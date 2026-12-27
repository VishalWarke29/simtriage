"""Find which changes broke a nightly regression.

Input: the list of changes since the last good version, and the failing logs.
Output: one cause per broken change, with the failures it explains.

1. Set aside runs that failed for reasons outside the design (no result line).
2. Group the rest by the first error, with numbers removed.
3. For each group, bisect one failure over the change list, looking for the change
   that brings in this error, not just any failure. Then check a few
   other members against that change; if one disagrees, bisect it as well.
4. Take the found changes out and run the failing tests again. A test that still
   fails has another cause that was hidden, so go back to step 2 with those.
"""
import random
import re
from collections import defaultdict
from dataclasses import dataclass, field

FIRST_ERROR = re.compile(r"^ERROR \[(\w+)\] @(\d+): (.*)$", re.M)


@dataclass
class Cause:
    change: str
    failures: list = field(default_factory=list)
    signatures: set = field(default_factory=set)
    hidden: bool = False


@dataclass
class Report:
    causes: list
    infra: list
    sims: int
    clean: bool


def finished(log):
    return "\nPASS " in log or "\nFAIL " in log


def signature(log):
    """The checker that fired first and its message, without the numbers."""
    m = FIRST_ERROR.search(log)
    if not m:
        return "no error line"
    return m.group(1) + " " + re.sub(r"=\S+", "=#", m.group(3))


def first_error_time(log):
    m = FIRST_ERROR.search(log)
    return int(m.group(2)) if m else 0


def shows(farm, changes, jobs, sig):
    """For each test: does it fail on this version with this first error?"""
    return ["\nPASS " not in log and signature(log) == sig for log in farm.run(changes, jobs)]


def bisect(farm, changes, job, sig):
    """Index of the change that brings this error into this test.

    Asking for the same error, not just for a failure, matters when two changes
    break the same test in different ways. The last version shows the error.
    """
    good, bad = 0, len(changes)
    while bad - good > 1:
        mid = (good + bad) // 2
        if shows(farm, changes[:mid], [job], sig)[0]:
            bad = mid
        else:
            good = mid
    return bad - 1


def explains(farm, changes, index, jobs, sig):
    """For each test: is the error absent just before this change and there with it?"""
    before = shows(farm, changes[:index], jobs, sig)
    after = shows(farm, changes[:index + 1], jobs, sig)
    return [a and not b for b, a in zip(before, after)]


def triage(farm, changes, failures, samples=3, seed=0):
    """`failures` maps (test, seed) to its log on the version with all changes."""
    rng = random.Random(seed)
    start = farm.sims
    infra = [j for j, log in failures.items() if not finished(log)]
    todo = {j: log for j, log in failures.items() if finished(log)}
    active = list(changes)
    causes = {}
    first_round = True

    while todo:
        groups = defaultdict(list)
        for job, log in todo.items():
            groups[signature(log)].append(job)

        for sig, jobs in sorted(groups.items(), key=lambda g: -len(g[1])):
            jobs.sort(key=lambda j: first_error_time(todo[j]))
            left = jobs
            while left:
                index = bisect(farm, active, left[0], sig)
                rest = left[1:]
                picked = rng.sample(rest, min(samples, len(rest)))
                if picked and not all(explains(farm, active, index, picked, sig)):
                    same = explains(farm, active, index, rest, sig)
                else:
                    same = [True] * len(rest)
                cause = causes.setdefault(active[index].id,
                                          Cause(active[index].id, hidden=not first_round))
                cause.signatures.add(sig)
                known = set(cause.failures)
                cause.failures += [j for j in [left[0]] + [j for j, s in zip(rest, same) if s]
                                   if j not in known]
                left = [j for j, s in zip(rest, same) if not s]

        active = [c for c in active if c.id not in causes]
        jobs = [j for j in failures if j not in infra]
        logs = farm.run(active, jobs)
        todo = {j: log for j, log in zip(jobs, logs) if "\nPASS " not in log}
        first_round = False

    return Report(list(causes.values()), infra, farm.sims - start, clean=True)
