"""Score the triage on nights whose answer is known.

A night is a random mix of harmless and breaking changes in a random order. The
answer for a failing test comes from a separate check: which breaking changes
give this same first error in this test when they are the only change in the
design. If none does (two changes acting together), any that make it fail count.
"""
import json
import random
import statistics
import sys
import time
from pathlib import Path

from .changes import BUGS, HARMLESS
from .simulate import TESTS, Farm
from .triage import bisect, signature, triage

SEEDS = 12
OUT = Path(__file__).resolve().parent.parent / "out"


def night(rng, bugs):
    picked = rng.sample(HARMLESS, 20) + rng.sample(bugs, rng.randint(1, 4))
    rng.shuffle(picked)
    first = rng.randint(1, 100000)
    jobs = [(t, first + s) for t in TESTS for s in range(SEEDS)]
    return picked, jobs


def lose_some_runs(rng, failures, jobs, logs):
    """About 3% of runs die on the machine: the log stops before the result line."""
    for job, log in zip(jobs, logs):
        if rng.random() < 0.03:
            failures[job] = "\n".join(log.split("\n")[:1])
    return failures


def score_night(rng, bugs):
    farm = Farm()
    changes, jobs = night(rng, bugs)
    logs = farm.run(changes, jobs)
    failures = {j: log for j, log in zip(jobs, logs) if "\nPASS " not in log}
    failures = lose_some_runs(rng, failures, jobs, logs)
    lost = {j for j, log in failures.items() if "\nPASS " not in log and "\nFAIL " not in log}
    real = [j for j in failures if j not in lost]

    began = time.time()
    report = triage(farm, changes, failures)
    seconds = time.time() - began

    # The answer key, from single-change designs.
    broke, same = {}, {}
    for c in (c for c in changes if c.bug):
        alone = dict(zip(jobs, farm.run([c], jobs)))
        broke[c.id] = {j: "\nPASS " not in log for j, log in alone.items()}
        same[c.id] = {j: broke[c.id][j] and signature(alone[j]) == signature(failures[j])
                      for j in real}
    answer = {j: {b for b in broke if same[b][j]} or {b for b in broke if broke[b][j]}
              for j in real}
    visible = {b for b, hit in broke.items() if any(hit[j] for j in jobs)}
    found = {c.change for c in report.causes}

    given = {j: c.change for c in report.causes if not c.hidden for j in c.failures}
    right = sum(given.get(j) in answer[j] for j in real)

    # Comparison 1: bisect only the first failure of the night, as people often do.
    one = changes[bisect(Farm(), changes, real[0], signature(failures[real[0]]))].id if real else None

    # Comparison 2: bisect every failure on its own.
    alone = Farm()
    for j in real:
        bisect(alone, changes, j, signature(failures[j]))

    return dict(changes=len(changes), bugs=len(visible), planted=len(broke), failures=len(real),
                right=right, found=len(found & visible),
                wrong=len(found - set(broke)), found_by_one_bisect=int(one in visible),
                infra=len(lost), infra_right=len(lost & set(report.infra)),
                infra_wrong=len(set(report.infra) - lost), sims=report.sims,
                sims_each=alone.sims, seconds=round(seconds, 2),
                all_found=found >= visible,
                multi=len(visible) > 1)


def main(nights=60, seed=2027, bugs=None, name="results.json"):
    rng = random.Random(seed)
    rows = [score_night(rng, bugs or BUGS) for _ in range(nights)]
    total = lambda k: sum(r[k] for r in rows)
    result = {
        "nights": nights,
        "tests_per_night": len(TESTS) * SEEDS,
        "failing_tests": total("failures"),
        "breaking_changes": total("bugs"),
        "breaking_changes_found": total("found"),
        "found_by_one_bisect_per_night": total("found_by_one_bisect"),
        "harmless_changes_blamed": total("wrong"),
        "nights_all_found": sum(r["all_found"] for r in rows),
        "failures_given_right_cause": total("right"),
        "failures_right_pct": round(100 * total("right") / total("failures"), 1),
        "lost_runs": total("infra"),
        "lost_runs_set_aside": total("infra_right"),
        "design_failures_called_lost": total("infra_wrong"),
        "sims_per_night_median": statistics.median(r["sims"] for r in rows),
        "sims_total": total("sims"),
        "sims_if_every_failure_is_bisected": total("sims_each"),
        "seconds_per_night_median": statistics.median(r["seconds"] for r in rows),
        "rows": rows,
    }
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    return result


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:3]))
