"""Retrieval over the paragraphs one item carries.

In the distractor setting the candidate passages travel with the question, so retrieval is a local
operation over a handful of paragraphs. That is what keeps ``retriever``, ``top_k``, ``chunk_size``
and ``reranker`` active parameters of the search space instead of collapsed ones, without anybody
having to build a Wikipedia index.

What is implemented here is lexical: chunking, BM25 and a coverage reranker, all in pure Python, so
the whole pipeline stays testable offline. ``dense`` and ``hybrid`` need an embedder, which is a
provider call; this module refuses them rather than faking them.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

_WORD = re.compile(r"[a-z0-9']+")

RETRIEVERS = ("none", "bm25", "dense", "hybrid")


class EmbedderRequired(ValueError):
    """Raised when a configuration asks for a retriever this module cannot serve offline."""


@dataclass(frozen=True)
class Chunk:
    """A passage handed to the model, with the title it came from."""

    title: str
    text: str


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def chunk_paragraphs(
    paragraphs: Sequence[tuple[str, Sequence[str]]], chunk_size: int
) -> tuple[Chunk, ...]:
    """Pack whole sentences into chunks of at most ``chunk_size`` characters.

    A sentence is never split: a sentence longer than ``chunk_size`` becomes its own chunk, because
    cutting mid-sentence destroys exactly the evidence a multi-hop question needs.
    """
    if chunk_size < 1:
        raise ValueError(f"chunk_size must be at least 1, got {chunk_size}")

    chunks: list[Chunk] = []
    for title, sentences in paragraphs:
        current: list[str] = []
        length = 0
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            if current and length + 1 + len(sentence) > chunk_size:
                chunks.append(Chunk(title=title, text=" ".join(current)))
                current, length = [], 0
            current.append(sentence)
            length += len(sentence) + (1 if length else 0)
        if current:
            chunks.append(Chunk(title=title, text=" ".join(current)))
    return tuple(chunks)


class BM25:
    """Okapi BM25 over a small set of chunks, with the usual parameters.

    Small on purpose: the corpus is the handful of paragraphs of one item, so there is no index to
    persist and no approximation to tune.
    """

    def __init__(self, chunks: Sequence[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self._chunks = tuple(chunks)
        self._k1 = k1
        self._b = b
        self._tokens = [tokenize(chunk.text) for chunk in self._chunks]
        self._lengths = [len(tokens) for tokens in self._tokens]
        self._average_length = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0
        self._document_frequency: Counter[str] = Counter()
        for tokens in self._tokens:
            self._document_frequency.update(set(tokens))

    def score(self, query: str, index: int) -> float:
        total = 0.0
        counts = Counter(self._tokens[index])
        length = self._lengths[index] or 1
        documents = len(self._chunks)
        for term in tokenize(query):
            frequency = counts.get(term, 0)
            if not frequency:
                continue
            containing = self._document_frequency.get(term, 0)
            idf = math.log(1 + (documents - containing + 0.5) / (containing + 0.5))
            denominator = frequency + self._k1 * (
                1 - self._b + self._b * length / (self._average_length or 1)
            )
            total += idf * frequency * (self._k1 + 1) / denominator
        return total

    def rank(self, query: str, top_k: int) -> tuple[Chunk, ...]:
        """The ``top_k`` best-scoring chunks. A chunk that matches nothing is not returned."""
        if top_k < 1:
            raise ValueError(f"top_k must be at least 1, got {top_k}")
        scored = [(self.score(query, index), index) for index in range(len(self._chunks))]
        hits = sorted(
            (pair for pair in scored if pair[0] > 0),
            key=lambda pair: (-pair[0], pair[1]),
        )
        return tuple(self._chunks[index] for _, index in hits[:top_k])


def coverage_rerank(query: str, chunks: Sequence[Chunk]) -> tuple[Chunk, ...]:
    """Reorder by how many distinct query terms a chunk covers.

    A deliberately weak, transparent baseline. A cross-encoder reranker is a provider call and
    belongs in the runner, not here; naming this one for what it is keeps the study honest about
    what ``reranker = 1`` meant in a given release.
    """
    terms = set(tokenize(query))
    if not terms:
        return tuple(chunks)

    def coverage(indexed: tuple[int, Chunk]) -> tuple[float, int]:
        index, chunk = indexed
        present = terms & set(tokenize(chunk.text))
        return (-len(present) / len(terms), index)

    return tuple(chunk for _, chunk in sorted(enumerate(chunks), key=coverage))


def retrieve(
    paragraphs: Sequence[tuple[str, Sequence[str]]],
    question: str,
    retriever: str,
    top_k: int,
    chunk_size: int,
    reranker: Any = False,
    embedder: Embedder | None = None,
) -> tuple[Chunk, ...]:
    """Run the retrieval stage of a configuration over one item's paragraphs."""
    if retriever not in RETRIEVERS:
        raise ValueError(f"unknown retriever {retriever!r}; choose one of {list(RETRIEVERS)}")
    if retriever == "none":
        return ()
    if retriever in ("dense", "hybrid") and embedder is None:
        raise EmbedderRequired(
            f"retriever {retriever!r} needs an embedder; pass one or collect only lexical "
            f"configurations in this release"
        )

    chunks = chunk_paragraphs(paragraphs, chunk_size)
    ranked = BM25(chunks).rank(question, top_k=top_k)
    return coverage_rerank(question, ranked) if reranker else ranked
