# The evidence bar as coded: false-change rate and power, measured (2026-12-09)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, a threshold or a plan file. Chunks 25.4 and 25.5 of `plan/25-loop-and-paper-path-fixes.md`, findings SIM-A to SIM-F of `docs/experiments/analysis-engine-audit-2026-12-08.md`.

**ADR-0036 stands.** The bar in `scripts/loop_decision.py` is unchanged: 0.95 Deflated Sharpe, 60 forward sessions, 20 of dwell, one change in 20 sessions, a strict beat of the never-change shadow, not fragile. A change to the bar is the owner's, by a new ADR (question Q-bar in the plan). No rule was tried and the attempt count does not move. Synthetic returns only: no file under `data/`, no network, no broker, nothing from the holdout.

## What was run

- Harness: `scripts/bar_sim.py`. A seeded generator and a numpy copy of `loop_decision.evidence` (`vec_pass`) for the first change. `tests/test_bar_sim.py` shows the copy equal to the real `evidence()` at every (path, candidate, session) point of seeded cases (no edge and edge, K of 1 and 5, N of K + 1 and 168; 0 disagreements, the same first-pass session on every path, and in every cell and every N both passes and refusals are seen), and an edit to the bar's logic in the real module breaks that equality. The copy reads the numbers (`DSR_BAR`, `MIN_CHALLENGER_SESSIONS`, `MIN_DWELL`) from the real module, so an edit to a number does not break the equality: the A9 bounds test and the recorded-run test catch that (the copy with the bar at 0.90 leaves the bounds).
- Returns: Gaussian, 15% yearly volatility, every pair of rules correlated through one common factor, equity from $2,000 rounded to cents. A session is a curve point; session t has t - 1 daily returns. The loop changes on session t when any candidate passes the six limbs on it, with a look every session (the daily loop). First change only: no change logged, the shadow is the rule in force, no fragile mark.
- Seed 20261208, one stream per cell name, drawn 250 paths at a time. The CI run (1,500 paths a cell) is the first 1,500 paths of the recorded run. Recorded run: 20,000 paths for each of the five CI cells, for the same cells with the bar at 0.90, and for the near-clones; 5,000 paths for each of the 48 rows of the overnight grid; 5,000 paths for each cell of the power sweep. Intervals are Wilson 95%, in brackets.
- Reproduce: `python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run full --paths 20000 --grid-paths 5000` (8 minutes 36 seconds on a 4-core machine) and `--run a10 --paths 20000`. Raw output: `results/analysis-bar-sim-2026-12-09/` (`run.json`, `ci_cells_full.json`, `ci_cells_bar090.json`, `grid.json`, `sweep.json`, `nearclone.json`, `a10_reference.json`). It sits in a folder, not a top-level `results/NNNN-*.json`, so `engine.trials.from_results_dir` does not count it into N.
- The CI cells (five cells, two values of N, 1,500 paths) take about 5 seconds.

## False-change rate and power (CI cells)

Share of paths on which the loop changes by 60, 250 and 500 sessions. Every rule is at yearly Sharpe 0.7 except where the cell says. N is K + 1 (an empty registry, as coded) or 168 (the registry's N today).

| Cell | N | by 60 | by 250 | by 500 |
|---|---|---|---|---|
| no edge, K=1, rho 0.5 | 2 | 4.0% (3.7-4.2) | 22.9% (22.4-23.5) | 34.8% (34.2-35.5) |
| no edge, K=1, rho 0.5 | 168 | 0.6% (0.5-0.7) | 10.0% (9.6-10.4) | 17.9% (17.3-18.4) |
| no edge, K=5, rho 0.9 | 6 | 7.1% (6.8-7.5) | 33.9% (33.2-34.6) | 47.6% (46.9-48.3) |
| no edge, K=5, rho 0.9 | 168 | 3.0% (2.8-3.2) | 19.5% (19.0-20.1) | 30.2% (29.6-30.9) |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 2 | 5.0% (4.7-5.3) | 31.2% (30.5-31.8) | 47.4% (46.7-48.1) |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 168 | 0.6% (0.5-0.7) | 12.7% (12.3-13.2) | 22.7% (22.1-23.3) |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 6 | 4.3% (4.0-4.6) | 28.9% (28.2-29.5) | 44.7% (44.0-45.4) |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 168 | 0.2% (0.1-0.3) | 4.4% (4.2-4.7) | 9.7% (9.2-10.1) |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 2 | 3.4% (3.2-3.7) | 19.5% (19.0-20.1) | 27.9% (27.3-28.5) |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 168 | 0.6% (0.5-0.7) | 8.4% (8.0-8.8) | 14.5% (14.0-15.0) |

Power: the share of paths on which the last candidate (the edge, or one of the identical candidates in the no-edge cell) is among those that pass.

| Cell | N | by 60 | by 250 | by 500 |
|---|---|---|---|---|
| no edge, K=5, rho 0.9 | 6 | 2.9% (2.7-3.2) | 18.5% (18.0-19.1) | 28.3% (27.7-29.0) |
| no edge, K=5, rho 0.9 | 168 | 1.3% (1.1-1.4) | 10.2% (9.8-10.7) | 17.1% (16.6-17.7) |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 2 | 5.0% (4.7-5.3) | 31.2% (30.5-31.8) | 47.4% (46.7-48.1) |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 168 | 0.6% (0.5-0.7) | 12.7% (12.3-13.2) | 22.7% (22.1-23.3) |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 6 | 1.4% (1.2-1.6) | 13.6% (13.1-14.1) | 25.2% (24.6-25.8) |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 168 | 0.1% (0.0-0.1) | 1.8% (1.7-2.0) | 4.9% (4.6-5.2) |

- SIM-A: with no edge in any rule the bar logs a change in a third of paths (one candidate, N as coded) to a half (five correlated candidates) by 500 sessions, and in 18% to 30% at N=168. Sharpe 0 gives less (grid below). In the Sharpe 0.7 cells the loop's rate is never near the 5% of one look.
- SIM-B: an edge of 1.0 against 0.7 is seen in 31% of paths by 250 sessions at N as coded and 12.7% at N=168; beside four no-edge candidates its own pass rate is 13.6% (N as coded) and 1.8% (N=168). A worse rule (0.5 against 0.7) passes 0.85 times as often as a clone by 250 sessions (N as coded: 19.5% against 22.9%) and 0.84 times at N=168.
- The rate rises with the looks in every cell (60, 250, 500 sessions).

## SIM-D: the looks

| Cell | N | every session by 250 | one look on 250 | every session by 500 | one look on 500 |
|---|---|---|---|---|---|
| no edge, K=1, rho 0.5 | 2 | 22.9% | 7.9% | 34.8% | 12.7% |
| no edge, K=1, rho 0.5 | 168 | 10.0% | 1.5% | 17.9% | 2.8% |
| no edge, K=5, rho 0.9 | 6 | 33.9% | 13.5% | 47.6% | 20.6% |
| no edge, K=5, rho 0.9 | 168 | 19.5% | 6.4% | 30.2% | 11.1% |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 2 | 31.2% | 12.9% | 47.4% | 22.6% |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 168 | 12.7% | 2.2% | 22.7% | 4.4% |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 6 | 28.9% | 11.7% | 44.7% | 20.9% |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 168 | 4.4% | 1.2% | 9.7% | 3.0% |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 2 | 19.5% | 5.5% | 27.9% | 7.9% |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 168 | 8.4% | 1.0% | 14.5% | 1.8% |

Looking every session from 60 to 250 passes about 2.4 to 8 times as often (2.41 at edge K=1 N=2 to 8.18 at worse K=1 N=168) as one look on session 250. The 0.95 is a fixed-sample bar, re-run every session with no allowance for the looks.

## The copy with the bar at 0.90

The same cells with `DSR_BAR` read as 0.90 (the real module is not edited; the copy takes the bar as an argument). Every cell leaves its bounds at 250 and 500 sessions, which is what `tests/test_bar_sim.py` pins.

| Cell | N | by 250 at 0.95 | by 250 at 0.90 | by 500 at 0.95 | by 500 at 0.90 |
|---|---|---|---|---|---|
| no edge, K=1, rho 0.5 | 2 | 22.9% | 36.5% | 34.8% | 50.0% |
| no edge, K=1, rho 0.5 | 168 | 10.0% | 18.6% | 17.9% | 29.9% |
| no edge, K=5, rho 0.9 | 6 | 33.9% | 49.5% | 47.6% | 63.9% |
| no edge, K=5, rho 0.9 | 168 | 19.5% | 32.0% | 30.2% | 45.6% |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 2 | 31.2% | 45.6% | 47.4% | 62.9% |
| edge 1.0 vs 0.7, K=1, rho 0.5 | 168 | 12.7% | 22.6% | 22.7% | 36.3% |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 6 | 28.9% | 47.3% | 44.7% | 65.1% |
| edge 1.0 beside four at 0.7, K=5, rho 0.5 | 168 | 4.4% | 11.4% | 9.7% | 20.9% |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 2 | 19.5% | 31.4% | 27.9% | 41.7% |
| worse 0.5 vs 0.7, K=1, rho 0.5 | 168 | 8.4% | 17.1% | 14.5% | 26.2% |

## The overnight grid (SIM-A)

Every rule at one true yearly Sharpe, 5,000 paths a row. (Rows for N as coded use N = K + 1.)

| Every rule at yearly Sharpe | K | rho | N as coded: by 250 | by 500 | N=168: by 250 | by 500 |
|---|---|---|---|---|---|---|
| 0.0 | 1 | 0.0 | 5.2% | 7.1% | 1.0% | 1.4% |
| 0.0 | 1 | 0.5 | 10.0% | 12.9% | 3.2% | 4.5% |
| 0.0 | 1 | 0.9 | 12.8% | 16.0% | 7.2% | 9.4% |
| 0.0 | 1 | 0.99 | 12.7% | 16.6% | 10.4% | 13.7% |
| 0.0 | 5 | 0.0 | 0.9% | 1.2% | 0.0% | 0.0% |
| 0.0 | 5 | 0.5 | 9.4% | 12.8% | 0.6% | 1.0% |
| 0.0 | 5 | 0.9 | 15.1% | 19.4% | 7.1% | 9.3% |
| 0.0 | 5 | 0.99 | 18.3% | 23.0% | 14.5% | 18.6% |
| 0.0 | 20 | 0.0 | 1.1% | 1.4% | 0.0% | 0.0% |
| 0.0 | 20 | 0.5 | 9.1% | 11.9% | 1.9% | 2.6% |
| 0.0 | 20 | 0.9 | 16.2% | 20.5% | 10.6% | 13.7% |
| 0.0 | 20 | 0.99 | 19.5% | 24.4% | 17.3% | 21.3% |
| 0.7 | 1 | 0.0 | 18.2% | 31.2% | 5.4% | 11.7% |
| 0.7 | 1 | 0.5 | 24.0% | 35.3% | 10.6% | 18.6% |
| 0.7 | 1 | 0.9 | 27.2% | 38.8% | 17.8% | 28.2% |
| 0.7 | 1 | 0.99 | 26.2% | 36.9% | 22.3% | 32.4% |
| 0.7 | 5 | 0.0 | 9.4% | 21.7% | 0.1% | 0.1% |
| 0.7 | 5 | 0.5 | 25.6% | 40.1% | 4.3% | 8.0% |
| 0.7 | 5 | 0.9 | 33.9% | 47.2% | 19.6% | 30.0% |
| 0.7 | 5 | 0.99 | 36.2% | 49.9% | 30.8% | 43.7% |
| 0.7 | 20 | 0.0 | 8.4% | 22.0% | 0.2% | 0.6% |
| 0.7 | 20 | 0.5 | 29.5% | 44.0% | 9.4% | 17.5% |
| 0.7 | 20 | 0.9 | 36.2% | 50.3% | 26.3% | 38.9% |
| 0.7 | 20 | 0.99 | 38.0% | 51.2% | 34.5% | 47.1% |

## Power sweep (SIM-B)

K = 1, correlation 0.5, edge candidate at the incumbent's Sharpe plus the advantage. Share of paths in which it passes by 252 sessions, 5,000 paths. Rule in force at 0:

| advantage | 0.5 | 1.0 | 1.5 | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 5.0 | 6.0 |
| N=2 | 17.4% | 28.2% | 38.6% | 52.3% | 65.4% | 76.7% | 84.6% | 91.7% | 98.0% | 99.8% |
| N=168 | 5.4% | 6.6% | 8.0% | 7.7% | 7.5% | 5.7% | 5.0% | 3.4% | 1.9% | 1.2% |

Rule in force at 0.7:

| advantage | 0.5 | 1.0 | 1.5 | 2.0 | 2.5 | 3.0 | 3.5 | 4.0 | 5.0 | 6.0 |
| N=2 | 37.3% | 52.6% | 65.5% | 77.9% | 86.9% | 93.0% | 95.9% | 98.5% | 99.8% | 100.0% |
| N=168 | 14.5% | 17.1% | 17.5% | 17.2% | 14.6% | 11.7% | 9.7% | 6.8% | 4.0% | 1.7% |

At N as coded, 80% power within a year needs an advantage of about 2.1 over a rule at 0.7 (77.9% at 2.0, 86.9% at 2.5) and 3.2 over a rule at 0 (76.7% at 3.0, 84.6% at 3.5). At N=168 the rate never reaches 80%, peaks near 17% and falls as the edge grows, because a bigger edge widens the spread of Sharpes that sets the luck bar (`overfit.dsr_of`). Both match the overnight figures.

## Near-clones (SIM-E) and the other pins (SIM-C, SIM-F)

- A near-clone of the rule in force (the same returns plus 1e-9 a day, unrounded) passes in 37.9% of paths by 250 sessions and 51.4% by 500 when the rule in force is at Sharpe 0.7, and 19.5% and 24.6% at Sharpe 0. N changes nothing (the rule and its clone have almost the same Sharpe, so the spread is near zero). Rounded to cents (4,000 paths in the reviewer's check, 20,000 in the record, kind `lead_1e-9_cents`) the 1e-9 lead is mostly lost but not always: the copy still strictly beats the shadow on some session on every path by 500 sessions (30% of paths by 60, 99.7% by 250), and the whole bar passes by 500 sessions on 17.0% of paths with the rule in force at Sharpe 0 (11.3% by 250) and 44.6% at Sharpe 0.7 (26.9% by 250), N making no difference; a clone with own noise of 1e-4 a day and cents gives 25.9% by 250 and 37.7% by 500 at Sharpe 0.7 (N=2).
- `tests/test_bar_sim.py`, through the real `evidence()` on 150 seeded paths asked every 10th session from 60 to 250 (the copy agrees on every path): a clone passes on 28 of 150 (stride 10; reference 20.2% of paths at this stride), a worse challenger (0.5 against 0.7) on 22 (reference 16.3%), a better one (1.0) on 33, a near-clone (+1e-9 a day) on 41 (reference 34.3%). Each lies inside the 99.9% band of its reference, and the worse challenger passes 0.79 times as often as the clone.
- SIM-C, through the real function: scaling the rule in force's returns (same Sharpe) leaves every limb's value unchanged; another Sharpe moves limb 4; limb 5 reads the fixed shadow, so no term compares the challenger's return with the rule in force's.
- SIM-F: limbs 2 (dwell) and 3 (change budget) flip on the same session for a change on any session day or the day after it (20 whole sessions after it). One of them adds nothing to the bar. `docs/specs/loop-log.md` "Evidence bar" says so.

## Beside the two overnight simulations

The audit's simulations (`proofs/sim-opus/`, `proofs/sim-sonnet/`, and the re-test `proofs/refute/SIM/sim3.py`, 400 to 500 paths a cell) agree with this run to within their own noise:

| Figure | Overnight | This run (20,000 paths) |
|---|---|---|
| Sharpe 0.7 clone, K=1, rho 0.5, N as coded, by 250 | 24.2% (RF) | 22.9% |
| Same, by 500 | 32.6% (RF) | 34.8% |
| Better (1.0) candidate by 250, N as coded | 31.4% (RF) | 31.2% |
| Better candidate by 250, N=168 | 12.0% (RF) | 12.7% |
| Worse over clone, by 250 | 0.77 give or take 0.09 (RF) | 0.85 (0.84 at N=168) |
| Sharpe 0, every cell, by 500, N as coded, at most | 24% | 24.4% (K=20, rho 0.99) |
| Sharpe 0.7, by 250 and by 500, N as coded, at most | 37% and 52% | 38.0% and 51.2% |
| Sharpe 0.7, by 500, N=168, at most | 47% | 47.1% |
| 80% power by 252, rule in force at 0.7, K=1, N as coded | advantage about 2.1 | between 2.0 (77.9%) and 2.5 (86.9%) |
| 80% power at N=168, any advantage up to 6 | never | never (peak 17.5%) |

Where they differ it is by what one reads from a simulation of this size: the overnight rows have an interval of 2 to 4 points, this run under 1.

## What the numbers do not say

They do not say the bar is wrong. They say how often it logs a change on pure luck, and how rarely and late it sees a real edge, at the registry's N. The rate is an upper bound under this model (Gaussian returns, fixed N, every candidate tried every session): the bar runs only when a change is proposed. What risk of a false change to accept is the owner's (question Q-bar). `tests/test_bar_sim.py` holds today's rates inside bounds (the reference rate plus or minus the 99.9% band at 1,500 paths, at most 4 points) so a later edit to the bar, or to the harness, shows up as a failing test instead of a quiet change. The bounds are descriptive, not targets.
