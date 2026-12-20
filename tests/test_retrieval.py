"""Tests for local retrieval over the paragraphs an item carries."""

import pytest

from mollm_bench.retrieval import (
    BM25,
    Chunk,
    EmbedderRequired,
    chunk_paragraphs,
    coverage_rerank,
    retrieve,
)

PARAGRAPHS = (
    ("Arthur", ("Arthur's Magazine was an American periodical.", "It began in 1844.")),
    ("Women", ("First for Women is a woman's magazine.", "It was started in 1989.")),
    ("Noise", ("Penguins are flightless birds of the southern hemisphere.",)),
)


def test_chunking_never_splits_a_sentence():
    chunks = chunk_paragraphs(PARAGRAPHS, chunk_size=45)

    assert all(isinstance(chunk, Chunk) for chunk in chunks)
    for chunk in chunks:
        assert chunk.text.strip() == chunk.text
        assert chunk.text.endswith(".")


def test_a_sentence_longer_than_the_chunk_becomes_its_own_chunk():
    long_sentence = "word " * 50 + "end."
    chunks = chunk_paragraphs((("T", (long_sentence,)),), chunk_size=10)

    assert len(chunks) == 1
    assert chunks[0].text == long_sentence


def test_a_larger_chunk_size_packs_more_sentences_together():
    small = chunk_paragraphs(PARAGRAPHS, chunk_size=45)
    large = chunk_paragraphs(PARAGRAPHS, chunk_size=1000)

    assert len(large) < len(small)
    assert len(large) == 3, "one chunk per paragraph once everything fits"


def test_bm25_prefers_the_passage_that_holds_the_rare_term():
    """A term that appears in one passage only must outweigh one that appears everywhere."""
    chunks = chunk_paragraphs(PARAGRAPHS, chunk_size=1000)
    index = BM25(chunks)

    ranked = index.rank("penguins magazine", top_k=1)

    assert ranked[0].title == "Noise"


def test_bm25_weighs_a_rare_term_above_a_common_one():
    """Same passage, same term frequency: the only thing left to separate them is the IDF."""
    corpus = (
        Chunk(title="target", text="magazine penguins."),
        Chunk(title="a", text="magazine of the month."),
        Chunk(title="b", text="magazine weekly edition."),
        Chunk(title="c", text="magazine yearly edition."),
    )
    index = BM25(corpus)

    assert index.score("penguins", 0) > index.score("magazine", 0)


def test_bm25_returns_at_most_top_k_passages():
    index = BM25(chunk_paragraphs(PARAGRAPHS, chunk_size=1000))

    assert len(index.rank("magazine", top_k=2)) == 2
    assert len(index.rank("magazine", top_k=99)) == 2, "the third paragraph holds no query term"


def test_bm25_without_a_single_matching_term_returns_nothing():
    index = BM25(chunk_paragraphs(PARAGRAPHS, chunk_size=1000))

    assert index.rank("xylophone", top_k=3) == ()


def test_the_reranker_puts_the_passage_covering_more_query_terms_first():
    both = Chunk(title="both", text="Arthur magazine started in 1844.")
    one = Chunk(title="one", text="A magazine about many things.")

    reordered = coverage_rerank("arthur magazine", (one, both))

    assert reordered[0].title == "both"


def test_retrieval_is_off_when_the_configuration_says_so():
    assert retrieve(PARAGRAPHS, "anything", retriever="none", top_k=5, chunk_size=512) == ()


def test_a_dense_retriever_without_an_embedder_is_refused_not_faked():
    with pytest.raises(EmbedderRequired, match="dense"):
        retrieve(PARAGRAPHS, "magazine", retriever="dense", top_k=2, chunk_size=512)


def test_bm25_retrieval_honours_top_k_and_the_reranker_flag():
    without = retrieve(PARAGRAPHS, "magazine 1844", retriever="bm25", top_k=2, chunk_size=1000)
    with_rerank = retrieve(
        PARAGRAPHS, "magazine 1844", retriever="bm25", top_k=2, chunk_size=1000, reranker=True
    )

    assert len(without) == 2 and len(with_rerank) == 2
    assert {chunk.title for chunk in without} == {chunk.title for chunk in with_rerank}


def test_an_unknown_retriever_is_refused():
    with pytest.raises(ValueError, match="retriever"):
        retrieve(PARAGRAPHS, "magazine", retriever="telepathy", top_k=2, chunk_size=512)
