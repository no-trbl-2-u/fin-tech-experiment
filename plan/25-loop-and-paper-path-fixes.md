# 25 — The loop's decision path, scorecard and paper path keep what they promise, each fix behind a test that failed first

> The defects the 2026-12-08 audit found in the loop's decision
> path, the scorecard, the evidence bar's behaviour, the paper
> run, its alerts, the pull-request hold and the workflows are
> shown again by a test in `tests/` that fails on today's code,
> then fixed. The two tier 1 paths that run every day go first.
> Anything that would change how hard ADR-0036's bar is, or
> what the paper run trades, waits for the owner.

## Why

The audit of 2026-12-08
(`docs/experiments/analysis-engine-audit-2026-12-08.md`) read
the scripts as well as `engine/`. Its sections P1 (the loop's
decision path), P2 (the scorecard) and P4 (the paper run,
alerts, pull-request flow, seal and workflows) hold 33 rows. A
follow-up commit adds to the same findings file the sections
SIM (a simulation of the evidence bar as coded), X (extra
findings), PL (lines no test pins), CR (clean-room readings),
MU (surviving mutants) and TW (tripwires from the loop
pre-mortem). Rows with ids SIM-, CR-, PL-, X-, MU- and TW- are
in that file from the follow-up commit. This spec takes P1, P2,
P4, the six SIM rows and the paper-path X rows (X-B, X-E,
X-F). Spec 26 takes the rest. Spec 24 (open pull request #116)
takes every S row and is not re-plotted here.

No open chunk removes any of these rows. Three of them are tier
1 on a path that runs every day:

- P1-A: a second loop run on the same day can change
  `paper_rules.yaml` with no evidence bar and no decision line
  (exit 10 reads "nothing to do").
- P1-C: a change the bar refused trades the next day, logged as
  "kept", when the rule file is not put back by hand.
- P4-A: the paper run trades a fixed $2,000 every day (gains
  sold, losses topped up), which is not the strategy the
  simulator scores.

The SIM rows say that with no true edge in any rule the bar as
coded logs a change in up to a quarter (rules at Sharpe 0) or a
half (rules at Sharpe 0.7) of simulated paths within 500
sessions (SIM-A), passes a real edge rarely and late and a
worse rule about as often as a clone (SIM-B), tests the
challenger's own Sharpe and not its lead (SIM-C), and re-runs a
0.95 test every session with no allowance for the looks
(SIM-D). Whether the bar changes is the owner's (ADR-0036).
This spec only builds the instrument that measures it and pins
the numbers.

Code references were read in the worktree on 2026-12-08. The
four drafts this spec is assembled from name a proof script for
each row under
`docs/experiments/analysis-engine-audit-2026-12-08/proofs/`;
none was re-run for this plot. Each chunk ports its proof to a
test and sees it fail first.

Learning metric this improves: whether the loop's own record
(the decision log, the trial count, the scorecard, the paper
account) says what happened. It changes no limit value, no
paper rule and no threshold of the evidence bar.

## Design

### Decisions made upfront (do not ask)

1. **Scope** (the owner's rule for spec 24, applied again):
   every row tagged `new` or `known in part` is work in a
   chunk. Rows tagged `known` or `covered` are listed under
   Open questions with the place they are written down.
2. **Prove first** (as spec 24): each chunk ports its proof
   to a test with made-up data and a fake client, sees it fail
   on today's code, then fixes. No real price file, no holdout,
   no network, no broker call. A row a builder cannot reproduce
   is recorded as "not reproduced" in `docs/experiments/` and
   no code changes (spec 24's Decisions made upfront, item 4).
3. **Pins before answers.** Where a fix needs the owner (P4-A,
   P4-D, P1-B, P1-C, P1-F), a chunk that pins today's answers
   in tests is built now and the fix chunk is held. The pins
   make the later change a deliberate one (D?pin-first).
4. **No chunk changes how hard ADR-0036's bar is.** The held
   chunks 25.8, 25.9 and 25.14 do, and wait for the owner. The
   simulation harness (25.4, 25.5) measures the bar; it does
   not move it.
5. **No chunk edits `config/limits.yaml`,
   `config/paper_rules.yaml` or `config/candidates.yaml`, or
   pushes `paper-config`, `paper-ledger` or `daily-sim`.**
   `engine/governor.py`, `engine/overfit.py` and
   `scripts/loop_decision.py` are edited only where no limit
   and no threshold changes; each such chunk says so.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`.

- **D?spec25-lanes** · Asap only for the tier 1 rows on a path
  that runs daily: 25.1 and 25.2 (P1-A, P1-C) and 25.3 (P4-A
  pins and measurement, no change to what is traded). Held:
  25.8 (Q-count), 25.9 (question 9), 25.11 (question 6), 25.14
  (question 8), 25.22 (question 7). The rest are `anytime`, in
  tier order, except that 25.6 comes before 25.7, which reads
  its date. Every chunk is S or M.
- **D?same-day** · P1-A. On a date the log already has,
  `loop_decision.py` exits 10 only when `--after` is the last
  line's `rule_after` (by `rule_key`); otherwise exit 2,
  nothing written. The skill already reads exit 2 as "put the
  rule back".
- **D?chain-check** · P1-A, P1-C. The check that ties
  `paper_rules.yaml` to the log is a flag of the existing
  `loop_decision.py` (`--check-rules`), run by the skill just
  before it commits. Not a git hook (none is armed on the PC)
  and not a new script (it would need an owner edit of
  `.claude/settings.json`'s allow-list).
- **D?results-main** · P1-G. The skill counts result files from
  a detached worktree of `origin/main` made in the same run,
  passed as `--results-dir`; the script stays free of git. If
  the allow-list does not cover the command, the chunk parks
  with the exact `.claude/settings.json` line for the owner.
- **D?fresh-forward** · P1-D. A forward file whose `last_date`
  is earlier than the last US session before `--date` cannot
  carry a change: every limb reads "not known", so the bar
  refuses; a kept line is still logged. It refuses on missing
  evidence and changes no threshold of the bar: what cannot be
  judged fails, as the bar already says.
- **D?future-date** · P1-D. `--date` may not be after today's
  New York date in `loop_decision.py` and `loop_idea.py`; a
  future line wedges the next real day today.
- **D?pm-previous** · P1-E. The post-mortem compares with the
  last post-mortem only when it is for the same rule and not
  newer; a same-day rerun keeps the earlier `since_last`; an
  older forward file never overwrites a newer post-mortem.
- **D?fence-spellings** · P1-H. The fence refuses a path or
  branch name with a character outside printable ASCII, or a
  `:` in a path part, and treats empty `--stdin` as bad input.
  The fenced file list (ADR-0032) is not touched.
- **D?recorded-date** · P1-J. `trials.line`'s `recorded` is the
  caller's date; `loop_decision.py` passes `--date`; other
  callers keep today's date as the default.
- **D?overfit-in-use** · P2-B. The scorecard's overfit section
  takes the rule in use from `rule_in_use(decisions, forward)`,
  the luck panel's source, not the forward file's `current`
  mark.
- **D?pbo-ties** · P2-C. When every compared rule ties out of
  sample, `overfit.pbo_of` returns `pbo: null` with a note;
  partial ties keep today's numbers. PBO is not in the bar.
- **D?pbo-both** · X-B. The scorecard shows `pbo` (strictly
  below 0, today's number) and `pbo_le_median` side by side and
  changes no number.
- **D?helped-note** · P2-G. `helped` gets a note that it leaves
  out the switch's own cost and tax, not a cost estimate.
- **D?bar-sim-copy** · SIM. The harness runs a vectorised copy
  of `loop_decision.evidence` (numpy, already installed through
  pandas) and a test proves it equal to the real function on
  seeded cases, point by point. Any edit to the bar breaks the
  equality test, so the copy cannot drift silently.
- **D?bar-sim-cells** · SIM. CI cells: Gaussian returns at 15%
  yearly volatility, equicorrelated through a common factor,
  seed 20261208; no edge (every rule at yearly Sharpe 0.7; K=1
  at correlation 0.5 and K=5 at 0.9), edge (1.0 against 0.7),
  worse (0.5 against 0.7); N of K+1 and 168; looks at 60, 250
  and 500 sessions; a near-clone case through the real
  `evidence()`. The full run adds the overnight grid.
- **D?bar-sim-bounds** · SIM. The bounds are descriptive, not
  targets: today's full-run rate plus or minus a 99.9%
  binomial band at the CI path count, at most 4 points each
  side, the CI cells under 20 seconds. A target for luck or
  power would decide how hard the bar is, which is the
  owner's. A copy with the 0.95 bar set to 0.90 must land
  outside the bounds.
- **D?bar-sim-output** · SIM. Raw output goes under
  `results/analysis-bar-sim-<date>/`, never a top-level
  `results/NNNN-*.json`, so `engine/trials.from_results_dir`
  does not count it into N.
- **D?pin-first** · P4-A, P4-D, P1-B, P1-C, P1-F. The part that
  needs the owner is split from the part that does not: pins
  and a measurement now, the change after the answer.
- **D?drift-measure** · P4-A. The drift script uses 20 seeded
  paths of 250 synthetic daily bars (drift 0.03% a day, daily
  volatility 1%, one set with three 30% crashes), prints a
  table and chooses nothing.
- **D?held-symbol** · P4-B. A symbol the account holds that
  this ledger bought (an order record with a fill) and the rule
  no longer names is priced from its own last bar and sold in
  full, as the simulator's switch does. A holding the ledger
  never bought is left alone and noted.
- **D?order-final-alert** · P4-C. An `order_final` note with
  status rejected, expired or canceled is an alert of kind
  `order-ended`; `filled` is not; a partial fill alone is not.
- **D?alert-reasons** · P4-F, P4-H, P4-L. `scripts/alerts.py`
  takes fixed reason words (`run-failed`, `run-cancelled`,
  `ledger-not-saved`, `ledger-missing`), never free text from
  a log.
- **D?ls-remote-exit** · P4-E. `git ls-remote --exit-code` exit
  2 means "no such branch" and is the only case that falls
  back; any other non-zero exit fails the step. One wrapper in
  all five places (three here, two in spec 26's 26.5).
- **D?heartbeat** · P4-I. The heartbeat runs Monday to Friday
  and flags a newest ledger record older than 4 days. The
  longest normal gap (Friday evening to Tuesday after a Monday
  holiday) is under 4 whole days.
- **D?decision-after-guard** · X-E. The `decision` record is
  written after the repeat guard, so a refused run writes none;
  a submit run with nothing to send writes `dry_run: false`
  with no intended orders.
- **D?dry-readonly** · X-F. A dry run asks the de-risk state
  through a read-only call; only a submit run writes safety
  notes.
- **D?p4g-no-retry** · P4-G. After a send that raised and that
  the lookup of 24.9 finds "not received", the run does not
  send again for the same signal bar; the next signal bar
  trades. Conservative: one missed session, never a double
  order. The draft's retry chunk is dropped.

### Workflow and skill lines that change (owner merges)

`.github/workflows/` files are fenced (`agents.md` rule 7). Each
chunk below proposes an edit on its branch; the owner reads and
merges it. Each recomputes the blob pin of its file in
`tests/test_cloud_loop_workflows.py`, so two of them are never
open at once on one file.

- `paper-run.yml`: the three `ls-remote` steps (25.19); the
  `alert` job's `needs`, `if`, experiment expression and build
  flags (25.20). Order on this file: 24.10 (spec 24), then
  25.19, then 25.20. Chunk 20.4 (the cron) lands in any place.
- `heartbeat.yml`: the cron and `MAX_AGE_DAYS` (25.23).

Chunks that edit `.claude/skills/` (not fenced, but pinned):

- `.claude/skills/daily-loop/SKILL.md`: 25.2 (steps 4 and 7),
  25.12 (step 5, `--date`), 25.24 (step 3 words). Each updates
  `tests/test_daily_loop_skill.py`. Chunk 20.3 edits the same
  skill; whichever lands second rebases.
- `.claude/skills/pr-review/SKILL.md`: 25.22 (steps 4 and 5),
  pinned by `tests/test_pr_review_skill.py`.

### Owner steps (not chunks)

- Answer questions 6, 7, 8, 9 and Q-count below. Then delete
  the matching Held line (25.11, 25.22, 25.14, 25.9, 25.8; and
  spec 26's 26.10 for Q-count).
- Answer Q-bar once 25.5's numbers and spec 21's paired-test
  numbers are in.
- Merge the workflow edits of 25.19, 25.20 and 25.23.

### Later (not built by this spec)

- Any change to ADR-0036's bar (Q-bar): a new ADR, the owner's.
- The fix for P2-A: spec 24's 24.5, held on its S3-A question.

## Contracts

- `overfit.dsr`, the 0.95 bar, N and every limb's threshold do
  not change. `tests/test_overfit.py`'s check-in 2 numbers do
  not move.
- The decision log stays one line a day (ADR-0030). Stored
  decision lines, trial lines and post-mortems still read.
- The paper ledger stays append-only and hash-chained; no old
  record's meaning changes.
- What the paper run trades does not change, except where an
  acceptance item says so (A28, A29: a held old symbol is sold
  instead of stopping the run).

## Acceptance

Each item names the rows it closes.

- **A1** A second `loop_decision.py` run on a date the log
  already has, whose `--after` differs by `rule_key` from the
  last line's `rule_after`, exits 2 with a message starting
  "already logged today" that names both rules, and writes
  nothing; with the same rule it exits 10 as today. (P1-A)
- **A2** With a decisions file whose last line has no newline,
  `loop_decision.py` exits 2 before anything is written: the
  trial registry is byte-identical after the run. (P1-I)
- **A3** `loop_decision.py --check-rules <rules file> --log
  <log> --date D` exits 0 only when the file's `rule_key`
  equals the last line's `rule_after` and that line is dated D;
  otherwise exit 2 naming both rules. After the proof's
  sequence (the bar refuses a change, the rule is not put back)
  and after a corrupt decisions file, the check exits 2. With
  an empty decisions file it exits 2 naming "no logged day",
  and the skill then pushes no rule change. (P1-A, P1-C)
- **A4** The daily-loop skill runs the check of A3 before it
  commits `paper_rules.yaml`, and on exit 2 puts
  `<tmp>/before.yaml` back, pushes no rule change and reports;
  the exit-10 step and the corrupt-log step both say to put the
  rule back. `tests/test_daily_loop_skill.py` checks each
  sentence. (P1-A, P1-C)
- **A5** The skill's step 7 passes `--results-dir` from a
  checkout of `origin/main` fetched in the same run; a skill
  test checks it. (P1-G)
- **A6** A test pins today's sizing after a gain, passing on
  today's code: a buy-and-hold holding worth $2,189 (19.9
  shares, price now $110) on a $100,000 account gets a sell of
  1.81 shares (1.808639). (P4-A)
- **A41** A test pins today's sizing after a loss, passing on
  today's code: a holding worth $1,194 (19.9 shares, price fell
  to $60) gets a buy of 13.267495 shares, about $796, back to
  $1,990 (the 0.5% sizing buffer). (P4-A)
- **A48** A test pins today's sizing equity: with account equity
  at or above $2,000 it is exactly $2,000, and below $2,000 it
  is the account's equity. (P4-A)
- **A7** A script on seeded synthetic bars only (no file under
  `data/`, nothing named holdout) prints, for fixed $2,000
  sizing and for the simulator's compounding slice, over the
  same 20 seeded paths of 250 days: days with an order, dollars
  traded, final slice value and the gap in maximum drawdown,
  for buy-and-hold and a 10-month trend rule. Two runs with one
  seed print the same numbers. (P4-A, measurement)
- **A8** `scripts/bar_sim.py` holds a seeded synthetic-return
  generator and a vectorised copy of `loop_decision.evidence`;
  a test shows the copy and the real `evidence()` agree on
  every (path, session) point of seeded cases (no edge and
  edge, K of 1 and 5, N of K+1 and 168), with 0 disagreements,
  and give the same first-pass session on whole paths. (SIM-A,
  SIM-B, instrument)
- **A9** At the CI seed, `tests/test_bar_sim.py` checks that the
  bar as coded gives a false-change rate (no edge) and a power
  (known edge) inside stated bounds, cell by cell, and that the
  rate rises with the number of daily looks (60, 250, 500
  sessions). The copy run with the 0.95 bar at 0.90 lands
  outside the bounds. (SIM-A, SIM-B, SIM-D, measured and
  pinned; the bar is unchanged)
- **A10** Through the real `evidence()`: a near-clone of the
  rule in force (+1e-9 a day) passes within a stated bound
  (SIM-E); a worse challenger (yearly Sharpe 0.5 against 0.7)
  is adopted within a stated bound of a clone's rate (SIM-B);
  the incumbent's returns reach limb 4 only as one Sharpe in the
  spread: two incumbent curves with the same per-session Sharpe
  (one a scaled copy of the other's returns) give the same limb 4
  value, a curve with another Sharpe moves it, and no term
  compares the challenger's return with the incumbent's (SIM-C);
  limbs 2 and 3 flip
  on the same session in every case (SIM-F). (SIM-B, SIM-C,
  SIM-E, SIM-F, pinned)
- **A11** `docs/experiments/analysis-bar-sim-<date>.md` reports
  the full run (seed, paths, cells, intervals) beside the two
  overnight simulations, and says that ADR-0036 stands, that a
  change to the bar is the owner's by a new ADR, and that no
  rule was tried and the attempt count does not move. Raw
  output is under `results/analysis-bar-sim-<date>/`.
  `docs/specs/loop-log.md` "Evidence bar" names the harness and
  the SIM-F redundancy. (SIM-A to SIM-F, record)
- **A12** A registry line that `loop_decision.py` writes carries
  `recorded` equal to `--date`, whatever the machine's date
  (`registry_lines` does not pass it today; `engine/generator.py`
  already passes its day). (P1-J)
- **A13** `tests/test_evidence_bar.py` pins today's answers, each
  with a comment naming the row and the owner question that
  would flip it: a rule first scored on session 59 meets limb 1
  at once (P1-B); 60 curve dates (59 returns) meet limb 1
  (P1-K); a `fragile` of null passes limb 6 (P1-F). (P1-B,
  P1-K, P1-F, pins only)
- **A14** Limb 1's note names the date the challenger was first
  scored (its first forward line in the registry) and its count
  of forward returns, so each day's evidence line shows the
  P1-B gap. (P1-B, part)
- **A15** Limb 1, and the luck panel's 60-day gate, count
  forward sessions as the owner answered Q-count; A13's P1-B
  and P1-K pins flip or stay to match; 25.5's harness shows the
  new false-change rate and power before it lands. (P1-B, P1-K;
  held)
- **A16** A run whose `--before` differs from the last line's
  `rule_after` is handled as the owner answered question 9.
  Under the recommended option it is judged as a change from
  the last `rule_after` to `--after`, through the bar, and in
  the proof's sequence the line is no longer written as "kept".
  (P1-C; held)
- **A17** Through `loop_decision.evidence` and the scorecard,
  tests pin P2-A's cases: with 8 rules the challenger's Deflated
  Sharpe stays below 0.6 while its yearly Sharpe rises from 3
  to 61, and passes 0.95 at 12 when the challenger is left out
  of the spread; six near-copies of the challenger raise its
  value at least 50 times. Each names spec 24's S3-A question.
  (P2-A, pins)
- **A18** Paper order sizing follows the owner's answer to
  question 6: under (a) the spec text and the gap report say
  "fixed dollars"; under (b) after a $1,000 slice loss the next
  target is $1,000 of exposure, not $2,000; under (c) the same,
  and after a gain the target stops at $2,000. The simulator's
  numbers do not change in any option. (P4-A; held)
- **A19** `loop_decision.py` and `loop_idea.py` refuse (exit 2,
  nothing written) a `--date` after today's New York date, with
  the clock passed in by the test; the next real day then logs
  normally. (P1-D)
- **A20** A `changed` line is refused when the forward file's
  `last_date` is earlier than the last US session before
  `--date`; every limb notes "forward file is stale". The same
  change judged on the day's own file gives today's answer. A
  `kept` line is still written, and its stdout line names the
  stale date. (P1-D)
- **A21** The scorecard, given `--date`, marks a forward file
  whose `last_date` is before the last session before that date
  with `stale: true` and a sentence naming the date; a weekday
  session missing from the curve, and a `forward_start` that is
  not the first curve date, are named in a note. Without
  `--date` the output is byte-identical to today's. (P2-E)
- **A22** `loop_postmortem.py` reads the last post-mortem only
  when it is for the same `rule_key` and an older or equal
  forward `last_date`; a same-day rerun keeps the earlier
  `since_last`; a forward file older than the stored
  post-mortem is exit 2 and the stored file is unchanged.
  (P1-E)
- **A23** Limb 6 treats a null `fragile` as the owner answered
  question 8; the A13 pin flips or stays, and
  `docs/specs/loop-log.md`'s limb table and its "not known is
  never a pass" line agree. (P1-F; held)
- **A24** On a change day the scorecard's overfit section and
  its command-line line name the new rule as the rule in use,
  the same rule as the luck panel and the baselines. (P2-B)
- **A25** When every compared rule ties out of sample,
  `overfit.pbo_of` returns a PBO of null with a note ("rules
  alike: not known"), never 0.0; the check-in 2 numbers in
  `tests/test_overfit.py` are unchanged. (P2-C)
- **A26** The scorecard's overfit section carries
  `pbo_le_median` beside `pbo`, and its note says in one
  sentence when they differ; `pbo` keeps today's value. With 3
  rules and a seeded null series the two differ; with 4 rules
  they are equal. (X-B)
- **A27** `docs/specs/loop-log.md` (the overfit table) says which
  of the two is the paper's figure as the code reads it, that
  the other is shown for odd rule counts, and that neither
  enters the evidence bar. (X-B)
- **A28** With the rules naming QQQ and the account holding SPY
  that this ledger bought, the run prices SPY from its own last
  bar, sends a sell for all of it and the QQQ buy, and exits 0.
  (P4-B)
- **A29** With the account holding a symbol this ledger never
  bought, the run exits 0, does not order it, and writes a note
  naming the symbol. A held symbol the ledger bought that has no
  price still stops the run, naming it. (P4-B)
- **A30** A new `order_final` note with status rejected, expired
  or canceled raises an `order-ended` alert listing the status
  and the symbol; a filled one raises none; the alert key is
  the same on two runs with the same statuses. (P4-C)
- **A31** Each of the three branch checks in `paper-run.yml`
  (the ledger fetch, the rules fetch, the persist step), run as
  written against a throwaway git repository, gives: branch
  there, it is used; `git ls-remote` exit 2, the documented
  fallback and exit 0; any other non-zero exit (for example
  128), the step exits non-zero, writes no
  `results/paper/ledger.jsonl`, and says the check failed.
  (P4-E, `paper-run.yml` half)
- **A32** When `persist-ledger` fails, or `run` is cancelled, the
  `alert` job still runs and its issue says "ledger not saved"
  or "run cancelled"; when both succeed with nothing wrong, no
  alert is built. Checked by parsing the YAML and by
  `scripts/alerts.py` tests for the two reasons. (P4-F)
- **A33** A run that reports `ran=true` and whose ledger
  artifact did not arrive in the alert job raises an alert of
  kind `ledger-missing`; a missing artifact on a run that did
  not run does not. (P4-H)
- **A34** A scheduled run and a manual run that fail the same
  way build the same alert key: the alert job reads the
  experiment with the run job's expression. `docs/specs/daily-run.md`
  and `docs/specs/alerts.md` no longer say the run is dispatch
  only or has no failure notice. (P4-M)
- **A35** Tests pin today's hold answers: `scripts/pr_hold.py`
  answers `auto` for a change to each of `config/limits.yaml`,
  `CHARTER.md`, a file under `docs/adr/`,
  `.github/workflows/paper-run.yml`, `config/paper_rules.yaml`,
  `.claude/settings.json`, `engine/governor.py`, and for the
  removal of `config/STOP`; the review skill's automatic-fail
  list is pinned word for word. (P4-D, pins)
- **A36** `scripts/pr_hold.py` and the review's automatic-fail
  list agree with the owner's answer to question 7 for the same
  eight changes, and a test says which answer each gets. (P4-D;
  held)
- **A37** The heartbeat runs on weekdays and flags a newest
  ledger record older than 4 days and not one that is 4 days
  old, so a dead run is noticed 4 to 5 days late, not 9 to 14.
  Checked by parsing the YAML and a test of the age check.
  (P4-I)
- **A38** A `--submit` run the repeat guard refuses (exit 2)
  writes no `decision` record. Two submit runs on one signal
  bar leave one decision and one order line per order. (X-E)
- **A39** A submit run with no order to send writes a `decision`
  with `dry_run` false and `intended_orders` empty, and
  `docs/specs/loop-log.md` ("Paper orders: sent or dry run")
  and the daily-loop skill's step 3 say that `false` means the
  run was allowed to send, and that orders sent are the `order`
  records after it. (X-E)
- **A40** A dry run leaves the ledger with its `decision` record
  and nothing else from the safety layer: no `safety_peak`,
  `safety_derisk_on` or `safety_latch_set` note and no latch
  file, even 22% below the peak; the de-risk answer it prints is
  the one a submit run would get. A submit run still writes
  them. (X-F)
- **A42** `loop_fence.py` refuses a path or branch name holding a
  full-width slash, an NTFS stream name (`:` in a path part) or
  a zero-width or other invisible character, and empty
  `--stdin` is exit 2. (P1-H)
- **A43** A ledger copied to a fresh runner without its `.head`
  file verifies as `engine/ledger.py` documents (the chain is
  checked, the tail is not), and the persist step still refuses
  a new ledger that is not a strict extension of the branch's.
  The persist step copies only `ledger.jsonl`, pinned by
  parsing the YAML. (P4-K, the part spec 24's 24.7 does not
  close)
- **A44** The alert text for a refusal that quotes `PA3ABCD12345`
  (letters and digits), a token ending in `==`, and an 8-digit
  run shows none of the three. The 8-digit run is scrubbed
  today and is a pin; the other two fail first. (P4-L)
- **A45** An error from `scripts/pr_review_input.py` that names a
  file holding a newline prints on one line, the name cut to a
  fixed length with no control characters; the answer stays
  `hold`. (P4-N)
- **A46** A forward file with 0 days gives a valid scorecard
  (exit 0, every figure null with a note), as
  `docs/specs/loop-log.md` "Bad input" says; with 1 day the
  luck panel's forward return is null, not 0.0. (P2-F)
- **A47** A scored change's `helped` carries a note that it is
  return only, without the switch's own trading cost and tax,
  and the spec says so. (P2-G)

### Covered by spec 24 (no item here)

- P4-G, the after-midnight path: 24.2's A3 (same signal bar,
  before or after 00:00 UTC). The lookup after a send that
  raised: 24.9's A17. The retry after "not received" is dropped
  (D?p4g-no-retry). The late-run path (a 00:05 UTC run for bar
  D does not block the 23:43 UTC run for bar D+1) passes once
  24.2 keys the guard on the signal bar; it is proposed to spec
  24 as an item of 24.2, not kept here, since it cannot fail
  first after 24.2.
- P4-K, the latch half: 24.7's A14.
- S4-K sightings from the P4 side (a crash after the sealed
  append, `--rev` twice): 24.25's A47. Two more P4 sightings
  are not named in A47: an empty folder is exit 0, and a crash
  before the meta update leaves the split unrecorded. Listed
  under Conflicts as a recommendation for 24.25.

## Open questions

Each is the owner's. A default is given where work goes on
without the answer. The rows in `plan/AUDIT.md` carry the same
wording.

**Reused from the findings file**

- **Question 6 (P4-A; money).** Is ADR-0024's $2,000 a fixed
  size traded every day (gains taken out, losses topped up from
  the account), or a starting stake that grows and shrinks with
  the strategy, as the simulator assumes? This is the same
  question as spec 24's "Order sizing on the slice"; it is
  printed once, here, and spec 24 points to it. It must be
  answered together with ADR-0046 (Proposed, spec 24), and
  before 24.8 lands: after 24.8, a slice that has lost money and
  still sizes at $2,000 has full buys refused (the resulting
  position is over 100% of slice equity).
  - No favourite: this is about your own money (interview
    rules, rule 12). The options run from least to most money
    at work.
  - (a) Capped: sizing is the lower of the slice's equity and
    $2,000. Losses stay lost and gains above $2,000 are trimmed;
    after a gain the paper run still trades a different strategy
    from the simulated one.
  - (b) Fixed $2,000 each day, as today: losses are topped up
    from the account and gains taken out; the simulator and the
    gap report get a fixed-dollar mode so the two match.
  - (c) A starting stake: sizing follows the slice's equity, up
    after gains and down after losses, as the simulator assumes.
  - (d) Reset or close out the paper account so it holds only
    $2,000 (the pre-mortem's third option): account and slice
    are then one, which also settles much of ADR-0046.
  - Default taken: none. 25.3 pins and measures (A7 gives the
    drift between (b) and (c) on synthetic paths); 25.11 is
    held.
- **Question 7 (P4-D).** Should a pull request that changes
  `CHARTER.md`, `config/limits.yaml`, an ADR, a workflow, or
  deletes `config/STOP` be held for you, as ADR-0033 chose for
  plot files only?
  - (a) `plot` only, as today.
  - (b) Also `CHARTER.md`, `config/limits.yaml`, ADRs, workflows
    and the removal of `config/STOP`.
  - (c) Those, plus `engine/governor.py`, `engine/overfit.py` and
    `scripts/loop_decision.py`.
  - For (b) and (c): a hold in `scripts/pr_hold.py`, an
    automatic fail in the review, or both.
  - Recommendation: (c), as both a hold and a fail (the
    pre-mortem's favourite too): those files set what counts as
    evidence and what a limit measures. A change to ADR-0033
    point 3 is a new ADR, which only you set Accepted. Answer in
    the same sitting as chunk 10.3.
  - Default taken: none. 25.21 pins; 25.22 is held.
- **Question 8 (P1-F).** Should a rule whose fragile mark is not
  known (null) pass the "not fragile" limb of ADR-0036's
  evidence bar?
  - (a) No: null fails the limb, as the spec's "not known is
    never a pass" says.
  - (b) Yes, as today; the spec's sentence is reworded.
  - (c) Yes, and the forward file writes a reason beside null.
  - Recommendation: (a). Changes how hard limb 6 is.
  - Default taken: none. 25.7 pins; 25.14 is held.
- **Question 9 (P1-C).** May a decision whose rule before does
  not match the last decision's rule after (a break in the
  chain) be logged without the bar?
  - (a) No: judge it as a change from the last logged rule to
    `--after`, through the bar.
  - (b) No: refuse it (exit 2) and leave the log for you.
  - (c) Yes, as today, and the line records the break.
  - Recommendation: (a): the log is the record of what was in
    force. 25.2 closes the "refused change trades" path whatever
    the answer.
  - Until you answer: after 25.2, a rules file you edit by hand
    on `paper-config` makes the check exit 2 each day, and the
    loop pushes no rule change. You log your edit with
    `--owner-override` (your flag; the loop never passes it).
  - Default taken: none. 25.9 is held.

**Raised by this spec**

- **Q-count (P1-B, P1-K; P5-C in spec 26).** What counts toward
  ADR-0036's numbers: does a backtest the loop runs in step 6
  count as a try in N, and do a late-added rule's 60 forward
  sessions count from when it was first scored?
  - (a) Both: the skill passes `--trials` to every step-6
    backtest and grid, and a rule's sessions count from its
    first scoring, as returns.
  - (b) Count step-6 backtests; sessions stay as today
    (2026-12-03 for every rule, curve dates) and the skill's
    sentence is corrected.
  - (c) Count sessions from first scoring; step-6 backtests stay
    uncounted, a known limit.
  - (d) Neither; both are written down as known limits.
  - Recommendation: (a). Both are what the plan already claims
    (`plan/ARCHIVE.md` 18.1 "every evaluation is counted"; the
    skill's "forward days count from the first daily simulation
    that scored it"). Both make the bar a little harder.
  - Default taken: none. 25.7 pins; 25.8 and spec 26's 26.10
    are held.
- **Q-bar (SIM-A to SIM-E).** The two overnight simulations say
  that with no true edge the bar as coded logs a change in up to
  a quarter (rules at Sharpe 0) or a half (rules at Sharpe 0.7)
  of paths within 500 sessions; that a worse rule passes about
  as often as a clone; that seeing an edge within a year at 80%
  power takes a Sharpe advantage of about 2.1 over a rule at 0.7
  (K=1, N as coded) and that at N=168 no advantage up to 5 does;
  and that the challenger's own Sharpe, not its lead, is tested
  with a 0.95 test re-run every session.
  Do you want ADR-0036 looked at again now, or after the
  paired-test numbers of spec 21's 21.4? The findings file's
  question 10 lists four options:
  - (a) Keep ADR-0036 and accept that the rule will not change
    within a year.
  - (b) Answer spec 24's S3-A question with its option (a) or
    (b): an even harder bar.
  - (c) Answer S3-A with its option (c): the challenger is left
    out of the spread and the limb fails closed on alike rules,
    so near-copies cannot pass.
  - (d) Replace limb 4, by a new ADR, with a paired test once
    21.4 reports.
  - No favourite among (a) to (d): they set how much risk of a
    false change you accept (interview rules, rule 12). On
    timing, the recommendation is to decide once 25.5 and 21.4
    have reported: ADR-0036's own "what would change this" asks
    for a test with the same false-pass rate, and those are the
    numbers that show it.
  - Default taken: 25.4 and 25.5 are built; nothing about the
    bar changes.
- **Question 11 (SIM-C).** Once a first change has been made,
  should a challenger be compared with the rule it would replace
  rather than with the day-one shadow?
  - (a) The day-one shadow, as today (by design, chunk 18.8).
  - (b) The rule in force, the one the challenger would replace.
  - (c) Both must be beaten.
  - No favourite: each sets how hard the bar is after a first
    change, which is part of Q-bar. Today a second change is
    never compared with the rule in force (SIM-C).
  - Default taken: none; no chunk. 25.5 pins today's behaviour.
- **Question 13 (charter s6).** What does the review about three
  months after signing (about March 2027) judge?
  - (a) As written: "nothing passed" leads to a re-scope.
  - (b) The bar's power and the plumbing, not a forward pass.
  - (c) A later date.
  - No favourite: it is your goal and scope (interview rules,
    rule 12). What the evidence shows: by design no rule can
    pass the bar before about March 2027 (60 forward sessions),
    and SIM-B says an edge is rarely seen within a year.
  - Default taken: none; no chunk.
- **Question 15 (charter s3, ADR-0009).** How much of the AI
  allowance goes to independent checks of the code?
  - (a) Nothing beyond `pr-review`.
  - (b) A monthly sliced audit with planted defects (this
    night's audit used about 5.4 to 7.3 million subagent
    tokens).
  - (c) A second reviewer model on every pull request that
    touches `engine/` or `scripts/loop_*`.
  - No favourite: it spends your money (interview rules, rule
    12). What the evidence shows: the suite let 3 of 16 planted
    defects through, and 202 of 791 mutants survived.
  - Default taken: none; no chunk.

**Tier 1 rows whose fix waits on you**

| Row | What the chunk does now | Question that unblocks the fix |
|---|---|---|
| P1-B | 25.7 pins limb 1's count and shows the first scored date | Q-count (25.8) |
| P1-C | 25.2 stops a refused change from trading; the chain break is still logged as today | question 9 (25.9) |
| P2-A | 25.10 pins the cases at the bar and the scorecard | spec 24's S3-A question (24.5) |
| P4-A | 25.3 pins today's sizing and measures the drift | question 6, with ADR-0046 (25.11) |
| SIM-A to SIM-D | 25.4 and 25.5 measure the bar and pin the rates | Q-bar, and question 11 for SIM-C |
- **Spec 24's S3-A question** covers P2-A's fix and is not asked
  again. For P2-A: its options (a), (b) and (c) end the lone
  challenger raising its own bar; (a) and (b) also end
  near-copies lifting it; (d) leaves both.

**Rows tagged `known` or `covered` (no chunk)**

- P2-D: a missing `--trials` path is an empty registry and a
  missing `--decisions` path skips the luck test, exit 0.
  Known: `docs/specs/loop-log.md` "Inputs";
  `.claude/skills/daily-loop/SKILL.md` step 5. A question only
  if you want a missing file to be an error.
- P4-J: a later commit merges on `tests` alone until
  `claude-review` is required. Covered by chunk 10.3 (Held).
- P4-O: the fence check fetches the branch twice; the land job
  checks again. Known: `docs/specs/loop-fence.md` "Not covered".

## Conflicts and ordering

Cross-pull-request needs are named here and in each chunk's
sub-bullets, not in `needs`: spec 24 (pull request #116) and
specs 21 to 23 (the other open plot) have no chunks on `main`
yet, so `needs` lists only chunks the plan holds.

- **Recommendation to the owner: 24.5 should land after 25.5.**
  This branch cannot edit spec 24. 24.5 (the S3-A fix, held)
  changes how the luck limb's spread is set. With the harness
  in place first, the S3-A fix shows its effect on the bar's
  false-change rate and power before it lands. 24.5's
  acceptance should also name P2-A: under S3-A options (a), (b)
  or (c) the lone-challenger pin of A17 flips; under (a) or (b)
  the near-copy pin flips too.
- **Spec 24, 24.29 and 24.5.** 25.10 and 25.15 come after 24.29
  (same test file, same pin pattern). 25.15 edits the overfit
  section next to 24.5's lines and lands before 24.5, which
  rebases; 25.16 follows 25.15. So 24.5 lands after 25.15 and,
  if you agree, after 25.5.
- **Spec 24, 24.3 and 24.4** change `load_rule` in
  `scripts/loop_decision.py` and every rules reader; 25.1 and
  25.2 change `main`. No logical order; the second rebases.
- **Spec 24, 24.22 to 24.24** change `engine/trials.py`. 25.6
  comes after 24.24, so three chunks do not edit `line` at once.
- **Spec 24, 24.14** changes the post-mortem's regime labels.
  25.13 comes after it.
- **Spec 24, 24.1, 24.2, 24.6, 24.7, 24.9, 24.10.** 25.17 and
  25.24 come after 24.2; 25.24 also after 24.7 (both edit
  `engine/safety.py`); 25.11 after 24.6 (options (b) and (c)
  read the slice's equity from it); 25.20 after 24.10 (both edit
  `paper-run.yml`); 25.26 after 24.7. 24.8 (held on ADR-0046)
  makes question 6 urgent.
- **Spec 24, 24.25.** Recommend adding two facts to its A47: an
  empty folder is a non-zero exit, and a crash before the meta
  update leaves a rerun that records the split.
- **Spec 21 (paired challenger test).** Its A5 compares
  `scripts/loop_decision.py` and `engine/overfit.py` with
  `origin/main` at its close, so chunks here that land first do
  not break it; none touches limb 4's value. 25.4 should land
  before 21.3 so 21.3 can reuse its equality fixture. Spec 21
  measures limb 4 against a paired test; 25.5 measures the whole
  bar as coded. They are not duplicates.
- **`scripts/daily_paper_run.py`, one run function.** 24.9,
  25.17, 25.24 and 25.11 all edit it, after 24.1 and 24.2. Order:
  24.9, then 25.17, then 25.24, then 25.11 (held); each rebases
  on the one before.
- **`scripts/loop_decision.py`, `decide` and `main`.** 25.12 lands
  before the held 25.8 and 25.9, which rebase on it; 25.9 also
  follows 25.2.
- **`scripts/loop_scorecard.py`.** 25.12 (`load_forward`, `main`)
  lands before 25.28, which edits the same functions.
- **The `ls-remote` wrapper.** 25.19 writes it; spec 26's 26.5
  reuses it and needs 25.19.
- **The daily-loop skill and `origin/main`.** 25.2 (asap) makes a
  worktree of `origin/main` for `--results-dir`; spec 26's 26.21
  reuses that one worktree for the loop's scripts instead of
  making a second.
- **Spec 23, 23.5** edits the same `weights_to_orders` call as
  25.17. Whichever lands second reads the other's per-symbol
  price loop.
- **Spec 20.** 25.12 needs 20.3 (the ET date). 25.2 edits the
  skill's steps 4 and 7 and is asap; if it lands first, 20.3
  rebases. 20.4 ends the after-midnight path of P4-G by another
  route; 25.24 must not put a clock date back into the guard.
- **Spec 19, 19.3** puts generated neighbours of the leading
  rule in the forward file, which widens P2-A and SIM-E. Nothing
  to order; the pins and the harness measure it as it is.
- **Bearings.** "The luck panel gives no verdict under 60
  forward days" changes wording only under Q-count's answer
  (25.8 updates it).

## Finding to chunk

Every P1, P2, P4 and SIM row, and the X rows this spec takes.

| Finding | Tier | Tag | Chunk |
|---|---|---|---|
| P1-A | 1 | new | 25.1, 25.2 |
| P1-B | 1 | known in part | 25.7 (pin and note), 25.8 (count; held, Q-count) |
| P1-C | 1 | known in part | 25.2 (refused change cannot be pushed), 25.9 (chain break; held, question 9) |
| P2-A | 1 | known in part | 25.10 (pins at the bar and scorecard); the fix is spec 24's 24.5 (held on S3-A) |
| P4-A | 1 | new | 25.3 (pins and measurement), 25.11 (sizing; held, question 6) |
| SIM-A | 1 | new | 25.4, 25.5; any change to the bar: question Q-bar |
| SIM-B | 1 | known in part | 25.4, 25.5; question Q-bar |
| SIM-C | 1 | known in part | 25.5 (pin); question Q-bar |
| SIM-D | 1 | new | 25.5 (pin); question Q-bar |
| P1-D | 2 | known in part | 25.12 |
| P1-E | 2 | known in part | 25.13 |
| P1-F | 2 | known in part | 25.7 (pin), 25.14 (held, question 8) |
| P1-G | 2 | new | 25.2 |
| P2-B | 2 | new | 25.15 |
| P2-C | 2 | new | 25.15 |
| P2-D | 2 | known | question (known: `docs/specs/loop-log.md` "Inputs") |
| P2-E | 2 | new | 25.12 |
| P4-B | 2 | known in part | 25.17 |
| P4-C | 2 | new | 25.18 |
| P4-D | 2 | known in part | 25.21 (pins), 25.22 (held, question 7) |
| P4-E | 2 | new | 25.19 (`paper-run.yml`), 26.5 (`daily-sim.yml`) |
| P4-F | 2 | known in part | 25.20 |
| P4-G | 2 | new | covered by 24.2 (the after-midnight and late-run paths) and 24.9 (the lookup); the retry is dropped (D?p4g-no-retry) |
| P4-H | 2 | new | 25.20 |
| P4-I | 2 | known in part | 25.23 (lateness). The "a refusal counts as a run" half is not a defect: every record on the ledger branch is written by a run, and with 25.24 a refused run writes no decision, so reading only `decision` records would flag a live run |
| P4-J | 2 | covered by 10.3 | covered by 10.3 |
| SIM-E | 2 | known in part | 25.5 (pin); questions Q-bar and spec 24's S3-A |
| X-B | 2 | new | 25.16 |
| X-E | 2 | new | 25.24 |
| P1-H | 3 | known in part | 25.25 (odd spellings, empty stdin; the fenced file list stays known) |
| P4-K | 3 | known in part | 25.26; the latch half is covered by 24.7 |
| P4-L | 3 | new | 25.27 |
| P1-I | 4 | new | 25.1 |
| P1-J | 4 | new | 25.6 |
| P1-K | 4 | known in part | 25.7 (pin), 25.8 (held, Q-count) |
| P2-F | 4 | new | 25.28 |
| P2-G | 4 | known in part | 25.28 (the switch-cost note; the before-first-day half stays known) |
| P4-M | 4 | new | 25.20 |
| P4-N | 4 | new | 25.27 |
| P4-O | 4 | known | known: `docs/specs/loop-fence.md` "Not covered" |
| SIM-F | 4 | new | 25.5 (pin and a spec line; no code change) |
| X-F | 4 | new | 25.24 |

## Chunks
Measure: 48 open · 0 closed · next A49

- [ ] **25.1** A second loop run on a logged day cannot slip a rule change through, and a log without a final newline writes nothing · S · closes A1, A2 · needs —
  - Findings P1-A, P1-I. Asap. D?same-day.
  - `scripts/loop_decision.py` (`main`), `tests/test_loop_decision.py`,
    `docs/specs/loop-log.md` "Writing a line". No threshold changes.
  - Fails first: ports of p1-opus `t1_decision.py` T1, p1-sonnet
    `t_decision2.py` case 2 and p1-opus `t2_decision.py` T6.
- [ ] **25.2** The loop never pushes a rules file that differs from the last logged rule, and counts result files from main · M · closes A3, A4, A5 · needs 25.1
  - Findings P1-A, P1-C, P1-G. Asap. D?chain-check, D?results-main.
  - `scripts/loop_decision.py` (`--check-rules`), edits
    `.claude/skills/daily-loop/SKILL.md` steps 4 and 7 (pin test
    `tests/test_daily_loop_skill.py`), `tests/test_loop_decision.py`,
    `docs/specs/loop-log.md`. No threshold changes.
  - Fails first: the refused-change sequence of p1-opus
    `t1_decision.py` T2 and p1-sonnet `t_decision2.py` case 5, and
    the corrupt log of p1-opus `t7_decision.py` T8, each ending in
    a check that must exit 2.
- [ ] **25.3** The paper run's fixed $2,000 sizing is pinned by tests and its drift from the simulated rule is measured, with no change to what is traded · M · closes A6, A7, A41, A48 · needs —
  - Finding P4-A (pins and measurement). Asap. D?pin-first,
    D?drift-measure. The numbers are for question 6.
  - `tests/test_daily_paper_run.py`, new `scripts/sizing_drift.py`
    and `tests/test_sizing_drift.py`, a `docs/experiments/` entry
    (what ran, the numbers, nothing adopted),
    `docs/specs/daily-run.md` ("Judgement calls").
  - Fails first: `tests/test_sizing_drift.py` (the script does not
    exist). The pins pass on today's code by design; their numbers
    come from p4-opus `t2_wrong_orders.py` (D) and `t6_daily_stop.py`.
  - Spec 26's 26.13 reuses the A41 fixture for its sizing canary.
- [ ] **25.4** A seeded simulation of the evidence bar as coded is in the repo, and a test shows it agrees with the real bar point by point · M · closes A8 · needs —
  - Findings SIM-A, SIM-B (instrument). D?bar-sim-copy. Measures,
    changes nothing.
  - New `scripts/bar_sim.py` and `tests/test_bar_sim.py`,
    `docs/specs/loop-log.md` (one section).
  - Fails first: through the real `evidence()`, limb 4's value is
    unchanged when the incumbent's returns are scaled (same Sharpe)
    and moves when its Sharpe changes (SIM-C), and a near-clone
    passes on a seeded path (SIM-E).
  - Recommended before 21.3 (spec 21) and before 24.5.
- [ ] **25.5** The bar's false-change rate and power are measured, recorded and held inside stated bounds by a test · M · closes A9, A10, A11 · needs 25.4
  - Findings SIM-A to SIM-F. D?bar-sim-cells, D?bar-sim-bounds,
    D?bar-sim-output. The bar is unchanged.
  - `tests/test_bar_sim.py`, `results/analysis-bar-sim-<date>/`,
    `docs/experiments/analysis-bar-sim-<date>.md` and its index
    line in `docs/experiments/README.md`, `docs/specs/loop-log.md`.
  - Fails first: the copy with the 0.95 bar at 0.90 must land
    outside the bounds.
- [ ] **25.6** A registry line records the loop's date, not the machine's · S · closes A12 · needs —
  - Finding P1-J. D?recorded-date. After spec 24's 24.24.
  - `engine/trials.py` (`line` and its callers),
    `scripts/loop_decision.py` (`registry_lines`),
    `tests/test_trials.py`, `docs/specs/loop-log.md`.
  - Fails first: `loop_decision.py --date 2026-12-07` on a clock
    reading 2026-12-08 writes `recorded` 2026-12-08 today.
- [ ] **25.7** Tests pin how the bar counts sessions and reads a null fragile mark, and limb 1 shows when the challenger was first scored · S · closes A13, A14 · needs 25.6
  - Findings P1-B, P1-K, P1-F (pins), P1-B (note). D?pin-first.
  - `scripts/loop_decision.py` (limb 1 note only; no threshold
    changes), `tests/test_evidence_bar.py`, `docs/specs/loop-log.md`.
  - Fails first: the note test (no first-scored date today); the
    pins port p1-opus `t2_decision.py` T4, p1-sonnet
    `t_decision1.py`, p1-opus `t1_decision.py` T3.
- [ ] **25.8** Limb 1 and the luck panel count forward sessions as the owner answered Q-count · S · closes A15 · needs 25.5, 25.7
  - Findings P1-B, P1-K. Held on Q-count: it changes how hard
    ADR-0036 limb 1 is.
  - `scripts/loop_decision.py` (limb 1), `scripts/loop_scorecard.py`
    (the 60-day gate), `scripts/forward_sim.py` only if the answer
    needs a per-rule start, edits `.claude/skills/daily-loop/SKILL.md`
    (the generated-rules sentence; pin test
    `tests/test_daily_loop_skill.py`), their tests,
    `docs/specs/loop-log.md`, `plan/bearings.md`'s luck-panel line
    through a pending edit.
  - Fails first: the P1-B and P1-K pins of 25.7 flip.
- [ ] **25.9** A decision whose rule before is not the last logged rule is handled as the owner answered question 9 · S · closes A16 · needs 25.2
  - Finding P1-C. Held on question 9.
  - `scripts/loop_decision.py` (`decide`, `main`),
    `tests/test_loop_decision.py`, `docs/specs/loop-log.md` "Not
    covered".
  - Fails first: p1-opus `t1_decision.py` T2 and p1-sonnet
    `t_decision3.py`: the line reads "kept" today.
- [ ] **25.10** Tests pin P2-A, the challenger raising its own luck bar, at the evidence bar and the scorecard · S · closes A17 · needs —
  - Finding P2-A (pins only; the fix is spec 24's 24.5). After
    spec 24's 24.29, which pins the same cases in `engine/overfit.py`.
  - `tests/test_evidence_bar.py`, `tests/test_loop_scorecard.py`.
  - Fails first: none by design (pins assert today's numbers);
    they port p2-opus `t_dsr_mono.py` and `t_dsr_sweep.py`.
- [ ] **25.11** Paper order sizing follows the owner's answer to question 6 · M · closes A18 · needs 25.3
  - Finding P4-A. Held on question 6 (money; ADR-0024 "caps buying
    power"). After spec 24's 24.6.
  - `scripts/daily_paper_run.py` (the sizing line only),
    `engine/sim_gap.py` only under option (a),
    `tests/test_daily_paper_run.py`, `docs/specs/daily-run.md`,
    `docs/specs/alpaca-adapter.md`. Does not edit `config/limits.yaml`.
  - Fails first: 25.3's pins flip to the chosen answer.
- [ ] **25.12** A future date or a stale forward file cannot wedge the logs or pass the bar, and the scorecard says when its forward file is old · M · closes A19, A20, A21 · needs 20.3, 25.1
  - Findings P1-D, P2-E. D?fresh-forward, D?future-date.
    Changes no threshold: no limb's number moves; a forward file
    older than the last session reads as "not known", which the
    bar already fails.
  - `scripts/loop_decision.py`, `scripts/loop_idea.py`,
    `scripts/loop_scorecard.py` (`load_forward`, `main`), edits
    `.claude/skills/daily-loop/SKILL.md` step 5 (pass `--date`; pin
    test `tests/test_daily_loop_skill.py`), their tests,
    `docs/specs/loop-log.md`, `docs/specs/idea-record.md`.
  - Fails first: p1-sonnet `t_decision2.py` (3, 3b, 4), p1-opus
    `t2_decision.py` T5, p1-sonnet `t_idea.py` (5a, 5b), p2-sonnet
    `t5.py`, p2-opus `t_luck_tax.py`.
- [ ] **25.13** The post-mortem's "new since last" compares with a post-mortem of the same rule and an older file only · S · closes A22 · needs —
  - Finding P1-E. D?pm-previous. After spec 24's 24.14.
  - `scripts/loop_postmortem.py`, `tests/test_postmortem.py`, its
    spec section in `docs/specs/loop-log.md`.
  - Fails first: p1-opus `t4_pm.py`, p1-sonnet `t_pm.py`.
- [ ] **25.14** Limb 6 reads a null fragile mark as the owner answered question 8, and the spec says one thing · S · closes A23 · needs 25.7
  - Finding P1-F. Held on question 8.
  - `scripts/loop_decision.py` (limb 6), `tests/test_evidence_bar.py`,
    `docs/specs/loop-log.md` "Evidence bar".
  - Fails first: the P1-F pin of 25.7 flips (under option (b) the
    spec line changes and the pin stays).
- [ ] **25.15** The scorecard's overfit section names the rule in use, and alike rules give no false "PBO 0.0" · M · closes A24, A25 · needs —
  - Findings P2-B, P2-C. D?overfit-in-use, D?pbo-ties. After spec
    24's 24.29; before 24.5.
  - `scripts/loop_scorecard.py` (overfit section, command line),
    `engine/overfit.py` (`pbo_of` only; no threshold changes),
    `tests/test_loop_scorecard.py`, `tests/test_overfit.py`,
    `docs/specs/loop-log.md` "Overfitting in the scorecard".
  - Fails first: p2-opus `t_overfit.py`; p2-sonnet `t9.py` and
    p2-opus `t_basic.py` (PBO 0.0 on identical rules).
- [ ] **25.16** The scorecard shows the PBO both ways and says when an odd rule count makes them differ · S · closes A26, A27 · needs 25.15
  - Finding X-B. D?pbo-both. Information only, not in the bar.
  - `scripts/loop_scorecard.py` (the PBO lines),
    `tests/test_loop_scorecard.py`, `tests/test_overfit.py`,
    `docs/specs/loop-log.md`.
  - Fails first: proofs `c04b_pbo_ties.py` and `c04_pbo_sonnet.py`
    as a test: no `pbo_le_median` key today.
- [ ] **25.17** A holding the rule no longer names no longer stops every paper run · M · closes A28, A29 · needs —
  - Finding P4-B. D?held-symbol. After spec 24's 24.2; see 23.5.
  - `scripts/daily_paper_run.py` (prices for held symbols),
    `engine/strategies.py` (`weights_to_orders`, only to name the
    symbol in its error), `tests/test_daily_paper_run.py`,
    `tests/test_strategy_table.py`, `docs/specs/daily-run.md`.
  - Fails first: p4-opus `t2_wrong_orders.py` (C) and p4-sonnet
    `t1.py` (T1): SPY held, rule QQQ, the run exits 2 today.
- [ ] **25.18** An order that ends rejected, expired or cancelled raises an alert · S · closes A30 · needs —
  - Finding P4-C. D?order-final-alert.
  - `scripts/alerts.py` (`summarize_ledger`, `alert_kinds`,
    `build`), `tests/test_alerts.py`, `docs/specs/alerts.md`.
  - Fails first: p4-opus `t3_alerts.py` case F.
- [ ] **25.19** A failed `git ls-remote` in the paper run stops the step instead of reading as "no branch" · S · closes A31 · needs —
  - Finding P4-E (`paper-run.yml` half; spec 26's 26.5 has
    `daily-sim.yml`). D?ls-remote-exit. The owner merges.
  - Edits `.github/workflows/paper-run.yml` (the three `ls-remote`
    steps); updates the blob pin in
    `tests/test_cloud_loop_workflows.py` and adds a shell test that
    runs each step's `run` against a throwaway bare repo with a
    fake `git` that exits 128; `docs/specs/daily-run.md`.
  - Fails first: p4-opus `t7_ls_remote.sh`: exit 128 reads as "no
    branch" and the step exits 0.
- [ ] **25.20** The alert job fires when the ledger is not saved, the run is cancelled or the artifact is missing, and both kinds of run share one key · M · closes A32, A33, A34 · needs 25.18, 25.19
  - Findings P4-F, P4-H, P4-M. D?alert-reasons. After spec 24's
    24.10. The owner merges.
  - Edits `.github/workflows/paper-run.yml` (job `alert`: `needs`,
    `if`, the experiment expression, the build step's flags);
    updates the blob pin and a YAML test in
    `tests/test_cloud_loop_workflows.py`; `scripts/alerts.py`
    (`--reason`, `--expect-ledger`), `tests/test_alerts.py`,
    `docs/specs/alerts.md`, `docs/specs/daily-run.md`.
  - Fails first: p4-opus `t3_alerts.py`, p4-sonnet `t9.py`:
    `alert.needs` is only `run`, and the experiment is blank on a
    schedule today.
- [ ] **25.21** Today's pull-request hold answers and the review's automatic-fail list are pinned by tests · S · closes A35 · needs —
  - Finding P4-D (pins). D?pin-first.
  - `tests/test_pr_hold.py`, `tests/test_pr_review_skill.py`.
  - Fails first: none by design (pins); source p4-sonnet `t4.py`.
- [ ] **25.22** The hold rule and the review's automatic-fail list cover the files the owner names · S · closes A36 · needs 25.21
  - Finding P4-D. Held on question 7 (and a new ADR superseding
    ADR-0033 point 3, which only the owner sets Accepted).
  - `scripts/pr_hold.py`, edits `.claude/skills/pr-review/SKILL.md`
    steps 4 and 5 (pin test `tests/test_pr_review_skill.py`),
    `tests/test_pr_hold.py`, `docs/specs/pr-hold.md`,
    `docs/specs/pr-review.md`.
  - Fails first: 25.21's pins flip to the answer.
- [ ] **25.23** The heartbeat notices a dead paper run in 4 to 5 days · S · closes A37 · needs —
  - Finding P4-I (the lateness half). D?heartbeat. The owner merges.
  - Edits `.github/workflows/heartbeat.yml` (cron to weekdays,
    `MAX_AGE_DAYS` to 4); updates its blob pin in
    `tests/test_cloud_loop_workflows.py`; `tests/test_alerts.py`,
    `docs/specs/alerts.md` ("Heartbeat").
  - Fails first: a YAML test reading a weekly cron and an 8-day
    limit today.
- [ ] **25.24** A refused paper run leaves no decision, and a dry run writes no safety notes · M · closes A38, A39, A40 · needs —
  - Findings X-E, X-F.
    D?decision-after-guard, D?dry-readonly. After spec 24's 24.2
    and 24.7.
  - `scripts/daily_paper_run.py` (the decision written after the
    guard), `engine/safety.py` (a read-only way to ask the de-risk
    state), `tests/test_daily_paper_run.py`, `tests/test_safety.py`,
    `docs/specs/daily-run.md`, `docs/specs/loop-log.md`, edits
    `.claude/skills/daily-loop/SKILL.md` step 3 words (pin test
    `tests/test_daily_loop_skill.py`).
  - Fails first: proofs `c16_refused_decision.py`,
    `c18_dryrun_writes.py`.
- [ ] **25.25** The fence refuses look-alike slashes, stream names, invisible characters and an empty list · S · closes A42 · needs —
  - Finding P1-H. D?fence-spellings.
  - `scripts/loop_fence.py` (`fold`, `protected_branch`, `main`),
    `tests/test_loop_fence.py`, `docs/specs/loop-fence.md`.
  - Fails first: p1-sonnet `t_fence.py`, `t_fence_git.sh`, p1-opus
    `t6_fence.py`.
- [ ] **25.26** A lost `.head` file on a fresh CI runner is shown to hide nothing · S · closes A43 · needs —
  - Finding P4-K (the part 24.7 does not close). After spec 24's
    24.7.
  - `tests/test_ledger.py`, `tests/test_ledger_branch.py`, a YAML
    test in `tests/test_cloud_loop_workflows.py` of what the
    persist step copies.
  - Fails first: p4-opus `t4_latch_ci.py` as a test of the head
    file. It passes on today's code if the pin is right; if it
    fails, the chunk grows a fix and says so in its close.
- [ ] **25.27** Alert text and the review's error text carry no account numbers with letters and no raw file names · S · closes A44, A45 · needs —
  - Findings P4-L, P4-N.
  - `scripts/alerts.py` (`_SECRETS`, `scrub`),
    `scripts/pr_review_input.py` (the two error lines),
    `tests/test_alerts.py`, `tests/test_pr_review_input.py`.
  - Fails first: p4-sonnet `t3.py` (case 5) and `t5.py` (case 3).
- [ ] **25.28** A 0-day forward file gives a valid scorecard, a 1-day return is null, and `helped` says what it leaves out · S · closes A46, A47 · needs —
  - Findings P2-F, P2-G. D?helped-note.
  - `scripts/loop_scorecard.py`, `tests/test_loop_scorecard.py`,
    `docs/specs/loop-log.md`.
  - Fails first: p2-sonnet `t1.py`, p2-opus `t_basic.py`.
