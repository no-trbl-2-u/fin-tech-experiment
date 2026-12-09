# 31 — The loop's plumbing checks itself: the paper run reconciles with the broker, a missed run raises an issue, the loop keeps what it learns, and `--now` is gone

> Four gaps the 2026-12-08 audits left open in the plumbing around
> the daily loop. The paper run never compares its ledger with the
> broker, so the charter's stage 3 fill count has nothing behind
> it. A failed `daily-sim`, or a day the daily simulation or the
> PC loop did not run, raises no alarm. The loop throws away the
> numbers it would learn from. And the AI decision script still has
> a flag that dates a decision after the fact. Each is closed by a
> test that fails first. Nothing here trades, changes a limit, a
> paper rule or a threshold of the evidence bar.

## Why

Four items, each read in the worktree on 2026-12-09.

**1. `engine/reconcile.py` has no caller** (audit rows S5-D and
TW-4; `plan/24-engine-audit-fixes.md` "Later";
`plan/26-forward-sim-runners-and-tripwires.md` "Later" and
decision 4; `plan/23-idle-cash-in-tbill-fund.md` "Reconcile and
sim-gap"). `grep reconcile` finds it in `engine/`, in tests and
in `scripts/alerts.py`, which turns a ledger record of kind
`reconcile` with `ok: false` into an issue. Nothing in
`scripts/daily_paper_run.py` writes such a record, and nothing
writes the `starting_cash` note that `reconcile` needs: without it
the report reads "no starting-cash record: cannot reconcile".
ADR-0013 lists the broker statement not reconciling with the log
as a reason to revisit unattended orders, `CHARTER.md` s5 stage 4
needs the statement to match the ledger, and ADR-0037 asks for
"at least 30 paper fills" as proof the plumbing works. Today a fill that
Alpaca made and the ledger missed, or the reverse, would go
unseen. Spec 24 chunk 24.21 first makes `reconcile` compare the
$2,000 slice with the broker without a false gap of about
$98,000; this spec adds the caller.

**2. No alarm for the other scheduled runs** (the analysis of
2026-12-08, Loop 1 "Repeat" and Loop 2 "A failed or missed
scheduled run"; `docs/specs/daily-run.md` "Not covered").
Chunk 25.20 gives the paper run's `alert` job the cases of a
cancelled run, an unsaved ledger and a missing artifact, and
25.23 makes the heartbeat notice a dead paper run in 4 to 5
days. Left over, as checked in the workflow files:

- `daily-sim.yml` has jobs `sim` and `persist` and no `alert`
  job. A red run is a red row in the Actions list and nothing
  else. When the Alpaca secrets are missing the run ends green
  with a notice and writes nothing.
- The PC loop writes one line a day to `log/decisions.jsonl` on
  `paper-config`. Nothing looks at that date.
- `verify-data.yml` has `workflow_dispatch` as its only trigger.
  It is not a scheduled run: the person who starts it is
  watching it. It is not chunked (see the table).

**3. The loop does not log what it needs to learn from** (the
analysis, Loop 1 "Learn" rows). Checked: a `kept` line holds no
limb values (`docs/specs/loop-log.md`, "A `kept` line is never
checked against the bar"); step 11 of
`.claude/skills/daily-loop/SKILL.md` removes `<tmp>`, so each
day's scorecard is deleted; a decision holds a free-text
`reason` and no prediction; `log/postmortem.json` is read by the
script that writes it and by the loop's agent, and by no code.
Spec 26 already takes two parts: 26.12 writes the bar's limb
values for every forward rule each day to `log/bar-watch.jsonl`
(so a second copy on the `kept` line is not built: see the
table), and 26.26 reads the decision log, the registry, the
post-mortem and the bar watch back once a week. 26.26's output
lists no figure from the post-mortem and nothing from a
prediction or a kept scorecard.

**4. `--now` in `scripts/ai_decision.py`** (audit row S6-A,
tier 1; `plan/24-engine-audit-fixes.md` question 5). With
`--now` a decision for a session that has opened is written,
stamped with an earlier time, and replayed by
`engine.ai_trader.load_dir` as if it had been made in time
(proofs `p3-sonnet/t4.py` and `refute/S6-A/t.py` under
`docs/experiments/analysis-engine-audit-2026-12-08/proofs/`).
The daily-loop skill forbids the flag in words only, and the
audit's re-test says the row is reached only by breaking that
instruction. The owner answered question 5 on 2026-12-09:
"Remove it (Recommended)". ADR-0034 point 2 says "code checks it
and refuses a file dated for a session that has already
opened"; with `--now` it does not.

Learning metric this improves: whether the loop's own record and
the paper account would show a broken plumbing or a stalled loop
within days instead of weeks, and whether the loop can look back
at what it predicted. It changes no limit value, no paper rule
and no threshold of the evidence bar.

## Design

### Decisions made upfront (do not ask)

1. **Report only.** Chunks 31.2 to 31.7 place, cancel and change
   no order, change no rule and no limit, and gate nothing. The
   reconcile caller reads the account and the ledger and writes
   one ledger record (`reconcile`, an existing kind). The alarms
   open and comment on GitHub issues. The prediction field and the
   kept digest are records for reading back.
2. **Free only** (`CHARTER.md` s3, ADR-0009, ADR-0022): GitHub
   Actions and GitHub issues. No service, no key, no new secret.
   The only token is the run's own `GITHUB_TOKEN`, as in
   `paper-run.yml`'s `alert` job. The two new jobs take well under
   a minute of runner time each run (about 10 minutes a month for
   the weekday check).
3. **Prove first** (as specs 24 and 25): each chunk's test is red
   on today's code. No real price file, no network, no broker
   call, no holdout date.
4. **Workflow files are the owner's to merge.** 31.3 edits
   `.github/workflows/daily-sim.yml` and 31.4 edits
   `.github/workflows/heartbeat.yml`. Both are in ADR-0032 point
   4's fence (`docs/specs/loop-fence.md`, group 3); the cloud loop
   cannot push them. The pull request carries the edit, the pin in
   `tests/test_cloud_loop_workflows.py` and the specs, and waits
   for the owner. No other workflow and no
   `.claude/settings.json` line changes (its allow-list already
   covers `python scripts/:*`).
5. **Nothing here is an attempt** (ADR-0036, ADR-0039): no chunk
   runs a grid, a backtest or a new rule, so the attempt count
   does not move.

### Engineering decisions (logged for the owner's review)

Each is a `(proposed)` decision, numbered at settle by the
pending file, and queued as a `[needs-user-call]` row in
`plan/AUDIT.md`.

- **D?spec31-lanes** · No Asap chunk and none held. 31.1 is first
  in the spec, then 31.2, then the alarms 31.3 and 31.4, then the
  learning log 31.5 to 31.7. Reason: S6-A is tier 1, but the
  audit's re-test reaches it only by breaking a written rule, and
  an Asap line would be a second edit of the lane line that spec
  24's pending file already edits. 31.1 is S and needs nothing; the
  owner may move it to the Asap lane. Confidence 70.
- **D?reconcile-caller** · The caller sits in
  `scripts/daily_paper_run.py`, after `refresh_pending` and before
  the day's orders are sized, and runs on dry runs and submit runs
  alike once a starting-cash note exists. A mismatch is a record,
  never a stop: the paper run's existing `alert` job turns it into
  an issue through `scripts/alerts.py` (the `reconcile-mismatch`
  kind). Alternative: a step in `heartbeat.yml`. Rejected: the
  heartbeat holds no keys and reads the ledger branch only; the
  paper run already has the broker open. Confidence 75; changes if
  the owner wants a mismatch to block the next order (that sets a
  limit-like rule and is the owner's).
- **D?reconcile-start** · The starting-cash note is the slice's
  $2,000 (`VIRTUAL_EQUITY_USD`, ADR-0024), tagged `alpaca_paper`,
  written once by the first submit run when the ledger holds no
  such note and no `fill` record. A ledger that has fills and no
  note is a mismatch ("no starting-cash record: cannot
  reconcile"), never a guess. Reason: a note written after fills
  would hide them. Confidence 80.
- **D?reconcile-tolerance** · The cash tolerance of the caller is
  $1.00 and the quantity tolerance is `reconcile`'s own default
  (1e-6 shares). Reason: Alpaca reports fills to 9 decimals and
  cash to the cent; over 30 or more fills the rounding can reach
  several cents, and a missed fill is hundreds of dollars.
  `docs/specs/reconcile.md` lists the tolerance as undecided; it
  is a size of a report, not a limit, so it is decided here and
  logged. Confidence 60; changes if live cash drifts by more than
  a few cents a fill.
- **D?fill-count** · The loop's page shows two counts, each beside
  the 30 of ADR-0037 point 1: the ledger's `fill` records of broker
  `alpaca_paper` (the rows `scripts/sim_gap.py` prices, each
  partial fill of an order its own row,
  `docs/specs/sim-gap.md`), and the distinct orders among them.
  The spec decides only what the page shows. Which of the two the
  stage 3 gate reads is the owner's (question 1, no favourite:
  it sets how much paper evidence stands before real money, rule
  12). Confidence 80 that showing both is right.
- **D?alarm-where** · The failure alarm for `daily-sim` is an added
  job in `daily-sim.yml`; the missed-run checks are an added job in
  `heartbeat.yml`. Alternative: one new workflow file
  (`workflow_run` and `schedule`). Rejected:
  `tests/test_cloud_loop_workflows.py` asserts that the only
  workflows beyond the five existing ones are the loop's three
  (`test_no_workflow_beyond_the_loops_three`) and that none has a
  schedule, a `workflow_run` trigger or names a protected branch;
  a fourth file would break the guard that keeps the build loop
  away from trading. An added job needs only the file's blob pin
  and the one test that pins `daily-sim.yml`'s jobs. Confidence 80.
- **D?alarm-age** · A missed-run issue opens when the newest record
  is older than 4 days and not when it is exactly 4 days old (the
  rule of 25.23). The daily-sim record is the newest commit time of
  the `daily-sim` branch; the loop's record is the date of the last
  line of `log/decisions.jsonl`, taken as the end of that day. A
  Friday line read on a Tuesday after a Monday holiday is 3.6 days:
  no issue. A loop or simulation that died on a Tuesday is noticed
  the next Monday, about 6 days after the missed run at worst. The
  issue title does not carry the number of days, so one issue is
  commented on each run instead of being renamed. Confidence 65.
  Worked case, with 25.23's cron kept at 14:17 UTC on weekdays
  (`17 14 * * 1-5`) and a limit of 4 days. The last record is a
  Monday decision line, read as Monday 23:59:59; the first missed
  run is Tuesday. Friday 14:17 is 3 days 14 h 17 min after it
  (Monday 23:59:59 plus 4 days is Friday 23:59:59, and 14:17 is
  9 h 43 min before that): 3.6 days, fresh. There is no check on
  Saturday or Sunday. The next Monday 14:17 is 7 days less 9 h 43
  min after it: 6.6 days, stale. The same case with a `daily-sim`
  commit on Monday 21:30 gives 3.7 days on Friday and 6.7 days on
  the next Monday. A last record on Tuesday is noticed the same
  Monday at 5.6 days, and one on Friday is noticed on Wednesday
  at 4.6 days, so Monday to the next Monday is the worst case.
- **D?alarm-verify-data** · `verify-data.yml` is not given an
  alarm: its only trigger is `workflow_dispatch`, so a failure is
  seen by the person who started it. Confidence 75; changes if the
  owner schedules it, and then it joins 31.3's job list.
- **D?digest-keep** · The loop keeps a digest, not the whole
  scorecard: one line a day in `log/scorecard.jsonl` on
  `paper-config`, with the numbers the scorecard already computed
  copied and nothing recomputed. Alternative: commit the scorecard
  file each day (its size is not measured here; it holds a change
  list and the AI trader's section, so it grows with the log). The
  digest is read in one pass and cannot disagree with the forward
  files; the whole file can be rebuilt from the decision record and
  the day's forward file only if the registry and the backtest file
  of that day are known. Confidence 70.
- **D?expected-form** · A prediction is an optional object on any
  decision line: `claim` (`beats_before` or `beats_benchmark`),
  `horizon_sessions` (1 to 252) and `confidence` (0 to 100). It is
  checked with the scorecard's own return rule and rounding
  (`docs/specs/loop-log.md`, "Since the change" and "`helped` and
  `beat_benchmark`"), so `met` and `missed` mean what `helped` and
  `beat_benchmark` already mean. Reason: a free-text expectation
  cannot be checked, and two claims cover what a daily decision can
  say (the new rule does better than the old; the rule in use does
  better than the benchmark). It gates nothing (ADR-0030, ADR-0036).
  Confidence 60; changes if the loop's agent writes the same claim
  every day (a reading in the weekly step would show it).
- **D?limbs-on-kept** · The bar's limb values are not copied onto a
  `kept` line. Spec 26's `log/bar-watch.jsonl` (26.12) holds them
  for every forward rule each day; a second copy on the decision
  line could disagree with it (the reasoning
  `docs/specs/loop-log.md` gives for not storing `set_on` twice),
  and `loop_log.check` refuses `evidence` on a `kept` line by
  design. Confidence 75.
- **D?readback-sections** · 26.26's readback gains three sections
  in one chunk (31.7): the predictions checked, the post-mortem by
  regime tag, and the kept digest's trend. It adds no new script.
  Confidence 70.

### Workflow and skill lines that change (owner merges)

- `.github/workflows/daily-sim.yml` (31.3): one added job `alert`,
  written in the file between `sim` and `persist` (YAML order is
  free; its `needs: [sim, persist]` fixes when it runs). `persist`
  stays the last job in the file, because the test hashes the text
  from `\n  persist:\n` to the end of the file
  (`tests/test_cloud_loop_workflows.py`, the `persist` slice), and
  a job written after it would change that hash. The `sim` and
  `persist` jobs, the workflow's permissions, its `on:` block and
  its secrets are not touched. The pin of the file in `EXISTING`
  and the test
  `test_daily_sim_gains_no_secret_no_permission_and_persist_is_as_it_was`
  change in the same pull request: the job set becomes
  `{sim, persist, alert}`, the new job is the only one with
  `issues: write`, and the only secret it names beyond the two
  Alpaca names is `GITHUB_TOKEN`. The `persist` hash in that test
  is not recomputed by 31.3: the slice it hashes is unchanged.
  (26.5 edits the persist step and moves that hash; that is 26.5's
  change.)
- `.github/workflows/heartbeat.yml` (31.4): one added job `watch`.
  The `check` job (25.23 edits it) is not touched. The file's pin
  in `EXISTING` and `test_workflow_permissions_and_gate` in
  `tests/test_alerts.py` change in the same pull request (the
  workflow's own permissions stay `contents: read`,
  `issues: write`).
- `.claude/skills/daily-loop/SKILL.md`: step 3 (31.2: the paper
  fill count and the last reconcile), step 7 (31.5: the digest
  command; 31.6: the prediction flags), step 8 (31.1: the `--now`
  sentence) and 26.26's weekly step (31.7). The file is not
  fenced; `tests/test_daily_loop_skill.py` pins each edit. Spec
  25, spec 26, chunk 20.3 and spec 33's 33.1 and 33.3 edit the same
  file and its pin test; whichever lands second rebases.

### Owner steps (not chunks)

- Merge the pull requests of 31.3 and 31.4 (workflow files).
- Review the `[needs-user-call]` rows of this spec in
  `plan/AUDIT.md`.
- Optional: set repository variable `PAPER_RUN_ACTIVE` as before.
  Nothing in this spec reads it.

### Later (not built by this spec)

- A dead-man's switch for the heartbeat itself: nothing notices if
  `heartbeat.yml` stops running. GitHub lists a scheduled
  workflow's runs; a later plot can add a check from outside
  GitHub if it matters.
- A check on the steps of the PC loop after step 7 (the AI
  trader's file, the dashboard link). The alarm sees only the
  decision line. A day with no AI file is a "hold" day by
  ADR-0034 and shows in the forward file's `ai_trader_note`.
- The agent spend ledger and scheduled audits: spec 34 (34.7 and
  34.8, held).
- The plan-motion stall row (`scripts/generators/motion.mjs`): a
  different signal (shipped chunks per week), not a scheduled run.
- Keeping the daily gap report (`sim_gap`): it can be rebuilt from
  the ledger and the day's forward file, and has no rows until
  fills exist; 26.7 changes how it prices a fill.
- Whether a mismatch should block the next order: the owner's
  (see D?reconcile-caller).

## Contracts

- Stored files still read: decision lines without `expected`,
  `reconcile` records without `fills`, the ledger, the trial
  registry, forward files, the scorecard (byte for byte, with or
  without the digest), `postmortem.json`.
- No chunk edits `config/limits.yaml`, `config/paper_rules.yaml`,
  `config/candidates.yaml`, `plan/AUDIT.md` or an ADR, or pushes
  `paper-config`, `paper-ledger` or `daily-sim`.
- No chunk places, cancels or modifies an order. The reconcile
  caller calls `broker.positions()` and `broker.cash()` and the
  ledger; a test gives it a trading client that fails on any other
  call.
- No test reads a holdout date or a real price file, calls the
  network, GitHub or a broker. `gh` is called only inside the
  workflow YAML, never by a test.
- `scripts/forward_sim.py --now` (a replay date used by many
  tests) is a different flag and is not changed.

## Acceptance

Each item names the rows it closes.

- **A1** `scripts/ai_decision.py` has no `--now` flag. A call
  that passes it exits 2 through the argument parser and writes
  nothing. A session that has opened is refused with the clock set
  after its open (a test patches the script's `_utcnow`); a session
  not yet open is written. (S6-A)
- **A2** Every case of the writer section of
  `tests/test_ai_trader.py` that passed `--now` is kept, setting
  the clock by patching `ad._utcnow` instead. The file still holds
  `written_at` at the whole second, exit 0, 10 and 2 as before and
  the six other flags. `write(...)` keeps `now` as an argument. The
  test that `--now` is malformed is replaced by one that it is an
  unknown flag. (S6-A)
- **A3** `docs/specs/ai-trader.md` (the flag table, the sentence
  on `written_at`, the exit-2 list), the module text of
  `scripts/ai_decision.py` and the daily-loop skill's step 8 say
  there is no `--now`; the skill's pin test expects exactly the six
  flags, all required, and no `--now` anywhere in the script text.
  (S6-A)
- **A4** `engine.reconcile.Report` has `fills`, the number of
  `fill` records the report was rebuilt from (after the `broker`
  filter), and the `reconcile` record's payload carries it. A
  record written before this chunk has no `fills`, and
  `scripts/alerts.py` and `engine/sim_gap.py` read it as they do
  today. (S5-D, TW-4)
- **A5** In `scripts/daily_paper_run.py`, after `refresh_pending`
  and before the day's orders are sized, a run that finds a
  `starting_cash` note in the ledger reads the broker's positions
  and cash, compares them with the ledger the way spec 24's 24.21
  leaves `reconcile` (a clean slice ledger against a $100,000
  account holding the same positions is `ok`; drift is reported),
  with cash tolerance $1.00 and the default quantity tolerance,
  appends one `reconcile` record and prints one line: `reconcile:
  ok, N paper fills` or `reconcile: MISMATCH <items>`. A mismatch
  changes no order and not the exit code. The trading client of the
  test fails on any call but the account, the positions and the
  order reads. (S5-D, TW-4)
- **A6** The first submit run whose ledger holds no `starting_cash`
  note and no `fill` record writes one note, 2000 USD, broker
  `alpaca_paper`, before it sends anything; a later run writes
  none. A ledger with a fill and no note gives a mismatch naming
  the missing starting cash, and no note is written. A dry run
  writes no note; with no note it prints `reconcile: not run, no
  starting cash yet` and writes no record. (S5-D, TW-4)
- **A7** The daily-loop skill's step 3 tells the loop to put on
  the day's page: the paper fills counted (`fill` lines whose
  `broker` is `alpaca_paper`) and the distinct orders among them,
  each shown against the 30 that ADR-0037 asks for (the page does
  not say which one the stage 3 gate reads: question 1), and the
  newest `reconcile`
  record: ok with its date and `fills`, a mismatch with its items,
  or "no reconcile yet". Fills after the newest ok record are
  named as not yet reconciled. With no fill it keeps today's "no
  paper fills yet". Words pinned by `tests/test_daily_loop_skill.py`;
  `docs/specs/reconcile.md`, `docs/specs/daily-run.md` and
  `docs/specs/alerts.md` say the caller exists. (S5-D, TW-4)
- **A8** `scripts/run_alarm.py failed --workflow <name> --jobs
  a=<result>,b=<result> --run-url <url> --title-out F --body-out F`
  writes an issue title and body and exits 0 when any job result is
  `failure` or `cancelled`; exits 10 and writes nothing when every
  result is `success` or `skipped`; exits 2 on any other word, a
  job or workflow name with characters outside letters, digits,
  `-` and `_`, or a missing flag. The title is `run alarm [ak-<8
  hex>]: <workflow> failed` (or `cancelled`), the key hashing the
  workflow and the word only, never a run id or a date, so a second
  run that fails the same way is found by the key. The body lists
  the job results and the run link, is scrubbed and bounded with
  `scripts/alerts.py`'s own `scrub`, and holds no secret-shaped
  text. (Loop 1 "Repeat", Loop 2 "failed scheduled run")
- **A9** `daily-sim.yml` has a job `alert` that needs `sim` and
  `persist`, runs `if: always()` when either result is `failure` or
  `cancelled`, holds `contents: read` and `issues: write` for that
  job only, names no secret but `GITHUB_TOKEN`, and opens an issue
  or adds a comment to the open issue with the same key, as
  `paper-run.yml`'s `alert` job does. The text of `sim` and
  `persist` and the `on:` block are as they were, and the job is
  written between `sim` and `persist` in the file, so the text
  from `\n  persist:\n` to the end of the file hashes as before.
  Checked by parsing the YAML and by that hash. (Loop 1 "Repeat",
  Loop 2 "failed scheduled run")
- **A10** `scripts/run_alarm.py stale --what <text> --last <time or
  date or empty> --now <time> --max-days 4 --title-out F --body-out
  F`: a last time within 4 days of now (4 days exactly included)
  exits 10 and writes nothing; older, or empty ("no record"), writes
  files and exits 0; a last time after now, or a time it cannot
  read, exits 2. A bare date is the end of that day, 23:59:59 UTC.
  The title is `run alarm [ak-<8 hex>]: no <what>` and holds no
  number of days; the body gives the last time, the age and the
  limit. (Loop 1 "Repeat", Loop 2 "missed scheduled run")
- **A11** `heartbeat.yml` has a job `watch`, not gated by
  `PAPER_RUN_ACTIVE`, that checks out the whole history, reads the
  newest commit time of the `daily-sim` branch and the date of the
  last line of `log/decisions.jsonl` on `paper-config`, runs
  `run_alarm.py stale` for each with `--max-days 4`, and opens or
  comments one issue for each that is stale. A branch or file that
  is not there is "no record"; a git command that fails for any
  other reason fails the job, it is never read as "no record". The
  `check` job's text is as it was. Checked by parsing the YAML and
  by running the job's two read commands against a throwaway
  repository with a fake `git` that exits 128. (Loop 1 "Repeat",
  Loop 2 "missed scheduled run")
- **A12** `scripts/loop_digest.py --scorecard F --out <log>/
  scorecard.jsonl --date D` appends one line, in the order and with
  the names of "The kept digest" (Contracts of its section in
  `docs/specs/loop-log.md`): `date`, `schema` (1), `forward_days`,
  `too_few_days`, the rule's label, the five totals, the luck
  fields it names, each baseline's `id`, `return`, `rule_return`
  and `ahead`, and the AI trader's `tracked` and `ahead`. Values
  are copied and nothing is recomputed; a `null` stays `null`. Exit
  0 written; exit 10 when the file already has that date (nothing
  written, the line is never replaced); exit 2 on a scorecard that
  is not valid JSON, has no `schema`, or a digest file whose last
  line is corrupt or has no final newline. (Loop 1 "Learn": the
  scorecard is deleted)
- **A13** The daily-loop skill's step 7 runs it once a day, after
  the scorecard's second run (with the first run's file when the
  second exited 2, as the page already does), commits
  `log/scorecard.jsonl` with `log/`, and says that "no scorecard
  today" leaves no line and that an older file is never kept as
  today's. Words pinned by `tests/test_daily_loop_skill.py`;
  `docs/specs/loop-log.md` has the section. (Loop 1 "Learn": the
  scorecard is deleted)
- **A14** A decision line may carry `expected`: an object with
  exactly `claim` (`beats_before` or `beats_benchmark`),
  `horizon_sessions` (an integer, 1 to 252) and `confidence` (an
  integer, 0 to 100). `loop_log.check` refuses any other shape, a
  `beats_before` on a `kept` line, a boolean for a number, and an
  unknown key inside it, by field name. `loop_decision.py` takes
  `--expect <claim> --expect-sessions N --expect-confidence P`, all
  three or none (otherwise exit 2, nothing written), and writes the
  object after the existing fields. A file of lines without it
  reads as before. (Loop 1 "Learn": no expected result)
- **A15** The daily-loop skill's step 7 tells the loop to pass the
  three flags on every line with its prediction for the next
  sessions, written before the result exists and never edited, and
  says it gates nothing: the evidence bar alone decides a change.
  Pinned by `tests/test_daily_loop_skill.py`; the line table and
  "Rules for one line" of `docs/specs/loop-log.md` say so. (Loop 1
  "Learn": no expected result)
- **A16** The weekly readback (26.26) has a section `expected`:
  for every decision with `expected`, from the forward file it is
  given, `met`, `missed`, `not yet` (fewer than `horizon_sessions`
  curve days after the base point) or `not known` (a rule without a
  curve, or `beats_benchmark` against a benchmark not known to hold
  dividends), using the scorecard's own base point and return
  rule. It reports the counts and, for every `missed`, the date,
  the claim and the confidence; no calibration figure under 10
  decisions with a verdict. Made-up files give the hand answers.
  (Loop 1 "Learn": no expected result)
- **A17** The readback has a section `postmortem` (the rule in
  use's worst days and drawdown episodes counted by regime tag, the
  deepest episode with its depth, sessions down and trough tag, and
  today's tag) and a section `digest` (the first and last of the
  last 20 digest lines: forward days, rules tried,
  `months_needed`, `gap_per_year`, and how many lines are missing
  against the decision log's dates). A missing file gives a `null`
  with a note, as A60 of spec 26 says. The weekly step puts three
  lines on the page and files nothing by itself. (Loop 1 "Learn":
  no reader for the post-mortem)

## Open questions

1. **Which count does the stage 3 gate read?** ADR-0037 point 1
   asks for "at least 30 paper fills" (`CHARTER.md` s5 stage 3).
   The ledger can hold one `fill` record for each partial fill of
   an order, so 30 fill records can be fewer than 30 orders. The
   loop's page shows both counts (31.2); the gate reads one.
   - (a) Fill records of broker `alpaca_paper`: each partial fill
     counts.
   - (b) Distinct orders with at least one such fill.
   - (c) Both must reach 30.
   - No favourite: it sets how much paper evidence stands before
     real money (rule 12). Default taken: none. 31.2 shows both
     and builds no gate, so it waits for no answer.

The one decision that would touch a limit-like rule (whether a
reconcile mismatch should block the next order) is not built and
not asked: nothing in the charter or an ADR calls for it today, and
D?reconcile-caller says what would change that. Every other
engineering choice above is decided and queued as a
`[needs-user-call]` row.

Question 5 of spec 24 (S6-A) is answered by the owner on
2026-12-09: remove `--now` (chunk 31.1).

## Conflicts and ordering

Specs 20 to 29 are in the plan; cross-spec needs are in each
chunk's `needs`.

- **Spec 24.** 31.2 needs 24.21 (`reconcile` compares the slice
  ledger with the broker with no false $98,000 gap; it needs 24.6,
  which builds the slice measure and the `daily_paper_run.py` note)
  and 27.10 (a NaN from the broker is a difference, never a match:
  without it a broken broker reply would read as `ok` and the new
  alarm would be silent). 24's "Later" line "A caller for
  `engine/reconcile.py` (S5-D)" is taken by 31.2; the pending file
  rewrites that line of spec 24 to say so. ADR-0046 (Proposed) changes what the limits
  measure, not what `reconcile` compares: 31.2 does not wait for
  it. 24.2, 24.9 and 25.24 edit `scripts/daily_paper_run.py` near
  the same lines; 24.21 needs 24.6, which needs 24.2 and so 24.1,
  so those are done before 31.2; 31.2 rebases on 24.9 and 25.24
  if they land first.
- **Spec 25.** 31.3 copies the pattern of 25.20 (the `alert` job's
  issue step and key) and edits no line of `paper-run.yml` or
  `scripts/alerts.py`. 31.4 needs 25.23 (it edits the same
  `heartbeat.yml` and recomputes its pin). 31.6 edits
  `scripts/loop_decision.py` (which 25.1, 25.2 and 25.9 edit) and
  `engine/loop_log.py` (which 24.3 edits); 31.6 needs 26.21 so that the loop runs
  its scripts from a fresh `origin/main`: a PC checkout older than
  31.6 would read a line with `expected` as "unknown fields" and
  stop the day.
- **Spec 26.** 26.15 adds the "first session after now" check to
  `ai_decision.write` and says it "does not touch `--now`". 31.1
  removes the flag: after both, the only clock is the machine's.
  31.1 needs nothing; if 26.15 lands first, 31.1 changes 26.15's
  new tests to patch the clock too. 26.5 and 26.6 edit `daily-sim.yml`
  (26.5 edits the persist step and so moves the persist hash); 31.3
  adds one job between `sim` and `persist`, which leaves that hash
  alone; whichever lands second recomputes the file's pin.
  26.12 holds the limb values (D?limbs-on-kept). 26.26 is the
  reader 31.7 extends: 31.7 needs 26.26.
- **Spec 23.** 23.6 proves `reconcile` with two symbols; the
  caller of 31.2 is per symbol already and needs no change.
- **Spec 20, 21, 22.** No overlap: no forward-file field, bar
  threshold or rule dial is touched.
- **Siblings (30 and 32 to 34).** 34's 34.7 and 34.8 (held) would
  add runs of their own; the alarms here do not cover them. 33
  changes the simulator's costs and grid; its 33.1 (the gap-report
  paragraph) and 33.3 (one cost-model line) edit the daily-loop
  skill and its pin test on other lines than these chunks.
- **Within this spec.** 31.1 first in order. 31.1, 31.2, 31.5 and
  31.6 each edit the skill and `tests/test_daily_loop_skill.py`
  (no code in common); the second to land rebases. 31.4 needs
  31.3 (the script). 31.7 needs 31.5 and 31.6.

## Fit with the rest of the plan

- **31.1:** ADR-0034 point 2 (code refuses a file dated for a
  session that has opened), ADR-0012 (no news: unchanged), spec 12
  as built (`docs/specs/ai-trader.md`). Resolves question 5 of
  spec 24 and the S6-A row of its tier 1 table. Pairs with 26.15.
- **31.2:** ADR-0013 (the broker statement reconciles with the
  log), ADR-0037 (stage 3: 30 paper fills), ADR-0024 (the virtual
  $2,000), ADR-0022 T7 (one issue per alert), ADR-0038 (limits
  untouched), `CHARTER.md` s5 stage 3. Builds on 24.6, 24.21 and
  27.10. Takes the "Later" item of specs 24 and 26. Nothing in 24 to
  29 builds a caller; spec 23's text says it is not changed there.
- **31.3, 31.4:** ADR-0022 T7, ADR-0023 T12 (a checker opens an
  issue when an expected run did not happen), `CHARTER.md` s3
  (free only) and s6 "Missed runs", ADR-0032 point 4 (workflows are
  the owner's), ADR-0030 (the loop runs daily). They extend 25.20
  and 25.23 to the runs those chunks leave out.
- **31.5 to 31.7:** ADR-0030 (the loop learns from its results),
  ADR-0036 (the bar is not touched: a prediction gates nothing),
  ADR-0037 (the same fill record), spec 18 (the post-mortem, 18.12;
  the scorecard, 08.2), 26.12 and 26.26.
- **What changes elsewhere if this is built:** spec 24 and spec 26
  each keep a "Later" line for a reconcile caller that 31.2 now
  covers; spec 26's decision 4 says "TW-4 is not a chunk" (this
  spec is the chunk). This plot's pending file rewrites those
  lines (and spec 24's S6-A lines) through `## Edit` blocks; the
  specs themselves are not edited here. `docs/specs/alerts.md` loses "a failure
  inside `persist-ledger`" only through 25.20, not here.
  `docs/specs/daily-run.md` "Not covered" ("notification on
  failure") is shortened by 25.20 and 31.3.

## Finding to chunk

Every item of the brief and every row it names.

| Source item | Where | Chunk |
|---|---|---|
| S6-A (tier 1): `--now` lets a decision be dated after the fact | audit; spec 24 question 5, answered 2026-12-09 | 31.1 |
| S5-D and TW-4: `reconcile` has no caller | audit; spec 24 and 26 "Later" | 31.2 (needs 24.21, 27.10) |
| Stage 3 fill count has nothing behind it | `CHARTER.md` s5; ADR-0037 | 31.2 (the page line, A7; which count the gate reads: question 1) |
| `daily-sim` failure raises no alarm | analysis, Loop 1 "Repeat"; `daily-run.md` "Not covered" | 31.3 |
| A day `daily-sim` did not run | same; heartbeat is the paper run's only check | 31.4 |
| A day the PC loop did not run | analysis, Loop 1 "Repeat" | 31.4 |
| `verify-data` failure | analysis, Loop 2 | Not chunked: `workflow_dispatch` is its only trigger; the person who starts a run is watching it (D?alarm-verify-data) |
| The paper run's own failure alarm | `daily-run.md` "Not covered" | Not chunked: 25.20 and 25.23 |
| Limb values on `kept` lines | analysis, Loop 1 "Learn" | Not chunked: 26.12 writes them for every forward rule to `log/bar-watch.jsonl` (D?limbs-on-kept) |
| The scorecard is deleted each run | same | 31.5 |
| The gap report is deleted each run | same | Not chunked: rebuilt from the ledger and the day's forward file; no rows until fills exist; 26.7 changes its pricing |
| No expected result in a decision | same | 31.6 (write), 31.7 (check) |
| The scorecard scores only `changed` lines, so none yet | same | 31.6 and 31.7: a prediction may sit on a `kept` line and is checked by 31.7 |
| `postmortem.json` has no reader | same | 31.7 (26.26 reads the file but reports nothing from it) |
| A check on the loop's steps after step 7 | analysis | Not chunked: Later, above |
| A dead-man's switch for the heartbeat | analysis | Not chunked: Later, above |
| Spend ledger and scheduled audits | analysis, Loop 2 | Not chunked: spec 34 (34.7 and 34.8, held) |

## Chunks
Measure: 17 open · 0 closed · next A18

- [ ] **31.1** The AI decision script has no `--now`, so a decision for a session that has opened cannot be written · S · closes A1, A2, A3 · needs —
  - Finding S6-A (tier 1). The owner's answer to spec 24's
    question 5, 2026-12-09. D?spec31-lanes.
  - Edits `scripts/ai_decision.py` (the flag, its use in `main`,
    the module text), `tests/test_ai_trader.py` (the `run` helper
    sets the clock with `unittest.mock.patch.object(ad, "_utcnow",
    ...)` instead of passing `--now`; the cases at the lines that
    pass `now=` keep their names and figures; the malformed-`now`
    case becomes an unknown-flag case; `--now` joins the list of
    flags that do not exist),
    `tests/test_daily_loop_skill.py`
    (`test_a3_ai_trader_command_passes_every_required_flag_the_script_has_and_never_now`:
    the flag set is the six required ones),
    `.claude/skills/daily-loop/SKILL.md` step 8 ("Never pass
    `--now`" becomes "There is no `--now` flag: the script stamps
    the time itself"), `docs/specs/ai-trader.md` (lines naming
    `--now`: the `written_at` sentence, the usage line, the flag
    table, the exit-2 list).
  - Every place that passes `--now` to this script, found by
    `grep -rn -e "--now"` on 2026-12-09: the writer helper
    `run` of `tests/test_ai_trader.py` and every case that calls
    it with `now=` or with `now=None`, the skill pin test above, the spec's flag table, and
    the audit proofs under
    `docs/experiments/analysis-engine-audit-2026-12-08/proofs/`
    (`p3-sonnet/t4.py`, `refute/S6-A/t.py` and others: reference
    material, left as they are; they will print the refusal). No
    workflow, no other script and no skill other than the daily
    loop's calls it. The many `--now` arguments of
    `scripts/forward_sim.py`, `scripts/plan/support.mjs` and
    `scripts/cloud/cadence.mjs` are other tools' flags and are
    not touched.
  - Fails first: a test that `ad.main([... "--now", X])` exits 2
    with nothing written (today it writes the file); the S6-A proof
    case as a test (session 2026-12-07, clock patched to
    2026-12-08 12:00 UTC: refused; today `--now 2026-12-07T09:00:00Z`
    writes it); a source test that `"--now"` is not in the script.
  - With 26.15 (after it or before it): 26.15's "first session
    after now" check and this removal together leave no way to
    choose `now`. If 26.15 lands first its new cases pass `now=`
    through the same helper, so this chunk converts them.
- [ ] **31.2** The paper run compares its ledger with the broker every run, records the result, and the daily page shows the paper fills and the distinct orders, each beside the 30 stage 3 needs · M · closes A4, A5, A6, A7 · needs 24.21, 27.10
  - Findings S5-D, TW-4. D?reconcile-caller, D?reconcile-start,
    D?reconcile-tolerance, D?fill-count. Report only.
  - Edits `engine/reconcile.py` (`Report.fills`, `to_payload`),
    `scripts/daily_paper_run.py` (the call after
    `refresh_pending`, the starting-cash note, the printed line),
    `tests/test_reconcile.py`, `tests/test_daily_paper_run.py`,
    `tests/test_alerts.py` (a `reconcile` record with and without
    `fills` builds the same alert), `.claude/skills/daily-loop/SKILL.md`
    step 3 with its pin in `tests/test_daily_loop_skill.py`,
    `docs/specs/reconcile.md` ("Not covered: scheduling" now says
    where it runs), `docs/specs/daily-run.md`, `docs/specs/alerts.md`.
  - A dry run's `reconcile` record is a report, not a safety note:
    25.24's read-only rule for dry runs covers safety notes only
    (dry runs already write a `decision` record,
    `docs/specs/daily-run.md`). A6 still holds: a dry run writes no
    starting-cash note.
  - The page shows both counts of D?fill-count and gates nothing;
    question 1 asks which one the stage 3 gate reads, and 31.2
    does not wait for the answer.
  - Uses `reconcile` as 24.21 and 27.10 leave it; adds no
    comparison rule of its own. The test copies 24.21's case: a
    ledger with two SPY fills at the slice's cash against a fake
    broker with $100,000 and the same two shares is `ok`; one share
    less at the broker is a mismatch naming `position:SPY`.
  - Hand figures for A5, in terms of the difference the tolerance
    reads (the builder fixes the slice cash by 24.21's own
    definition and writes the working in a comment): starting note
    2000, buy 2 SPY at 100 with no fee, tolerance 1.00; a broker
    cash $0.50 away from the slice's expected cash is `ok`, $1.50
    away is a mismatch of 1.50 on `cash`.
  - The fake trading client in the new tests raises on any call
    other than the ones `refresh_pending`, `positions`, `cash` and
    `equity` already use. A mismatch leaves the exit code 0 and the
    orders of the run as they were; `paper-run.yml`'s `alert` job
    raises the issue through the existing `reconcile-mismatch` kind
    (no workflow edit).
  - Fails first: no `reconcile` record is written by a run today
    (`kinds` after a fake run has none); `Report` has no `fills`;
    the skill's step 3 has no "reconcile" word.
  - Rebases on 24.9 and 25.24 if they land first (same function).
- [ ] **31.3** A failed or cancelled `daily-sim` run opens one issue, and the same failure the next day adds a comment · M · closes A8, A9 · needs —
  - Findings of Loop 1 "Repeat" and Loop 2 (`daily-sim`).
    D?alarm-where. Copies the pattern of 25.20; the owner merges
    `.github/workflows/daily-sim.yml` (fenced, ADR-0032 point 4).
  - New `scripts/run_alarm.py` (the `failed` command; it imports
    `scrub` from `scripts/alerts.py` and has no other dependency),
    `tests/test_run_alarm.py`; edits `.github/workflows/daily-sim.yml`
    (one added job `alert`: `needs: [sim, persist]`, `if: always()
    && (contains(needs.*.result, 'failure') ||
    contains(needs.*.result, 'cancelled'))`, job permissions
    `contents: read` and `issues: write`, steps: checkout, the
    script with `--jobs "sim=${{ needs.sim.result }},persist=${{ needs.persist.result }}"`,
    then the same `gh issue list --search "<key> in:title"` and
    `gh issue create` or `gh issue comment` steps as
    `paper-run.yml`), the pin of the file and
    `test_daily_sim_gains_no_secret_no_permission_and_persist_is_as_it_was`
    in `tests/test_cloud_loop_workflows.py`,
    `docs/specs/alerts.md` (a section "Other scheduled runs"),
    `docs/specs/daily-run.md` ("Not covered" loses "notification on
    failure" for `daily-sim`).
  - Fails first: the script does not exist; the workflow has no
    `alert` job (the job-set test reads `{sim, persist}`). Hand
    cases for A8: `sim=failure,persist=skipped` gives files and exit
    0; `sim=success,persist=success` exit 10; `sim=success,persist=cancelled`
    files, title ending `cancelled`; `sim=oops` exit 2; the same
    `daily-sim` failure on two days gives one key.
  - A run with the Alpaca secrets missing ends green and raises
    nothing here; 31.4's age check sees it within a week.
  - The job is written between `sim` and `persist` in the file, so
    the slice the test hashes (from `\n  persist:\n` to the end of
    the file) is unchanged and 31.3 does not recompute that hash;
    the job-set assertion, the permissions assertion and the file's
    pin do change.
- [ ] **31.4** A day the daily simulation or the PC loop did not run raises an issue within a week · M · closes A10, A11 · needs 25.23, 31.3
  - Findings of Loop 1 "Repeat" (the PC loop) and the missed
    `daily-sim`. D?alarm-where, D?alarm-age. The owner merges
    `.github/workflows/heartbeat.yml` (fenced).
  - Edits `scripts/run_alarm.py` (the `stale` command),
    `tests/test_run_alarm.py`, `.github/workflows/heartbeat.yml`
    (one added job `watch`; no `PAPER_RUN_ACTIVE` gate; checkout
    with `fetch-depth: 0`; each read command ends in a test of its
    own exit code: `git rev-parse --verify --quiet origin/<branch>`
    exit 1 is "no record", any other non-zero exit fails the job red
    as 25.19 does for `ls-remote`), the file's pin in
    `tests/test_cloud_loop_workflows.py`,
    `test_workflow_permissions_and_gate` in `tests/test_alerts.py`,
    `docs/specs/alerts.md` ("Heartbeat").
  - Hand figures for A10 (limit 4 days): last `2026-12-04T21:30:00Z`
    at now `2026-12-08T14:47:00Z` is 3.7 days, fresh (exit 10); last
    `2026-12-03T21:30:00Z` is 4.7 days, stale (exit 0); last
    `2026-12-04T14:47:00Z` is exactly 4 days, fresh; the bare date
    `2026-12-04` is read as `2026-12-04T23:59:59Z` (3.6 days, fresh)
    and `2026-12-03` is 4.6 days, stale; a last time after now exits
    2.
  - Fails first: the script has no `stale` command; the heartbeat
    has one job.
  - Reads the same two records the loop writes (the `daily-sim`
    branch's newest commit time; the date of the last line of
    `log/decisions.jsonl`, read with `git show`, the date taken from
    the JSON, not by `loop_log`, so a corrupt older line does not
    hide a stale one). It writes nothing to either branch.
- [ ] **31.5** The loop keeps one digest line of its scorecard each day · S · closes A12, A13 · needs —
  - Finding of Loop 1 "Learn" (the scorecard is deleted at the
    end of each run). D?digest-keep.
  - New `scripts/loop_digest.py`, `tests/test_loop_digest.py`;
    edits `.claude/skills/daily-loop/SKILL.md` step 7 (the command,
    and `log/scorecard.jsonl` in the commit list; pin in
    `tests/test_daily_loop_skill.py`), `docs/specs/loop-log.md` (a
    section "The kept digest": the line, the fields, the exit
    codes, what is never kept).
  - The line: `date`, `schema` (1), `forward_days`, `too_few_days`,
    `rule` (the label), `totals` (`decisions`, `kept`,
    `changes_made`, `changes_scored`, `changes_helped`), `luck`
    (`rules_tried`, `forward_return`, `forward_return_per_year`,
    `backtest_return_per_year`, `gap_per_year`, `verdict`,
    `t_statistic`, `critical_value`, `months_needed`,
    `months_needed_floor`), `baselines` (a list of `id`, `return`,
    `rule_return`, `ahead`), `ai_trader` (`tracked`, `ahead`). Every
    value is copied from the scorecard's sections of the same
    names; a missing section or key reads `null`.
  - Fails first: the script does not exist; the skill's step 7 has
    no `scorecard.jsonl`. A made-up scorecard (the spec's example
    file) gives the hand line; a second run with the same date exits
    10 with the file's bytes unchanged; a scorecard with `schema`
    missing exits 2.
  - A day with "no scorecard today" leaves no line; the readback
    (31.7) counts the missing days.
- [ ] **31.6** Each decision line can carry the loop's prediction, written before the result exists · M · closes A14, A15 · needs 26.21
  - Finding of Loop 1 "Learn" (no expected result). D?expected-form.
    The field gates nothing (ADR-0036).
  - Edits `engine/loop_log.py` (`OPTIONAL`, `check`, `append`),
    `scripts/loop_decision.py` (the three flags and the line),
    `tests/test_loop_log.py`, `tests/test_loop_decision.py`,
    `.claude/skills/daily-loop/SKILL.md` step 7 (pin in
    `tests/test_daily_loop_skill.py`, which already checks that
    every flag the skill passes exists in the scripts),
    `docs/specs/loop-log.md` ("The line": a second optional field;
    "Rules for one line"; "Writing a line"; the flag table).
  - Fails first: `check` refuses `expected` as an unknown field
    today. Cases: a `kept` line with `beats_benchmark`, 20 sessions,
    confidence 40 is accepted; a `changed` line with `beats_before`
    is accepted; `beats_before` on a `kept` line, `horizon_sessions`
    0 or 253 or `True` or `20.0`, `confidence` 101 or -1, a missing
    or extra key, and `expected` that is not an object are each
    refused with the field named; the script with only two of the
    three flags exits 2 and writes nothing; the line with the flags
    reads back through `loop_log.read` and a file without them
    reads as before.
  - Needs 26.21 so that a PC checkout older than this chunk never
    reads a line it does not know (see Conflicts).
- [ ] **31.7** The weekly readback checks each prediction when its horizon is reached and reports the post-mortem and the kept digest · M · closes A16, A17 · needs 26.26, 31.5, 31.6
  - Findings of Loop 1 "Learn" (no expected result; no reader for
    the post-mortem). D?readback-sections. Reports only.
  - Edits `scripts/loop_readback.py` (26.26's script: three
    sections and a `--forward` input), `tests/test_loop_readback.py`,
    `.claude/skills/daily-loop/SKILL.md` (26.26's weekly step: the
    three-line summary names the three sections; pin in
    `tests/test_daily_loop_skill.py`), `docs/specs/loop-log.md`.
  - The check imports the scorecard's own base-point and return
    functions from `scripts/loop_scorecard.py` and defines none of
    its own: a test that a `met` agrees with `helped` /
    `beat_benchmark` of the scorecard on the same files.
  - Hand case for A16: a decision dated 2026-12-04 (a trading day)
    with `beats_before` and 3 sessions. Made-up forward file, closes
    on 2026-12-04, 12-07, 12-08, 12-09: new rule 100, 101, 102, 103
    (+0.03 on the base); old rule 100, 99, 99, 98 (-0.02);
    benchmark 100, 100, 101, 101 (+0.01). `beats_before` reads
    `met`; the same decision with `beats_benchmark` reads `met`; with
    4 sessions it reads `not yet` (3 curve days after the base); a
    forward file without the old rule's curve reads `not known` for
    `beats_before`. The builder writes the working in a comment.
  - Fails first: the readback has no `expected`, `postmortem` or
    `digest` key (26.26's output as built); the seeded files of A16
    and A17 give the hand answers.
