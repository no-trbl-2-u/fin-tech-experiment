---
date: 2026-12-09
---

## Edit plan/README.md
~~~ old

> What was built before adoption is in
~~~
~~~ new
| 30 | Spec 21's paired test is corrected before it is built: it allows for its daily looks, is checked against its own stated rate, refuses copies it cannot judge, and its measurement shows its power and its blind spots | [30-paired-test-fixes.md](30-paired-test-fixes.md) | planned | 4 left |

> What was built before adoption is in
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
4. **The correction for the number of challengers tried is
   Bonferroni:** the one-sided level 0.05 is divided by `m`, the
   number of challengers tried, passed in by the caller. The
   measurement reports `m` = 1, 39 (the registry's distinct
   rules today) and 168 (its lines, the N the Deflated Sharpe
   bar uses today), so the owner sees both readings.
~~~
~~~ new
4. **The correction for the number of challengers tried is
   Bonferroni:** the one-sided level 0.05 is divided by `m`, the
   number of challengers tried, which the caller must pass (no
   default). The measurement reports `m` = 1, K (the challengers
   in the cell, 7), 39 (the registry's distinct rules today) and
   168 (its lines, the N the Deflated Sharpe bar uses today). The
   daily looks are allowed for by a spending boundary (spec 30,
   D?paired-looks); the test is also reported without it, as first
   written. Which `m`, which look design and which lead floor a
   real limb would use is the owner's, asked only if the owner
   answers Q-bar (spec 25) with its option (d) (spec 30, Open
   questions); this spec reports, it does not choose.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
The measurement reports the default and the scaled-difference
candidate side by side. The bootstrap is run only on a small
sample (200 paths per cell) as a check of the default's
false-pass rate.

What would change the default: the default's false-pass rate on
the block-shuffled data, at the same horizon, is above twice
that of today's bar. Then the scaled difference becomes the
default, or the bootstrap if both fail. A statistic that fails
its false-pass check on no-edge data is not used, however
powerful.
~~~
~~~ new
The measurement reports the default and the scaled-difference
candidate side by side, the scaled difference's t read against
the same z boundary through `t_to_z` (spec 30,
D?paired-scaled-bound). The bootstrap is run only on a small
sample (200 paths per cell) as a check of the default's
false-pass rate; spec 30's 30.4 builds it, with the block length
chosen at each look by Politis and White (2004, as corrected in
2009), at least 1 and at most n/3 (spec 30, D?boot-block).

What would change the default: the default must hold its own
stated rate. On no-edge data (4,000 paths a cell), at `m` = K
with the look boundary, its share of paths with any change by H
must be at most 0.075 (1.5 times 0.05, Bradley's liberal
criterion) on both recipes at every horizon. If it fails, the
scaled difference becomes the default under the same check; if
both fail, no statistic is the default and the analysis says so.
The analysis gives each statistic's measured rate with its
interval against 0.05; 0.075 is a tolerance for simulation size
and Memmel's small-sample excess, not a claim that the rate
equals ADR-0036's. The comparison with today's bar is reported
and decides nothing. A statistic that fails its false-pass check
on no-edge data is not used, however powerful (spec 30,
D?paired-size-check). The rule is a pure function of spec 30's
30.2; 21.3 does not build it.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
`scripts/paired_measure.py`, given a seed (default 20261208) and
an output path. For each cell it builds `P` synthetic paths
(default 1,000; 200 for the bootstrap check):
~~~
~~~ new
`scripts/paired_measure.py`, given a seed (default 20261208) and
an output path. For each cell it builds `P` synthetic paths
(default 1,000; 4,000 for the no-edge cells, which the absolute
check reads; 200 for the bootstrap check):
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
  the yearly number divided by 252). The added edge is the only
  difference from the no-edge cell.
~~~
~~~ new
  the yearly number divided by 252). The added edge is the only
  difference from the no-edge cell. Spec 30's 30.3 adds a sweep
  of Sharpe leads 0.25 to 3.0 and a worse-rule cell.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- **Horizons** `H` = 60, 126 and 252 forward sessions.
- **Peeking**: the test is evaluated on every session from the
  60th to `H`, the way the loop runs daily. A path passes if it
  passes on any of them.
~~~
~~~ new
- **Horizons** `H` = 60, 126, 252 and 504 forward sessions (504
  added by spec 30's 30.3).
- **Peeking**: the test is evaluated on every session from the
  60th to `H`, the way the loop runs daily. Uncorrected, a path
  passes if it passes on any of them; with the look boundary
  (spec 30's 30.2), a path passes at the first session whose
  statistic is at or above that session's boundary.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- `engine/paired.py` exposes `paired_test(challenger, incumbent,
  m=1, alpha=0.05)` returning a dict: `statistic` (the Sharpe
  difference over its standard error), `diff_sharpe_ann`, `p_value`
  (one-sided), `n` (sessions), `m`, `passed` (true or false), and
  `basis` (the string `"sharpe_difference_paired"`). It returns
  `None` when it cannot judge (series of different lengths, under
  3 sessions, no spread in either series): a missing answer never
  passes, as in `scripts/loop_decision.py`.
~~~
~~~ new
- `engine/paired.py` exposes `paired_test(challenger, incumbent,
  *, m, alpha=0.05)` returning a dict: `statistic` (the Sharpe
  difference over its standard error), `diff_sharpe_ann`,
  `p_value` (one-sided), `n` (sessions), `m`, `passed` (true or
  false), and `basis` (the string `"sharpe_difference_paired"`).
  `m` has no default. The statistic is (a - b) / sqrt(V / n),
  with a and b the daily Sharpes of challenger and incumbent
  (mean over sd, sd with n - 1, as `engine/overfit.py`), r their
  sample correlation, n the number of returns, and V = 2 - 2r +
  0.5 (a^2 + b^2 - 2 a b r^2) (Memmel 2003). It returns `None`
  when it cannot judge (series of different lengths, under 3
  sessions, no spread in either series, or V itself, not V / n,
  at or below 1e-12, which is a copy or a scaled copy of the
  incumbent): a missing answer never passes, as in
  `scripts/loop_decision.py`. Spec 30's 30.1 adds
  `min_lead_ann=0.0` and `z_bound=None`; with those defaults the
  function is this test.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- **A1** `engine/paired.py` has `paired_test`, with unit tests on
  made-up series showing: identical series give a statistic of 0
  and no pass; a challenger that is the incumbent times 1.5
  (more market, the same Sharpe) does not pass; a challenger with
  a clear added drift passes; the same series do not pass when `m`
  is large enough, and the bar rises with `m`; unequal lengths,
  under 3 sessions and a flat series return `None`.
~~~
~~~ new
- **A1** `engine/paired.py` has `paired_test`, with unit tests on
  made-up series showing: identical series, and a challenger that
  is the incumbent times 1.5 (more market, the same Sharpe),
  return `None` (Memmel's variance is 0 up to rounding, so the
  closed form would be 0/0) and do not pass; the incumbent times
  1.5 plus noise with a daily sd of 1e-7 is judged (not `None`)
  and does not pass at `m` = 168 (the incumbent: 250 daily
  returns drawn from a normal of mean 0.0004 and sd 0.01, the
  recipe of the audit's `check.py`, with the unit-test seed
  20261209); a challenger with a clear added drift passes; the
  same series do not pass when `m` is large enough, and the bar
  rises with `m`; a call without `m` is a `TypeError`; unequal
  lengths, under 3 sessions and a flat series return `None`.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- **A4** `docs/experiments/analysis-paired-test-<date>.md` reports
  the false-pass rate and the power of both tests, side by side,
  for each of the two no-edge recipes, each horizon, `m` of 1, 39
  and 168, and each edge, with intervals, and the bootstrap check
  of the default.
~~~
~~~ new
- **A4** `docs/experiments/analysis-paired-test-<date>.md` reports
  the false-pass rate and the power of today's bar and of the
  paired test, side by side, with Wilson intervals, for each of
  the two no-edge recipes and the AR(1) cell, each horizon (60,
  126, 252, 504), `m` of 1, K, 39 and 168, the test with and
  without the look boundary, the lead floor at 0 and 0.2, and each
  edge (2%, 5%, 10% a year and the lead sweep); the smallest lead
  with 80% power within each horizon beside the one-look floor;
  the worse-rule and clone rates and their ratio; the
  autocorrelations; the boundary's size check; which statistic
  passed the absolute check and so is the default, or that none
  did; and the bootstrap check of the default with its block
  lengths. It lists every seed and says the attempt count did not
  move. The analysis gives each statistic's measured rate with
  its interval against 0.05; 0.075 is a tolerance for simulation
  size and Memmel's small-sample excess, not a claim that the
  rate equals ADR-0036's.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- Engineering: Bonferroni for the number of challengers. Default:
  Bonferroni, `m` as given. Alternatives are Holm or Sidak, which
  differ little at this size.
~~~
~~~ new
- Engineering: Bonferroni for the number of challengers. Default:
  Bonferroni, `m` required, no default (spec 30, D?paired-m).
  Alternatives are Holm or Sidak, which differ little at this
  size.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- If the numbers show the paired test passes real edges inside a
  year at a false-pass rate no worse than today's bar: does the
  owner want a new ADR to replace limb 4? Not asked now; this
  spec only produces the numbers.
~~~
~~~ new
- If the numbers show the paired test passes real edges inside a
  year while holding its stated false-pass rate (within 0.075 at
  `m` = K with the look boundary, spec 30's absolute check): does
  the owner want a new ADR to replace limb 4? Not asked now; this
  spec only produces the numbers.
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
  - `scripts/paired_measure.py`; edge injection; the Wilson
    intervals; the equality test against `loop_decision.evidence`.
~~~
~~~ new
  - `scripts/paired_measure.py` and `tests/test_paired_measure.py`;
    the uncorrected paired test at `m` = 1, 39 and 168 with d = 0;
    the scaled difference's t; today's bar; horizons 60, 126 and
    252; edge injection; the Wilson intervals; the equality test
    against `loop_decision.evidence`. The boundary column, `m` = K,
    d = 0.2, the rule that picks the default, the lead sweep, H =
    504, the AR cell and the bootstrap check are spec 30's (30.2 to
    30.4).
~~~

## Edit plan/21-paired-challenger-test.md
~~~ old
- [ ] **21.4** Run it and write the analysis file · M · closes A4, A5 · needs 21.3
~~~
~~~ new
- [ ] **21.4** Run it and write the analysis file · M · closes A4, A5 · needs 21.3, 30.2, 30.3, 30.4
~~~

## Edit plan/AUDIT.md
~~~ old
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.
~~~
~~~ new
- owner: accepted the call miss on 2026-12-07 (`/oversight`); A6 counts as met, spec 05 complete; ADR-0042 proposed.

### [ ] [needs-user-call] Spec 30 corrects spec 21's paired test before it is built (rows SIM2-A to SIM2-G); nothing is held and the bar does not move (21, 30)
- category: product
- context: `docs/experiments/analysis-engine-audit-2026-12-08.md` section SIM2 and its proofs under `proofs/sim-paired/`; plan spec 21 (not built: no chunk closed); plan spec 30, "What changes in spec 21" and "Finding to chunk".
- default taken: ten passages of spec 21 are rewritten at settle (decision 4, the bootstrap sentence and the paragraph that picks the default, the paths line, the known-edge bullet, the horizons and peeking bullets, the contract with the statistic's exact form, A1, A4, two open questions' wording), 21.3's sub-bullet says what it builds and what spec 30 adds, and 21.4 waits for 30.2 to 30.4. Four chunks in spec 30 (three M, one L). No rule is tried, the attempt count does not move, and `scripts/loop_decision.py` and `engine/overfit.py` stay as they are. `requirements.txt` gains `numpy`, already installed by `pandas>=2`. No new ADR.

### [ ] [needs-user-call] If Q-bar is answered with option (d): which `m`, which look design and whether a lead floor (spec 30, Open questions) (21, 25, 30)
- category: product
- context: plan spec 25, Q-bar, option (d) "Replace limb 4, by a new ADR, with a paired test once 21.4 reports"; plan spec 30, Open questions; audit rows SIM2-A, SIM2-B, SIM2-D. Q-bar's text names none of the three choices, and this plot does not change it.
- default taken: not asked now; no chunk waits. They are three further choices, asked only if the owner picks Q-bar's option (d), each with no favourite (interview rules, rule 12): which `m` a real limb passes, which look design it uses, and whether it has a lead floor and how large. 21.4 reports each as a reading (`m` of 1, K, 39 and 168; with and without the look boundary; d of 0 and 0.2).

### [ ] [needs-user-call] D?paired-looks, D?paired-bounds-module, D?paired-m, D?paired-size-check, D?paired-scaled-bound: the look boundary and how it is computed, the m readings, the absolute false-pass check and the scaled difference on the same boundary (21, 30)
- category: engineering
- context: audit rows SIM2-A, SIM2-B, SIM2-C; BD Tables 1 and 3 (B2's size and cost), BD-L; `proofs/sim-paired/variants.py` (`obf_bounds`); `requirements.txt`; plan spec 30, Design. SIM2-B and SIM2-C are rule 11 for what the measurement reports and rule 12 for what a real limb would use.
- default taken: the test is reported uncorrected and with a Lan-DeMets O'Brien-Fleming-type spending boundary over the daily looks from session 60 to H, on a clock from the forward start that a change of incumbent does not restart (confidence 70; the clock 65); the boundary is computed in a new `engine/paired_bounds.py` with numpy (already installed; named in `requirements.txt`), on the audit's grid with a smooth crossing chance, while `engine/paired.py` stays standard library only (confidence 75); `m` has no default and is reported at 1, K (7), 39 and 168 (confidence 80); the default statistic must hold at most 0.075 (1.5 times 0.05, Bradley 1978) at `m` = K with the boundary on both recipes at every horizon, read on the point estimate of 4,000 no-edge paths, Memmel then the scaled difference, else none, and 0.075 is a tolerance, not a claim of ADR-0036's rate; the comparison with today's bar decides nothing (confidence 70); the scaled difference's t is converted to z by `t_to_z` and read against the same boundary (confidence 75).

### [ ] [needs-user-call] D?paired-degenerate, D?paired-lead-floor: copies the test cannot judge, and a lead floor as a reading (21, 30)
- category: engineering
- context: audit rows SIM2-D and SIM2-G (`proofs/sim-paired/degenerate.json`, `check.json`); BD-B, BD Tables 3, 5 and 11; plan spec 30, Design and Contracts.
- default taken: `paired_test` returns `None` when Memmel's undivided variance V is at or below 1e-12 (an exact or scaled copy; the proofs' cases are 1e-14 or less; confidence 85). It takes `min_lead_ann` (default 0) with the null shifted to "lead of d or less", and the measurement reports d of 0 and 0.2 (the form: confidence 65; BD's caveat that it fails at lag 21 is stated). Whether a real limb has a floor and its size is yours, asked only under Q-bar (d); no favourite.

### [ ] [needs-user-call] D?paired-power, D?paired-autocorr, D?boot-block, D?spec30-shape: power readings, autocorrelation, the bootstrap check and where the fixes live (21, 30)
- category: engineering
- context: audit rows SIM2-E and SIM2-F; BD-C, BD Table 4, the BD floor ("A's form"); plan spec 30, Design; `plan/pending/README.md` (Add versus Edit).
- default taken: a lead sweep of 0.25 to 3.0, H of 504 added, the smallest lead with 80% power by linear interpolation beside the one-look floor by BD's A's form, and a worse-rule ratio (confidence 70); no variance correction (Newey-West did not repair it in the BD runs); autocorrelation of SPY and QQQ on the tuning window and of the rule differences on block-shuffled paths, plus an AR(1) 0.1 cell on the asset returns outside the check, with the stated cost that the default would probably fail if the measured lag-1 is near 0.1 (confidence 65); the bootstrap check built by 30.4: 200 paths, 500 circular-block resamples, looks every 20 sessions, a bootstrap standard error read against the same boundary at `m` = K, block length the larger of the two series' Politis-White lengths, between 1 and n/3; it decides nothing (confidence 55); spec 30 owns the new chunks and spec 21's text is corrected by Edit, because an Add cannot rewrite A1, the contract or the default paragraph (confidence 75).
~~~

## Decisions
- **D?paired-looks** · 2026-12-09 · (proposed) Spec 21's measurement reports the paired test uncorrected and with a Lan-DeMets O'Brien-Fleming-type spending boundary over daily looks from session 60 to H, at level 0.05/m, on a clock from the forward start that a change of incumbent does not restart; no rate is claimed past the first change. *Why:* it keeps the statistic, its boundary size is exact, and among designs that look daily its power cost was the smallest (BD Tables 1 and 3). Confidence 70.
- **D?paired-bounds-module** · 2026-12-09 · (proposed) `spending_bounds` lives in `engine/paired_bounds.py` and uses numpy (installed with `pandas>=2`, named in `requirements.txt`), on the audit's grid of 0.004 with the crossing chance summed against the normal tail; `engine/paired.py` stays standard library only. *Why:* 445 daily looks are slow in pure Python, and the grid-mass sum of the proofs makes the crossing chance a step function. Confidence 75.
- **D?paired-m** · 2026-12-09 · (proposed) `paired_test` takes `m` with no default; the measurement reports `m` of 1, K, 39 and 168 and reads its check at K. *Why:* the choice moves the no-edge rate up to 60 times (SIM2-B); which `m` a real limb uses is the owner's, asked only under Q-bar (d). Confidence 80.
- **D?paired-size-check** · 2026-12-09 · (proposed) The default statistic must hold at most 1.5 times its stated rate (0.075) at `m` = K with the boundary, on both recipes at every horizon, read on the point estimate of 4,000 no-edge paths a cell; 0.075 is a tolerance, not a claim of ADR-0036's rate; today's bar is a comparison only; the bootstrap is no fallback. *Why:* "twice today's bar" keeps a test that passes 23 to 40% of no-edge paths (SIM2-C); Bradley's liberal criterion is the textbook size check. Confidence 70.
- **D?paired-scaled-bound** · 2026-12-09 · (proposed) The scaled difference's t (n - 1 degrees of freedom) is converted to z by `t_to_z` and read against the same z boundary; d = 0 only. *Why:* one boundary for both statistics keeps the comparison like for like, and the map is exact. Confidence 75.
- **D?paired-degenerate** · 2026-12-09 · (proposed) `paired_test` returns `None` when Memmel's undivided variance V is at or below 1e-12. *Why:* an exact or scaled copy gives 0/0 (SIM2-G); a missing answer never passes. Confidence 85.
- **D?paired-lead-floor** · 2026-12-09 · (proposed) `paired_test` takes `min_lead_ann` with the null shifted to "lead of d or less"; the measurement reports d of 0 and 0.2. *Why:* a copy plus 1e-6 a day passes at any `m` (SIM2-D); the shifted null refused it in every BD path (it does not hold at lag 21); the value for a real limb is the owner's. Confidence 65.
- **D?paired-power** · 2026-12-09 · (proposed) The measurement adds a lead sweep (0.25 to 3.0), H of 504, the smallest lead with 80% power by linear interpolation beside the one-look floor (BD's A's form), and a worse-rule ratio. *Why:* spec 21's edges are out of reach within a year (SIM2-F), so the run would read "no power" with nothing to compare. Confidence 70.
- **D?paired-autocorr** · 2026-12-09 · (proposed) No variance correction; the measurement reports autocorrelations of SPY and QQQ on the tuning window and of rule differences on block-shuffled paths, and an AR(1) 0.1 cell on the asset returns outside the check. *Why:* lag-1 autocorrelation of 0.1 lifts false changes by half or more (SIM2-E) and Newey-West did not repair it (BD-C). Confidence 65.
- **D?boot-block** · 2026-12-09 · (proposed) 30.4 builds spec 21's bootstrap check: 200 paths, 500 circular-block resamples of the pair, looks every 20 sessions plus H, a bootstrap standard error read against the boundary at `m` = K; block length the larger of the two series' Politis-White lengths (2004, D_CB as corrected 2009), between 1 and n/3. *Why:* no chunk built it, spec 21 names no length, and this is the published automatic rule. Confidence 55.
- **D?spec30-shape** · 2026-12-09 · (proposed) Spec 30 owns four new chunks; spec 21's text is corrected by `## Edit` at settle and 21.4 needs 30.2 to 30.4; no Asap, none held. *Why:* the fixes must land before 21.1 and 21.3 are built, and an Add cannot rewrite existing text. Confidence 75.
