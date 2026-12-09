# 30 — Spec 21's paired test is corrected before it is built: it allows for its daily looks, is checked against its own stated rate, refuses copies it cannot judge, and its measurement shows its power and its blind spots

> The audit's SIM2 section ran spec 21's paired test on synthetic
> returns before any of it was built and found seven faults
> (SIM2-A to SIM2-G). This spec corrects spec 21's text where a
> fault is in what 21.1 to 21.4 would build, and adds four chunks
> that run before spec 21's last chunk: a boundary for the daily
> looks and a lead floor as pure functions, then the readings the
> measurement must report. Nothing in the loop's decision step
> changes, and no rule is tried.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`), section
"SIM2: the proposed paired test and the S3-A options, simulated",
rows SIM2-A to SIM2-G. Its proofs are in
`docs/experiments/analysis-engine-audit-2026-12-08/proofs/sim-paired/`
(`sim2.py`, `robust2.py`, `degenerate.py`, `check.py`,
`variants.py`, with `results.json`, `tables.txt`, `check.json`,
`degenerate.json`). I read every row whole and the proofs each
cites; none was re-run for this plot. The audit is reference
material (ADR-0001): its figures are evidence for the corrections,
not decisions.

Checked in the repo on 2026-12-09 (worktree at `fab255f`):

- **Spec 21 is not built.** No `engine/paired.py`, no
  `scripts/paired_measure.py`, no `21.` line in `plan/ARCHIVE.md`
  and no pending close. Its four chunks are open. So every fault
  can still be fixed in what spec 21 will build, rather than by a
  later chunk that undoes it.
- **No spec has a chunk for these rows.** A search of `plan/` for
  `SIM2` finds nothing. Spec 25 (25.4, 25.5) measures and pins
  today's bar (rows SIM-A to SIM-F, a different section); spec 27
  (27.1) measures today's bar past its first change (BD-J) and
  leaves the 11 tier 3 BD rows as evidence for the owner's Q-bar.
  Neither touches the paired test.
- **numpy is already installed.** `requirements.txt` lists
  `pandas>=2`, which installs numpy; no engine module imports
  numpy today, and the engine's statistics modules are standard
  library only (`engine/overfit.py`, `engine/metrics.py`).
  scipy is not installed.

The seven rows, in one line each (all tier 3 but SIM2-G, tier 4;
"None: not built" is the reach of every one):

- **SIM2-A.** The test is run on every session from 60 with no
  allowance for the looks. At `m` = K its no-edge change rate is 5%
  at session 60 and 23 to 40% by 500, still rising; at `m` = 168,
  0.2 to 8.7% (Table 1b). Conf. 90.
- **SIM2-B.** `m` is "passed in by the caller" with a default of 1,
  and nothing says which the loop would pass. The choice moves the
  no-edge rate up to 60 times (24% against 0.4% by 500, K=1) and the
  smallest lead seen within a year about 2 times. Conf. 85.
- **SIM2-C.** Spec 21 keeps its default statistic unless its no-edge
  rate is "above twice that of today's bar". Today's limb 4 runs at
  0 to 50% by 500, so a test twice as loose still passes. Conf. 70.
- **SIM2-D.** A copy of the rule in force plus a small constant lead
  passes at any `m`: as the correlation goes to 1, z tends to
  sqrt(2n), 10.95 at 60 sessions and 22.36 at 250 for +1e-6 a day
  (`degenerate.json`). Conf. 85.
- **SIM2-E.** The standard error assumes independent days. Lag-1
  autocorrelation of 0.1 lifts the no-edge rate from 40% to 62%
  (`m` = K) and from 8% to 20% (`m` = 168) (Table 5). Conf. 75.
- **SIM2-F.** Within a year the test cannot reach the edges spec 21
  measures (Sharpe leads 0.13 to 0.67): 80% power within 252
  sessions needs a lead of 0.9 (`m` = 1, correlation 0.9) to 5.9
  (`m` = 168, correlation 0). A worse rule passes 0.87 times as
  often as a clone (correlation 0.5, `m` = 1). Conf. 75.
- **SIM2-G.** For an exact copy, or the rule in force times 1.5,
  Memmel's variance is 0 up to rounding (-4.45e-16 and -8.91e-16 in
  `check.json`) and the statistic is 0/0. Spec 21's A1 asks for "a
  statistic of 0 and no pass", and its `None` cases miss it. Conf. 85.

Learning metric this improves: whether the paired-test numbers the
owner will read for Q-bar (spec 25) are what they say they are, at
the false-pass rate they claim. It changes no limit value, no paper
rule and no threshold of the bar, and it does not move the attempt
count.

## Design

### Decisions made upfront (do not ask)

1. **Measure only, as spec 21.** Spec 21's decision 1 stands:
   `scripts/loop_decision.py` and `engine/overfit.py` are unchanged
   at the close, and limb 4 of ADR-0036 is not replaced or loosened.
   Every correction here changes what spec 21 builds and reports;
   none changes what counts as evidence for a rule change. So no
   chunk here is held. Whether limb 4 is replaced is Q-bar
   (spec 25). The choices that would follow if the owner picked
   Q-bar's option (d) (which `m`, which look design, whether a lead
   floor) are not in Q-bar's text; they are asked only then (Open
   questions). The measurement reports each as a reading, side by
   side.
2. **Correct spec 21's text, do not follow it with a fix.** Where a
   fault sits in what 21.1 or 21.3 will build (the `None` case, the
   default `m`, the statistic's exact form, the rule that picks the
   default), the pending file rewrites spec 21's text before it is
   built. A later chunk that undid 21.1's case would redo work,
   which the plan forbids. The corrected text is in "What changes in
   spec 21" below; settle applies it.
3. **New work lives here, and 21.4 waits for it.** The look
   boundary, the lead floor and the t-to-z conversion (30.1) extend
   the engine after 21.1. The new readings and the bootstrap check
   (30.2 to 30.4) extend `scripts/paired_measure.py` after 21.3.
   Spec 21's final run and analysis (21.4) then report all of them
   in one file. The pending file adds 30.2, 30.3 and 30.4 to 21.4's
   `needs`.
4. **Synthetic returns or the tuning window only.** The paths are
   spec 21's two no-edge recipes (`grw`, `block_shuffle`) built
   through `engine.data.load_tuning_bars`, which clamps at
   2024-12-02 (ADR-0039). The one reading of real bars (30.4) is the
   autocorrelation of SPY's and QQQ's daily returns on the tuning
   window: data, not a rule, so no rule is tried on real data and
   the attempt count does not move (ADR-0011, ADR-0036).
5. **Seeds.** Every cell takes a sub-seed derived from spec 21's run
   seed (20261208) and the cell's name; the output JSON lists each.
   Unit tests use the fixed seed 20261209, except where a test
   replays a series of the audit's proofs, which names its seed.
   Two runs with one seed write byte-identical files (spec 21's A2
   already requires this of the script).
6. **Not chunked: the BD rows.** The audit's BD section measured
   what limb 4 could become (designs B0 to B11) and left the choice
   to the owner with no favourite. This spec uses one of those
   designs as the look correction of a measurement (D?paired-looks)
   and cites BD figures as evidence; it does not close a BD row and
   does not build a design for limb 4.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the pending
file, and queued as a `[needs-user-call]` row in `plan/AUDIT.md`
(ADR-0031). Each gives a favourite, the reason, a confidence (0 to
100) and what would change it (interview rules, rule 11).

**Which rule applies to SIM2-B and SIM2-C.** The inventory flagged
both as `[needs-user-call]` rows. Each has two halves:

- SIM2-B. What `m` the measurement reports, and that the function
  has no silent default, is engineering: it decides what is shown,
  not what is accepted (rule 11, D?paired-m). Which `m` a real limb
  would pass sets how much risk of a false change the owner accepts:
  that is the owner's (rule 12, no favourite). Q-bar's text does not
  name it; it arises only under Q-bar's option (d) (Open
  questions). The BD section lists `m` among the "numbers the owner
  would set, whichever design".
- SIM2-C. Checking a test against the level it states is
  calibration, with one textbook answer (rule 11,
  D?paired-size-check). The level itself (spec 21's one-sided 0.05,
  which mirrors ADR-0036's 0.95) is not changed here; if the owner
  ever picks another level for a real limb, the check moves with it.

The decisions:

- **D?paired-looks** (SIM2-A). The measurement reports the paired
  test twice on the same paths: uncorrected, as spec 21 first wrote
  it (for comparison), and with a group-sequential boundary for the
  daily looks. The boundary is the Lan-DeMets spending function of
  O'Brien-Fleming type, alpha(t) = 2 - 2 Phi(z_{1 - a/2} / sqrt(t))
  with a = 0.05/m one-sided, t the share of the cell's last look
  (returns at the look over returns at H), looks every session from
  60 to H, worked out by recursive numerical integration (Armitage,
  McPherson and Rowe 1969; Lan and DeMets 1983, Biometrika 70(3));
  how it is computed is D?paired-bounds-module. Why this one: it
  keeps spec 21's statistic, so the comparison isolates the effect
  of the correction; its size is exact on the boundary (the BD
  section measured 0.0496 and 0.0501 on 400,000 null walks for H of
  252 and 504); and among designs that look daily its cost in power
  is the smallest the BD section found (1.85 within 504 sessions
  against a one-look floor of 1.77, correlation 0.5, `m` = 1; BD
  Table 3; the single look at 504, B4, needs 1.80 but does not look
  daily). What it gives in the SIM2 harness is not yet known for
  daily looks there: SIM2's own O'Brien-Fleming illustration looked
  at four sessions only (60, 120, 250, 500) and held 3.3 to 6.2% at
  `m` = K by 500 (Table 1c, V4). The BD section's daily-look version
  held a worst of 6.2 to 6.5% by 1,000 (BD Table 1, B2 H504), above
  5% because Memmel's z runs heavy at small n (BD-L). Confidence 70.
  **The look clock.** The boundary counts sessions from the forward
  start (session 1 of the path) and is not restarted when the
  incumbent changes. The no-edge rate spec 21 reports ("any change
  by H") is decided by a path's first change alone, so it is the
  number the boundary is built for. Changes after the first are
  counted on the same clock and reported as changes per year, with
  the analysis saying that no rate is claimed for them: the BD
  section's other clock readings (a restart at each change, or each
  challenger's own clock; BD Round 2) are not measured here.
  Confidence 65 for the clock. Would change if the boundary's size
  check in 30.2 misses 0.05/m by more than four binomial standard
  errors (A3), or if the owner, answering Q-bar (d), asks for
  looking with no last session (then a normal-mixture boundary,
  BD's B5, is measured instead).
- **D?paired-bounds-module** (SIM2-A, how the boundary is
  computed). `spending_bounds` lives in a new module,
  `engine/paired_bounds.py`, which imports numpy; `engine/paired.py`
  stays standard library only (spec 21's decision 2), and the
  daily loop imports neither. numpy is already installed by
  `pandas>=2`; 30.1 names it in `requirements.txt` so the import
  does not rest on another package's dependency. Nothing new is
  installed and nothing is paid (charter s3, ADR-0015). The method,
  on the Brownian scale (B(t), variance t): the density of B is held
  on a grid of spacing 0.004 from -9 to 12 (the grid of the audit's
  `obf_bounds`, `proofs/sim-paired/variants.py`); the first look's
  boundary is the exact normal quantile z_{1 - alpha(t_1)}; at each
  later look the chance of crossing is the sum over the grid of the
  carried mass times the normal upper tail of the step from that
  grid point to the boundary (variance t_k - t_{k-1}), so the
  crossing chance is a smooth function of the boundary, and the
  boundary is found by 60 bisection steps on z in [-2, 40] so that
  this chance equals alpha(t_k) - alpha(t_{k-1}); then the mass is
  carried to the look by convolution with the normal density of that
  variance, cut at 10 of its standard deviations, and set to 0 above
  the boundary. A look whose spend is 1e-300 or less gets the
  boundary 40. Why: the proofs summed the grid mass above the
  boundary, which makes the crossing chance a step function of the
  boundary (off by up to one grid cell); the smooth form removes
  that, and a pure-Python version of the same grid would be slow at
  445 looks. 30.1 records the time of one boundary of 445 looks in
  its close. Confidence 75. Would change if numpy is ever removed
  from the install (then the module is rewritten in the standard
  library with thinned looks, and its size measured again).
- **D?paired-m** (SIM2-B, the measurement half). `paired_test` takes
  `m` with no default (a call without it is a `TypeError`). The
  measurement reports `m` = 1, K (the challengers in the cell: 7,
  the eight candidates less the rule in force), 39 and 168. The
  absolute check (next item) is read at `m` = K, the reading at
  which Bonferroni across the challengers and the look boundary
  together claim a rate of 0.05 for the path. Confidence 80. Would
  change if spec 21's measurement grows a registry during a path:
  then `m` counted at each look is added (BD Table 7 shows it holds
  3.5 to 6.2% where a fixed `m` reaches 18 to 38%).
- **D?paired-size-check** (SIM2-C). The default statistic is the one
  that holds its own stated rate. On no-edge data, at `m` = K with
  the look boundary, its share of paths with any change by H must be
  at most 1.5 times 0.05, that is 0.075, on both recipes at every
  horizon (eight cells): Bradley's liberal criterion for a test's
  size in a simulation (Bradley 1978, British Journal of
  Mathematical and Statistical Psychology 31(2)). The check reads
  each cell's point estimate. The no-edge cells run 4,000 paths
  (edge cells keep spec 21's 1,000): by the binomial, a statistic
  whose true rate is 6.5% (inside BD-L's 6.0 to 6.8%) reads above
  0.075 in a cell of 1,000 paths about 9% of the time, and the
  check reads eight cells; in a cell of 4,000 paths, about 0.5% of
  the time. The 1.5
  allows for Memmel's small-sample excess (BD-L) and for the
  simulation's size; the Wilson interval is reported beside. **The
  analysis gives each statistic's measured rate with its interval
  against 0.05; 0.075 is a tolerance for simulation size and
  Memmel's small-sample excess, not a claim that the rate equals
  ADR-0036's.** Order: Memmel first, then the scaled difference
  (judged against the same boundary by D?paired-scaled-bound); if
  both fail, no statistic is the default and the analysis says so.
  The bootstrap stays a check (D?boot-block) and is no fallback
  default. The comparison with today's bar is reported and decides
  nothing. Confidence 70. Would change if the owner sets another
  level for a real limb (the check is then 1.5 times that), or if
  4,000 paths are too slow for the no-edge cells (then the check
  reads the Wilson interval's lower bound against 0.075 at 1,000
  paths, and the analysis says the check is the weaker one).
- **D?paired-scaled-bound** (SIM2-C, the scaled difference). Spec
  21's second candidate is a paired t on the daily difference of
  the challenger scaled to the incumbent's sd and the incumbent,
  with n - 1 degrees of freedom; 21.3 builds it in
  `scripts/paired_measure.py`. To compare it with the same z
  boundary, its t is converted by `t_to_z(t, n - 1)` (30.1,
  `engine/paired.py`): the z with the same one-sided upper tail.
  Uncorrected, it passes when that z is at or above z_{1 - 0.05/m}
  (the same decision as its one-sided p below 0.05/m); corrected,
  when it is at or above the look's boundary from
  `spending_bounds(0.05/m, looks)`. It is reported at d = 0 only (a
  Sharpe floor has no meaning for it), and it does not pass when
  the difference series has a sd of 1e-12 or less (a copy). 30.2
  adds the conversion and the corrected column to 21.3's scaled
  difference. Why: one boundary for both statistics keeps the
  comparison like for like, and the t-to-z map is exact. Confidence
  75. Would change if the run shows the scaled difference's t far
  from normal at n of 60 or more (it is not expected to be: it has
  59 or more degrees of freedom).
- **D?paired-degenerate** (SIM2-G). `paired_test` returns `None`
  when Memmel's variance V, the undivided bracket of the Contracts
  (not V/n), is at or below 1e-12: an exact copy, a scaled copy, or
  a copy shifted by less than about 1e-8 a day at a daily sd near
  0.01. The proofs used the same cut on the same V; the cases it
  catches have V of 1e-14 or less (the largest in the proofs is
  6.77e-15, `degenerate.json`), and the smallest real case in
  `degenerate.json` (+1e-6 a day) is far above it. `None` never
  passes, as in `scripts/loop_decision.py`. Confidence 85. Would
  change if a real pair of candidates sits between 1e-14 and 1e-12
  (then the cut is read relative to the two Sharpes).
- **D?paired-lead-floor** (SIM2-D, the measurement half).
  `paired_test` takes `min_lead_ann` (d, a yearly Sharpe lead,
  default 0). With d above 0 the null is "the lead is d or less":
  the statistic is (Sharpe lead minus d/sqrt(252)) over Memmel's
  standard error, BD's form B7b. Why the shifted null and not a
  check on the point estimate (B7a): a noisy near-copy cannot pass
  on one lucky estimate, and BD found B7b refuses the copy plus 1e-6
  a day in every path and holds under lag-1 autocorrelation in A's
  cell, for about 10% more lead (2.04 against 1.85; BD Table 3).
  BD's own caveats: B7b stays near 0 there by its margin, not by
  modelling the dependence, and it does not hold at lag 21 (5.0 to
  14.1%; BD Table 11). 30.4 reads lags 1 to 21 for that reason. The
  measurement reports d = 0 (spec 21 as written) and d = 0.2.
  Whether a real limb has a floor, and its size, is the owner's
  (rule 12), asked only under Q-bar's option (d): a lower-cost twin
  of the rule in force has a real but tiny lead, and whether that is
  worth a change is a judgement of value. Confidence 65 (the form;
  no confidence is given on a value). Would change if the owner
  prefers a money condition (BD Table 10's tested return lead) to a
  Sharpe floor.
- **D?paired-power** (SIM2-F). The measurement adds what can be
  seen: (a) a sweep of edges given as yearly Sharpe leads, 0.25,
  0.5, 0.75, 1.0, 1.5, 2.0 and 3.0, added to one randomly chosen
  challenger as a constant daily return equal to the lead times the
  challenger's daily sd on that path over sqrt(252); (b) H = 504
  beside 60, 126 and 252, on no-edge and edge cells alike; (c) the
  smallest lead with at least 80% power within each H, read by
  linear interpolation between the two sweep points whose power
  brackets 0.8 (as the BD section read its tables), "at most 0.25"
  when the first point already reaches it, and "none up to 3.0"
  when the last does not; beside it the one-look floor by BD's "A's
  form" (the formula is in A5), with n = H, the correlation the
  median over the cell's paths of the edge challenger's with the
  incumbent, and the incumbent's Sharpe the median over those
  paths; (d) a worse-rule cell (one challenger 0.2 below its
  no-edge Sharpe) and the ratio of its pass rate to a clone's.
  Spec 21's 2%, 5% and 10% edges stay; the analysis says plainly
  where they are out of reach. Spec 21 marks edge sizes as
  engineering defaults that change "the cost of the run and nothing
  else". Why A's form for the floor: the BD section found it within
  0.4% of simulated power at `m` = 1 and right at `m` = 168, where
  the form that keeps n (B's) falls to a power of 0.791. Confidence
  70. Would change if the run is too slow at 1,000 paths a cell:
  then the sweep uses 500 and the analysis says so.
- **D?paired-autocorr** (SIM2-E). No variance correction is added
  to the statistic: the BD section found Newey-West does not repair
  autocorrelation at these sample sizes and lifts the rate even on
  independent days (B2 from 4.8 to 7.3%; BD-C, BD Table 4). The
  measurement instead shows how large the problem is: (a) the sample
  autocorrelations at lags 1 to 21 of SPY's and QQQ's daily returns
  on the tuning window, with the plus or minus 1.96/sqrt(n) band;
  (b) the same for each challenger-minus-incumbent difference on 100
  block-shuffled no-edge paths (median and range); (c) a `grw` cell
  whose SPY and QQQ returns follow AR(1) with phi 0.1, in the manner
  of SIM2's Table 5. Table 5 put the AR(1) on each rule's return
  series directly; here it is on the asset returns, which then pass
  through the eight rules (vol target, trend), so the rules' own
  autocorrelation differs from 0.1, and (b)'s reading is also given
  for this cell. The AR cell does not enter the absolute check: its
  phi is a stress setting; the block-shuffled recipe, which carries
  the data's own dependence within 21-day blocks, does. What that
  costs, stated plainly: BD Table 4 has the corrected test (B2 H504,
  `m` = K) at 13.8% (A's cell) and 9.8% (B's) under AR +0.1, above
  0.075. So if (a) shows a lag-1 autocorrelation near 0.1 for SPY
  or QQQ, the default will probably fail once the AR cell joins the
  check, and the analysis will read "no statistic is the default".
  Confidence 65. Would change if (a) shows a lag-1 autocorrelation
  outside the band for SPY or QQQ: then the AR cell takes the
  measured phi and joins the check.
- **D?boot-block** (SIM2-E, the bootstrap half; SIM2's open choice
  6). Spec 21's bootstrap check is built by 30.4 (no chunk of spec
  21 names it). Exactly: on 200 paths of each no-edge cell, at `m`
  = K and d = 0, at the looks 60, 80, 100 and so on every 20
  sessions, plus H; at each look the challenger's and the
  incumbent's returns so far are resampled together (the same
  blocks for both) by the circular block bootstrap, 500 resamples;
  the statistic is the observed daily Sharpe difference over the sd
  of the 500 resampled differences, a z read against
  z_{1 - 0.05/K} (uncorrected) and against `spending_bounds(0.05/K,
  those looks)` (corrected). The block length at each look is the
  larger of the two series' circular-block lengths by Politis and
  White (2004), with the constant D_CB as corrected by Patton,
  Politis and White (2009) and the 2004 paper's lag-window rule
  (flat-top window, M = 2 m-hat, c = 2, K_N = max(5,
  sqrt(log10 n))), rounded up and kept between 1 and n/3. 30.4
  checks those constants against both papers and names the pages
  in its close. The check reports the bootstrap's no-edge rate
  beside the default's on the same 200 paths and the same looks,
  with Wilson intervals, and the median and range of the block
  lengths; it decides nothing. Why: spec 21 names no length, a
  fixed length is either too short for a monthly pattern or leaves
  too few blocks at 60 sessions, and this is the published
  automatic rule; the larger of the two lengths keeps the
  dependence of either series; looks every 20 sessions match the
  change budget and keep the run to 200 x 7 x at most 24 looks x
  500 resamples a cell; a bootstrap standard error plugs into the
  same boundary. Ledoit and Wolf's studentised form (spec 21's
  table cites them) is not built. Confidence 55. Would change if
  30.4's autocorrelations show a pattern at lag 21 that the chosen
  blocks are shorter than (then 21 is reported beside), or if the
  run time of a cell is out of reach (then the resamples drop to
  200 and the analysis says so).
- **D?spec30-shape**. Spec 30 owns the new chunks; spec 21's text is
  corrected through the pending file (`## Edit`), and 21.4 needs
  30.2, 30.3 and 30.4. Not `## Add plan/21-...`: an Add only appends
  acceptance items and chunks, and the fixes rewrite text 21.1 and
  21.3 would otherwise build wrong (A1, the contract, decision 4,
  the paragraph that picks the default, the horizons and the 21.3
  chunk line), which only an Edit can do; and a spec of its own
  keeps the SIM2 rows traceable as the audit's other rows are
  (specs 24 to 28). No Asap chunk, none held. Confidence 75. Would
  change if the owner would rather have every paired-test chunk in
  spec 21: the four chunks move there by an Add, unchanged.

### What changes in spec 21 (applied at settle)

The pending file rewrites ten passages of
`plan/21-paired-challenger-test.md`, the 21.3 chunk's sub-bullet
and the 21.4 chunk line. The A-IDs keep their numbers; spec 21's
Measure line does not move. After settle they read:

**Decision 4.**

> 4. **The correction for the number of challengers tried is
>    Bonferroni:** the one-sided level 0.05 is divided by `m`, the
>    number of challengers tried, which the caller must pass (no
>    default). The measurement reports `m` = 1, K (the challengers
>    in the cell, 7), 39 (the registry's distinct rules today) and
>    168 (its lines, the N the Deflated Sharpe bar uses today). The
>    daily looks are allowed for by a spending boundary (spec 30,
>    D?paired-looks); the test is also reported without it, as first
>    written. Which `m`, which look design and which lead floor a
>    real limb would use is the owner's, asked only if the owner
>    answers Q-bar (spec 25) with its option (d) (spec 30, Open
>    questions); this spec reports, it does not choose.

**The bootstrap sentence and the paragraph that picks the
default.**

> The measurement reports the default and the scaled-difference
> candidate side by side, the scaled difference's t read against
> the same z boundary through `t_to_z` (spec 30,
> D?paired-scaled-bound). The bootstrap is run only on a small
> sample (200 paths per cell) as a check of the default's
> false-pass rate; spec 30's 30.4 builds it, with the block length
> chosen at each look by Politis and White (2004, as corrected in
> 2009), at least 1 and at most n/3 (spec 30, D?boot-block).
>
> What would change the default: the default must hold its own
> stated rate. On no-edge data (4,000 paths a cell), at `m` = K
> with the look boundary, its share of paths with any change by H
> must be at most 0.075 (1.5 times 0.05, Bradley's liberal
> criterion) on both recipes at every horizon. If it fails, the
> scaled difference becomes the default under the same check; if
> both fail, no statistic is the default and the analysis says so.
> The analysis gives each statistic's measured rate with its
> interval against 0.05; 0.075 is a tolerance for simulation size
> and Memmel's small-sample excess, not a claim that the rate
> equals ADR-0036's. The comparison with today's bar is reported
> and decides nothing. A statistic that fails its false-pass check
> on no-edge data is not used, however powerful (spec 30,
> D?paired-size-check). The rule is a pure function of spec 30's
> 30.2; 21.3 does not build it.

**Contract, first bullet.**

> - `engine/paired.py` exposes `paired_test(challenger, incumbent,
>   *, m, alpha=0.05)` returning a dict: `statistic` (the Sharpe
>   difference over its standard error), `diff_sharpe_ann`,
>   `p_value` (one-sided), `n` (sessions), `m`, `passed` (true or
>   false), and `basis` (the string `"sharpe_difference_paired"`).
>   `m` has no default. The statistic is (a - b) / sqrt(V / n),
>   with a and b the daily Sharpes of challenger and incumbent
>   (mean over sd, sd with n - 1, as `engine/overfit.py`), r their
>   sample correlation, n the number of returns, and V = 2 - 2r +
>   0.5 (a^2 + b^2 - 2 a b r^2) (Memmel 2003). It returns `None`
>   when it cannot judge (series of different lengths, under 3
>   sessions, no spread in either series, or V itself, not V / n,
>   at or below 1e-12, which is a copy or a scaled copy of the
>   incumbent): a missing answer never passes, as in
>   `scripts/loop_decision.py`. Spec 30's 30.1 adds
>   `min_lead_ann=0.0` and `z_bound=None`; with those defaults the
>   function is this test.

**The paths line, the known-edge bullet, the horizons and the
peeking.**

> `scripts/paired_measure.py`, given a seed (default 20261208) and
> an output path. For each cell it builds `P` synthetic paths
> (default 1,000; 4,000 for the no-edge cells, which the absolute
> check reads; 200 for the bootstrap check):

> ... The added edge is the only difference from the no-edge cell.
> Spec 30's 30.3 adds a sweep of Sharpe leads 0.25 to 3.0 and a
> worse-rule cell.

> - **Horizons** `H` = 60, 126, 252 and 504 forward sessions (504
>   added by spec 30's 30.3).
> - **Peeking**: the test is evaluated on every session from the
>   60th to `H`, the way the loop runs daily. Uncorrected, a path
>   passes if it passes on any of them; with the look boundary
>   (spec 30's 30.2), a path passes at the first session whose
>   statistic is at or above that session's boundary.

**A1.**

> - **A1** `engine/paired.py` has `paired_test`, with unit tests on
>   made-up series showing: identical series, and a challenger that
>   is the incumbent times 1.5 (more market, the same Sharpe),
>   return `None` (Memmel's variance is 0 up to rounding, so the
>   closed form would be 0/0) and do not pass; the incumbent times
>   1.5 plus noise with a daily sd of 1e-7 is judged (not `None`)
>   and does not pass at `m` = 168 (the incumbent: 250 daily
>   returns drawn from a normal of mean 0.0004 and sd 0.01, the
>   recipe of the audit's `check.py`, with the unit-test seed
>   20261209); a challenger with a clear added drift passes; the
>   same series do not pass when `m` is large enough, and the bar
>   rises with `m`; a call without `m` is a `TypeError`; unequal
>   lengths, under 3 sessions and a flat series return `None`.

**A4.**

> - **A4** `docs/experiments/analysis-paired-test-<date>.md` reports
>   the false-pass rate and the power of today's bar and of the
>   paired test, side by side, with Wilson intervals, for each of
>   the two no-edge recipes and the AR(1) cell, each horizon (60,
>   126, 252, 504), `m` of 1, K, 39 and 168, the test with and
>   without the look boundary, the lead floor at 0 and 0.2, and each
>   edge (2%, 5%, 10% a year and the lead sweep); the smallest lead
>   with 80% power within each horizon beside the one-look floor;
>   the worse-rule and clone rates and their ratio; the
>   autocorrelations; the boundary's size check; which statistic
>   passed the absolute check and so is the default, or that none
>   did; and the bootstrap check of the default with its block
>   lengths. It lists every seed and says the attempt count did not
>   move. The analysis gives each statistic's measured rate with
>   its interval against 0.05; 0.075 is a tolerance for simulation
>   size and Memmel's small-sample excess, not a claim that the
>   rate equals ADR-0036's.

**Open questions.** The Bonferroni line reads "`m` required, no
default (spec 30, D?paired-m)". The last question's yardstick
becomes "while holding its stated false-pass rate (within 0.075 at
`m` = K with the look boundary, spec 30's absolute check)" in place
of "no worse than today's bar"; the question is otherwise as it was.

**Chunk 21.3**'s sub-bullet names its test file
(`tests/test_paired_measure.py`) and says what it builds and what
spec 30 adds: the uncorrected test at `m` = 1, 39 and 168, d = 0,
the scaled difference's t, today's bar, horizons 60, 126 and 252,
edge injection, the Wilson intervals and the equality test; the
boundary column, `m` = K, d = 0.2, the default-picking rule, the
lead sweep, H = 504, the AR cell and the bootstrap check are spec
30's (30.2 to 30.4).

**Chunk 21.4** needs `21.3, 30.2, 30.3, 30.4` (was `21.3`).

### Workflow and skill lines that change (owner merges)

None. No chunk edits a workflow, a skill or a config file. 30.1
adds one line, `numpy`, to `requirements.txt`
(D?paired-bounds-module); it is already installed.

### Owner steps (not chunks)

None now. When 21.4 reports, Q-bar (spec 25) is the owner's to
answer; this spec does not change its text. If the answer is
option (d), three further choices follow (Open questions).

### Later (not built by this spec)

- A normal-mixture boundary (BD's B5) on spec 21's recipes, if the
  owner, answering Q-bar (d), asks for looking with no last session.
- `m` counted at each look in a registry that grows during a path
  (BD-E), if spec 21's measurement ever simulates one.
- A condition against near-cash rules (BD-A, a volatility band):
  not a SIM2 row; evidence for Q-bar.
- The change process past the first change for the paired test
  (SIM2's "What these numbers cannot tell", BD's clock readings):
  27.1 does it for today's bar only. A later plot, if Q-bar asks.
- Ledoit and Wolf's studentised bootstrap, if 30.4's check shows the
  bootstrap standard error form disagreeing with the default.

## Contracts

- `engine/paired.py` stays standard library only, as spec 21 says,
  and imports only `mean` and `sd` from `engine/overfit.py`.
- **The statistic** (21.1's, by the corrected spec 21 contract, and
  30.1's extension). a and b are the daily Sharpes of challenger
  and incumbent (mean over sd, sd with n - 1, as
  `engine/overfit.py`); r is their sample correlation (covariance
  with n - 1 over the two sds); n is the number of returns; V = 2 -
  2r + 0.5 (a^2 + b^2 - 2 a b r^2), undivided; the statistic is
  (a - b - d / sqrt(252)) / sqrt(V / n), with d = `min_lead_ann`
  (0 unless given). `None` when V <= 1e-12 (V itself, so the cut
  does not move with n). This is the form of the audit's proofs
  (`check.py` `py_paired`, `variants.py` `memmel_z`).
- 30.1 adds `t_to_z(t, df)` to `engine/paired.py`: the z whose
  one-sided upper normal tail equals Student's t upper tail at `t`
  with `df` degrees of freedom. The tail q is the regularised
  incomplete beta (continued fraction, `math.lgamma`), q = 0.5
  I_{df/(df+t^2)}(df/2, 1/2) for t >= 0 and 1 minus that for t < 0;
  z = -NormalDist().inv_cdf(q), read from the tail so the far tail
  keeps its precision; q of 0 gives `inf` and q of 1 gives `-inf`.
  Deterministic.
- 30.1 adds `engine/paired_bounds.py` with `spending_bounds(alpha,
  looks)`: `looks` is a strictly rising list of return counts; it
  returns one upper z boundary per look, for a one-sided test whose
  chance of crossing any of them under no edge is `alpha`, by the
  method of D?paired-bounds-module. It imports numpy and
  `statistics.NormalDist`; nothing else. Deterministic: the same
  input gives the same floats.
- 30.1 extends `paired_test` with `min_lead_ann=0.0` (yearly Sharpe
  lead d; the statistic subtracts d/sqrt(252) from the daily Sharpe
  lead) and `z_bound=None` (when given, `passed` is `statistic >=
  z_bound` and `m` and `alpha` are only reported). The dict gains
  `min_lead_ann`. With both defaults every key 21.1 returns is equal
  and `min_lead_ann` reads 0.0.
- 30.2 judges the scaled difference by D?paired-scaled-bound inside
  `scripts/paired_measure.py`, and puts the default-picking rule
  there as a pure function of the measured rates.
- `scripts/loop_decision.py`, `engine/overfit.py`,
  `config/candidates.yaml`, `config/paper_rules.yaml` and
  `config/limits.yaml` do not change. No registry line is written.
- No bar after 2024-12-02 is read; real bars come only through
  `engine.data.load_tuning_bars`.

## Acceptance

- **A1** `spending_bounds` gives, for one look, the one-sided
  quantile z_{1-alpha} to 1e-9; for two looks (60 and 252 returns),
  boundaries whose crossing chance by the bivariate normal
  (correlation sqrt(n1/n2)) is alpha to within 1e-5 and within 1%
  of alpha, at alpha 0.05, 0.05/7 and 0.05/168; boundaries that
  fall from look to look; and, for daily looks from 60 to 252
  returns at alpha 0.05 and 0.05/7, a crossing share in a seeded
  simulation of 50,000 Gaussian walks (seed 20261209) within four
  binomial standard errors of alpha, 4 sqrt(alpha (1 - alpha) /
  50,000). `t_to_z` equals the exact map for one degree of freedom
  (the Cauchy, whose upper tail is 0.5 - atan(t)/pi) to 1e-9 at t
  of -3, -0.5, 0, 0.5, 3 and 30, rises with t, and is within 1e-3
  of t at 1,000,000 degrees of freedom for t of -2 and 2. (SIM2-A)
- **A2** `paired_test` with `min_lead_ann` and `z_bound`: with their
  defaults every key 21.1 returns is equal on 20 seeded pairs, and
  `min_lead_ann` reads 0.0; the incumbent plus 1e-6 a day passes at
  `m` = 168 with d = 0, its statistic within 1e-3 of sqrt(2n) at n =
  60 and 250 (V / n, as the Contracts), and does not pass with d =
  0.2; the same through curves of $2,000 rounded to cents, on the
  series of the audit's `degenerate.py` (numpy
  `default_rng(20261208)`; returns from a normal of mean 0.7/252
  and sd 0.15/sqrt(252), drawn in that script's order, the 250
  returns being its third draw), passes at 250 sessions at `m` = 168
  with d = 0, its statistic within 1e-6 of the proofs' 6.589497, and
  does not pass with d = 0.2; a challenger made of the incumbent
  plus noise with a tenth of its daily sd and a yearly Sharpe lead
  of 1 passes over 500 sessions at `m` = 1 with d = 0.2 (a real lead
  is not refused); with `z_bound` set, `passed` follows the bound
  and not alpha/m. (SIM2-D)
- **A3** `scripts/paired_measure.py` scores, on the same paths, the
  paired test uncorrected and with the boundary of `spending_bounds`
  to each H, at `m` of 1, K, 39 and 168 and d of 0 and 0.2, and the
  scaled difference uncorrected and corrected at d = 0
  (D?paired-scaled-bound), beside today's bar; its output records
  the boundary's size in a seeded simulation of 200,000 Gaussian
  walks per (H, `m`), each within four binomial standard errors of
  0.05/m, 4 sqrt(p (1 - p) / 200,000) with p = 0.05/m; a test on a
  small cell shows every reading is present and that the
  uncorrected columns equal 21.3's. (SIM2-A, SIM2-B, SIM2-D)
- **A4** A pure function in the script picks the default by the
  absolute check (at most 0.075 at `m` = K, corrected, both
  recipes, every H, read on the point estimate; Memmel, then the
  scaled difference, else none). A test with made-up rates shows: a
  statistic at 0.08 is not picked even when today's bar is at 0.20
  (the old "twice today's bar" rule would keep it); 0.07 passes;
  Memmel failing and the scaled difference passing picks the scaled
  difference; both failing picks none. The script runs 4,000 paths
  in each no-edge cell. (SIM2-C)
- **A5** The script runs the lead sweep (0.25 to 3.0) and H = 504,
  and reports per recipe, H, `m` and correction the power, the
  smallest lead with 80% power by linear interpolation between the
  bracketing sweep points (or "at most 0.25", or "none up to 3.0"),
  the one-look floor beside it, and the worse-rule and clone rates
  with their ratio. The floor function solves, per day, delta =
  (z_{1-0.05/m} + z_{0.8}) sqrt(V / (n - 1)) with V = 2 (1 - rho) +
  0.5 (a^2 + b^2 - 2 a b rho^2), a = b + delta and b the
  incumbent's daily Sharpe, and returns delta sqrt(252) (BD's "A's
  form"). A test shows it gives BD's 1.765 at n = 504, rho = 0.5,
  `m` = 1, and BD's 3.054 at `m` = 168, both with the incumbent's
  Sharpe 0, each to 0.001; and that on a small seeded cell the power
  at a lead of 3.0 is above the power at 0.25 and at no edge.
  (SIM2-F)
- **A6** The script reports the lag 1 to 21 autocorrelations of
  SPY's and QQQ's daily returns on the tuning window and of the
  challenger-minus-incumbent differences on 100 block-shuffled
  paths and on the AR cell, runs the AR(1) phi 0.1 `grw` cell, and
  runs the bootstrap check of D?boot-block, reporting its rate
  beside the default's on the same paths and looks and the block
  lengths. A test feeds the autocorrelation reader a bar file with
  rows after 2024-12-02 and shows none reach it and the sealed file
  is refused (ADR-0039); a test shows an AR(1) series of phi 0.1
  gives a lag-1 estimate within 0.03 of 0.1 on 20,000 points (seed
  20261209); a test shows the block length is between 1 and n/3,
  longer for an AR(1) series of phi 0.5 than for independent noise
  of the same length (seed 20261209), and that two bootstrap runs
  with one seed give identical output. (SIM2-E)

## Open questions

None asked now. Three choices would be the owner's if a paired test
ever replaced limb 4 by a new ADR: which `m` it passes (SIM2-B),
whether it has a lead floor and how large (SIM2-D), and which look
design it uses (SIM2-A). Q-bar's text (spec 25) names none of them:
its option (d) says only "replace limb 4, by a new ADR, with a
paired test once 21.4 reports". So they are further choices, asked
only if the owner picks Q-bar's option (d), each with no favourite:
each sets how much risk of a false change the owner accepts and how
long a real edge waits (interview rules, rule 12). Q-bar's text is
not changed by this spec. No chunk waits on them; 21.4 reports each
as a reading. The pending file queues one `[needs-user-call]` row
saying so.

## Conflicts and ordering

- **Within this spec.** 30.1 first (after 21.1). 30.2 after 21.3
  and 30.1. 30.3 after 30.2 (it uses the corrected readings). 30.4
  after 21.3 and 30.1 (the bootstrap uses `spending_bounds`); it
  edits the same script as 30.2 and 30.3, so whichever lands later
  rebases. 21.4 needs 30.2 to 30.4.
- **Spec 21.** 21.1 builds the function to the corrected contract
  and A1; 21.3 builds the script with the uncorrected test, the
  scaled difference's t and today's bar, as its corrected
  sub-bullet lists; 30.2 to 30.4 add the boundary column, the
  default-picking rule, the sweep, H = 504, the AR cell and the
  bootstrap check; 21.4 runs once with everything. Nothing here
  redoes a 21 chunk.
- **Spec 25.** 25.4 is recommended before 21.3 (spec 25 says so)
  and is unaffected. 25.5 measures today's bar on its own harness;
  30.2 to 30.4 measure the paired test on spec 21's. Not duplicates.

## Fit with the rest of the plan

- **Charter and ADRs.** The goal and the benchmark (charter s1,
  ADR-0018, ADR-0019) are untouched. ADR-0036 stands: limb 4 is not
  replaced, and its "What would change this" ("a cheaper test with
  the same false-pass rate") is the reason the measurement must
  report a rate the test actually holds (SIM2-A, SIM2-C); the 0.075
  check is a tolerance, not a claim of the same rate. ADR-0039 and
  charter s5: tuning window only; the holdout stays sealed.
  ADR-0011 and ADR-0036: no rule is tried, no grid is rerun, no rule
  version is added, so the attempt count does not move. ADR-0030:
  21.4's analysis file is the log of the run. ADR-0031: every
  engineering decision here is a `[needs-user-call]` row. ADR-0001:
  the SIM2 and BD figures are cited as evidence only. Charter s3
  and ADR-0015: numpy is free and already installed.
- **Spec 21.** Corrected in place by the pending file (ten
  passages, 21.3's sub-bullet and 21.4's `needs`), before any of it
  is built. Its Measure line, A-IDs, A2, A3 and A5 are unchanged.
- **Spec 25.** Q-bar's text does not change. The owner halves of
  SIM2-A, SIM2-B and SIM2-D are not in it; they follow only from its
  option (d) (Open questions). 25.4 and 25.5 are a separate harness
  for today's bar.
- **Spec 27.** 27.1 extends 25.4's harness, not spec 21's; the BD
  rows stay unchunked there and here. D?paired-looks and
  D?paired-lead-floor use BD's B2 and B7b as measurement readings;
  they decide nothing about what limb 4 becomes.
- **Spec 24.** Its S3-A options (24.5, held) change limb 4's spread;
  SIM2 measured them, but they are not SIM2 rows and nothing here
  touches them.
- **Specs 18, 20, 22, 23, 26, 28, 29.** No shared file. 26.22 and
  28 pin today's loop files by tests; spec 30 does not edit them.
- **Siblings 31 to 34.** No shared file: 31 is loop plumbing, 32
  mutation gaps, 33 simulator items, 34 held rule and spend work.
  Spec 34's 34.6 (held) waits on 21.4, so on this spec's 30.2 to
  30.4; nothing here changes for it.
- **What changes elsewhere if this is built.** Spec 21's text (by
  settle). `requirements.txt` gains `numpy`. The analysis 21.4
  writes gains the readings of A4 above, which are the numbers
  Q-bar waits on. Nothing else.

## Finding to chunk

| Finding | Tier | Fix | Chunk |
|---|---|---|---|
| SIM2-A | 3 | Look boundary (D?paired-looks, D?paired-bounds-module); spec 21 decision 4 corrected | 30.1 (function), 30.2 (measured); owner half: only under Q-bar (d) |
| SIM2-B | 3 | `m` required, readings 1, K, 39, 168 (D?paired-m) | 21.1 (corrected contract and A1), 30.2; owner half: only under Q-bar (d) |
| SIM2-C | 3 | Absolute check at 1.5 times the stated rate, the scaled difference on the same boundary (D?paired-size-check, D?paired-scaled-bound) | 30.1 (`t_to_z`), 30.2; spec 21's default paragraph corrected |
| SIM2-D | 3 | Lead floor as a reading, d of 0 and 0.2 (D?paired-lead-floor) | 30.1, 30.2; owner half: only under Q-bar (d) |
| SIM2-E | 3 | Autocorrelation measured, AR cell, the bootstrap check and its block length (D?paired-autocorr, D?boot-block) | 30.4; 21's bootstrap sentence corrected |
| SIM2-F | 3 | Lead sweep, H 504, smallest lead and floor, worse-rule ratio (D?paired-power) | 30.3 |
| SIM2-G | 4 | `None` at Memmel's V of 1e-12 or less (D?paired-degenerate) | 21.1 (corrected contract and A1) |

**Tier 1 rows whose fix waits on you**

None. No SIM2 row is tier 1 while spec 21 only measures.

## Chunks
Measure: 6 open · 0 closed · next A7

- [ ] **30.1** The paired test gets a boundary for daily looks and an optional minimum lead, as pure functions · M · closes A1, A2 · needs 21.1
  - Findings SIM2-A (function), SIM2-D (function), SIM2-C (the
    t-to-z map). D?paired-looks, D?paired-bounds-module,
    D?paired-lead-floor, D?paired-scaled-bound.
  - `engine/paired.py` (two keywords of `paired_test`, `t_to_z`;
    standard library only), `engine/paired_bounds.py`
    (`spending_bounds`, numpy), `requirements.txt` (one line,
    `numpy`), `tests/test_paired.py`, `tests/test_paired_bounds.py`.
  - Fails first: `spending_bounds` and `t_to_z` do not exist; the
    copy plus 1e-6 a day passes with no way to ask for d = 0.2
    (`degenerate.json`: z 10.95 at 60 and 22.36 at 250; cents 6.59
    at 250).
  - Records in its close the time of one boundary of 445 looks.
- [ ] **30.2** The measurement reports the corrected and uncorrected test at every m and floor, and picks its default by an absolute check · M · closes A3, A4 · needs 21.3, 30.1
  - Findings SIM2-A, SIM2-B, SIM2-C, SIM2-D (measurement).
    D?paired-looks, D?paired-m, D?paired-size-check,
    D?paired-scaled-bound, D?paired-lead-floor. Synthetic paths
    only; seeds per decision 5.
  - `scripts/paired_measure.py`, `tests/test_paired_measure.py`.
  - Fails first: the A4 test (no picker exists after 21.3: 21.3
    scores, 30.2 owns the pure function that picks the default; the
    test shows a statistic at 0.08 beside today's bar at 0.20 is not
    picked) and the small-cell test asking for the `m` = K,
    corrected and scaled-corrected columns.
  - The full run is 21.4's; this chunk runs test cells only.
- [ ] **30.3** The measurement shows the smallest lead it can see within each horizon, up to 504 sessions, and how often a worse rule passes · M · closes A5 · needs 30.2
  - Finding SIM2-F. D?paired-power. Synthetic paths only.
  - `scripts/paired_measure.py`, `tests/test_paired_measure.py`.
  - Fails first: the small-cell output has no H = 504, no sweep and
    no `smallest_lead_80`; the floor function is missing (A5's
    1.765 and 3.054).
  - Says in the output where spec 21's 2%, 5% and 10% edges are
    below the smallest lead seen.
- [ ] **30.4** The measurement shows how autocorrelated the data and the rule differences are, adds an AR(1) cell, and runs the bootstrap check · L · closes A6 · needs 21.3, 30.1
  - Finding SIM2-E. D?paired-autocorr, D?boot-block (30.4 builds
    the bootstrap and its block length; no chunk of spec 21 does).
  - `scripts/paired_measure.py`, `tests/test_paired_measure.py`.
    Real bars only through `engine.data.load_tuning_bars`, SPY and
    QQQ returns only; no rule is run on them, so the attempt count
    does not move.
  - Fails first: the clamp test of A6 (the reader does not exist),
    the missing AR cell and the missing bootstrap check.
  - Checks the Politis and White constants against both papers and
    names the pages in its close.
  - Lands after 30.2 or rebases on it (same file).
