import os

import pytest

pytest.importorskip("fastapi")
if "DATABASE_URL" not in os.environ:
    pytest.skip("set DATABASE_URL to run the API tests", allow_module_level=True)

from fastapi.testclient import TestClient

from simtriage import api


@pytest.fixture(scope="module")
def client():
    with TestClient(api.app) as c:
        with api.pool.connection() as db:
            db.execute("truncate night cascade")
        yield c


@pytest.fixture(scope="module")
def night(client):
    made = client.post("/api/nights")
    assert made.status_code == 201
    return client.get(f"/api/nights/{made.json()['id']}").json()


def test_a_night_ends_with_its_causes(night):
    assert night["state"] == "done"
    assert night["causes"]
    assert all(c["diff"].startswith("--- a/rtl/") for c in night["causes"])


def test_the_first_error_is_inside_the_wave_window(client, night):
    cause = next(c for c in night["causes"] if c["failures"])
    run = client.get(f"/api/causes/{cause['id']}/runs").json()[0]
    wave = client.get(f"/api/runs/{run['id']}/wave").json()
    assert wave["start"] <= run["first_error_at"] <= wave["end"]
    assert {s["name"] for s in wave["signals"]} >= {"clk", "take", "wb_data"}


def test_state_and_note_are_saved(client, night):
    path = f"/api/causes/{night['causes'][0]['id']}"
    assert client.patch(path, json={"state": "fixing"}).json()["state"] == "fixing"
    after = client.patch(path, json={"note": "see the rounding"}).json()
    assert (after["state"], after["note"]) == ("fixing", "see the rounding")
    assert client.patch(path, json={"state": "done"}).status_code == 422


def test_pages_of_failures_do_not_overlap(client, night):
    first = client.get("/api/failures?limit=5").json()
    second = client.get(f"/api/failures?limit=5&before={first[-1]['id']}").json()
    assert {r["id"] for r in first}.isdisjoint(r["id"] for r in second)


def test_events_end_when_the_night_is_done(client, night):
    assert '"state": "done"' in client.get(f"/api/nights/{night['id']}/events").text


def test_unknown_ids_give_404(client):
    assert client.get("/api/nights/999999").status_code == 404
    assert client.get("/api/runs/999999").status_code == 404
