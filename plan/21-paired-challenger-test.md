# 21 — A paired test of challenger against incumbent is measured before anything changes

> A test of the challenger's return minus the incumbent's, on the
> same days, exists and has been measured on data with no edge and
> with a known edge, next to today's bar. Nothing in the loop's
> decision step changes.

## Why

The owner chose "Measure a paired test first" (owner, question
dialog, round 6, 2026-12-08). ADR-0036 stays as it is until the
owner sees the numbers. Checked in the code on 2026-12-08:

- **Limb 4 tests one rule alone.** The evidence bar's fourth
  limb takes the challenger's forward returns and works out its
  Deflated Sharpe at the registry's N
  (`scripts/loop_decision.py:192-206`, calling
  `overfit.dsr_of`, `engine/overfit.py:60`). The incumbent's
  returns are not an input. Limb 5 compares the two as a bare
  total return, with no test (`scripts/loop_decision.py:207-223`).
- **It needs a Sharpe no rule here has shown.** From
  `results/analysis-loop-tightening-2026-12-08/power_check.py`
  and `power.json`: at N=168 the challenger needs an observed
  yearly Sharpe of 4.08 at 60 sessions, 2.28 at 252 and 1.58 at
  756. The best Sharpe measured in this repo is 1.09 (95%
  interval 0.41 to 1.76; `docs/experiments/analysis-loop-tightening-2026-12-08.md`,
  "The update step cannot fire"). The spread of Sharpes across
  trials in that calculation is taken from the 2026-12-05 audit
  (confidence 65, the analysis says so).
- **ADR-0036 names this.** Its "What would change this" says: "a
  cheaper test with the same false-pass rate". The analysis lists
  it as the first gap in loop 1: "A test with power on the data
  there is".
- **The no-edge data exists as a recipe.** The audit's null
  generators are `grw` (a geometric random walk matched to the
  tuning window's mean, volatility and SPY-QQQ correlation, QQQ
  given SPY's mean) and `block_shuffle` (21-day blocks of the
  joint daily returns permuted, QQQ demeaned to SPY's mean), in
  `results/analysis-audit-2026-12-05/scripts/loop/nullgen.py`.
  Their own README says they are "a record, not a tool": they
  hardcode a cloud session's paths and read `data/verified/`
  with a manual cut. This spec re-implements the two recipes
  with the engine's clamped loaders; it does not import them.
  The audit's finding on this data: the pick-the-best step
  passed the gate in 19-30% of zero-edge runs
  (`docs/experiments/analysis-audit-2026-12-05.md`, "Loop").

Learning metric this improves: the time a real improvement takes
to show, with the false-pass rate held where ADR-0036 put it.

## Design

### Decisions made upfront (do not ask)

1. **Measure first, change nothing.** No file of the loop's
   decision step changes: `scripts/loop_decision.py` and
   `engine/overfit.py` are byte-identical at the end. Replacing
   limb 4 needs a new ADR by the owner, which this spec does not
   write and does not recommend before the numbers (owner,
   question dialog, round 6, 2026-12-08).
2. **A new module, `engine/paired.py`.** Pure functions on lists
   of returns, standard library only, as `engine/overfit.py`
   is. A new module and not a new function in `overfit.py`
   because that file's formulas are pinned by tests and by
   check-in 2's numbers (its own header), and the loop imports
   it; a new file cannot disturb either. It imports `mean` and
   `sd` from `engine/overfit.py` and nothing else.
3. **The statistic is risk-matched** (see the caveat below).
   Default: the difference in Sharpe ratios of the two return
   series, with the paired standard error of Memmel (2003, a
   correction of Jobson and Korkie 1981), one-sided, using the
   observed correlation of the two series. Returns are per day,
   zero risk-free rate, as in `engine/overfit.py`.
4. **The correction for the number of challengers tried is
   Bonferroni:** the one-sided level 0.05 is divided by `m`, the
   number of challengers tried, which the caller must pass (no
   default). The measurement reports `m` = 1, K (the challengers
   in the cell, 7), 39 (the registry's distinct rules today) and
   168 (its lines, the N the Deflated Sharpe bar uses today). The
   daily looks are allowed for by a spending boundary (spec 30,
   D129); the test is also reported without it, as first
   written. Which `m`, which look design and which lead floor a
   real limb would use is the owner's, asked only if the owner
   answers Q-bar (spec 25) with its option (d) (spec 30, Open
   questions); this spec reports, it does not choose.
5. **"Today's bar" in the comparison is limb 4 alone**, worked
   out the way the loop works it (`overfit.dsr_of`, bar 0.95,
   N=168). The new test is compared with it one limb against one
   limb. Limbs 1 to 3 (60 sessions, 20 in place, one change per
   20 sessions) are applied to both, as ADR-0036 states them.
   Limbs 5 and 6 are not simulated (limb 6 needs a second run at
   doubled costs), so every false-pass rate here is an upper
   bound on the full bar's. The analysis file says so.
6. **Tuning window only.** Nothing here loads a bar after
   2024-12-02 (ADR-0039). The generators take their means,
   volatilities and blocks from `engine.data.load_tuning_bars`
   (`engine/data.py:159`), which clamps. There is no holdout bar
   for the new test: it is an analysis, not a gate, and the
   holdout stays sealed.
7. **Forward sessions only**, as limb 4 reads them. The
   challenger's backtest history is not used by the statistic:
   every candidate was chosen on it, so it would count luck as
   evidence (open question).

### The caveat that shapes the statistic

A raw return difference rewards a challenger that simply holds
more of the market. QQQ held at 100% beats QQQ held at 53% on a
rising market with no skill. So the statistic must compare on a
risk-matched basis. Candidates:

| Candidate | What it is | For | Against |
|---|---|---|---|
| Difference in Sharpe, paired standard error (default) | Sharpe of challenger minus Sharpe of incumbent; Memmel's variance uses the two Sharpes and their correlation | Scale-free, so more market is not skill; closed form, fast enough to run on thousands of daily peeks | Assumes returns close to independent and normal; fat tails and volatility clusters can make it too eager |
| Return difference scaled to equal volatility | Scale the challenger by sd(incumbent) / sd(challenger), then a paired t-test on the daily difference | Easy to read: "extra return at the incumbent's risk" | The scale is estimated from the same days, which adds noise |
| Bootstrap of the Sharpe difference | Circular block bootstrap of the paired series (Ledoit and Wolf 2008) | Handles clusters and fat tails | Slow: thousands of paths x daily peeks x 7 challengers |

The measurement reports the default and the scaled-difference
candidate side by side, the scaled difference's t read against
the same z boundary through `t_to_z` (spec 30,
D133). The bootstrap is run only on a small
sample (200 paths per cell) as a check of the default's
false-pass rate; spec 30's 30.4 builds it, with the block length
chosen at each look by Politis and White (2004, as corrected in
2009), at least 1 and at most n/3 (spec 30, D138).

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
D132). The rule is a pure function of spec 30's
30.2; 21.3 does not build it.

### The measurement

`scripts/paired_measure.py`, given a seed (default 20261208) and
an output path. For each cell it builds `P` synthetic paths
(default 1,000; 4,000 for the no-edge cells, which the absolute
check reads; 200 for the bootstrap check):

- **No-edge data**, two recipes as the audit used them: a
  Gaussian random walk (`grw`) and a block shuffle of 21-day
  blocks (`block_shuffle`). On each path: a synthetic history
  as long as the tuning window, then `H` forward sessions.
- **Known-edge data**: the same paths, with a constant daily
  excess return added to one randomly chosen challenger. Edges
  of 2%, 5% and 10% a year over the incumbent (a daily value of
  the yearly number divided by 252). The added edge is the only
  difference from the no-edge cell. Spec 30's 30.3 adds a sweep
  of Sharpe leads 0.25 to 3.0 and a worse-rule cell.
- **Candidates**: the eight rules of `config/candidates.yaml`
  as the audit used them, the incumbent being QQQ hold with a
  15% vol target (the rule in force,
  `paper-config:paper_rules.yaml`). Daily returns of each come
  from the engine's own simulator. If that is too slow for 1,000
  paths per cell, the builder may use a vectorised equivalent
  only after a test shows it equals the engine's curve to 1e-9
  on one real tuning-window path, as the audit's own
  `loop/validate.py` did for its fast simulator.
- **Horizons** `H` = 60, 126, 252 and 504 forward sessions (504
  added by spec 30's 30.3).
- **Peeking**: the test is evaluated on every session from the
  60th to `H`, the way the loop runs daily. Uncorrected, a path
  passes if it passes on any of them; with the look boundary
  (spec 30's 30.2), a path passes at the first session whose
  statistic is at or above that session's boundary.
- **The change budget**: one change per 20 sessions and the
  incumbent in place 20 sessions. After a passing challenger
  replaces the incumbent, the next comparison uses the new
  incumbent and the budget blocks a second change for 20
  sessions.
- **Both bars on the same paths**: today's limb 4 and the
  paired test, on identical simulated returns.

Reported per cell, with a 95% Wilson interval: the **false-pass
rate** (no-edge data: the share of paths on which any change is
made), the **power** (edge data: the share of paths on which the
edge challenger is the one that passes), the median session of
the first pass, and the changes per year on no-edge data (the
audit measured about 19 a year for chasing the leader).

The output is a JSON file under `results/` and an analysis file
`docs/experiments/analysis-paired-test-<date>.md`. Nothing in it
is an experiment: no rule is tried on real data and the attempt
count does not move.

### Out of scope

- Replacing or loosening limb 4, or any limb. Needs a new ADR.
- Using the backtest history in the test.
- Limbs 5 and 6 in the simulation.
- Changing what the daily loop does today.

## Contracts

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
- The two series are daily simple returns on the same sessions,
  oldest first.

## Acceptance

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
- **A2** `scripts/paired_measure.py` run twice with one seed
  writes byte-identical results, shown by a test on a small cell;
  it loads bars only through `engine.data.load_tuning_bars`, and a
  test feeds it a file with rows after 2024-12-02 and shows none
  reach a generator and the sealed file is refused (ADR-0039).
- **A3** The script scores today's bar and the paired test on the
  same simulated returns, and a test shows its limb-4 value equals
  `scripts/loop_decision.evidence(...)["limbs"]["deflated_sharpe"]`
  on one made-up forward document.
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
- **A5** `scripts/loop_decision.py` and `engine/overfit.py` are
  unchanged from `origin/main` at the close, `tests/test_loop_decision.py`
  and `tests/test_overfit.py` pass unedited, and the analysis file
  says that ADR-0036 stands and that replacing limb 4 is the
  owner's call by a new ADR.

## Open questions

Each is the owner's unless marked.

- Engineering: the risk-matching basis. Default: the Sharpe
  difference with Memmel's paired standard error (table above).
  It changes if the false-pass check fails.
- Engineering: Bonferroni for the number of challengers. Default:
  Bonferroni, `m` required, no default (spec 30, D131).
  Alternatives are Holm or Sidak, which differ little at this
  size.
- Engineering: should the statistic ever use backtest days?
  Default: no (selection bias). A version that does needs the
  owner's word, as the analysis asks (question 1).
- Engineering: edge sizes of 2%, 5% and 10% a year and 1,000
  paths a cell are defaults. They change the cost of the run
  and nothing else.
- If the numbers show the paired test passes real edges inside a
  year while holding its stated false-pass rate (within 0.075 at
  `m` = K with the look boundary, spec 30's absolute check): does
  the owner want a new ADR to replace limb 4? Not asked now; this
  spec only produces the numbers.

## Chunks
Measure: 5 open · 0 closed · next A6

- [ ] **21.1** The paired test as a pure function with unit tests · M · closes A1 · needs —
  - `engine/paired.py` and `tests/test_paired.py`. No other file.
- [ ] **21.2** The two no-edge recipes and the candidates' returns on synthetic paths, tuning window only · M · partial A2 · needs —
  - Re-implements `grw` and `block_shuffle` with
    `engine.data.load_tuning_bars`; returns of the eight
    candidates per path; the clamp test.
- [ ] **21.3** The peeking loop with the change budget, both bars side by side, as a seeded script · L · closes A2, A3 · needs 21.1, 21.2
  - `scripts/paired_measure.py` and `tests/test_paired_measure.py`;
    the uncorrected paired test at `m` = 1, 39 and 168 with d = 0;
    the scaled difference's t; today's bar; horizons 60, 126 and
    252; edge injection; the Wilson intervals; the equality test
    against `loop_decision.evidence`. The boundary column, `m` = K,
    d = 0.2, the rule that picks the default, the lead sweep, H =
    504, the AR cell and the bootstrap check are spec 30's (30.2 to
    30.4).
- [ ] **21.4** Run it and write the analysis file · M · closes A4, A5 · needs 21.3, 30.2, 30.3, 30.4
  - Raw output under `results/`, the analysis under
    `docs/experiments/`; the final check that the two loop files
    are unchanged.
