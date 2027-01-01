"""The two components of the proposed method that are judged by what they deliver (ADR 0053).

The verdicts are made by hand: a method that always delivers more than its own ablation, one that
always delivers less, and one that is the same. What each ablation removes is tested on the search.
"""

import random
from dataclasses import replace

import pytest
from scripts.comparison import ABLATIONS, METHODS

from mollm_bench import proposed
from mollm_bench.ablations import COMPONENTS, compare, main, write_tables
from mollm_bench.external import encode
from mollm_bench.problem import TabularProblem
from mollm_bench.proposed import ProposedMethod
from mollm_bench.reevaluation import METHOD, PLANNED_SEEDS, Paired, judge
from mollm_bench.study import START, run, write_results
from tests.test_proposed import wide_world
from tests.test_report import Picks, Spends, files, study, world

NO_INVERSE, NO_INSTABILITY = COMPONENTS


def other_instability(problem):
    """The same table with an instability drawn anew in every repetition."""
    rng = random.Random(7)
    return TabularProblem(
        records={
            problem.space.canonical_key(one): [
                replace(reading, instability=rng.uniform(0.0, 0.5))
                for reading in problem.repetitions(one)
            ]
            for one in problem.catalogue()
        },
        space=problem.space,
        scenario=problem.scenario,
    )


def path(method, problem, seed=1):
    return [one.key for one in run(method, problem, budget=60, seed=seed).history]


def test_each_ablation_signs_its_runs_and_stays_out_of_the_ten():
    made = {name: make() for name, make in ABLATIONS.items()}

    assert set(made) == set(COMPONENTS)
    assert not set(made) & set(METHODS)
    assert {name: one.name for name, one in made.items()} == {name: name for name in COMPONENTS}


def test_two_components_are_never_removed_at_once():
    """A difference would then belong to neither."""
    with pytest.raises(ValueError, match="one component"):
        ProposedMethod(inverse=False, reevaluate=False)
    with pytest.raises(ValueError, match="one component"):
        ProposedMethod(inverse=False, instability=False)


def test_without_the_inverse_model_a_proposal_is_the_incumbent_moved(monkeypatch):
    """Nothing is fitted, and with no noise added the proposal is the incumbent itself."""
    problem = wide_world()
    asked = []
    real = proposed.nearest

    def spy(vector, choices, space):
        asked.append(tuple(vector))
        return real(vector, choices, space)

    monkeypatch.setattr(proposed, "nearest", spy)
    monkeypatch.setattr(
        proposed.InverseModel, "fit", lambda *_, **__: pytest.fail("a model was fitted")
    )
    run(ProposedMethod(inverse=False, step=0.0), problem, budget=50, seed=1)

    measured = {encode(one, problem.space) for one in problem.catalogue()}
    assert asked and set(asked) <= measured


def test_without_the_instability_the_search_never_hears_of_it():
    """The method takes another path when only the instability changes. The ablation does not."""
    problem, changed = wide_world(), other_instability(wide_world())

    for seed in (1, 2, 3):
        blind = ProposedMethod(instability=False)
        assert path(blind, problem, seed) == path(blind, changed, seed)
    assert path(ProposedMethod(), problem) != path(ProposedMethod(), changed)


@pytest.mark.parametrize("name", COMPONENTS)
def test_an_ablation_starts_where_every_method_does_and_still_looks_twice(name):
    """All else stays: the shared twenty, the whole budget, and the rule of the leader."""
    whole = run(ProposedMethod(), wide_world(), budget=50, seed=2)
    without = run(ABLATIONS[name](), wide_world(), budget=50, seed=2)

    assert [o.key for o in without.history[:START]] == [o.key for o in whole.history[:START]]
    assert without.evaluations == 50
    assert len({one.key for one in without.history}) < 50


def test_a_component_is_judged_by_what_it_adds_to_the_delivery():
    """The first row beats the second everywhere, on every seed."""
    better, worse = Picks(METHOD, 0), Picks(NO_INVERSE, 1)
    problem = world()

    verdict = compare(planned(problem, better, worse), [problem])[NO_INVERSE]
    (one,) = verdict.tables.values()
    assert (one.status, verdict.outcome) == ("supported", "open")
    assert one.delivered > 0

    swapped = planned(problem, Picks(METHOD, 1), Picks(NO_INVERSE, 0))
    verdict = compare(swapped, [problem])[NO_INVERSE]
    (one,) = verdict.tables.values()
    assert (one.status, verdict.outcome) == ("contradicted", "fails")
    assert one.delivered < 0


def planned(problem, *methods):
    """Runs of the design: ``Spends`` reads one row to the end, here the row of the pick."""
    return study([problem], [Row(one.name, one.rows[0]) for one in methods], seeds=31, budget=200)


class Row(Spends):
    def __init__(self, name, row):
        super().__init__(name)
        self.row = row

    def search(self, oracle):
        config = oracle.candidates[self.row]
        while oracle.remaining > 0:
            oracle.evaluate(config)
        return [config]


def test_two_equal_methods_leave_the_table_unresolved():
    problem = world()
    runs = planned(problem, Picks(METHOD, 0), Picks(NO_INSTABILITY, 0))

    (one,) = compare(runs, [problem])[NO_INSTABILITY].tables.values()

    assert one.status == "unresolved"
    assert one.delivered == 0.0


def test_runs_outside_the_design_are_described_and_never_judged():
    problem = world()
    methods = [Row(METHOD, 0), Row(NO_INVERSE, 1)]

    for changes in ({"seeds": 30, "budget": 200}, {"seeds": 31, "budget": 50}):
        runs = study([problem], methods, **changes)
        (one,) = compare(runs, [problem])[NO_INVERSE].tables.values()
        assert one.status == "outside", changes


def test_a_run_cut_short_or_without_its_pair_is_refused():
    problem = world()
    runs = planned(problem, Picks(METHOD, 0), Picks(NO_INVERSE, 1))

    with pytest.raises(ValueError, match="seeds"):
        compare(runs[:-1], [problem])
    with pytest.raises(ValueError, match="evaluations"):
        compare([replace(runs[0], evaluations=199), *runs[1:]], [problem])
    with pytest.raises(ValueError, match="no ablation"):
        compare(runs[:31], [problem])


def test_the_tables_say_what_was_removed_and_never_name_another_method():
    """The file of the ten methods comes in whole. Nothing about the other nine goes out."""
    problem = world()
    runs = planned(problem, Picks(METHOD, 0), Picks(NO_INVERSE, 1), Picks("nsga2", 0))

    text = write_tables(compare(runs, [problem]))

    assert "modelo inverso" in text and "apoiado" in text
    assert "nsga2" not in text


def test_the_command_reads_both_files_and_writes_one(tmp_path):
    _, _, release, *_ = files(tmp_path)
    first, second = tmp_path / "ten.jsonl", tmp_path / "ablations.jsonl"
    write_results(first, study([world()], [Row(METHOD, 0)]))
    write_results(second, study([world()], [Row(NO_INVERSE, 1)]))
    out = tmp_path / "ablations.md"

    assert main([str(first), str(second), "--release", release, "--out", str(out)]) == 0
    assert "fora do desenho" in out.read_text(encoding="utf-8")


def test_the_command_refuses_a_release_without_its_reference(tmp_path, capsys):
    runs, _, release, *_ = files(tmp_path, reference=False)

    assert main([runs, "--release", release, "--out", str(tmp_path / "ablations.md")]) == 2
    assert not (tmp_path / "ablations.md").exists()


def test_each_conclusion_is_written_as_the_criterion_says_it():
    """Nine tables by hand: silent, all in favour, and one against."""
    same, more, less = (0.0,) * 31, (0.1,) * 31, (-0.1,) * 31

    def text(*deliveries):
        tables = {
            ("t", str(i)): Paired(
                seeds=PLANNED_SEEDS,
                budget=200,
                belief=tuple(-value for value in one),
                delivered=one,
                aside={"three": one, "belief_error": one},
            )
            for i, one in enumerate(deliveries)
        }
        return write_tables({NO_INVERSE: judge(tables)})

    assert "Nao se justifica: nao foi apoiado em nenhuma das 9" in text(*[same] * 9)
    assert "Justificado: apoiado em 9 tabelas" in text(*[more] * 9)
    assert "Nao se justifica: contrariado em 1 das 9" in text(*[more] * 8, less)
    assert "Em aberto: 1 das 9 tabelas" in text(more)
