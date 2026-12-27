import pytest

from simtriage.changes import ALL, BUGS, HARMLESS
from simtriage.simulate import TESTS, ChangeDoesNotApply, Farm, sources
from simtriage.triage import bisect, signature, triage

JOBS = [(t, s) for t in TESTS for s in range(1, 7)]


@pytest.fixture(scope="module")
def farm():
    return Farm()


def mix(*bugs, at):
    """Fifteen harmless changes with each bug put in at its place."""
    changes = HARMLESS[:15]
    for bug, place in zip(bugs, at):
        changes = changes[:place] + [ALL[bug]] + changes[place:]
    return changes


def failing(farm, changes):
    return {j: log for j, log in zip(JOBS, farm.run(changes, JOBS)) if "\nPASS " not in log}


def test_the_design_is_right_without_changes(farm):
    assert not any(farm.fails([], JOBS))


def test_harmless_changes_break_nothing(farm):
    assert not any(farm.fails(HARMLESS, JOBS))


@pytest.mark.parametrize("bug", BUGS, ids=lambda b: b.id)
def test_every_bug_is_seen_by_some_test(farm, bug):
    assert any(farm.fails([bug], JOBS))


def test_a_change_that_does_not_fit_is_refused():
    with pytest.raises(ChangeDoesNotApply):
        sources([ALL["B09"], ALL["B09"]])


@pytest.mark.parametrize("place", [0, 7, 15])
def test_one_bug_is_found_wherever_it_landed(farm, place):
    changes = mix("B09", at=[place])
    report = triage(farm, changes, failing(farm, changes))
    assert [c.change for c in report.causes] == ["B09"]


def test_the_change_that_brought_this_error_is_named_not_the_first_one_that_failed(farm):
    changes = mix("B10", "B04", at=[2, 9])
    logs = failing(farm, changes)
    job = next(j for j, log in logs.items() if signature(log).startswith("QUEUE"))
    assert changes[bisect(farm, changes, job, signature(logs[job]))].id == "B04"


def test_a_bug_hidden_behind_another_one_is_found(farm):
    changes = mix("B10", "B16", at=[3, 11])
    report = triage(farm, changes, failing(farm, changes))
    found = {c.change: c.hidden for c in report.causes}
    assert set(found) == {"B10", "B16"}


def test_a_lost_run_is_not_called_a_design_bug(farm):
    changes = mix("B09", at=[5])
    failures = failing(farm, changes) | {("solid", 99): "INFO test=solid seed=99"}
    report = triage(farm, changes, failures)
    assert report.infra == [("solid", 99)]
    assert [c.change for c in report.causes] == ["B09"]


def test_the_signature_ignores_numbers_but_not_the_checker():
    a = "INFO\nERROR [COVER] @115000: where=1 expected=49 got=65\nFAIL errors=1"
    b = "INFO\nERROR [COVER] @95000: where=7 expected=2 got=3\nFAIL errors=1"
    assert signature(a) == signature(b) != signature(a.replace("COVER", "QUEUE"))
