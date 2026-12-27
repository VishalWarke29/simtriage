"""HTTP API and web page for the triage results."""
import asyncio
import json
import os
import random
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from .simulate import Farm
from .store import changes_of, create_night, run_night
from .wave import window

HERE = Path(__file__).resolve().parent
DATABASE = os.environ.get("DATABASE_URL", "postgresql://postgres@localhost:5433/simtriage")
pool = ConnectionPool(DATABASE, min_size=2, max_size=10, open=False,
                      kwargs={"row_factory": dict_row, "autocommit": True})
farm = Farm()


@asynccontextmanager
async def lifespan(app):
    pool.open(wait=True)
    with pool.connection() as db:
        db.execute((HERE / "schema.sql").read_text())
    yield
    pool.close()


app = FastAPI(title="SimTriage", lifespan=lifespan)


def rows(sql, *args):
    with pool.connection() as db:
        return db.execute(sql, args).fetchall()


def one(sql, *args):
    found = rows(sql, *args)
    if not found:
        raise HTTPException(404, "not found")
    return found[0]


class CauseEdit(BaseModel):
    state: Literal["open", "fixing", "fixed", "not a bug"] | None = None
    note: str | None = Field(None, max_length=2000)


@app.get("/api/nights")
def nights(limit: int = Query(50, le=200)):
    return rows("""select n.*, (select count(*) from cause c where c.night_id = n.id) as causes,
                          (select count(*) from cause c where c.night_id = n.id
                            and c.state in ('open', 'fixing')) as open
                   from night n order by n.id desc limit %s""", limit)


@app.post("/api/nights", status_code=201)
def start_night(work: BackgroundTasks):
    with pool.connection() as db:
        night_id = create_night(db)

    def run():
        with pool.connection() as db:
            try:
                run_night(db, night_id, random.randrange(10**6))
            except Exception:
                db.execute("update night set state = 'stopped by an error' where id = %s", (night_id,))
                raise

    work.add_task(run)
    return {"id": night_id}


@app.get("/api/nights/{night_id}")
def night_detail(night_id: int):
    night = one("select * from night where id = %s", night_id)
    night["changes"] = rows("select position, change_id, title, file from night_change"
                            " where night_id = %s order by position", night_id)
    night["causes"] = rows("""select c.*, count(r.id) as failures,
                                     array_remove(array_agg(distinct r.test), null) as tests,
                                     array_remove(array_agg(distinct r.signature), null) as signatures
                              from cause c left join run r on r.cause_id = c.id
                              where c.night_id = %s group by c.id
                              order by count(r.id) desc, c.id""", night_id)
    night["lost"] = one("select count(*) as n from run where night_id = %s and result = 'lost'",
                        night_id)["n"]
    return night


@app.get("/api/nights/{night_id}/events")
async def night_events(night_id: int):
    """Sends the state of a night each time it changes, until it is done."""
    async def stream():
        last = None
        while True:
            row = await asyncio.to_thread(one, "select id, state, tests, failed, sims from night"
                                               " where id = %s", night_id)
            if row != last:
                last = row
                yield f"data: {json.dumps(row)}\n\n"
            if row["state"] in ("done", "stopped by an error"):
                return
            await asyncio.sleep(0.3)
    return StreamingResponse(stream(), media_type="text/event-stream")


@app.patch("/api/causes/{cause_id}")
def edit_cause(cause_id: int, edit: CauseEdit):
    return one("""update cause set state = coalesce(%s, state), note = coalesce(%s, note)
                  where id = %s returning id, state, note""", edit.state, edit.note, cause_id)


@app.get("/api/causes/{cause_id}/runs")
def cause_runs(cause_id: int, limit: int = Query(20, le=100)):
    return rows("""select id, test, seed, signature, first_error_at from run
                   where cause_id = %s order by first_error_at limit %s""", cause_id, limit)


@app.get("/api/failures")
def failures(test: str | None = None, signature: str | None = None, before: int | None = None,
             limit: int = Query(50, le=200)):
    """Failures from every night, newest first. `before` is the last id of the previous page."""
    where, args = ["result <> 'pass'"], []
    for clause, value in (("test = %s", test), ("signature = %s", signature), ("id < %s", before)):
        if value is not None:
            where.append(clause)
            args.append(value)
    return rows(f"""select id, night_id, cause_id, test, seed, result, signature, first_error_at
                    from run where {' and '.join(where)} order by id desc limit %s""", *args, limit)


@app.get("/api/runs/{run_id}")
def run_detail(run_id: int):
    return one("select * from run where id = %s", run_id)


@app.get("/api/runs/{run_id}/wave")
def run_wave(run_id: int):
    run = one("select * from run where id = %s", run_id)
    if run["result"] != "fail":
        raise HTTPException(409, "this run has no first error to show")
    with pool.connection() as db:
        changes = changes_of(db, run["night_id"])
    return window(farm, changes, run["test"], run["seed"], run["first_error_at"])


page = HERE.parent / "web" / "dist"
if page.exists():
    app.mount("/", StaticFiles(directory=page, html=True))
