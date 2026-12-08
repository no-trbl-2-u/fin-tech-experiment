# 26 — The forward simulation, the research runners and the dashboard say what they did, and tripwires watch the loop

> The defects the 2026-12-08 audit found in the forward
> simulation, the research runners, the fetch, the check-in
> dashboard and the simulated broker's edges are shown again by
> a test that fails on today's code, then fixed. Lines no test
> pins get tests, the specs say what the code does, and the
> loop gets tripwires that report drift without changing a rule.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`) holds
sections P3 (the forward simulation, `sim_gap`, `export_curves`,
`ai_decision`, `daily-sim.yml`) and P5 (the research runners,
fetch, cross-check, dashboard, `verify-data.yml`): 21 rows. A
follow-up commit adds to the same findings file the sections X
(extra findings), PL (three lines no test pins, found by
planting one-line defects: the suite caught 13 of 16 plants),
CR (six clean-room readings: where a blind rebuild had to read
the code, because the spec says otherwise or says nothing),
MU (the mutation test of the suite: 791 mutants, 589 killed,
202 survived, 156 judged real gaps; the 15 most serious are filed
as rows MU-A onward) and TW (tripwires from the loop pre-mortem).
Rows with ids SIM-, CR-, PL-, X-, MU- and TW- are in that file
from the follow-up commit. This spec takes P3, P5, X-A, X-C,
X-D, PL, CR, MU and TW. Spec 25 takes P1, P2, P4, SIM and the
paper-path X rows. Spec 24 (open pull request #116) takes every
S row.

One row here is tier 1: P5-A, the check-in dashboard collapses
rules that differ in vol target, tsmom or regime into one row
and one label. It is not on a daily path, but the next check-in
page is built from grids that hold such rows.

Code references were read in the worktree on 2026-12-08. The
drafts this spec is assembled from name a proof script for each
row; none was re-run for this plot. Each chunk ports its proof
to a test and sees it fail first; the PL and MU chunks show
their pins red against the planted line in the pull request.

Learning metric this improves: whether the numbers the loop and
the check-ins rest on (the forward file, the trial count, the
dashboard, the simulator's edges) are what they say they are,
and whether drift is seen before it decides anything. It changes
no limit value, no paper rule and no threshold of the bar.

## Design

### Decisions made upfront (do not ask)

1. **Scope, prove first, no owner files:** as spec 25, items 1,
   2 and 5. A row a builder cannot reproduce (P3-D, P5-I are
   plausible only) is recorded as "not reproduced" and no code
   changes.
2. **Tripwires report, they never act.** 26.12, 26.13 and 26.26
   write a log line or a page line. None changes a rule, a
   limit or the bar.
3. **Spec text follows the code** for CR-A to CR-F
   (D?readings-follow-code): no stored number moves. If a
   reading would move one, the owner decides.
4. **TW-4 (no caller for `engine/reconcile.py`) is not a
   chunk.** Spec 24 lists a reconcile caller under "Later"
   (S5-D, pull request 110). Until it lands, spec 25's alert
   chunks cannot raise `reconcile-mismatch`.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`.

- **D?spec26-lanes** · No Asap chunk. 26.1 (P5-A) is first in
  table order and must land before the next check-in page is
  built. 26.2 is recommended to land before spec 24's numeric
  chunks (24.13, 24.15, 24.18, 24.19, 24.22): it is the net
  that shows whether one of them moves a stored number it
  should not. Held: 26.10 (Q-count). The rest by tier. Every
  chunk is S or M.
- **D?fwd-stale-exit** · P3-E, P3-A. A benchmark whose last bar
  is not the last completed XNYS session at `now` makes
  `forward_sim.py` exit non-zero and write no file. A red run
  is loud; a stale file named for today is not.
- **D?fwd-notrun-shape** · P3-A, P3-F, P3-K. A stock candidate
  that cannot be scored uses the "not run" shape chunk 20.6
  chose for a crypto candidate.
- **D?warmup-pure** · P3-F. "Bars a rule needs" is a new pure
  function in `engine/warmup.py`, so it does not collide with
  24.3, 24.4 and 20.5 in `engine/paper_rules.py`.
- **D?sim-keep-main-config** · P3-C. When `paper-config` lacks
  `candidates.yaml`, `paper_rules.yaml` or `generated.yaml`, the
  checked-out file stays: the step writes to a temporary file
  and moves it only when `git show` succeeds.
- **D?sim-keep-first** · P3-D. The first forward file of a date
  is the record. A rerun the same day goes to
  `forward/<date>.rerun-<run id>.json` beside it, and the run
  summary says whether it differs (20.1's comparison). The loop
  reads `<date>.json`.
- **D?sim-symbol-list** · P3-H. The fetch list comes from
  `forward_sim.py --list-symbols`, not inline Python in the
  workflow: one source for what is scored and what is fetched.
- **D?gap-day-file** · P3-B. The gap report takes a session's
  open from the earliest forward file whose `last_date` reaches
  it, and that file's `costs_used`; a file without
  `costs_used` falls back to `config/costs.yaml` and says so.
- **D?export-strict** · P3-I. A re-run combination with no
  stored match, and a stored cost-1x result with no curve, are
  errors, not skips.
- **D?ai-write-atomic** · P3-J. A decision file is written to a
  temporary file in the folder's parent and linked to its final
  name, which fails if the name exists.
- **D?ai-next-session** · P3-J. A decision is for the first XNYS
  session whose open is after `now`.
- **D?dash-row-key** · P5-A. Each dashboard row and curve has one
  key: the canonical text of the combination without
  `cost_multiplier`. Stored pages and curves files are not
  rewritten; the key is added at build time.
- **D?dash-gate-stored** · P5-B. The page's pass mark is the
  row's stored `gate_pass`; `passes()` only for a row with none.
- **D?dash-tax-grid** · P5-D. The page's after-tax figure is
  `engine.metrics.after_tax_return` on realised profit plus cash
  interest, as the grid does. Reported only (ADR-0025).
- **D?trials-order** · P5-H. Registry lines are appended before
  the result file is written; a rerun after a failed write adds
  0.
- **D?loo-gate** · P5-E. The leave-one-year-out gate calls the
  same CVaR limb as `engine.grid.verdict`; N comes from
  `--attempts`, with no default.
- **D?verify-end** · P5-F. The `verify-data` fetch ends at the
  earlier of yesterday and 2024-12-02; the holdout is never
  fetched into a CI artifact.
- **D?cross-tol** · P5-G. Gaps are compared after rounding each
  to 6 decimals, so a gap equal to the limit passes. It changes
  no limit in `config/crosscheck.yaml`.
- **D?cross-window** · P5-G. Optional `--qc-start`, `--qc-end`
  and `--qc-capital` are compared with the run's own; a
  difference blocks; omitted, the verdict says "window not
  compared".
- **D?adj-known-only** · P5-I. The loader refuses only when two
  known adjustments differ; a file with no meta is unknown and
  loads.
- **D?crypto-clip** · X-A. A crypto buy that costs more than the
  cash at the open is clipped to the cash, fee included, as an
  equity buy is. The builder reruns grid 0012 and logs it; if
  its gate verdict flips, the chunk stops and asks the owner.
- **D?readings-follow-code** · CR-A to CR-F. The spec text
  follows the code; no code changes.
- **D?pin-bite** · PL, MU. A pin is proved by applying its
  one-line variant by hand and showing the red run in the pull
  request; the mutation harness is not called from the suite.
- **D?grid-repeat** · X-C. A repeated strategy entry or dial
  value is refused at load, not deduped quietly.
- **D?governor-cent** · X-D. `drawdown_pct` rounds the
  percentage to 9 decimals before it is compared, so an exact
  fall to the cent reads as exact. No limit value and no
  threshold changes: the 15% and 22% bars stay where they are.
- **D?replay-rows** · TW-3. Three stored rows, one per rule type,
  on tuning windows already in the repo; moved figures are listed
  in a test file, `tests/golden/moved.json`.
- **D?watch-thresholds** · TW-1, TW-2. A flag at 0.2 of limb 4
  between the two spreads, at 2% of the slice ($40) for the paper
  gap, and at a rule's first scored date. Flags stop nothing.
- **D?watch-weights** · TW-2. The forward file stores each rule's
  target weights per session (an added field); the paper check
  reads them and does not recompute rules from bars.
- **D?loop-from-main** · TW-5. The loop runs its scripts from a
  throwaway worktree of `origin/main`, not by pulling the PC
  checkout.
- **D?readback-form** · TW-6. The readback is a script plus one
  weekly step of the daily-loop skill, not a new skill.

### Workflow and skill lines that change (owner merges)

Each workflow chunk proposes an edit on its branch; the owner
reads and merges it, and the chunk recomputes the blob pin of
its file in `tests/test_cloud_loop_workflows.py`.

- `daily-sim.yml`: the `paper-config` reads and the branch update
  (26.5: keep main's file, the two `ls-remote` checks, never
  overwrite a day's file); the fetch list (26.6). Chunks 19.3,
  20.2, 20.8 and spec 23's 23.3 (the BIL fetch) edit other lines; each
  recomputes the pin.
- `verify-data.yml`: the fetch's end date (26.17).

Chunks that edit `.claude/skills/daily-loop/SKILL.md` and update
its pin test `tests/test_daily_loop_skill.py`: 26.7 (step 5,
copy the day files), 26.10 (step 6, `--trials`), 26.12 (step 5,
the bar watch), 26.13 (step 5, the paper watch), 26.21 (step 1
and the `PY` lines), 26.26 (a weekly step). Spec 25 and chunk
20.3 edit the same skill; whichever lands second rebases.

### Owner steps (not chunks)

- Answer Q-count (spec 25, Open questions); then delete 26.10's
  Held line.
- Answer Q-secrets below.
- Merge the workflow edits of 26.5, 26.6 and 26.17.
- If you want the replay net in place before spec 24's numeric
  chunks, move 26.2 to the Asap lane.

### Later (not built by this spec)

- A caller for `engine/reconcile.py` (TW-4): spec 24 "Later".
- Mutants that survive in lines an open chunk rewrites: left to
  that chunk's own tests.

## Contracts

- Stored result files, check-in pages and curves files are not
  rewritten. A rerun is a new experiment.
- Forward files already on `daily-sim` still read; the new
  `weights` field is added, no field changes.
- The trial registry's N, distinct N and effective N for stored
  lines do not change.
- No chunk loads a date after 2024-12-02 from a real price file.

## Acceptance

Each item names the rows it closes.

- **A1** Two rows that differ only in `vol_target`, in a `tsmom`
  or `regime` rule, or in a limit dial, are two rows on the
  page, with two keys, two labels, and each its own curve. The
  headline names a row the page shows. (P5-A)
- **A2** A vol-target buy-and-hold is not labelled "buy and
  hold"; a `tsmom` 12 rule is not labelled "monthly 12 rule"; a
  regime rule is labelled with its tags. (P5-A)
- **A3** Each row's pass mark on the page equals the stored
  `gate_pass`, a row with `dd_ratio` 0.750033 included. (P5-B)
- **A4** A test re-runs three stored result rows from `results/`
  on their tuning windows (one buy-and-hold, one trend, one
  vol-target) and compares every metric to the stored figure to
  1e-9. It reads only repo files under `data/` and `results/`,
  never a holdout date, in under 60 seconds. (TW-3)
- **A5** A change that moves a replayed metric fails the test
  unless it adds an entry to `tests/golden/moved.json` naming the
  row, the metric, the old and new figure and a
  `docs/experiments/` file that exists; an entry for a figure
  that did not move fails too. A planted CVaR floor in
  `engine/metrics.py` makes the replay fail. (TW-3)
- **A6** The replay runs in `pytest -q tests` and in `pnpm
  verify` with no workflow change. (TW-3)
- **A7** A forward simulation whose benchmark's last bar is not
  the last completed XNYS session at `now` writes no forward
  file, exits non-zero and names both dates; the test pins both
  23:43 and 00:10 UTC. A benchmark that ends one day early no
  longer cuts every rule to its dates without a message. (P3-E,
  P3-A)
- **A8** A benchmark file that misses a session inside the
  forward window, or has an extra one, stops `main` with a
  message that names the date, and no file is written. (P3-A)
- **A9** A candidate whose own bars miss a benchmark date, or
  have an extra date, is listed as not run with the reason and
  the date; every other entry is still scored and the file is
  written. (P3-A)
- **A10** A candidate whose look-back reaches before its first
  bar is listed as not run with the reason, not scored 0.0
  against SPY; a candidate with enough history gives the same
  numbers as before. (P3-F)
- **A11** `trend` with `months: 10` and plain `trend` are one
  entry in the forward file and count once in N; the match uses
  `engine.loop_log.rule_key`. (P3-G)
- **A12** A forward window of one day writes a file; each entry
  says "too few days" and carries no metrics; nothing raises
  "need at least two points". (P3-K)
- **A13** When the `paper-config` branch has no `candidates.yaml`
  (or no `paper_rules.yaml`, or no `generated.yaml`), the
  checked-out file on the runner is not emptied, and the run
  scores the candidates in it. (P3-C)
- **A14** A second daily simulation for a date that already has
  a forward file on `daily-sim` leaves that file as it was; the
  new one is saved beside it under a rerun name, and the run's
  summary says whether it differs. (P3-D)
- **A15** The two branch checks in `daily-sim.yml` (the rules
  fetch and the branch update), run as written against a
  throwaway repository: branch there, used; `git ls-remote` exit
  2, the fallback; any other non-zero exit stops the job, which
  does not score `main`'s rules. (P4-E, `daily-sim.yml` half)
- **A16** The symbols the daily simulation fetches come from one
  function in `scripts/forward_sim.py`: the rule in force, the
  candidates, the generated rules, SPY, and every symbol an AI
  decision file the replay uses names. A decision naming a
  symbol no longer in the candidates still replays. (P3-H)
- **A17** The gap report prices each paper fill with the open
  from the earliest forward file that holds the fill's session;
  with one ex-dividend date after the fill, the sim price equals
  the raw open. (P3-B)
- **A18** The gap report reads the costs from `costs_used` in the
  forward file it took the open from, and says so; a later edit
  of `config/costs.yaml` does not move an old row. (P3-B)
- **A19** The page's after-tax return equals the grid's own
  `after_tax_total_return` for the same row, cash interest
  included (27.84% against 28.80% in the proof). (P5-D)
- **A20** A row whose `dd_ratio` is null builds; it shows as not
  passing, with "no figure", and nothing raises. (P5-J)
- **A21** An experiment's status is read from `- status:` in any
  letter case and with bold marks; a missing status reads
  "unknown". (P5-J)
- **A22** The builder refuses a row whose end date is after
  2024-12-02, naming the experiment. (P5-J)
- **A23** If appending the registry lines fails, a grid or
  backtest run leaves no result file, and a rerun counts each
  combination once. (P5-H)
- **A24** `scripts/run_backtest.py --trials <registry>` adds one
  registry line for the run; without the flag it writes none and
  its output file is as before. (P5-C)
- **A25** The daily-loop skill's step 6 says to pass `--trials
  <paper-config>/log/trials.jsonl` to `run_backtest.py` and
  `run_grid.py`, as the owner answered Q-count; after such a
  backtest the N that `loop_decision.py --trials` reads is one
  higher. (P5-C; held)
- **A26** A crypto buy whose cost at the open (with spread,
  slippage and the taker fee) is above the cash is filled for
  what the cash buys, fee included, with the `clipped_buy` note
  an equity buy gets: with a gap of 0.30% and of 0.50% above the
  signal close, the rule is long afterwards in both. The cash
  after the fill is not below 0 and is less than the price of one
  more 6-decimal step of the asset. (X-A)
- **A27** A buy is still refused when the cash after the fee
  buys nothing; whole-share and option buys are never clipped;
  an equity buy clips exactly as before. (X-A, CR-A)
- **A28** `docs/specs/sim-broker.md`, `docs/specs/alpaca-adapter.md`
  and `docs/specs/backtest-metrics.md` say, in one fixed phrase
  each, that a fractional buy short of cash at the open is
  filled for the cash (equity and crypto) and refused only when
  nothing is affordable; a test reads the phrase in each file.
  (CR-A, X-A)
- **A29** `scripts/bar_watch.py` takes the newest forward file
  and the registry, runs the bar's calculation read-only for
  every forward rule as if it were the challenger, and appends
  one line per rule per day to `<pc>/log/bar-watch.jsonl`: the
  date, the rule key, each limb's value, limb 4 with the rule in
  the spread and left out, the first scored date and its forward
  sessions from that date. Twice on one day gives one line per
  rule; it writes nothing else. (TW-1)
- **A30** A line carries `flags`: `limb1_from_before_added` when
  the rule meets the 60-session limb on sessions from before its
  first scored date, and `dsr_moves` when limb 4 differs by more
  than 0.2 between the two spreads. On seeded made-up files: a
  rule added on session 20 of 70 flags the first; a lone strong
  rule among like rules flags the second; 8 like rules flag
  neither. (TW-1)
- **A31** The daily-loop skill's step 5 runs `bar_watch.py` after
  the scorecard, commits the line to `paper-config` with the
  other logs, and the day's page names every flag as "not
  evidence"; `docs/specs/loop-log.md` describes the file. (TW-1)
- **A32** Each rule row of the forward file carries `weights`:
  the target weights after each forward session's decision.
  Every existing field is byte for byte as before. (TW-2)
- **A33** A read-only check takes the paper ledger and the
  forward file and, for each paper `decision`, compares its
  targets times the sizing equity with the forward weights of
  the same rule on the same signal date; a row is flagged when
  the dollar gap is over $40 (2% of the slice), and when paper
  ordered on a date the rule's weights did not change. It sends
  nothing and writes only `<tmp>/watch.json`. (TW-2)
- **A34** On made-up files: a paper decision with the old flags
  (no week-end on a Friday) is flagged on that Friday only; the
  same week with spec 24's 24.1 flags is clean; spec 25's A6
  fixed-$2,000 rebalance after a gain is flagged. (TW-2)
- **A35** `scripts/export_curves.py` stops, naming the
  combination, when a re-run combination has no stored match or
  a stored cost-1x result gets no curve; it never writes `[]`
  with "all match", and its success line gives the matched
  count. (P3-I)
- **A36** A crash in the middle of writing an AI decision file
  leaves no file in `ai_trader/`; the rerun writes it; a second
  call for the same session writes nothing and exits 10. (P3-J)
- **A37** `scripts/ai_decision.py` refuses a decision for a
  session that is not the first XNYS session opening after
  `now`. (P3-J)
- **A38** The leave-one-year-out gate includes the CVaR limb of
  ADR-0035: a year the full gate fails on CVaR no longer passes.
  (P5-E)
- **A39** `scripts/analyze_checkin.py` takes the attempt count as
  an argument and writes it in its output; run with `--attempts
  143`, the check-in 2 analysis is as before. (P5-E)
- **A40** The `verify-data` workflow never fetches a date after
  2024-12-02; with matching data its comparison exits 0. (P5-F)
- **A41** A cross-check gap equal to the limit passes (1.0 and
  3.0 as typed, and after float arithmetic); no case in the
  proof's list blocks. (P5-G)
- **A42** Given the QuantConnect window and capital, a window or
  capital that differs from ours blocks and the verdict names
  the difference; not given, the verdict says "window not
  compared". (P5-G)
- **A43** The tuning loaders read each file's adjustment from its
  `.meta.json`; a run mixing two known, different adjustments is
  refused, naming the files; a file with no meta reads as
  unknown and loads. (P5-I)
- **A44** `compare_csv` refuses to compare a file fetched `all`
  against one fetched `raw`, naming both. (P5-I)
- **A45** `tests/test_loss_basket.py` pins the size of the CVaR
  tail: 21 returns `[-0.10, -0.04] + [0.01]*19` give 0.07; 39
  returns of the same shape give 0.07; exactly 20 returns
  `[-0.10] + [0.01]*19` give 0.10; one return gives its own
  loss. (PL-A)
- **A47** `tests/test_strategies.py` pins how `VolTarget.scale`
  rounds: with target 0.7 times the volatility and step 0.25 the
  weight is 0.5; 0.99 times gives 0.75; exactly 0.75 times gives
  0.75; 1.5 times gives 1.0. The flat-series case is not pinned
  (24.15 changes it). (PL-B)
- **A48** A test pins the periods a year `scripts/run_backtest.py`
  hands to `compare` and `basket_report`: 252 for `us_equity`,
  365 for `crypto`; the result file's `volatility` equals the
  sample sd of daily returns times the matching square root. A
  swap of the two fails. (PL-C)
- **A49** The daily-loop skill's first step fetches
  `origin/main` and runs every `PY scripts/...` line from a
  worktree of it, removed at the end; when the fetch fails it
  carries on from the checkout and writes "scripts from the
  checkout, not main" on the day's page. (TW-5)
- **A50** The day's page and the decision log line name the
  commit the scripts ran from. (TW-5)
- **A51** Tests pin the MU rows of the findings file (MU-A
  onward), at most 20, each named after its
  mutant id, green on today's code and red under its mutant. A
  mutant in a line an open chunk rewrites, or already pinned by
  26.20, is skipped. (MU)
- **A52** The harness re-run on the pinned mutants shows them
  killed; the survivor count (202 of 791) falls by the number
  pinned, and each remaining survivor has a reason. (MU)
- **A53** A grid spec that lists the same strategy entry twice,
  or the same dial value twice (`months: [6, 6]`), is refused at
  load, naming it; a spec without a repeat expands to the same
  combinations in the same order. (X-C)
- **A54** `drawdown_pct(782.73, 1003.5)` is 22.0 and the halt
  applies; at 782.74 it is allowed; the same holds at the 15%
  bar and at peaks 1003 and 2303 in cents. Every existing
  governor test passes unchanged, and `docs/specs/governor.md`
  row 5c says the percentage is worked to 9 decimals. (X-D)
- **A55** A test pins today's reading of a session's start: the
  day-start equity from the previous close's marks, the held
  positions then marked at the open, so an overnight gap counts
  as that day's loss; `docs/specs/sim-broker.md` and
  `docs/specs/governor.md` say it in one sentence. (CR-B)
- **A56** A test pins today's order size: the target quantity is
  rounded down to 6 decimals, then the difference from the held
  quantity is rounded down again (a sell of 4.376168 in the
  proof, not 4.376167); `docs/specs/strategies.md` says so.
  (CR-C)
- **A57** A test pins that the price handed to the governor is
  the last close, not the sizing price; `docs/specs/governor.md`
  and `docs/specs/strategies.md` say the position cap is judged
  at the last close. (CR-D)
- **A58** `docs/specs/strategies.md` states the TSMOM rule
  (strictly above the close `months` calendar months earlier,
  else cash; too few month-ends is cash; a missing month inside
  the look-back is cash), and a test shows the engine and a
  hand-written calendar-month reading agree with and without a
  missing month. (CR-E)
- **A59** `tests/test_spec_readings.py` holds the four pins of
  A55 to A58, and each asserts its spec file holds the anchor
  sentence. (CR-B, CR-C, CR-D, CR-E)
- **A46** `docs/specs/backtest-metrics.md` defines the Sharpe
  ratio as the code computes it (daily returns, the square root
  of the periods a year, no risk-free rate taken off), and
  `docs/specs/loop-log.md`'s ranking metric points to it; a test
  shows `engine/metrics.py` and `engine/generator.py` give that
  number on made-up returns and that the spec holds the anchor
  sentence. (CR-F)
- **A60** `scripts/loop_readback.py` reads the decision log, the
  registry, the post-mortem and `bar-watch.jsonl` and writes
  `<tmp>/readback.json`: kept and changed days, how often each
  limb was the one that failed, how far limb 4 was from 0.95
  over the last 20 sessions, rules tried, and days the loop did
  not run. A missing file gives a null with a note. (TW-6)
- **A61** The daily-loop skill gets one weekly step that runs it
  and puts a three-line summary on the page; a number that looks
  wrong is filed as an idea with `scripts/loop_idea.py`. Nothing
  in it changes a rule. (TW-6)

## Open questions

Each is the owner's.

- **Q-count** covers P5-C's skill half (26.10). Printed once, in
  spec 25's Open questions.
- **Q-secrets (P3-E, the known half).** Should a daily
  simulation that runs with the Alpaca secrets missing end red,
  not green with a notice?
  - (a) Red.
  - (b) Green, with a failure alarm on the loop's side.
  - (c) Leave it as it is.
  - Recommendation: (a): a green run that scored nothing reads
    as normal. The alarm design sits with the rest of
    `docs/experiments/analysis-loop-tightening-2026-12-08.md`
    "Loop 2: Gaps".
  - Default taken: none; no chunk. 26.3 makes a stale benchmark
    red whatever the answer.

## Conflicts and ordering

Cross-pull-request needs are named here and in each chunk's
sub-bullets, not in `needs` (spec 24 and specs 21 to 23 have no
chunks on `main` yet).

- **26.2 before spec 24's numeric chunks** (recommended, D?spec26-lanes).
  Spec 24's row sits above this spec's, so in table order 24.13,
  24.15, 24.18, 24.19 and 24.22 are built first. Move 26.2 to the
  Asap lane if the net should be in place first. 26.20 is the
  same kind of net for 24.13, 24.15 and 24.27 and for spec 22's
  22.1.
- **Spec 20.** 26.4 needs 20.6 (the "not run" shape; it edits
  `simulate` and `_curve` too). 26.5 needs 20.1 (the comparison)
  and 20.8 (same workflow lines). 20.2's new time makes "the last
  completed session at now" depend on the clock (A7 pins both
  times). 20.3 puts the same freshness guard in the skill; they
  agree.
- **Spec 24.** 26.4 after 24.4 (it rewrites `candidates()`);
  26.15 after 24.4 (`scripts/ai_decision.py`); 26.9 after 24.23
  (`run_backtest.py`, `engine/trials.py`); 26.19 after 24.11,
  24.12 and 24.27 (the meta they write), reusing 24.26's
  "unadjusted" function; 26.11 after 24.18 and 24.19 (same lines
  of `engine/broker.py`; A27 keeps 24.19's $1 minimum at the
  fill); 26.25 after 24.15 and 24.19; 26.23 after 24.13 (same
  load function); 26.13 after 24.1.
- **Spec 25.** 26.12 needs 25.7 (the first scored date) and 25.12
  (stale inputs). 26.13 needs 25.3 (the pinned sizing fixture).
  26.5 and 25.19 share one `ls-remote` wrapper (D?ls-remote-exit).
- **Spec 23.** 23.2 (held) rewrites the forward runner: if it
  lands first, 26.4 and 26.13 must cover the BIL leg. 23.6 edits
  `tests/test_sim_gap.py`; 26.7 should land first or rebase.
  23.3 edits `daily-sim.yml` (the BIL fetch); 26.6's
  `--list-symbols` must include the cash symbol when 23.2 is on.
  23.3 and 26.6 land in the order the owner merges them; the
  second recomputes the pin.
- **Spec 22** adds grid keys; 26.1 keys on the whole combination,
  so they are in the row key with no change. 22.2 adds the two
  keys where `engine/grid.py` builds a strategy item; 26.23 (spec
  load) and 26.19 (the bar-file check) edit the same file. Spec
  22's row sits above this one, so 22.2 lands first and 26.23 and
  26.19 rebase on it.
- **Chunk 19.3.** `scripts/forward_sim.py` already has
  `--generated`, and `candidates()` already matches generated
  entries with `rule_key`; the rule-in-force match still uses
  `==` (P3-G, 26.4).
- **26.24 and `engine/governor.py`.** Question 7 (spec 25) asks
  whether the governor file should be held for review; 26.24 is
  not held by today's rule (ADR-0033 holds plot files only). It
  changes no threshold (see the chunk).
- **Within this spec.** 26.13 after 26.3 and 26.4 (the same entry
  loop of `scripts/forward_sim.py`); 26.6 after 26.4 (the same
  file). 26.11 after spec 24's 24.26 as well as 24.18 and 24.19
  (nearby lines of `engine/broker.py`). 26.25 after spec 24's
  24.15: A58 fails until then. Spec 24 orders 24.15 before spec
  22's 22.1 (both change `VolTarget`).
- **Specs 25 and 26 together.** 25.19 lands first and writes the
  `ls-remote` wrapper; 26.5 reuses it (26.5 needs 25.19). 25.2
  (asap) makes the worktree of `origin/main` for step 7; 26.21
  reuses that worktree for every script, so there is one worktree
  a run.

## Finding to chunk

Every P3, P5, X, PL, CR, TW and MU row this spec takes.

| Finding | Tier | Tag | Chunk |
|---|---|---|---|
| P5-A | 1 | new | 26.1 |
| P3-A | 2 | new | 26.3 (benchmark), 26.4 (candidate bars) |
| P3-B | 2 | known in part | 26.7 |
| P3-C | 2 | new | 26.5 |
| P3-D | 2 | new | 26.5 |
| P3-E | 2 | known in part | 26.3 (late bar); the no-secrets half is question Q-secrets |
| P5-B | 2 | new | 26.1 |
| P5-C | 2 | known in part | 26.9 (`--trials` on `run_backtest.py`), 26.10 (the skill line; held, Q-count) |
| P5-D | 2 | new | 26.8 |
| X-A | 2 | known in part | 26.11 |
| CR-A | 2 | known in part | 26.11 |
| TW-1 | 2 | none in the findings file | 26.12 |
| TW-2 | 2 | none in the findings file | 26.13 |
| TW-3 | 2 | none in the findings file | 26.2 |
| P3-F | 3 | known in part | 26.4 |
| P3-G | 3 | new | 26.4 |
| P3-H | 3 | known in part | 26.6 |
| P3-I | 3 | new | 26.14 |
| P3-J | 3 | known in part | 26.15 |
| P5-E | 3 | new | 26.16 |
| P5-F | 3 | new | 26.17 |
| P5-G | 3 | new | 26.18 |
| P5-H | 3 | new | 26.9 |
| P5-I | 3 | known in part | 26.19 |
| PL-A | 3 | new | 26.20 |
| PL-B | 3 | new | 26.20 |
| PL-C | 3 | new | 26.20 |
| TW-4 | 3 | none in the findings file | known: spec 24 "Later" (a caller for `engine/reconcile.py`, S5-D, pull request 110) |
| TW-5 | 3 | none in the findings file | 26.21 |
| MU-A onward | 3 | new | 26.22 |
| P3-K | 4 | new | 26.4 |
| P5-J | 4 | new | 26.8 |
| X-C | 4 | new | 26.23 |
| X-D | 4 | new | 26.24 |
| CR-B | 4 | known in part | 26.25 |
| CR-C | 4 | new | 26.25 |
| CR-D | 4 | new | 26.25 |
| CR-E | 4 | known in part | 26.25 |
| CR-F | 4 | new | 26.25 |
| TW-6 | 4 | none in the findings file | 26.26 |

26.5 also closes the `daily-sim.yml` half of P4-E, a row of spec
25. The findings file gives the TW rows no Plan tag; TW-4's
"known" is this spec's reading (spec 24 "Later").

**Tier 1 rows whose fix waits on you**

None. P5-A, the one tier 1 row here, is fixed by 26.1.

## Chunks
Measure: 61 open · 0 closed · next A62

- [ ] **26.1** A dashboard row is keyed and labelled by its whole setting, and its pass mark is the grid's · M · closes A1, A2, A3 · needs —
  - Findings P5-A, P5-B. D?dash-row-key, D?dash-gate-stored.
    Anytime, first in table order: it must land before the next
    check-in page is built (grids 0014, 0016 and 0022 hold
    vol-target and tsmom rows).
  - `scripts/build_dashboard.py` (`rows_for`, `label`, `passes`,
    the curve match), `docs/checkins/template/dashboard.html`
    (the key, `find`, the curve lookup),
    `tests/test_build_dashboard.py`, `docs/specs/dashboard.md`.
  - Fails first: p5-opus `t3_dash.py`, p5-sonnet `t5_dash.py` and
    `t5b.js` (the JS part skipped if `node` is missing).
- [ ] **26.2** Three stored result rows are re-run in CI and must match to 1e-9 unless the change says why · M · closes A4, A5, A6 · needs —
  - Finding TW-3. D?replay-rows. Recommended before spec 24's
    24.13, 24.15, 24.18, 24.19 and 24.22.
  - New `tests/test_replay_stored.py` and `tests/golden/moved.json`
    (empty), `docs/specs/backtest-metrics.md` (one line).
  - Fails first: a planted CVaR floor in `engine/metrics.py` makes
    it fail; on today's code it passes.
- [ ] **26.3** The forward simulation refuses a stale or holed benchmark and says why · S · closes A7, A8 · needs —
  - Findings P3-E (late bar), P3-A (benchmark). D?fwd-stale-exit.
  - `scripts/forward_sim.py` (`simulate`, `main`, the benchmark
    read), `tests/test_forward_sim.py`, `docs/specs/loop-log.md`.
  - Fails first: p3-opus `t3_gaps.py` (a, c), p3-sonnet `t2.py`,
    and proof `c11_candidate_missing_bar.py` run through `main`
    (exit code, no file). The stale case has no proof: the test
    is the proof.
- [ ] **26.4** A stock candidate with missing bars, too little history, or a second spelling is handled per entry, not for the whole file · M · closes A9, A10, A11, A12 · needs 20.6, 26.3
  - Findings P3-A, P3-F, P3-G, P3-K. D?fwd-notrun-shape,
    D?warmup-pure. After spec 24's 24.4.
  - `scripts/forward_sim.py` (`candidates`, `_curve`, the entry
    loop), new `engine/warmup.py`, `tests/test_forward_sim.py`,
    `tests/test_warmup.py`, `docs/specs/loop-log.md`.
  - Fails first: p3-opus `t3_gaps.py` (a, b), `t2_warmup.py`,
    p3-sonnet `t2.py`, `t7.py`, `t3.py`.
- [ ] **26.5** The daily-sim workflow keeps main's config when the branch lacks a file, never overwrites a day's file, and stops on a failed `ls-remote` · M · closes A13, A14, A15 · needs 20.1, 20.8, 25.19
  - Findings P3-C, P3-D, and P4-E's `daily-sim.yml` half (spec
    25's row). D?sim-keep-main-config, D?sim-keep-first,
    D?ls-remote-exit. The owner merges.
  - Edits `.github/workflows/daily-sim.yml` (the `paper-config`
    reads, the two `ls-remote` checks, the branch update);
    recomputes its blob pin in `tests/test_cloud_loop_workflows.py`
    and adds a shell test over each step's `run`;
    `tests/test_forward_sim.py`, `docs/specs/loop-log.md`.
  - Fails first: p3-opus `t8_workflow_git.sh` (A) and p4-opus
    `t7_ls_remote.sh` as tests; a rerun-same-day test with a fake
    `daily-sim` worktree.
- [ ] **26.6** The daily simulation fetches every symbol the AI replay needs, from one list · S · closes A16 · needs 26.4, 26.5
  - Finding P3-H. D?sim-symbol-list. The owner merges.
  - `scripts/forward_sim.py` (`--list-symbols`), edits
    `.github/workflows/daily-sim.yml` (the fetch list); recomputes
    its blob pin in `tests/test_cloud_loop_workflows.py`;
    `tests/test_forward_sim.py`.
  - Fails first: p3-opus `t4_ai.py`, p3-sonnet `t4.py`.
- [ ] **26.7** The gap report prices a fill with the open and the costs of the day the session first appeared · M · closes A17, A18 · needs —
  - Finding P3-B. D?gap-day-file.
  - `engine/sim_gap.py`, `scripts/sim_gap.py` (`--forward` takes
    more than one file or a folder), edits
    `.claude/skills/daily-loop/SKILL.md` step 5 (copy the day
    files; pin test `tests/test_daily_loop_skill.py`),
    `tests/test_sim_gap.py`, `docs/specs/sim-gap.md`.
  - Fails first: p3-opus `t5_gap.py`, p3-sonnet `t5.py`.
- [ ] **26.8** The dashboard's after-tax figure matches the grid's, and a null, a bold status or a holdout row does not break the build · S · closes A19, A20, A21, A22 · needs 26.1
  - Findings P5-D, P5-J. D?dash-tax-grid.
  - `scripts/build_dashboard.py` (`after_tax`, `rows_for`,
    `statuses`, a holdout check in `build`),
    `tests/test_build_dashboard.py`.
  - Fails first: p5-sonnet `t5_dash.py`, p5-opus `t3_dash.py`.
- [ ] **26.9** A grid or backtest run counts its tries first, and `run_backtest.py` can write registry lines · S · closes A23, A24 · needs —
  - Findings P5-H, P5-C (the option). D?trials-order. After spec
    24's 24.23.
  - `scripts/run_grid.py`, `scripts/run_backtest.py` (new
    `--trials`), `tests/test_trials.py`,
    `tests/test_run_backtest.py`, `docs/specs/loop-log.md`.
  - Fails first: p5-sonnet `t2_grid.py` (I), p5-opus
    `t8_k_ignored.py`, p5-sonnet `t3_trials_bt.py`.
- [ ] **26.10** The daily-loop skill tells step 6 to count the backtests it runs · S · closes A25 · needs 26.9
  - Finding P5-C (the skill half). Held on Q-count: it moves N.
  - Edits `.claude/skills/daily-loop/SKILL.md` step 6 (pin test
    `tests/test_daily_loop_skill.py`), `tests/test_loop_decision.py`.
  - Fails first: N after one step-6 backtest with `--trials` is
    not one higher today.
- [ ] **26.11** A crypto buy short of cash at the open is filled for the cash, as an equity buy is, and the broker specs say so · M · closes A26, A27, A28 · needs —
  - Findings X-A, CR-A. D?crypto-clip. After spec 24's 24.18,
    24.19 and 24.26.
  - `engine/broker.py` (the crypto exclusion and a clip that
    solves for the proportional fee), `tests/test_broker.py`,
    `tests/test_fractional_crypto.py`, `docs/specs/sim-broker.md`,
    `docs/specs/alpaca-adapter.md`, `docs/specs/backtest-metrics.md`,
    a `docs/experiments/` entry (grid 0012 rerun).
  - Fails first: proofs `c02_cryptogap.py`, `c02b_threshold.py`:
    a crypto buy 0.50% over the signal close is refused today.
- [ ] **26.12** Each day every forward rule is dry-run through the evidence bar and logged with two flags · M · closes A29, A30, A31 · needs 25.7, 25.12
  - Finding TW-1. D?watch-thresholds. Reports only.
  - New `scripts/bar_watch.py` and `tests/test_bar_watch.py`,
    `docs/specs/loop-log.md`, edits
    `.claude/skills/daily-loop/SKILL.md` step 5 (pin test
    `tests/test_daily_loop_skill.py`).
  - Fails first: the script does not exist (import fails); the
    flag cases are the seeded files of A30.
- [ ] **26.13** Each day the paper run's dollar target is compared with the simulator's position for the same rule · M · closes A32, A33, A34 · needs 25.3, 26.3, 26.4, 26.7
  - Finding TW-2. D?watch-weights, D?watch-thresholds. After spec
    24's 24.1. Reports only; its sizing case reuses 25.3's
    fixture instead of measuring the sizing again.
  - `scripts/forward_sim.py` (the `weights` field),
    `scripts/sim_gap.py` or a new `scripts/paper_watch.py`,
    `engine/sim_gap.py`, `tests/test_forward_sim.py`,
    `tests/test_sim_gap.py`, `docs/specs/sim-gap.md`,
    `docs/specs/loop-log.md`, edits
    `.claude/skills/daily-loop/SKILL.md` step 5 (pin test
    `tests/test_daily_loop_skill.py`).
  - Fails first: a forward file has no `weights` field; the canary
    cases of A34.
- [ ] **26.14** `export_curves.py` stops when a combination cannot be checked, instead of writing `[]` · S · closes A35 · needs —
  - Finding P3-I. D?export-strict.
  - `scripts/export_curves.py`, new `tests/test_export_curves.py`,
    `docs/specs/dashboard.md`.
  - Fails first: p3-opus `t6_export.py`, p3-sonnet `t6.py`.
- [ ] **26.15** An AI decision file is written whole or not at all, and only for the next session · S · closes A36, A37 · needs —
  - Finding P3-J. D?ai-write-atomic, D?ai-next-session. After spec
    24's 24.4. Does not touch `--now` (spec 24's S6-A question).
  - `scripts/ai_decision.py` (`write`), `tests/test_ai_trader.py`,
    `docs/specs/ai-trader.md`.
  - Fails first: p3-opus `t7_ai2.py`, p3-sonnet `t4.py`.
- [ ] **26.16** The leave-one-year-out gate has the CVaR limb, and the attempt count is an argument · S · closes A38, A39 · needs —
  - Finding P5-E. D?loo-gate.
  - `scripts/analyze_checkin.py`, `tests/test_analyze_checkin.py`.
  - Fails first: p5-opus `t4_analyze.py`, p5-sonnet
    `t7_analyze.py`.
- [ ] **26.17** The data check stops its fetch at the verified file's last date · S · closes A40 · needs —
  - Finding P5-F. D?verify-end. The owner merges.
  - Edits `.github/workflows/verify-data.yml` (the fetch dates);
    recomputes its blob pin in `tests/test_cloud_loop_workflows.py`
    and adds a test of the step's date arithmetic.
  - Fails first: p5-opus `t9_verify.py`.
- [ ] **26.18** A cross-check gap equal to the limit passes, and the window and capital are compared · S · closes A41, A42 · needs —
  - Finding P5-G. D?cross-tol, D?cross-window. Does not edit
    `config/crosscheck.yaml`.
  - `scripts/crosscheck_gap.py` (`check`, `main`),
    `tests/test_crosscheck_gap.py`,
    `docs/specs/quantconnect-crosscheck.md`.
  - Fails first: p5-opus `t6_cross.py`, `t7_cross_path.py`,
    p5-sonnet `t6_cross.py`.
- [ ] **26.19** A run that mixes raw and adjusted bar files is refused, and the file comparison refuses `all` against `raw` · M · closes A43, A44 · needs —
  - Finding P5-I (plausible: not reproduced closes with no code).
    D?adj-known-only. After spec 24's 24.11, 24.12 and 24.27;
    reuses 24.26's "unadjusted" function.
  - `engine/data.py` (the loader reads the sibling meta),
    `engine/grid.py`, `scripts/run_backtest.py`, `engine/fetch.py`
    (`compare_csv`), `tests/test_data.py`, `tests/test_fetch.py`,
    `tests/test_grid.py`, `docs/specs/data-clock-gate.md`,
    `docs/specs/fetch.md`.
  - Fails first: p5-opus `t5_fetch.py` (5).
- [ ] **26.20** Three lines no test pinned are pinned: the CVaR tail size, the vol-target rounding and the periods a year · M · closes A45, A47, A48 · needs —
  - Findings PL-A, PL-B, PL-C. D?pin-bite. Tests only. Recommended
    before spec 24's 24.13, 24.15, 24.27 and spec 22's 22.1.
  - `tests/test_loss_basket.py`, `tests/test_strategies.py`,
    `tests/test_run_backtest.py` (or `tests/test_fractional_crypto.py`).
  - Fails first: each pin is red on its one-line variant (plant 4,
    `int` for `ceil` in the CVaR tail; plant 8, round to nearest in
    `VolTarget.scale`; plant 13, 252 and 365 swapped in
    `run_backtest.py`); the pull request shows each red run. The
    grid cutoff plant is not a finding: `tests/test_holdout.py`
    already catches it.
- [ ] **26.21** The daily loop runs its scripts from a fresh `origin/main` and says which commit · S · closes A49, A50 · needs —
  - Finding TW-5. D?loop-from-main.
  - Edits `.claude/skills/daily-loop/SKILL.md` (step 1 and the
    `PY` lines; pin test `tests/test_daily_loop_skill.py`).
  - Reuses the worktree of `origin/main` that 25.2 makes for
    step 7 (25.2 is asap). The scripts are run as
    `cd <worktree> && python scripts/...`; `.claude/settings.json`
    allows `python scripts/:*`, so if that form is refused the
    chunk parks with the exact allow-list line for the owner, as
    25.2 does.
  - Fails first: step 4 has `git fetch origin main` but no
    `git worktree` words; a test asserts the worktree, its use
    for each `PY` line and its removal.
- [ ] **26.22** The highest-ranked surviving mutants each get a test, at most 20 · M · closes A51, A52 · needs 26.20
  - Findings MU-A onward (the 15 most serious of 202 survivors
    of 791 mutants). D?pin-bite. Anytime.
  - The test files of the mutated modules, the findings file's MU
    section (survivors list updated).
  - Fails first: each test is red under its mutant; the pull
    request shows the harness output.
- [ ] **26.23** A grid spec with a repeated entry or value is refused at load · S · closes A53 · needs —
  - Finding X-C. D?grid-repeat. After spec 24's 24.13.
  - `engine/grid.py` (spec load), `tests/test_grid.py`,
    `docs/specs/grid.md`.
  - Fails first: proof `c07_grid.py`: `buyhold` twice gives
    `attempt_count` 2 today.
- [ ] **26.24** An exact 22% or 15% fall to the cent reads as exact in the governor · S · closes A54 · needs —
  - Finding X-D. D?governor-cent. Edits `engine/governor.py`
    (`drawdown_pct` only).
  - Changes no threshold: the 15% and 22% bars stay; an exact
    fall that reads 21.999999999999996% today reads 22%, as the
    limit says.
  - `engine/governor.py`, `tests/test_governor.py`,
    `docs/specs/governor.md`.
  - Fails first: proof `c09_governor.py`: peak 1003.5, equity
    782.73 is allowed today.
- [ ] **26.25** The specs say what the code does for the open mark, the two roundings, the governor's price, TSMOM and the Sharpe ratio · M · closes A46, A55, A56, A57, A58, A59 · needs 26.11
  - Findings CR-B to CR-F. D?readings-follow-code. Builds after
    spec 24's 24.15 (A58 fails until then) and 24.19. No number
    changes.
  - New `tests/test_spec_readings.py`, `docs/specs/sim-broker.md`,
    `docs/specs/governor.md`, `docs/specs/strategies.md`,
    `docs/specs/backtest-metrics.md`, `docs/specs/loop-log.md`.
  - Fails first: the anchor-phrase asserts (no spec holds them);
    the pins port `s1_open_mark.py`, `s2_qty_rounding.py`,
    `s3_est_price.py`, `s4_tsmom.py`.
- [ ] **26.26** A weekly step reads the loop's logs back and reports what they show · M · closes A60, A61 · needs 26.12, 26.21
  - Finding TW-6. D?readback-form. Reports only.
  - New `scripts/loop_readback.py` and `tests/test_loop_readback.py`,
    `docs/specs/loop-log.md`, edits
    `.claude/skills/daily-loop/SKILL.md` (a weekly step; pin test
    `tests/test_daily_loop_skill.py`).
  - Fails first: the script does not exist; the fixture logs are
    made up.
