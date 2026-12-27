# SimTriage: Find the Change That Broke the Chip Tests

![tests](https://github.com/VishalWarke29/simtriage/actions/workflows/tests.yml/badge.svg)

Every night a chip team runs its tests on the newest version of the design. In the morning many tests are red, and someone has to work out which of the day's changes broke them. SimTriage does that work: it finds the change behind each failure and shows its diff, the log and the waveform at the first error on one page.

Stack: TypeScript, React, Python, FastAPI, PostgreSQL, Verilog (Icarus Verilog), pytest, Vitest

## What it runs on

- **The design:** a small graphics pipeline in Verilog. Four command queues, a round-robin arbiter, a rasterizer, a blend unit and a 16x16 framebuffer.
- **The tests:** a self-checking testbench with a reference model. Six kinds of random tests check queue order, fairness, covered pixels, colors, counters and the final picture.
- **A night:** 20 harmless changes and 1 to 4 breaking ones in random order, then 72 tests. Some harmless changes look risky, such as removing a bypass that can never fire. About 3% of runs die on the machine, as they do in real life.

The changes are planted, so the right answer is known and the result can be scored.

## How it finds the change

1. Runs with no result line are set aside. The machine lost them; the design is not to blame.
2. Failures are grouped by their first error, without the numbers.
3. One failure per group is bisected over the list of changes. A few others are checked against the answer, and bisected too if they disagree.
4. The found changes are taken out and the failing tests run again. Whatever still fails was hidden behind another bug, so the search goes on until every test passes.

The first version asked "when did this test start to fail?" With two bugs in the same night that often names the wrong one. It now asks "when did *this error* first appear in this test?"

## Measured results

From `python -m simtriage.evaluate 60 2027`, saved in `out/results.json`.

| 60 nights, 3,772 failing tests | Result |
|---|---|
| Breaking changes found | 149 of 149 |
| Harmless changes blamed | 1 |
| Failures given the right cause | 97.7% |
| Lost runs set aside | 117 of 117 |
| Simulations needed | 8,525 (17,403 if every failure is bisected) |
| Time to find the causes of one night (median) | 2.7 seconds on 2 cores |
| Breaking changes found by bisecting only the first failure | 60 of 149 |

From `python -m simtriage.load_test`, with 1,000,288 runs in the database: every page of the API answers in under 3 ms at the 95th percentile, measured inside one process without a network.

## Limits

- The design is tiny and a test takes well under a second. On a real chip one simulation can take hours, so the number of simulations matters more than the seconds here.
- The 16 kinds of bugs were written for this project. Real bugs are more varied.
- The one wrong answer came from changes that act together. Bisecting assumes that a single change brings the error in.

## Run it

Needs Python 3.12+, Node 22+, PostgreSQL and Icarus Verilog (`apt install iverilog`).

```
pip install -r requirements.txt
(cd web && npm ci && npm run build)
createdb simtriage
export DATABASE_URL=postgresql://localhost/simtriage
uvicorn simtriage.api:app
```

Open http://localhost:8000 and press "Run a night".

Tests: `python -m pytest -q tests` and `npm test` in `web`.
