# The evidence bar as coded, past its first change: changes per path, measured (2026-12-09)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, a threshold or a plan file. Chunk 27.1 of `plan/27-unchecked-code-and-bar-process.md`, finding BD-J of `docs/experiments/analysis-engine-audit-2026-12-08.md` (decision D95; spec 25's D50, D52 and D53).

**ADR-0036 stands.** The bar in `scripts/loop_decision.py` is unchanged: 0.95 Deflated Sharpe, 60 forward sessions, 20 of dwell, one change in 20 sessions, a strict beat of the never-change shadow, not fragile. A change to the bar is the owner's, by a new ADR (question Q-bar, spec 25; whether a second change should be compared with the rule in force or the day-one shadow is its question 11). No rule was tried and the attempt count does not move. Synthetic returns only: no file under `data/`, no network, no broker, nothing from the holdout.

`docs/experiments/analysis-bar-sim-2026-12-09.md` (chunk 25.5) measures the first change. This file measures the changes after it.

## What was run

- Harness: `scripts/bar_sim.py`, its process mode (`proc_static`, `run_process`, `proc_limbs`; `--run process`). It runs the bar as coded session after session over a whole path.
- Readings of the loop (D95), written here as readings, not rules. They are ported from the audit's `proofs/bd/r2/eng.py`, `run1.py` and `run2.py` (its design B0, today's bar); its designs F1 to F4 are not ported.
  - Each session every rule in the forward file other than the rule in force is a challenger, judged by `evidence()` against the rule in force with the decision log as it stands.
  - At most one change a session, to the passing challenger with the largest limb 4 value. `.claude/skills/daily-loop/SKILL.md` step 6 names no other way to pick among passing challengers.
  - The replaced rule rejoins as a challenger.
  - Limb 5 stays against the day-one shadow, as coded, so the day-one rule is never taken back.
  - Limbs 2 and 3 count from the last change. A change made on session s is dated session s's last curve date. Dated the next calendar day instead, the next change can come one session later at most (SIM-F), so the counts here are an upper bound for that reading too.
  - N is fixed (K + 1, an empty registry as coded, or 168, the registry's N today) or grows as the registry would (the number of rules in the file that session).
  - The growing registry: K 5 on day one, one rule more every 20 sessions (sessions 20, 40, ...) up to 60 challengers. Late rules are back-filled from the forward start, as P1-B says the code does today: a rule's curve, limb 1 and the spread of Sharpes hold every session from the day it joins.
  - No rule is fragile. Every rule is at yearly Sharpe 0.7 (no edge).
- Limbs 1, 4, 5 and 6 do not hang on the rule in force, so they are worked out once for every (path, rule, session); limbs 2 and 3 are read from the changes so far.
- Equality (A1): `tests/test_bar_sim.py` drives the real `evidence()` session after session on seeded cases (K 3 at 0.5, K 5 at 0.9, and a registry growing from K 3 at 0.9; N of K + 1 and 168; 6 paths of 140 sessions each), its decision log growing with each change. At every (path, session, challenger) point from session 55 on, the copy's six limbs equal the real ones, ok and value (limb 4 to its 4-place rounding, limb 5's returns to their 6). The real run, picking by the largest limb 4 value, makes the same changes on the same sessions as the copy. The cases hold paths with 2 to 5 changes, dwell and budget limbs that fail and then pass after a change, and replaced rules that pass again (the rule in force going 1, 2, 1 on one path and 2, 3, 2, 3 on another). Four wrong copies were each caught on every case: dwell counted from the first change, a replaced rule dropped, limb 5 read against the rule in force, and the lowest-numbered passing challenger picked.
- Returns: Gaussian, 15% yearly volatility, every pair of rules correlated through one common factor (25.4's generator), equity from $2,000 rounded to cents. Beside the BD tables, the same cells are also run with the audit's generator (`structure="day_one"`: each rule correlated rho with the day-one rule and rho squared with another challenger).
- Seed 20261208, one stream per cell name, drawn 250 paths at a time. The first 500 sessions of each path come from the cell's stream; sessions 501 to 1,260 continue each curve from a second stream (`<cell>|tail`). So the CI run (1,500 paths, 500 sessions) is the head of the recorded run's first 1,500 paths.
- Paths: 20,000 a cell for the three CI cells, 5,000 a cell for the seven others (K 20, and the audit's generator). Sized to finish well inside 40 minutes on 2 cores of a shared machine: it took 9 minutes 9 seconds with 2 worker processes, about 1 GB of memory each.
- Intervals: Wilson 95% for shares, normal 95% for means, in brackets.
- Reproduce: `python3 scripts/bar_sim.py --out results/analysis-bar-sim-2026-12-09 --date 2026-12-09 --run process --paths 20000 --extra-paths 5000 --workers 2`. Raw output: `results/analysis-bar-sim-2026-12-09/process/` (`run.json`, `process_full.json`, `process_ci.json`, `process_ci_bar090.json`). It sits in a folder, so `engine.trials.from_results_dir` does not count it into N (D53).
- A change costs 0.10% of $2,000 ($2; one full turnover at 5 bp a side, as BD item 4). The cost a year is the mean changes by 1,260 sessions times $2, over 5 years.

## Changes per path, to 1,260 sessions

| Cell | N | paths | mean by 500 | mean by 1,260 | 0 / 1 / 2 / 3+ changes by 1,260 (%) | any change by 1,260 (%) | $ a year | % a year |
|---|---|---|---|---|---|---|---|---|
| K 5, rho 0.5 | K+1 | 20,000 | 1.58 (1.53-1.62) | 7.42 (7.25-7.59) | 33.1 / 22.1 / 5.2 / 39.5 | 66.9 (66.2-67.5) | 2.97 | 0.148 |
| K 5, rho 0.5 | 168 | 20,000 | 0.22 (0.21-0.24) | 1.38 (1.32-1.45) | 76.8 / 10.6 / 1.9 / 10.7 | 23.2 (22.6-23.8) | 0.55 | 0.028 |
| K 5, rho 0.9 | K+1 | 20,000 | 2.97 (2.90-3.04) | 11.92 (11.70-12.14) | 30.9 / 12.7 / 3.3 / 53.1 | 69.1 (68.4-69.7) | 4.77 | 0.238 |
| K 5, rho 0.9 | 168 | 20,000 | 1.53 (1.48-1.58) | 6.94 (6.77-7.11) | 48.7 / 11.9 / 3.1 / 36.4 | 51.3 (50.6-52.0) | 2.78 | 0.139 |
| growing, rho 0.9 | K+1 | 20,000 | 3.91 (3.83-4.00) | 16.99 (16.73-17.25) | 27.2 / 6.8 / 2.8 / 63.2 | 72.8 (72.2-73.4) | 6.80 | 0.340 |
| growing, rho 0.9 | 168 | 20,000 | 2.61 (2.54-2.67) | 13.77 (13.54-14.01) | 34.4 / 7.1 / 2.9 / 55.5 | 65.6 (64.9-66.2) | 5.51 | 0.275 |
| K 20, rho 0.5 | K+1 | 5,000 | 2.00 (1.89-2.11) | 10.38 (9.99-10.78) | 29.5 / 16.0 / 5.3 / 49.2 | 70.5 (69.3-71.8) | 4.15 | 0.208 |
| K 20, rho 0.5 | 168 | 5,000 | 0.51 (0.46-0.56) | 3.35 (3.13-3.57) | 59.8 / 15.6 / 3.5 / 21.2 | 40.2 (38.9-41.6) | 1.34 | 0.067 |
| K 20, rho 0.9 | K+1 | 5,000 | 3.85 (3.68-4.01) | 15.96 (15.45-16.47) | 28.2 / 8.0 / 2.9 / 60.9 | 71.8 (70.6-73.0) | 6.38 | 0.319 |
| K 20, rho 0.9 | 168 | 5,000 | 2.64 (2.50-2.78) | 11.73 (11.28-12.18) | 39.1 / 8.7 / 3.2 / 49.0 | 60.9 (59.5-62.2) | 4.69 | 0.235 |

"growing" is the registry growing by one rule every 20 sessions up to 60, back-filled; its N of "K+1" is the number of rules in the file that session.

- With no edge in any rule, today's bar keeps changing rule after the first change. By 1,260 sessions (five years) a path changes 1.4 to 17.0 times on average. 67% to 73% of paths change at least once at N as coded, and 23% to 66% at N = 168.
- Changes come in runs: in every cell more paths change three times or more than exactly once (39.5% against 22.1%, K 5 at 0.5, N as coded). With limb 5 read against the day-one shadow, any rule ahead of the day-one rule that passes limb 4 can take over, so the rule in force swaps back and forth between lucky challengers.
- The cost is small in dollars: $0.55 to $6.80 a year on $2,000 (0.03% to 0.34% a year), before any loss from switching between rules with no edge.
- Higher correlation and more rules give more changes; N = 168 gives fewer, but at correlation 0.9 it still allows about 7 to 14 changes per path in five years.

## Beside BD Tables 6 and 7

BD Table 6 (B0, today's bar at N = K + 1, 1,000 paths a cell) gives 4.58 to 15.26 changes per path by 1,260. BD Table 7 (growing registry) gives 50.5 to 86.2% of paths with any change by 1,260, 64.4% at N = 168 back-filled. The audit's generator correlates every challenger rho with the day-one rule and rho squared with each other; this harness correlates every pair at rho. So the same cells are run here with both:

| Cell (N) | BD Table 6 or 7 | This run, the audit's generator (5,000 paths) | This run, 25.4's generator |
|---|---|---|---|
| K 5, 0.5 (K+1): mean by 500 / by 1,260 | 0.87 / 4.58 | 0.85 / 4.71 | 1.58 / 7.42 |
| same: 0/1/2/3+ by 1,260 (%) | 31 / 31 / 7 / 30 | 31.8 / 29.4 / 7.5 / 31.3 | 33.1 / 22.1 / 5.2 / 39.5 |
| K 5, 0.9 (K+1): mean by 500 / by 1,260 | 2.73 / 11.44 | 2.88 / 12.09 | 2.97 / 11.92 |
| same: 0/1/2/3+ by 1,260 (%) | 30 / 11 / 4 / 55 | 27.0 / 14.5 / 3.6 / 54.8 | 30.9 / 12.7 / 3.3 / 53.1 |
| K 20, 0.5 (K+1): mean by 500 / by 1,260 | 0.87 / 6.29 | 0.89 / 6.37 | 2.00 / 10.38 |
| K 20, 0.9 (K+1): mean by 500 / by 1,260 | 3.58 / 15.26 | 3.59 / 15.72 | 3.85 / 15.96 |
| growing, 0.9 (N = rules in the file): any by 500 / by 1,260 (%) | 49.4 / 74.1 | 50.2 / 73.2 | 50.9 / 72.8 |
| growing, 0.9 (N = 168): any by 500 / by 1,260 (%) | 33.0 / 64.4 | 33.0 / 61.9 | 39.1 / 65.6 |
| cost a year, K 5 0.9 (K+1) | $4.58 | $4.83 | $4.77 |

- With the audit's generator this run gives BD's figures to within what 1,000 paths a cell can read. The largest gap, 61.9% against 64.4% at N = 168 in the growing cell, is about 1.5 standard errors of the difference.
- With 25.4's generator the challengers are more alike at correlation 0.5 (0.5 between them against 0.25), the spread of Sharpes that sets the luck bar is narrower, and the bar passes more often: 7.42 against 4.71 changes per path at K 5, 10.38 against 6.37 at K 20. At 0.9 the two generators agree.
- BD Table 7's other columns (50.5% and 86.2%) are readings this run does not take: m fixed at 5 (N = 6 however many rules the file holds), and a late rule counted from its first scoring. The plan's growing cell is the back-filled registry as coded today, with N of the rules in the file and 168.
- BD-J's figures stand, and this run gives the change rate on the CI generator as well.

## Pinned in CI (A2)

`tests/test_bar_sim.py` runs the three CI cells (K 5 at 0.5 and 0.9, the growing registry at 0.9; N of K + 1 and 168) at the CI seed, 1,500 paths of 500 sessions, and holds two measures by 500 sessions inside bounds: the mean changes per path, and the share of paths with two or more changes (in the growing cell, the share with any change). A bound is the recorded 20,000-path figure plus or minus the 99.9% band at 1,500 paths: for the mean, from the recorded per-path standard deviation; for the share, the binomial band at most 4 points each side (D52). The bounds are descriptive of today's bar, not targets. The CI cells take about 9 seconds on one core.

| Cell | N | reference mean by 500 (bound) | CI | 0.90 copy | reference share by 500 (bound) | CI | 0.90 copy |
|---|---|---|---|---|---|---|---|
| K 5, rho 0.5 | K+1 | 1.577 (1.284-1.870) | 1.631 | 3.220 | 2+: 20.7% (17.3-24.2) | 20.5% | 37.2% |
| K 5, rho 0.5 | 168 | 0.223 (0.128-0.318) | 0.242 | 0.638 | 2+: 3.7% (2.1-5.4) | 4.6% | 9.1% |
| K 5, rho 0.9 | K+1 | 2.969 (2.535-3.402) | 2.896 | 4.764 | 2+: 33.8% (29.8-37.8) | 34.2% | 49.4% |
| K 5, rho 0.9 | 168 | 1.527 (1.217-1.836) | 1.467 | 2.755 | 2+: 19.6% (16.2-23.0) | 19.2% | 32.9% |
| growing, rho 0.9 | K+1 | 3.914 (3.407-4.420) | 3.785 | 6.095 | any: 50.9% (46.9-54.9) | 49.9% | 66.6% |
| growing, rho 0.9 | 168 | 2.606 (2.191-3.020) | 2.520 | 4.393 | any: 39.1% (35.1-43.1) | 38.4% | 54.1% |

The copy with the 0.95 bar read as 0.90 (the real module is not edited; the copy takes the bar as an argument) lands outside the bounds in every cell on both measures, which is what the test pins. So a later edit to the bar's number, or to the copy, shows as a failing test.

## What the numbers do not say

They do not say the bar is wrong, and they propose no design for limb 4. They say how often today's bar, run every session with no edge in any rule, changes rule past the first change. The figures are upper bounds, as SIM-A's are: every challenger is tried every session, the loop changes whenever one passes, and returns are Gaussian with fixed Sharpes. The bar runs only when the loop proposes a change. Whether the bar should be harder after a first change is the owner's (Q-bar); 25.5 measures the first change and this file the changes after it, and the two are read together for that question. ADR-0036 stands. No rule was tried and the attempt count does not move.
