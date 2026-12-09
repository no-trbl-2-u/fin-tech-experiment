# 32 — Tests pin the severity 3 gaps the full mutation run left, and the modules it never mutated get a run of their own

> The full mutation run found 116 more places (severity 3, in 16
> modules) where a wrong one-line change to the code passes every
> test, and left 34 modules with no run at all. Each of the 116
> gets a test that is green on today's code and red under its
> mutant. A run on 11 of the unmutated modules finds their gaps,
> and those at severity 3 or higher are pinned the same way.
> Tests and records only: no code and no limit changes.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`), section
"MU, full run": 3,203 one-line change points in 20 modules, 704
survived, 458 were read as real gaps. A reader gave each real gap
a severity from 1 (cosmetic) to 5. The count by severity is 121 at
1, 154 at 2, 135 at 3, 39 at 4 and 9 at 5. Spec 26's chunk 26.22
takes MU-A to MU-O and spec 28 takes MU-P to MU-Z. Between them
they take the severity 4 and 5 rows, except one that a second
reader showed to be caught after all (see "How the rows were
counted"). Spec 28's "Later" and its pending file say plainly that
severity 3 and lower were not chunked and name `engine/metrics.py`,
`engine/trials.py` and `engine/grid.py` as the next to take. The
audit's "Not checked" list adds that modules outside the 20
(`engine/fetch.py`, `engine/options.py`, `engine/generator.py`, the
dashboard builder and others) were not mutated at all.

So there are two open gaps in the safety net. The first is 116
severity 3 rows with no test. Many of them sit on code every
result file or every paper run goes through: the volatility and
bootstrap figures (`engine/metrics.py`), the registry's identity
and file reading (`engine/trials.py`), the grid's load checks and
default settings (`engine/grid.py`), the simulated broker's
tax, sizing and refusals (`engine/broker.py`), and the refusals
of the paper run, the fence and the evidence bar. The second is
code the harness never touched, which may hold gaps as large as
the ones found elsewhere (the full run's kill rate was 78%; a
module with no run has no number at all).

I read the code at the lines of every row, group by group, on
2026-12-09 (main at fab255f; no engine or script file has changed
since the run). **All 116 rows are missing tests. The code is
right in every group.** Where a spec or an accepted ADR speaks to
the line I give it in "Fit with the rest of the plan"; where none
does, the test pins today's behaviour and the missing sentence is
named under "Later". No row feeds a limit value or a threshold of
the evidence bar in a way that is open: the one that touches the
bar (`scripts/loop_decision.py:202`, whether a Deflated Sharpe of
exactly 0.95 passes) is settled by ADR-0036 ("at least 0.95"), and
the code agrees.

Learning metric this improves: whether a later change to the
figures, the registry, the grid, the simulated broker or the paper
run's refusals would be noticed by the tests. It changes no limit,
no paper rule and no threshold of the bar, and it reruns no grid,
so it adds no attempt (ADR-0036, ADR-0039).

## Design

### Decisions made upfront (do not ask)

1. **Tests only.** No chunk edits a file under `engine/`,
   `scripts/` or `config/`. A test that is red on today's code
   means a row was a real defect after all: the builder stops,
   keeps the red run, changes no code, and the chunk is parked on
   a `[needs-user-call]` row naming the line (as spec 28's
   decision 1). A limit input is never changed on a builder's
   reading.
2. **Each test is shown red.** As spec 26 (D?pin-bite): the
   builder applies the row's one-line change by hand to a copy or
   the working tree, shows the red run in the pull request, and
   puts the line back. The harness is not called from the suite.
3. **Tests name their row.** A test's name carries its row ids
   (`test_mu3_metrics_62_...`), so the next reader finds the
   mutant it kills.
4. **The rule for the rest.** Every row in a chunk's table is
   killed by a test of that chunk, or is recorded as equivalent
   with a reason (a change that cannot alter any output, or a line
   no run can reach) in the chunk's pull request and in 32.8's
   experiment file. Nothing else counts. A row is found by its
   quoted original text, not by its line number: where an open
   chunk of another spec has rewritten the line, the row is
   recorded as "rewritten by NN.M" and left to that chunk's tests.
5. **New tests run in a bare container.** They need no
   `exchange_calendars`, no network, no file under `data/` and no
   date after 2024-12-02. Seven forward-simulation tests fail in a
   bare container for want of holidays; the rows in
   `scripts/forward_sim.py` (lines 296 to 325) are reached by
   those tests only, so their new tests call the functions with
   fakes.

### How the rows were counted (the exclusion rule)

Source: `proofs/mu/classify_full.tsv` (the 502 survivors found
after the sample) and `proofs/mu/classify.py` (the hand reading
of the sample's 202, `survivors.json`). The inventory that led to
this plot read only the first file; the second holds 77 more
severity 3 and higher rows, so I used both. Every survivor is a
row of `proofs/mu/full_run.tsv`; each row id below is
`<module>#<index>`, the index of that file. A row's source is `f`
(`classify_full.tsv`) or `s` (the sample's reading).

| Step | Rows |
|---|---|
| Real gaps (class b), both readings | 458 |
| Severity 1 or 2 (not chunked, see "Later") | 275 |
| Severity 3, 4 or 5 | 183 (3: 135, 4: 39, 5: 9) |
| Less those on a line a row of MU-A to MU-Z names | 66 (3: 19, 4: 38, 5: 9) |
| Less one shown caught by a test (`daily_paper_run#50`, line 89) | 1 |
| **Chunked here (all severity 3)** | **116** |

A row is "behind" a MU row when its module and line are a line
that MU row names: `engine/overfit.py:71`;
`scripts/loop_decision.py:170, 220, 221`; `engine/safety.py:62`;
`engine/alpaca_adapter.py:204, 213, 249, 305`;
`engine/governor.py:231, 242, 245, 253`; `engine/backtest.py:70,
135`; `engine/broker.py:419, 482`;
`scripts/daily_paper_run.py:92, 93` (the one refusal is two lines:
`verify_high.tsv` names line 93 as MU-I); `engine/strategies.py:134,
193, 261-270, 321`; `engine/metrics.py:53, 107, 194`;
`engine/grid.py:380`; `engine/holdout.py:125`;
`engine/trials.py:87, 203, 227`; `scripts/forward_sim.py:81, 243`;
`scripts/loop_fence.py:257, 281`. All 47 survivors rated 4 or 5
are behind such a line, bar `daily_paper_run#50`: the second
reader's table (`verify_high.tsv`) says that removing the refusal
at `scripts/daily_paper_run.py:89` is caught by
`tests/test_paper_rules.py::test_paper_run_uses_rules_file` when
nothing is deselected. That row is therefore not a gap and is not
chunked.

The exclusion is by line, so it is wide: a severity 3 mutant on
a MU line that the MU test does not happen to kill (for example a
second mutant at `engine/metrics.py:194`) is not in a table here.
32.8 finds those: its tally lists every survivor still standing
on a line of MU-A to MU-Z, and any left go to the plot after this
one. The inventory's counts (metrics 24, trials 18, grid 16, strategies
12, broker 11 and others, about 106 in all) were off in both
directions. They read only `classify_full.tsv`, which holds 68 of
the 116 rows (the sample's reading adds 48, for example 9 more in
`engine/grid.py` and 5 of the 6 in `engine/backtest.py`), and they
counted rows of severity 4 that are behind a MU line (7 in
`engine/strategies.py`, 4 in `engine/trials.py`). The true figures
are in the table below.

| Module | Chunk | Rows | Distinct lines |
|---|---|---|---|
| `engine/metrics.py` | 32.1 | 23 | 10 |
| `engine/overfit.py` | 32.1 | 3 | 3 |
| `engine/trials.py` | 32.2 | 14 | 8 |
| `engine/holdout.py` | 32.2 | 2 | 2 |
| `engine/paper_rules.py` | 32.2 | 1 | 1 |
| `engine/grid.py` | 32.3 | 25 | 21 |
| `engine/broker.py` | 32.4 | 16 | 14 |
| `engine/backtest.py` | 32.4 | 6 | 5 |
| `engine/strategies.py` | 32.4 | 1 | 1 |
| `engine/alpaca_adapter.py` | 32.5 | 3 | 2 |
| `engine/governor.py` | 32.5 | 2 | 2 |
| `engine/safety.py` | 32.5 | 1 | 1 |
| `scripts/daily_paper_run.py` | 32.5 | 4 | 4 |
| `scripts/forward_sim.py` | 32.5 | 7 | 7 |
| `scripts/loop_decision.py` | 32.5 | 3 | 3 |
| `scripts/loop_fence.py` | 32.5 | 5 | 5 |
| Total | | 116 | 89 |

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the pending
file, and queued as a `[needs-user-call]` row in `plan/AUDIT.md`
(ADR-0031).

- **D?mu-cap32** · How spec 32 counts. Spec 26's "at most 20"
  (26.22, A51) stays with MU-A to MU-O; spec 28's "at most 24"
  (A15) stays with MU-P to MU-Z. Spec 32 has **no cap on the
  number of tests**. Its measure is closure: every row of the five
  tables in "Finding to chunk" is killed or recorded as equivalent
  (decision 4). The size guard is the suite's time instead: the
  five pin chunks together add at most 20 seconds to the suite on
  the machine that runs `pnpm verify`, measured in each pull
  request, and a test that kills several rows of one line is
  written once (a table-driven test over the quoted changes is the
  usual shape). Reason: spec 26's 20 and spec 28's 24 were set from
  a count of rows that needed a test each; here the rows are a
  closed list of 116 on 89 lines, and a number below 89 would
  force the builder to leave rows out and a number above it is no
  guard at all. Closure is checkable by the rerun in 32.8, a test
  count is not. Confidence 65 (the 20 seconds is a judgement; the
  switch from a count to a closed list is not). What would change
  it: the owner wanting a test count; then set it in A6.
- **D?mu-sev3-scope** · The 116 include the sample's 48 rows
  (`classify.py`) as well as the 68 of `classify_full.tsv`, and
  the 66 rows behind a MU line are excluded by line (see "How the
  rows were counted"). Reason: a gap read as severity 3 is a gap
  whichever file holds the reading; leaving the sample's rows out
  would hide 41% of them. Line-level exclusion is the only rule a
  builder can apply without reading three specs. Confidence 80.
  What would change it: a MU test that is shown not to kill a
  mutant on its own line; 32.8 reports any, and the next plot
  takes them.
- **D?mu-needs** · A pin chunk `needs` another only where that
  chunk rewrites the very code a row quotes (32.1 needs 24.13;
  32.2 needs 24.16, 24.22 and 24.25; 32.3 needs 22.2 and 26.23;
  32.4 needs 24.15, 24.18, 24.19, 24.26, 26.11 and 33.3; 32.5
  needs 25.25 and 26.4). Everywhere else the two chunks touch
  other lines of the same file and whichever lands second
  rebases, as spec 28 does. Reason: a test written first against
  a line that is about to be rewritten is thrown away; a test
  written after it pins the behaviour that will stay. The cost is
  that 32.1 to 32.5 wait on spec 24, 26 and 33 chunks. They are
  tier 3 pins and nothing is wrong today, so waiting costs only a
  later break going unseen. **The run of 32.6 is the exception.**
  It waits on nothing: it is made on the 11 modules as they
  stand, because a run is a survey and an early run keeps the
  harness's whole result. A survivor on a line that an open chunk
  rewrites is recorded in 32.7's table as "rewritten by NN.M" and
  is pinned only after that chunk has landed, so 32.7 `needs`
  the chunks that rewrite a module of the batch (24.1, 24.3,
  24.11, 24.12, 24.14, 24.21, 24.26, 24.27, 24.28, 26.1, 26.7,
  26.8, 26.13, 26.19, 27.2, 27.3, 27.10, 31.2, 31.6 and 33.1).
  Two open chunks that also touch a module of the batch are held
  on an owner answer (25.11 on `engine/sim_gap.py` under option
  (a), 33.4 on `scripts/build_dashboard.py` under option (c)); a
  held chunk is never a `needs`, so a survivor on their lines is
  recorded as "rewritten by NN.M" and goes to the plot that
  follows them. 27.13 changes the docstring of `engine/regime.py`
  only, so no mutation point moves. Confidence 70. What would
  change it: the owner wanting the pins now; then drop the
  `needs` and accept the rebase.
- **D?mu-new-batch** · The run on never-mutated modules covers 11
  of the 34: `engine/data.py`, `engine/fetch.py`,
  `engine/options.py`, `engine/generator.py`, `engine/loop_log.py`,
  `engine/regime.py`, `engine/sim_gap.py`, `engine/reconcile.py`,
  `engine/envkeys.py`, `scripts/build_dashboard.py` and
  `scripts/loop_generate.py`. Reason: the audit names the first
  four and the dashboard builder; the others are on the daily
  path or the loop's logs, have a test file of their own, and
  have no network or sealed file in their tests (the loader, the
  decision log, the paper sizing log, reconcile, the credential
  reader, the generator's script). The other 23 are one-shot
  tools, fetchers that need the network, or modules a later spec
  rewrites; they are "Later". Eleven modules is about 2,100 lines,
  about 1,200 mutation points by the full run's rate of 0.56 a
  line (an estimate: `enumerate` gives the count), so the run is
  a few hours on three workers. Confidence 60. What would change it: the owner
  wanting every module in one run; then 32.6 takes the list
  `engine/*.py` and `scripts/*.py` less the 20 and runs longer.
- **D?spec32-lanes** · No Asap chunk and none held. Chunks 32.1 to
  32.5 are independent pins (each after the spec 24, 22 and 26
  chunks it needs), 32.6 then 32.7 the new modules, 32.8 last.
  Every chunk is M. Reason: no row is a defect; the harm of
  waiting is a later break going unseen, not a wrong number
  today. Confidence 85.
- **D?mu-new-record** · The run on new modules is recorded in a
  folder of its own under `docs/experiments/`, with the harness
  copy it ran and the same columns as `full_run.tsv` and
  `classify_full.tsv`; the stored harness under
  `docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/`
  is not edited. Reason: that folder is the audit's record and the
  audit file says its proofs are what they were on 2026-12-08.
  Confidence 85.

### Workflow and skill lines that change (owner merges)

None. No chunk edits a workflow, a skill or a config file.

### Owner steps (not chunks)

None.

### Later (not built by this spec)

- **Severity 1 and 2: 275 real gaps** (121 at 1, 154 at 2; 196 in
  `classify_full.tsv` and 79 in the sample's reading; 10 of the
  275 sit on a MU line). Not chunked. Reason: a severity 1 or 2
  change alters a message, a default nobody reads, or a figure
  that is only reported; none sizes an order, feeds a limit or
  moves a threshold. Two hundred and seventy-five more tests for
  the same suite time would buy little. The list stays in
  `proofs/mu/classify_full.tsv` and `classify.py`; a later plot
  can take a module whose kill rate is still low after 32.8.
- **The other 23 never-mutated modules**: `engine/provenance.py`,
  `engine/montecarlo.py`, `engine/archive.py`,
  `engine/baselines.py`, `engine/idea.py`, `engine/ai_trader.py`,
  `engine/ledger_branch.py`, and the scripts `export_curves`,
  `fetch_bars`, `fetch_option_bars` (network), `run_grid`,
  `run_backtest`, `loop_postmortem`, `seal_holdout` (touches the
  sealed file: never mutated without the owner), `sim_gap`,
  `ai_decision` (31.1 removes `--now`; run after it),
  `pr_hold`, `pr_review_input`, `crosscheck_gap`, `loop_idea`,
  `loop_archive`, `alerts` and `analyze_checkin`. Same command as
  32.6 with another module list. Spec 27 and spec 24 rewrite
  several of them (`archive`, `ledger_branch`, `pr_hold`,
  `pr_review_input`), so a run now would be thrown away. (The
  11 of 32.6 are not treated so: they are run as they stand and
  32.7 waits on the chunks that rewrite them; see D?mu-needs. The
  23 are left because a rewrite there would void most of a run,
  not a few lines of it.)
- **Severity 3 survivors on a MU line that a MU test misses**
  (up to 19 rows were read at severity 3 on MU lines, for
  example the second mutant at `engine/metrics.py:194`): found by
  32.8's tally, taken by the plot after it.
- **Two spec sentences the tests pin but no spec writes**: the
  grid's default capital of 2,000.0 (it equals CHARTER s3 "Paper
  size", ADR-0024, but `docs/specs/grid.md` does not say it) and
  its default `calendar: true`; and the simulated broker's refusal
  of a session dated before the last (`engine/broker.py:354-355`).
  A later doc chunk can write them down; this spec edits no spec
  text, so it stays tests only.
- **Fixing the code under a row**: none is needed. Where a pin
  turns red on today's code, decision 1 applies.

## Contracts

- No stored result file, forward file, registry line, sealed file
  or limit changes. `config/limits.yaml`, `config/costs.yaml` and
  `config/paper_rules.yaml` are read by no new test except as an
  existing test already reads them.
- Each pin test is green on today's code and red under the row's
  quoted change.
- A test uses hand-worked figures written as numbers in the test,
  with the working in a comment. It never recomputes the expected
  value with the code under test.
- No test reads a holdout date or a real price file, and none
  needs `exchange_calendars`, the network or an Alpaca key.
- The mutation run (32.6, 32.8) reads no price data dated after
  2024-12-02 (decision 5 of the Design and 32.6's guard).
- No chunk reruns a grid or adds a rule version, so no chunk adds
  to the attempt count (ADR-0036, ADR-0039).

## Acceptance

Each item names the chunks that close it.

- **A1** Every row of table 32.1 (`engine/metrics.py` and
  `engine/overfit.py`) is killed by a test or recorded as
  equivalent with a reason (Design, decision 4). The tests
  include: the mean in `compute` pinned on a curve with a drift
  (the volatility then differs under `sum * n`), two points on one
  date refused, `window_returns` on a curve longer than twice the
  window, the bootstrap pinned on a curve of known blocks (start
  positions, the sign of each return step, the year count, the
  CAGR and Calmar formula), the quantile index, the direction of
  the two loss figures in `LOWER_IS_BETTER`, and in `engine/overfit.py`
  a flat block never best in sample, the even-count median logit
  and the tie at logit 0 counted as not overfit. (32.1)
- **A2** Every row of table 32.2 (`engine/trials.py`,
  `engine/holdout.py`, `engine/paper_rules.py`) is killed or
  recorded. The tests include: the canonical text identical for
  two key orders, a line with no returns hashing to `None`,
  `returns_from_curve` pairing each point with the next, a
  registry file with no final newline refused and left unchanged
  by `append`, `correlation` of a flat series, the cluster loop
  never pairing a group with itself, a forward line's end date and
  its stored series, the holdout seal writing one header once, the
  span test taking the first window item as the start, and a trend
  rule with no `months` building 10. (32.2)
- **A3** Every row of table 32.3 (`engine/grid.py`) is killed or
  recorded. The tests include: a leap-day window end, a date
  object in a spec, a bad dial value (negative, NaN, boolean,
  text) and a repeated one each refused, an unknown spec key and an
  unknown strategy name each refused, `cost_multiplier` 0 and
  negative refused, the default calendar and default capital, a
  drawdown ratio of exactly 0.75 passing, an unreadable cash-rate
  file refused, a benchmark that does not cover a symbol refused
  and not reused, `return_diff` and `shortfall` on a beating and a
  trailing rule, interest added in the pre-tax figure, and the
  doubled-cost run on mismatched dates refused. (32.3)
- **A4** Every row of table 32.4 (`engine/broker.py`,
  `engine/backtest.py`, `engine/strategies.py`) is killed or
  recorded. The tests include: a broker with zero starting cash
  refused, after-tax figures with a cash rate (interest taxed
  as income, tax subtracted), the sizing buffer as spread plus
  slippage plus fee, a bar dated before the last refused, an
  order for a symbol with no bar refused and logged, an option
  filling on its expiry date, a clipped buy sized from cash less
  the fee and debited by price times quantity plus the fee, the
  no-shorting refusal logged, `run_multi` raising on no sessions,
  cutting a buy to cash only after a sell and with the buffer
  added, and `VolTarget`'s default look-back of 21. (32.4)
- **A5** Every row of table 32.5 (the Alpaca adapter, governor,
  safety layer, paper run, forward simulation, evidence bar and
  fence) is killed or recorded. The tests include: a crypto
  position symbol normalised only for crypto without a slash,
  reconcile following only this broker's own labelled orders,
  `derisk_resume_pct` equal to `derisk_drawdown_pct` refused,
  zero drawdown limits refused, a boolean `peak_equity` in a note
  ignored, the paper run refusing a bar exactly 5 days old as
  allowed and 6 as stale, measuring staleness on the newest bar,
  and `--strategy trend_weekly` building the weekly trend, the
  forward simulation's candidates counted once, its end-date
  label, the replay's three failure returns and its success
  return, the "no bars" shadow row, an unreadable forward file or
  registry stopping the decision, a Deflated Sharpe of exactly the
  bar passing, and the fence refusing a malformed row, an
  option-looking revision and a bad argument. (32.5)
- **A6** Each pin test of 32.1 to 32.5 is shown red under its
  row's change in the pull request (D?pin-bite) and the suite's
  time grows by at most 20 seconds in all (D?mu-cap32). (32.8
  checks it for 32.1 to 32.5)
- **A7** The run on the 11 modules (D?mu-new-batch) is done with
  the stored harness and recorded in `docs/experiments/`: points,
  killed, survived, kill rate per module, every survivor read as
  harmless (a) or a gap (b) with a severity 1 to 5 and a note, and
  the readers' ten worst. The record shows that the work folder
  held no `data/` directory and no price file, that the network
  was off and no key was set, and that the checkout's `git status`
  was clean before and after. (32.6)
- **A8** Every survivor of the run on the new modules read at
  severity 3 or higher is killed by a new test or recorded as
  equivalent with a reason; any that shows a defect in the code is
  not fixed: it is parked on a `[needs-user-call]` row, or written
  HELD if it touches a limit or the bar. If the table holds more
  than 60 rows, every row of severity 4 or 5 is pinned and the
  rest are queued for a new plot. (32.7)
- **A9** The harness is run again on the modules this spec
  touched (the 16 of tables 32.1 to 32.5 and the 11 new ones, or
  those of them with a new test) and the tally records survivors
  before and after per module, every row of the five tables killed
  or with its reason, every survivor still standing on a line of
  MU-A to MU-Z, and the count of tests added. The record also
  marks the findings file's MU section. (32.8)
- **A10** No chunk of this spec changes a file under `engine/`,
  `scripts/`, `config/` or `.github/`: `git diff` of each shows
  only `tests/` and `docs/experiments/`. (32.8 checks all)
- **A11** No new test needs `exchange_calendars`, the network, an
  Alpaca key, a file under `data/` or a date after 2024-12-02;
  each is run once in a copy of the repository without `data/`
  and passes. (32.8)

## Open questions

None for the owner. The engineering questions are decided above
as D?mu-cap32, D?mu-sev3-scope, D?mu-needs, D?mu-new-batch,
D?spec32-lanes and D?mu-new-record and queued for review. No row
is about money, a limit, the scope or the evidence bar's
thresholds. The row nearest the bar (`loop_decision#109`, a
Deflated Sharpe of exactly 0.95) is settled by ADR-0036, so it is
not a question.

## Conflicts and ordering

- **Within this spec.** 32.1 to 32.5 are independent of each other
  (no two share a test file; 32.4 and 32.5 each touch several).
  32.6 needs nothing (it runs on the modules as they stand);
  32.7 follows 32.6 and the chunks that rewrite the 11 modules
  (D?mu-needs), and 32.8 needs all of them and the two other
  reruns (26.22, 28.8) so that its "before" figures are theirs.
- **Spec 24.** 24.13 rewrites the block bootstrap
  (`engine/metrics.py:166-190`, the 16 bootstrap rows of 32.1 on
  lines 184-190, and the two on line 197);
  24.16 and 24.25 rewrite the holdout span test and the seal
  (`engine/holdout.py:103, 151`); 24.22 changes a registry line's
  identity (`engine/trials.py:52, 78`); 24.18, 24.19 and 24.26
  rewrite `engine/backtest.py:89-150` and
  `engine/broker.py:440-469` (the sizing room, the fill price
  check and the expiry-day rule); 24.15 changes `VolTarget`
  (`engine/strategies.py:245-271`, which holds the default
  look-back at line 246, row `strategies#110`). Each is a need of
  the chunk it hits (D?mu-needs). 24.5 and 25.15 change `engine/overfit.py:60-76`
  and `pbo_of`, not the lines of 32.1's three rows; 25.16
  adds the `pbo_le_median` figure beside `pbo` and keeps `pbo`
  strict, which is what `overfit#155` pins.
- **Spec 22.** 22.2 edits `engine/grid.py` strategy items and
  their refusals (`:135-136`); 22.1 adds a rebalance dial to
  `VolTarget`. 32.3 needs 22.2; 32.4's `VolTarget` default row
  stays valid after 22.1 (the default is unchanged).
- **Spec 25.** 25.25 changes the fence's revision check
  (`scripts/loop_fence.py:269, 312`), so 32.5 needs it; 25.1,
  25.2, 25.7, 25.9, 25.12 and 25.14 change other lines of
  `scripts/loop_decision.py`, and 25.24 other lines of
  `scripts/daily_paper_run.py`: rebase.
- **Spec 26.** 26.22 and spec 28 take every MU row: no row here is
  on a line they name (the exclusion rule). 32.1 and 26.22 share
  `basket_intervals` (MU-O is its quantile line 194) and the two
  test files `tests/test_metrics.py` and `tests/test_loss_basket.py`
  (MU-K, line 53, and MU-N, line 107, are in them too); the second
  to land rebases, and a 32.1 row that a 26.22 test already kills
  is recorded as "killed by 26.22". 26.4 changes how a
  candidate with missing bars is handled in
  `scripts/forward_sim.py`, near the replay's returns at 296-307,
  so 32.5 needs it. 26.11 changes the crypto clip in
  `engine/broker.py` (`:464-469`), a need of 32.4. 26.23 changes
  the grid's load for repeated entries, a need of 32.3.
  26.19 adds a check to `engine/grid.py` and `engine/data.py`
  without touching the rows of 32.3; its `engine/data.py` change
  is one of the things 32.7 waits on. 26.7, 26.13, 26.1 and 26.8
  rewrite `engine/sim_gap.py` and `scripts/build_dashboard.py`,
  two modules of 32.6's batch, so 32.7 needs them too.
- **Spec 27.** 27.12 adds a refusal to `run_multi` and 27.11 changes
  the option position key; neither edits a row of 32.4: rebase.
  27.2, 27.3 and 27.10 rewrite the generator, its script and
  reconcile, which are in 32.6's list, so 32.7 needs them (with
  24.11, 24.12 and 24.26, which rewrite the loader, the fetcher
  and the option fill; 27.13 changes only a docstring).
- **Specs 31 and 33.** 31.2 rewrites `engine/reconcile.py`
  (`Report.fills`, `to_payload`) and 31.6 `engine/loop_log.py`
  (`OPTIONAL`, `check`, `append`); 33.1 rewrites `engine/sim_gap.py`
  and 33.4 (held) `scripts/build_dashboard.py`. All are modules of
  32.6's batch, so 32.6 runs before them on purpose and 32.7
  needs 31.2, 31.6 and 33.1 (D?mu-needs). 33.3 rewrites the fee
  line and the sell branch of `SimBroker.submit`, `COST_MODEL` and
  `sizing_buffer` (`engine/broker.py:349, 464, 469`, rows of
  32.4), so 32.4 needs 33.3. 31.2 edits `scripts/daily_paper_run.py`
  and 31.6 `scripts/loop_decision.py` on other lines than 32.5's
  rows: rebase. 31.1 removes `--now` from `scripts/ai_decision.py`,
  a module of the "Later" list, not of any table. Spec 31's
  line 494 says 25.1, 25.2, 25.9 and 24.3 edit
  `engine/loop_log.py`; in specs 24 and 25 only 24.3 does (25.1,
  25.2 and 25.9 edit `scripts/loop_decision.py`), so only 24.3 is
  a need.
- **Spec 28.** 28.1 to 28.7 pin lines on which 32.1 to 32.5
  have no row. 28.8 reruns eight modules that 32.8 reruns again;
  32.8 needs 28.8 for that reason and reports its "before" from
  28.8's "after".

## Fit with the rest of the plan

- **CHARTER and ADRs.** The goal and the free-only rule
  (CHARTER s1, s3) are kept: every chunk is tests and records, and
  the harness runs on a copy with no network and no key.
  ADR-0001: nothing in `findings-dump/` or `research/` is read.
  ADR-0011 and ADR-0039: the holdout stays sealed; 32.6's guard
  keeps all price data out of the run, and no chunk reruns a grid,
  so no attempt is added. ADR-0035: the gate's drawdown limb is
  "at most 0.75 x the benchmark's" (`engine/grid.py:239` is
  right with `<=`); `docs/specs/grid.md` line 9 says the same.
  ADR-0036: limb 4 needs "at least 0.95", so `v >= DSR_BAR` at
  `scripts/loop_decision.py:202` is right. ADR-0030: nothing here
  changes a paper rule. ADR-0031: the engineering decisions are
  logged as above.
- **Specs the code follows where one speaks.**
  `docs/specs/daily-run.md` line 8 (refuses a newest bar over 5
  days old: `> MAX_STALE_DAYS` is right);
  `docs/specs/governor.md` line 79 (resume < derisk < halt: strict,
  all above 0); `docs/specs/strategies.md` line 9 (`TrendSMA`
  months 10); `docs/specs/options-fill.md` line 23 (on the expiry
  date the option is priced at its intrinsic value, so a fill on
  that date is allowed); `docs/specs/sim-broker.md` line 21 (tax is
  on realised profit plus interest).
- **Overlaps found and how each was settled.** 26.22 and spec 28:
  excluded by line, 66 rows. Spec 24 and 22, 25, 26: the `needs`
  above. 24.25 and the seal header (`holdout#56`): 24.25's test
  may already kill it; if so the row is recorded as killed there.
  25.16 and `overfit#155`: no conflict (see Conflicts). 26.23
  (repeated grid entries) and `grid#57`/`#27` (repeated dial values
  today): different lists; 26.23 needs nothing from 32.3 but
  32.3 follows it.
- **What would have to change elsewhere if this spec is built.**
  Spec 28's 28.8 and spec 26's 26.22 record the survivor counts
  of the eight modules they rerun; after 32.8 those figures are
  superseded for all 27 modules it reruns and the findings file's
  MU section is updated by 32.8. `docs/specs/grid.md` should say
  the two defaults (Later). Nothing else.

## Finding to chunk

Every source item is below. "Kind" says whether a surviving change
is only a missing test (the code is right) or shows a defect. I
read the code at each line.

| Source item | Rows | Kind | Chunk |
|---|---|---|---|
| Severity 3 gaps in `engine/metrics.py`, `engine/overfit.py` | 26 | Missing tests | 32.1 |
| Severity 3 gaps in `engine/trials.py`, `engine/holdout.py`, `engine/paper_rules.py` | 17 | Missing tests | 32.2 |
| Severity 3 gaps in `engine/grid.py` | 25 | Missing tests | 32.3 |
| Severity 3 gaps in `engine/broker.py`, `engine/backtest.py`, `engine/strategies.py` | 23 | Missing tests | 32.4 |
| Severity 3 gaps in the adapter, governor, safety layer, paper run, forward simulation, evidence bar, fence | 25 | Missing tests | 32.5 |
| Severity 3 rows on a line of MU-A to MU-Z | 19 | Not chunked: behind 26.22 and spec 28; 32.8 lists any a MU test misses | |
| Severity 4 and 5 rows (47) | 47 | Not chunked: every one is behind a MU line (26.22, spec 28) | |
| `daily_paper_run#50` (line 89, severity 4) | 1 | Not chunked: caught by `test_paper_run_uses_rules_file` (`verify_high.tsv`) | |
| Severity 1 and 2 gaps | 275 | Not chunked: Later | |
| Harmless survivors (class a) | 246 | Not gaps | |
| Modules never mutated: 11 named | 11 modules | Run, then pin | 32.6, 32.7 |
| Modules never mutated: the other 23 | 23 modules | Not chunked: Later | |
| The rerun of the touched modules | 27 modules | Tally | 32.8 |

Nothing here is a defect in the code. No row waits on the owner.

**Tier 1 rows whose fix waits on you**

None.

In the five tables, "Src" is `f` for `classify_full.tsv` and `s` for
the sample's reading in `classify.py`. A row id is `<module>#<index>`
of `full_run.tsv`. "Reading" is the reader's note, shortened; the
whole note is in the source file. The original and mutated text are
from `full_run.tsv` (the harness writes code back with
`ast.unparse`, so quotes and spacing differ from the source).


**Table 32.1 (`engine/metrics.py`, `engine/overfit.py`)** 26 rows

| Row | Line | Kind | Original → mutated | Src | Reading |
|---|---|---|---|---|---|
| `metrics#137` | 33 | cmp | `out[i][0] >= out[i + 1][0]` → `out[i][0] > out[i + 1][0]` | f | Two curve points on the same date are accepted (>= became >) … |
| `metrics#62` | 52 | arith | `sum(rets) / len(rets)` → `sum(rets) * len(rets)` | f | compute(): mean of returns becomes sum*n; test curve 100,110,99 has mean 0 so volatility is … |
| `metrics#72` | 106 | const | `True` → `False` | f | LOWER_IS_BETTER: one loss figure's direction flipped (higher is better) … |
| `metrics#74` | 106 | const | `False` → `True` | f | LOWER_IS_BETTER: worst_21d direction flipped, so the mean rank in basket_ranks prefers the … |
| `metrics#213` | 124 | arith | `i + n` → `i - n` | f | window_returns uses values[i-n]: the test curve is 4 long with n=2 so the negative index wraps … |
| `metrics#194` | 184 | arith | `L - b + 1` → `L - b - 1` | f | randrange(0, L-b-1): block starts never reach the last positions and a block as long as the … |
| `metrics#216` | 184 | arith | `L - b` → `L + b` | f | randrange(0, L+b+1): block starts run past the end, giving short or empty blocks and a biased … |
| `metrics#217` | 184 | const | `1` → `0` | s | bootstrap never starts a block at the last possible start (biased intervals) |
| `metrics#236` | 185 | arith | `i + b` → `i - b` | f | rets[i:i-b] instead of rets[i:i+b]: blocks are mostly empty or wrong slices … |
| `metrics#195` | 188 | arith | `v[-1] * (1 + r)` → `v[-1] / (1 + r)` | f | bootstrap curve divides by (1+r) instead of multiplying; intervals are wrong |
| `metrics#218` | 188 | arith | `1 + r` → `1 - r` | f | bootstrap curve uses 1-r so gains and losses are swapped … |
| `metrics#128` | 189 | arith | `L / periods_per_year` → `L * periods_per_year` | s | bootstrap calmar uses years = L * periods |
| `metrics#26` | 190 | index | `-1` → `-2` | f | bootstrap calmar uses the second-to-last value: calmar interval wrong |
| `metrics#29` | 190 | index | `-1` → `-2` | s | bootstrap CAGR uses the second-to-last value |
| `metrics#30` | 190 | index | `0` → `1` | f | bootstrap calmar uses v[1] as the base: calmar interval wrong |
| `metrics#164` | 190 | arith | `(v[-1] / v[0]) ** (1 / years) - 1` → `(v[-1] / v[0]) ** (1 / years) + 1` | f | bootstrap calmar is (ratio)**(1/years)+1: calmar interval wrong |
| `metrics#198` | 190 | const | `1` → `0` | f | bootstrap calmar exponent/offset altered (1->0): calmar interval wrong |
| `metrics#219` | 190 | const | `0` → `1` | f | bootstrap years>1 test: any curve with 252 returns or fewer loses its calmar interval … |
| `metrics#221` | 190 | arith | `v[-1] / v[0]` → `v[-1] * v[0]` | f | bootstrap calmar uses v[-1]*v[0] instead of the ratio; calmar interval wrong |
| `metrics#222` | 190 | arith | `1 / years` → `1 * years` | f | bootstrap calmar uses 1*years as the exponent: calmar interval wrong |
| `metrics#238` | 190 | const | `1` → `0` | s | bootstrap CAGR exponent 0 |
| `metrics#226` | 197 | arith | `math.ceil(p * len(s)) - 1` → `math.ceil(p * len(s)) + 1` | s | quantile index off by two |
| `metrics#243` | 197 | arith | `p * len(s)` → `p / len(s)` | f | quantile index uses p/len(s): both bounds collapse to the smallest draw … |
| `overfit#95` | 96 | const | `0.0` → `1` | f | a block with zero variance (a rule that never trades) gets Sharpe 1.0 instead of 0 … |
| `overfit#142` | 110 | arith | `len(ls) // 2 - 1` → `len(ls) // 2 + 1` | s | PBO median_logit wrong for even counts |
| `overfit#155` | 111 | cmp | `v < 0` → `v <= 0` | s | pbo counts logit == 0 as overfit (tie boundary) |

**Table 32.2 (`engine/trials.py`, `engine/holdout.py`, `engine/paper_rules.py`)** 17 rows

| Row | Line | Kind | Original → mutated | Src | Reading |
|---|---|---|---|---|---|
| `trials#127` | 52 | const | `True` → `False` | f | canonical JSON stops sorting keys, so the identity of the same evaluation depends on dict … |
| `trials#24` | 78 | guard | `if returns is None: return None` → `if False: return None` | f | A line with no returns gets the hash of the text null instead of None … |
| `trials#0` | 86 | index | `1` → `2` | f | returns_from_curve pairs each point with the one two ahead: returns span two days and one is … |
| `trials#79` | 157 | guard | `if parts != [b'']: raise TrialsError("the fil…` → `if False: raise TrialsError("the file's last …` | f | same as above |
| `trials#109` | 157 | cmp | `parts != [b'']` → `parts == [b'']` | f | a registry file whose last line lacks a newline is read as fine … |
| `trials#110` | 158 | raise | `raise TrialsError("the file's last line does …` → `pass` | f | same as above |
| `trials#44` | 207 | guard | `if sxx <= 0 or syy <= 0: return None` → `if False: return None` | f | zero-variance series are not caught; a flat return series (a rule that never trades) crashes … |
| `trials#83` | 207 | boolop | `sxx <= 0 or syy <= 0` → `sxx <= 0 and syy <= 0` | f | one flat series (never traded) against a varying one is not caught and the correlation divides … |
| `trials#114` | 207 | cmp | `sxx <= 0` → `sxx < 0` | f | a flat first series (zero variance) is not caught; division by zero crashes counts() |
| `trials#115` | 207 | cmp | `syy <= 0` → `syy < 0` | f | a flat second series (zero variance) is not caught; sqrt(0) division crashes counts() |
| `trials#165` | 226 | arith | `x + 1` → `x - 1` | f | the group loop also pairs a group with itself (diagonal zeros lower its average … |
| `trials#176` | 226 | const | `1` → `0` | f | same self-pairing defect as above |
| `trials#15` | 305 | index | `-1` → `-2` | s | forward trial end date recorded as the day before |
| `trials#180` | 305 | boolop | `rets or None` → `rets and None` | f | every forward registry line is stored with no return series … |
| `holdout#56` | 103 | cmp | `sealed_path.stat().st_size == 0` → `sealed_path.stat().st_size != 0` | f | Sealing into an existing non-empty sealed file writes a second header line and into an empty … |
| `holdout#8` | 151 | index | `0` → `1` | s | span test takes the second window item as start |
| `paper_rules#57` | 35 | const | `10` → `11` | f | a trend rule with no months builds TrendSMA(11) while its label says 10m … |

**Table 32.3 (`engine/grid.py`)** 25 rows

| Row | Line | Kind | Original → mutated | Src | Reading |
|---|---|---|---|---|---|
| `grid#231` | 75 | arith | `d.year - years` → `d.year + years` | f | Feb-29 window end: cutoff becomes end plus holdout years instead of minus … |
| `grid#51` | 80 | return | `return x` → `return None` | s | a validator returns None instead of its value |
| `grid#55` | 91 | guard | `if isinstance(v, bool) or not isinstance(v, (…` → `if False: raise GridError(f'dial {name}: bad …` | f | negative, NaN, bool or string dial values are accepted and flow into the limits file and the … |
| `grid#105` | 91 | boolop | `isinstance(v, bool) or not isinstance(v, (int…` → `isinstance(v, bool) and (not isinstance(v, (i…` | f | Dial values that are bool, text, negative or NaN pass validation (and becomes or) … |
| `grid#106` | 92 | raise | `raise GridError(f'dial {name}: bad value {v!r…` → `pass` | f | same: a bad dial value (negative, NaN, bool) no longer raises |
| `grid#27` | 93 | guard | `if len(set(vals)) != len(vals): raise GridErr…` → `if False: raise GridError(f'dial {name}: dupl…` | f | duplicate dial values are accepted, so duplicate combos inflate attempt_count (ADR-0011) |
| `grid#57` | 94 | raise | `raise GridError(f'dial {name}: duplicate valu…` → `pass` | f | same: duplicate dial values no longer raise and are counted as separate attempts |
| `grid#30` | 111 | guard | `if extra: raise GridError(f'unknown spec keys…` → `if False: raise GridError(f'unknown spec keys…` | s | unknown spec keys silently ignored (a typo drops a dial) |
| `grid#61` | 112 | raise | `raise GridError(f'unknown spec keys: {sorted(…` → `pass` | f | unknown or misspelled top-level spec keys (holdout_year … |
| `grid#75` | 135 | guard | `if not isinstance(s, dict) or s.get('name') n…` → `if False: raise GridError('strategies: entrie…` | s | unknown strategy names accepted |
| `grid#119` | 135 | boolop | `not isinstance(s, dict) or s.get('name') not …` → `not isinstance(s, dict) and s.get('name') not…` | f | an unknown strategy name (typo like tsmon) is accepted and then built as TrendSMA in play() … |
| `grid#120` | 136 | raise | `raise GridError('strategies: entries are {nam…` → `pass` | f | An unknown strategy name (a typo) is accepted and falls through to TrendSMA in play() … |
| `grid#38` | 169 | guard | `if any((v <= 0 for v in dials.get('cost_multi…` → `if False: raise GridError('cost_multiplier mu…` | s | non-positive cost multiplier accepted |
| `grid#158` | 169 | cmp | `v <= 0` → `v < 0` | s | cost_multiplier 0 accepted: a zero-cost run goes through |
| `grid#82` | 170 | raise | `raise GridError('cost_multiplier must be > 0')` → `pass` | s | same |
| `grid#130` | 187 | const | `True` → `False` | f | calendar defaults to False when omitted, so Saturday or holiday bars are no longer rejected … |
| `grid#213` | 193 | const | `2000.0` → `2001.0` | f | default capital becomes 2001.0 when omitted, so every money figure and return of the grid … |
| `grid#136` | 239 | cmp | `ratio <= DD_RATIO_MAX` → `ratio < DD_RATIO_MAX` | s | drawdown-ratio verdict boundary (<= vs <) |
| `grid#181` | 310 | raise | `raise GridError(f'cash_rate: {e}')` → `pass` | f | an unreadable cash_rate file is swallowed and the grid runs with no cash interest while the … |
| `grid#227` | 377 | raise | `raise GridError(f"benchmark does not cover {c…` → `pass` | f | a benchmark that does not cover the dates is swallowed and the previous combo's benchmark … |
| `grid#267` | 386 | arith | `s['total_return'] - b['total_return']` → `s['total_return'] + b['total_return']` | f | return_diff is reported as strategy plus benchmark return |
| `grid#275` | 387 | const | `0.0` → `1` | f | shortfall is floored at 1 instead of 0, so a beating rule shows a shortfall of 1 |
| `grid#276` | 387 | arith | `b['total_return'] - s['total_return']` → `b['total_return'] + s['total_return']` | f | shortfall is reported as benchmark plus strategy return |
| `grid#277` | 390 | arith | `broker.tax_report()['realised_pnl'] + broker.…` → `broker.tax_report()['realised_pnl'] - broker.…` | s | pre-tax P&L subtracts interest |
| `grid#228` | 411 | raise | `raise GridError(f'the doubled-cost run of {co…` → `pass` | s | a doubled-cost run on mismatched benchmark dates is no longer refused |

**Table 32.4 (`engine/broker.py`, `engine/backtest.py`, `engine/strategies.py`)** 23 rows

| Row | Line | Kind | Original → mutated | Src | Reading |
|---|---|---|---|---|---|
| `broker#27` | 212 | guard | `if self._start <= 0: raise BrokerError('start…` → `if False: raise BrokerError('starting_cash mu…` | f | starting_cash of 0 is accepted and every ratio on it divides by zero later … |
| `broker#69` | 212 | cmp | `self._start <= 0` → `self._start < 0` | f | starting_cash of 0 is accepted; every ratio on it (drawdown, tax … |
| `broker#70` | 213 | raise | `raise BrokerError('starting_cash must be posi…` → `pass` | s | starting_cash of 0 is accepted (every ratio on it divides by zero later) |
| `broker#199` | 337 | arith | `self._realised + self._interest` → `self._realised - self._interest` | f | tax with a cash rate is charged on realised minus interest … |
| `broker#140` | 339 | arith | `self._realised + self._interest - tax` → `self._realised + self._interest + tax` | f | after-tax realised P&L adds the tax instead of subtracting it … |
| `broker#200` | 339 | arith | `self._realised + self._interest` → `self._realised - self._interest` | s | after-tax realised P&L subtracts interest instead of adding it (reported number only) |
| `broker#201` | 349 | arith | `c['half_spread_bps'] + c['slippage_bps']` → `c['half_spread_bps'] - c['slippage_bps']` | s | sizing buffer subtracts slippage from spread: all-in buys can exceed cash |
| `broker#41` | 354 | guard | `if self._today is not None and bar.date < sel…` → `if False: raise BrokerError('sessions must mo…` | f | an out-of-order bar is accepted: day-start equity, orders_today and interest credit are reset … |
| `broker#87` | 355 | raise | `raise BrokerError('sessions must move forward…` → `pass` | f | same as above |
| `broker#104` | 434 | boolop | `bar is None or self._today is None` → `bar is None and self._today is None` | f | An order for a symbol with no bar in progress hits bar.date on None and crashes instead of … |
| `broker#105` | 435 | return | `return self._refuse('broker', ['no session in…` → `return None` | f | no-session refusal returns None: no refusal is logged or counted … |
| `broker#166` | 441 | cmp | `contract.expiry < bar.date` → `contract.expiry <= bar.date` | s | an option expiring on the fill date is refused |
| `broker#273` | 464 | arith | `self._cash - fee` → `self._cash + fee` | s | clipped buy is sized from cash + fee instead of cash - fee (only differs when commission > 0 … |
| `broker#253` | 465 | const | `0` → `1` | f | a clipped buy is only made when it still buys over one whole share … |
| `broker#254` | 469 | arith | `order.qty * price + fee` → `order.qty * price - fee` | f | after a clip, cost is qty x price minus fee, so cash is debited too little and cost basis is … |
| `broker#178` | 477 | return | `return self._refuse('broker', ['insufficient …` → `return None` | s | no-shorting refusal returns None: no refusal logged or counted |
| `backtest#13` | 101 | guard | `if not sessions: raise ValueError('no session…` → `if False: raise ValueError('no sessions betwe…` | s | run_multi with no sessions in the window returns an empty curve instead of raising |
| `backtest#22` | 102 | raise | `raise ValueError('no sessions between start a…` → `pass` | s | same |
| `backtest#26` | 111 | const | `False` → `True` | s | run_multi: buys are cut to cash even when no sell came first |
| `backtest#59` | 116 | arith | `1 + 0.005 + extra_buffer` → `1 + 0.005 - extra_buffer` | s | run_multi: cash-cut sizing buffer applied with the wrong sign |
| `backtest#62` | 116 | const | `0.005` → `1.005` | f | run_multi cash-cut after a sell sizes buys with a 100.5% buffer … |
| `backtest#52` | 143 | arith | `0.005 + extra_buffer` → `0.005 - extra_buffer` | s | run_multi order sizing buffer sign (cost margin subtracted instead of added) |
| `strategies#110` | 246 | const | `21` → `22` | f | VolTarget default lookback 22 instead of 21; paper_rules builds VolTarget without lookback so … |

**Table 32.5 (adapter, governor, safety, paper run, forward simulation, evidence bar, fence)** 25 rows

| Row | Line | Kind | Original → mutated | Src | Reading |
|---|---|---|---|---|---|
| `alpaca_adapter#16` | 145 | boolop | `'crypto' in ac and '/' not in sym` → `'crypto' in ac or '/' not in sym` | s | crypto symbol normalisation applied to the wrong symbols |
| `alpaca_adapter#63` | 281 | guard | `if p.get('broker') != BROKER or not coid: con…` → `if False: continue` | f | ledger records from other brokers or without a client id get tracked … |
| `alpaca_adapter#93` | 281 | boolop | `p.get('broker') != BROKER or not coid` → `p.get('broker') != BROKER and (not coid)` | s | reconcile treats foreign or unlabeled orders as ours |
| `governor#14` | 126 | guard | `if not all((_num(dd[k], positive=True) for k …` → `if False: raise LimitsError(f'{list(DRAWDOWN_…` | f | Zero or negative drawdown limits (resume pct, exposure factor) load without error … |
| `governor#108` | 128 | cmp | `dd['derisk_resume_pct'] < dd['derisk_drawdown…` → `dd['derisk_resume_pct'] <= dd['derisk_drawdow…` | s | derisk_resume_pct == derisk_drawdown_pct accepted: de-risk flaps on and off |
| `safety#34` | 75 | boolop | `isinstance(v, (int, float)) and (not isinstan…` → `isinstance(v, (int, float)) or not isinstance…` | s | non-numeric or bool peak_equity in a note is accepted |
| `daily_paper_run#8` | 41 | const | `5` → `6` | s | stale-bar tolerance 5 -> 6 days |
| `daily_paper_run#0` | 100 | index | `-1` → `-2` | s | staleness measured on the second-to-last completed bar |
| `daily_paper_run#29` | 101 | cmp | `(now.date() - last.date).days > MAX_STALE_DAYS` → `(now.date() - last.date).days >= MAX_STALE_DA…` | s | stale boundary: refuses at exactly 5 days |
| `daily_paper_run#52` | 108 | cmp | `a.strategy == 'trend_weekly'` → `a.strategy != 'trend_weekly'` | s | --strategy trend_weekly builds the monthly trend, any other value builds weekly |
| `forward_sim#21` | 101 | index | `0` → `1` | f | candidates() de-duplicates against the current flag instead of the rule … |
| `forward_sim#11` | 257 | index | `-1` → `-2` | s | forward end date label wrong |
| `forward_sim#63` | 296 | arith | `[bench] + sorted(named - {bench})` → `[bench] - sorted(named - {bench})` | f | List minus list raises TypeError whenever an AI decision log can be replayed … |
| `forward_sim#97` | 302 | return | `return (None, None, None, f"{sym}: its forwar…` → `return None` | s | 'no bars' path returns None (only forward_sim tests that fail at baseline reach it) |
| `forward_sim#99` | 305 | return | `return (None, None, None, f"{sym}: its bars' …` → `return None` | s | same |
| `forward_sim#36` | 307 | return | `return (replay, feeds, series, _left_out(repl…` → `return None` | s | success path returns None (only reached by baseline-failing tests) |
| `forward_sim#69` | 325 | return | `return {**row, 'status': 'no bars', 'reason':…` → `return {}` | s | 'no bars' row replaced by {} |
| `loop_decision#55` | 94 | raise | `raise DecisionError(f'forward: cannot read {p…` → `pass` | s | an unreadable forward file no longer stops the decision |
| `loop_decision#109` | 202 | cmp | `v >= DSR_BAR` → `v > DSR_BAR` | s | DSR exactly at the bar fails the limb |
| `loop_decision#100` | 281 | raise | `raise DecisionError(f'trials: {e}') from None` → `pass` | f | an unreadable or corrupt trial registry no longer stops the run: the attempt count falls back … |
| `loop_fence#15` | 168 | guard | `if not isinstance(status, str) or not isinsta…` → `if False: raise BadInput(f'a row is not (stat…` | s | a malformed change row is accepted without validation |
| `loop_fence#51` | 230 | boolop | `tokens and tokens[-1] == ''` → `tokens or tokens[-1] == ''` | f | parse_z drops the last token even when the output has no trailing NUL … |
| `loop_fence#102` | 269 | raise | `raise BadInput(f'{rev!r} is not a commit')` → `pass` | s | option-looking rev not rejected before git (defence in depth; --end-of-options still protects) |
| `loop_fence#63` | 286 | raise | `raise BadInput(message)` → `pass` | s | argparse errors no longer raise BadInput |
| `loop_fence#133` | 312 | boolop | `not rev or rev.startswith('-')` → `not rev and rev.startswith('-')` | s | option-looking rev check weakened |

## Chunks
Measure: 11 open · 0 closed · next A12

- [ ] **32.1** The metrics' mean, window and bootstrap figures and loss directions, and the luck test's flat block and PBO ties, are pinned · M · closes A1 · needs 24.13
  - Findings: 26 survivors of severity 3 in `engine/metrics.py`
    (23) and `engine/overfit.py` (3), table 32.1. **Missing tests
    only; the code is right** (read at each line; the loss
    directions follow `docs/specs/backtest-metrics.md` and ADR-0035;
    the PBO keeps its strict count, which 25.16 keeps).
    D?pin-bite (spec 26), D?mu-cap32. Tests only.
  - `tests/test_metrics.py`, `tests/test_loss_basket.py`,
    `tests/test_overfit.py`. Names: `test_mu3_metrics_<index>_*`,
    `test_mu3_overfit_<index>_*`.
  - Rule for the rest: every row of table 32.1 is killed or
    recorded as equivalent with a reason; a row on a line 24.13 has
    rewritten (the bootstrap draw, `:184-190`) is recorded as
    "rewritten by 24.13" only when its quoted text is gone, else
    it is pinned.
  - Fails first, four examples (file, line, original → mutated):
    `engine/metrics.py:52` `sum(rets) / len(rets)` → `sum(rets) *
    len(rets)` (the mean; a curve with a drift gives a different
    volatility; today's test curve has mean 0);
    `engine/metrics.py:124` `i + n` → `i - n` (`window_returns`
    wraps to the same numbers on a 4-point curve; use 25 points);
    `engine/metrics.py:190` `-1` → `-2` (the bootstrap's Calmar
    and CAGR read the second-to-last value; compare each interval
    with a hand figure on a curve whose blocks are all one length
    so the draw is the whole curve); `engine/metrics.py:197`
    `p * len(s)` → `p / len(s)` (both bounds collapse to the
    smallest draw). A fifth: `engine/overfit.py:96` `0.0` → `1`
    (a zero-variance block must not rank best in sample).
  - Hand figures go in the test as numbers with the working in a
    comment. The bootstrap tests fix the seed and a block length
    equal to the curve length, where every draw is the curve itself
    and the interval is the point figure; one more case with two
    blocks pins the start positions (the first and the last).
- [ ] **32.2** The registry's identity, series, file reading, correlation and clusters, the seal header and the span start, and the trend default are pinned · M · closes A2 · needs 24.16, 24.22, 24.25
  - Findings: 17 survivors of severity 3 in `engine/trials.py`
    (14), `engine/holdout.py` (2) and `engine/paper_rules.py` (1),
    table 32.2. **Missing tests only; the code is right.** The
    trend default is `docs/specs/strategies.md` line 9 (months 10);
    nothing else here is stated by a spec, so the tests pin
    today's behaviour. D?pin-bite, D?mu-cap32. Tests only.
  - `tests/test_trials.py`, `tests/test_holdout.py`,
    `tests/test_paper_rules.py`. Names as 32.1.
  - Rule for the rest: as 32.1. 24.16 and 24.25 rewrite the two
    holdout rows' functions; 24.22 changes a line's identity
    (`trials#127`, `#24`): where its test already kills a row the
    row is recorded as killed there. 24.25 may kill `holdout#56`
    (the seal header) itself.
  - Fails first, five examples: `engine/trials.py:86` `1` → `2`
    (`returns_from_curve` pairs each point with the one two ahead);
    `engine/trials.py:157` `parts != [b""]` → `parts == [b""]` (a
    registry file whose last line has no newline is read as
    fine: write one without `"\n"`, assert `TrialsError` and that
    `append` leaves the file unchanged); `engine/trials.py:305`
    `rets or None` → `rets and None` (a forward line stored with
    no series: a 30-point curve must give 29 pairs and a hash);
    `engine/holdout.py:151` `0` → `1` (the span test starts at
    the second window item); `engine/paper_rules.py:35` `10` →
    `11` (a trend rule with no `months` builds 10).
  - Also the four mutants at `engine/trials.py:207`
    (`sxx <= 0 or syy <= 0`): one test per case (flat first, flat
    second, both flat, neither) with a `MIN_OVERLAP` series; and
    `:226` (the cluster loop pairs a group with itself): a cluster
    of two near-identical series beside a third, as 28.5 uses.
- [ ] **32.3** The grid's leap-day window, load refusals, defaults, gate boundary, result differences and dated refusals are pinned · M · closes A3 · needs 22.2, 26.23
  - Findings: 25 survivors of severity 3 in `engine/grid.py`,
    table 32.3 (16 from `classify_full.tsv`, 9 from the sample).
    **Missing tests only; the code is right.** The drawdown
    boundary is ADR-0035 and `docs/specs/grid.md` line 9
    ("dd_ratio <= 0.75"); duplicate dial values count as separate
    attempts, which ADR-0011 forbids. The default capital 2,000.0
    equals CHARTER s3 "Paper size" (ADR-0024) and the default
    `calendar: true` is not written in `docs/specs/grid.md` (Later):
    the tests pin both as they are. D?pin-bite, D?mu-cap32.
    Tests only.
  - `tests/test_grid.py` (it builds small specs in `tmp_path` on
    the synthetic bars `tests/synth.py` gives; no real file).
  - Rule for the rest: as 32.1. A row on a line 22.2 or 26.23 has
    rewritten is recorded as such.
  - Fails first, five examples: `engine/grid.py:75` `d.year -
    years` → `d.year + years` (a Feb-29 window end reaches into the
    holdout years: build a spec ending on 2024-02-29); `:135`
    `or` → `and` (a strategy named `tsmon` is accepted and run as
    a trend rule); `:193` `2000.0` → `2001.0` (the default
    capital); `:377` `raise GridError(...)` → `pass` (a second
    symbol whose dates the benchmark does not cover reuses the
    last benchmark curve); `:386` `s['total_return'] -
    b['total_return']` → `+` (`return_diff`; also assert `shortfall`
    on a beating and a trailing rule, `:387`).
  - Not chased: the harmless rows are not in the table.
- [ ] **32.4** The simulated broker's cash, tax and refusal paths, the multi-symbol run's guards and the vol target's default look-back are pinned · M · closes A4 · needs 24.15, 24.18, 24.19, 24.26, 26.11, 33.3
  - Findings: 23 survivors of severity 3 in `engine/broker.py`
    (16), `engine/backtest.py` (6) and `engine/strategies.py` (1),
    table 32.4 (12 from `classify_full.tsv`, 11 from the sample).
    **Missing tests only; the code is right.** Tax on realised
    profit plus interest is `docs/specs/sim-broker.md` line 21; an
    option may fill on its expiry date (`docs/specs/options-fill.md`
    line 23). D?pin-bite, D?mu-cap32. Tests only.
  - `tests/test_broker.py`, `tests/test_backtest.py`,
    `tests/test_strategies.py`. The fake cash-rate and the option
    helpers the files already use are reused.
  - Rule for the rest: as 32.1. 24.18, 24.19, 24.26 and 26.11
    rewrite the sizing room, the fill price check, the expiry-day
    rule and the crypto clip (`engine/backtest.py:89-150`,
    `engine/broker.py:440-469`); 33.3 rewrites the fee line, the
    sell branch, `COST_MODEL` and `sizing_buffer`
    (`engine/broker.py:349, 464, 469`); 24.15 rewrites `VolTarget`
    (`engine/strategies.py:245-271`, line 246). The rows on those
    lines are pinned on the code as it stands when this chunk is
    built.
  - Fails first, five examples: `engine/broker.py:337` `self._realised
    + self._interest` → `self._realised - self._interest` and
    `:339` `... - tax` → `... + tax` (the after-tax figure on a
    cash-rate run); `engine/broker.py:349` `c['half_spread_bps'] +
    c['slippage_bps']` → `-` (the sizing buffer: an all-in buy
    must not exceed cash); `engine/broker.py:464` `self._cash -
    fee` → `self._cash + fee` (a clipped buy with commission above
    0 is sized from cash less the fee); `engine/backtest.py:116`
    `1 + 0.005 + extra_buffer` → `1 + 0.005 - extra_buffer` (the
    cash cut in `run_multi` after a sell); `engine/strategies.py:246`
    `21` → `22` (`VolTarget`'s default look-back: build it as
    `paper_rules.build` does, with no look-back).
  - Also: `engine/broker.py:212, 213` (starting cash of 0 or below
    refused); `:354, 355` (a bar dated before the last refused);
    `:434, 435` (an order for a symbol with no bar in progress is
    refused, logged and counted); `:441` (an option filling on
    its expiry date is allowed); `:465` (a clip over less than one
    share still fills); `:469` (cash is debited price times
    quantity plus the fee); `:477` (the no-shorting refusal is
    logged and counted); `engine/backtest.py:101, 102` (no
    sessions between the dates raises), `:111` and `:116` (a buy
    is cut to cash only after a sell, with the buffer added) and
    `:143` (the sizing buffer adds the cost margin).
- [ ] **32.5** The paper path's symbol, order and limit checks and its stale-bar rule, the forward simulation's replay, the bar's boundary and the fence's refusals are pinned · M · closes A5 · needs 25.25, 26.4
  - Findings: 25 survivors of severity 3 in
    `engine/alpaca_adapter.py` (3), `engine/governor.py` (2),
    `engine/safety.py` (1), `scripts/daily_paper_run.py` (4),
    `scripts/forward_sim.py` (7), `scripts/loop_decision.py` (3)
    and `scripts/loop_fence.py` (5), table 32.5 (6 from
    `classify_full.tsv`, 19 from the sample). **Missing tests only;
    the code is right.** The stale bar is
    `docs/specs/daily-run.md` line 8; the limit order is
    `docs/specs/governor.md` line 79; the Deflated Sharpe boundary
    is ADR-0036 ("at least 0.95"). The adapter, governor and safety
    rows validate or follow limits and orders but change no limit
    value; the test files already fake the broker. D?pin-bite,
    D?mu-cap32. Tests only. If a test is red on today's code, stop
    (decision 1): none of these lines may be changed on a
    builder's reading.
  - `tests/test_alpaca_adapter.py`, `tests/test_governor.py`,
    `tests/test_safety.py`, `tests/test_daily_paper_run.py`,
    `tests/test_forward_sim.py`, `tests/test_loop_decision.py` and
    `tests/test_evidence_bar.py`, `tests/test_loop_fence.py`.
  - Rule for the rest: as 32.1. The rows at
    `scripts/forward_sim.py:302-325` are reached today only by
    tests that fail without a holiday list: the new tests call
    `ai_replay` (the function holding `:296-307`) and
    `score_shadow` with fake readers and a fake decision folder,
    and need no calendar (Design, decision 5).
  - Fails first, six examples: `engine/alpaca_adapter.py:281`
    `p.get('broker') != BROKER or not coid` → `... and (not coid)`
    (a record of another broker, or with no client id, is
    followed up: seed both); `engine/governor.py:128`
    `derisk_resume_pct < derisk_drawdown_pct` → `<=` (equal values
    refused at load); `scripts/daily_paper_run.py:101`
    `.days > MAX_STALE_DAYS` → `.days >= MAX_STALE_DAYS` (a bar
    exactly 5 days old runs, 6 refuses); `scripts/loop_decision.py:202`
    `v >= DSR_BAR` → `v > DSR_BAR` (a Deflated Sharpe of exactly
    0.95 passes limb 4); `scripts/loop_fence.py:312` `not rev or
    rev.startswith('-')` → `not rev and rev.startswith('-')` (an
    option-looking revision is refused before git runs);
    `scripts/forward_sim.py:325` the "no bars" shadow row →
    `return {}`.
  - Not chased: `scripts/daily_paper_run.py:89` (the rules-file
    refusal) is caught by `tests/test_paper_rules.py` when nothing
    is deselected (`verify_high.tsv`) and is not in the table.
- [ ] **32.6** The mutation run is made on 11 modules it never mutated, and what survives is recorded and read · M · closes A7 · needs —
  - Finding: the audit's "Not checked" (modules outside the 20 were
    not mutated). D?mu-new-batch, D?mu-new-record. Reads files and
    runs copies; no engine or script file changes. The run is made
    on the 11 modules as they stand on the day it starts, with no
    `needs` (D?mu-needs): the record names the commit it ran on, so
    32.7 can tell which survivors an open chunk has since
    rewritten.
  - Script and command, from
    `docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/README.md`:
    in a work folder **outside the checkout**, put `mutator.py`
    and `baseline.json`; copy `engine/`, `scripts/`, `tests/`,
    `config/` and the fixtures the tests read (`results/`,
    `docs/specs`, `docs/adr`, `CHARTER.md`, `.claude/`) into
    `repo/`; run `python3 mutator.py enumerate`, then `python3
    mutator.py run --workers 3` (resumable through `results.json`;
    `--only <module>` for one). Three changes, in the work
    folder's copy of `mutator.py` only (the stored file is not
    edited; the change is saved as a diff in the new folder):
    `MODULES` becomes the 11 modules of D?mu-new-batch, and
    `CAP[m]` is set to the module's point count so every point is
    run, as the full run did; `baseline.json` is made again by one
    run of the whole suite on the unmutated copy (a test that
    fails there is deselected, as for the first run).
  - **Why no price data after 2024-12-02 is read.** (1) `repo/` is
    built from the list above, which has no `data/` directory
    (`data/long`, `data/options` and `data/verified` hold the
    price files), no `results/forward` and no `quantconnect/`;
    before the run `test ! -e repo/data` and a `find repo -name
    '*.csv'` listing (only files under `tests/` and `results/`
    allowed) are run and their output kept in the record; the
    check is repeated after the run. (2) A test that needs a real
    price file fails in the copy for want of the file, is
    deselected by the baseline, and is listed in the record as a
    test the run could not use; no real file is put back. (3) The
    run has no network (`unshare -n`, or the proxy variables
    unset) and no Alpaca key in its environment. (4) The checkout's
    `git status` is clean before and after. (5) `tests/test_results_holdout.py`
    passes in the copy: the results files it reads carry no
    date after the tuning end.
  - Result recorded in `docs/experiments/` (next free name,
    `analysis-mutation-new-modules-<date>.md`, and a folder of the
    same name holding `run.tsv`, `classify.tsv`, `top_gaps.md`,
    `mutator-modules.diff` and `baseline.json`): per module points,
    killed, survived, kill rate; each survivor read as harmless (a)
    or a gap (b) with a severity 1 to 5 and a note, in the
    columns of `classify_full.tsv`; the readers' ten worst, each
    run once against the whole suite with nothing deselected (as
    `verify_high.tsv` did); the tests the run could not use; what
    changed, why, the result (CLAUDE.md, "Every run is logged").
    The harness is not rerun on the 20 modules.
  - Fails first: the experiment file does not exist.
- [ ] **32.7** The gaps of severity 3 or higher found in the 11 modules are pinned, each by a test red under its change · M · closes A8 · needs 32.6, 24.1, 24.3, 24.11, 24.12, 24.14, 24.21, 24.26, 24.27, 24.28, 26.1, 26.7, 26.8, 26.13, 26.19, 27.2, 27.3, 27.10, 31.2, 31.6, 33.1
  - Findings: the rows of 32.6's `classify.tsv` read at severity 3
    or higher (none is behind a MU line: these modules have no MU
    row). Missing test or a defect: the builder reads the code at
    each line, as this spec did, and sorts the rows into three
    sets. **Missing tests** are pinned. A row that shows a real
    defect with one correct fix backed by an accepted ADR or spec
    is not fixed here: it is queued as a new chunk in a new plot,
    naming the law. A row that feeds a limit, the bar or the
    owner's money is written HELD on a numbered owner question
    with the options and no favourite.
  - Test files: `tests/test_data.py`, `tests/test_fetch.py`,
    `tests/test_options_*.py`, `tests/test_generator.py`,
    `tests/test_loop_log.py`, `tests/test_regime_filter.py`,
    `tests/test_sim_gap.py`, `tests/test_reconcile.py`,
    `tests/test_envkeys.py`, `tests/test_build_dashboard.py`,
    `tests/test_loop_generate.py`. Names `test_mu3_<module>_<index>_*`.
  - Rule for the rest: as 32.1, over the table the builder writes
    into the pull request from `classify.tsv` (severity 3 or
    higher), each row with its file, line, original and mutated
    text. 32.6 ran before the chunks in `needs` landed, so the
    builder first checks each row's quoted text against the code as
    it stands: a row whose text is gone is recorded as "rewritten
    by NN.M" and not pinned; a row on a module the held 25.11 or
    33.4 may still change (`engine/sim_gap.py`,
    `scripts/build_dashboard.py`) is pinned on today's text and
    noted for rebase. If the table holds more than 60 rows the builder
    pins the severity 4 and 5 rows and queues a `[needs-user-call]`
    row to plot the rest, and A8 is met on the rows pinned.
  - Fails first: the same as every pin chunk: each test red under
    its row's change (D?pin-bite); and the table does not exist
    before 32.6.
- [ ] **32.8** The mutation run is repeated on the modules this spec touched and records what now survives · M · closes A6, A9, A10, A11 · needs 32.1, 32.2, 32.3, 32.4, 32.5, 32.7, 26.22, 28.8
  - Findings: all rows of tables 32.1 to 32.5, and 32.7's. Models:
    28.8. D?mu-cap32.
  - Follows the same README as 32.6 for the modules that have a
    new test: `engine/metrics.py`, `engine/overfit.py`,
    `engine/trials.py`, `engine/holdout.py`, `engine/paper_rules.py`,
    `engine/grid.py`, `engine/broker.py`, `engine/backtest.py`,
    `engine/strategies.py`, `engine/alpaca_adapter.py`,
    `engine/governor.py`, `engine/safety.py`,
    `scripts/daily_paper_run.py`, `scripts/forward_sim.py`,
    `scripts/loop_decision.py`, `scripts/loop_fence.py` and those
    of 32.6's 11 that gained one, with the same guards as 32.6
    (no `data/`, no network, no key). It deselects the same tests
    as the full run, and says which of the new tests, if any,
    are among them (none may be).
  - Writes one new file in `docs/experiments/`
    (`analysis-mutation-rerun-spec32-<date>.md`): per module the
    survivors before (the full run's 79, 43, 61, 19, 11, 115, 76,
    26, 58, 35, 33, 10, 17, 49, 37, 30; or the figures 26.22 and
    28.8 recorded after their run, for the modules they reran) and
    after; every row of the five tables killed or with its reason
    (an equivalent change, or "rewritten by NN.M"); every survivor
    still standing on a line of MU-A to MU-Z, for the next plot;
    the number of tests added and the suite's added time (A6); the
    check that `git diff` of chunks 32.1 to 32.7 shows only
    `tests/` and `docs/experiments/` (A10); and one run of every
    new test in a copy with no `data/`, no network and no key
    (A11). It also marks the findings file's MU section (the
    severity 3 rows pinned), as 26.22 and 28.8 do for theirs.
  - Fails first: the experiment file does not exist.
