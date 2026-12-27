"""Run one night, triage it and write every step to PostgreSQL."""
import difflib
import random

from .changes import ALL, BUGS
from .evaluate import lose_some_runs, night
from .simulate import Farm, sources
from .triage import finished, first_error_time, signature, triage


def diff_of(change):
    before, after = sources([]), sources([change])
    return "".join(difflib.unified_diff(
        before[change.file].splitlines(True), after[change.file].splitlines(True),
        f"a/rtl/{change.file}", f"b/rtl/{change.file}", n=3))


def create_night(db):
    return db.execute("insert into night default values returning id").fetchone()["id"]


def run_night(db, night_id, seed):
    rng = random.Random(seed)
    farm = Farm()
    changes, jobs = night(rng, BUGS)
    with db.cursor() as cur:
        cur.executemany("insert into night_change values (%s, %s, %s, %s, %s)",
                        [(night_id, i, c.id, c.title, c.file) for i, c in enumerate(changes)])

    logs = dict(zip(jobs, farm.run(changes, jobs)))
    failures = {j: log for j, log in logs.items() if "\nPASS " not in log}
    failures = lose_some_runs(rng, failures, jobs, list(logs.values()))
    logs.update(failures)
    db.execute("update night set state = 'finding causes', tests = %s, failed = %s where id = %s",
               (len(jobs), len(failures), night_id))

    report = triage(farm, changes, failures)
    cause_of = {}
    for cause in report.causes:
        change = ALL[cause.change]
        row = db.execute(
            "insert into cause (night_id, change_id, title, file, diff, hidden)"
            " values (%s, %s, %s, %s, %s, %s) returning id",
            (night_id, change.id, change.title, change.file, diff_of(change), cause.hidden)).fetchone()
        for job in cause.failures:
            cause_of.setdefault(job, row["id"])

    rows = []
    for (test, s), log in logs.items():
        failed = (test, s) in failures
        result = "pass" if not failed else "fail" if finished(log) else "lost"
        rows.append((night_id, cause_of.get((test, s)), test, s, result,
                     signature(log) if result == "fail" else None,
                     first_error_time(log) if result == "fail" else None,
                     log if failed else ""))
    with db.cursor() as cur:
        cur.executemany(
            "insert into run (night_id, cause_id, test, seed, result, signature, first_error_at, log)"
            " values (%s, %s, %s, %s, %s, %s, %s, %s)", rows)
    db.execute("update night set state = 'done', sims = %s where id = %s",
               (farm.sims, night_id))
    return report


def changes_of(db, night_id):
    rows = db.execute("select change_id from night_change where night_id = %s order by position",
                      (night_id,)).fetchall()
    return [ALL[r["change_id"]] for r in rows]
