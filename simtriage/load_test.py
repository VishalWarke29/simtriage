"""How fast the API answers with a million runs in the database."""
import json
import random
import statistics
import time
from pathlib import Path

from fastapi.testclient import TestClient

from . import api

RUNS = 1_000_000


def main():
    with TestClient(api.app) as client:
        with api.pool.connection() as db:
            have = db.execute("select count(*) as n from run").fetchone()["n"]
            if have < RUNS:
                db.execute("""
                    with n as (insert into night (state, tests, failed) select 'done', 2000, 400
                               from generate_series(1, 500) returning id),
                         c as (insert into cause (night_id, change_id, title, file, diff)
                               select id, 'C' || g, 'load test change', 'gpu.v', ''
                               from n, generate_series(1, 4) g returning id, night_id)
                    insert into run (night_id, cause_id, test, seed, result, signature, first_error_at)
                    select night_id, case when g % 5 = 0 then id end,
                           (array['random', 'small', 'burst', 'solid', 'slow', 'overlap'])[1 + g % 6], g,
                           case when g % 5 = 0 then 'fail' else 'pass' end,
                           case when g % 5 = 0 then 'CHECK' || g % 40 end, g * 10
                    from c, generate_series(1, 500) g""")
                db.execute("analyze")
            total = db.execute("select count(*) as n from run").fetchone()["n"]
            nights = [r["id"] for r in db.execute("select id from night").fetchall()]
            causes = [r["id"] for r in db.execute("select id from cause").fetchall()]
        rng = random.Random(1)
        paths = {
            "list of nights": lambda: "/api/nights",
            "one night with its causes": lambda: f"/api/nights/{rng.choice(nights)}",
            "failures of a cause": lambda: f"/api/causes/{rng.choice(causes)}/runs",
            "failures of a test, any page":
                lambda: f"/api/failures?test=burst&before={rng.randrange(1000, total)}",
        }
        times = {}
        for name, path in paths.items():
            took = []
            for _ in range(300):
                began = time.perf_counter()
                assert client.get(path()).status_code == 200
                took.append((time.perf_counter() - began) * 1000)
            took.sort()
            times[name] = {"p50_ms": round(statistics.median(took), 1), "p95_ms": round(took[284], 1)}
    out = {"runs_in_database": total, "times": times}
    (Path(__file__).resolve().parent.parent / "out" / "load.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
