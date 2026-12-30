# 45 — A daily retro for each track logs its mistakes by code, so a repeat can be seen and acted on

> Each night a script reads the day's records of the four
> paper tracks and lists the mistakes a record can prove. A
> scheduled reviewer session that is not the trader adds its
> opinion on the calls. Every row has a code from a fixed
> list. A code that repeats goes to the weekly review as a
> suggestion. The retro reads only. It changes no rule, limit,
> config or skill.

## Why

The owner asked on 2026-12-28 for "a scheduled 'retro' for
each of the traders for the day", with "mistakes to be logged
so we can make adjustments if need be", and to "align on the
definition of a mistake". The answers are in
`docs/interview/round-20.md` and ADR-0072 (Proposed).

Checked in the code on 2026-12-30:

- **The raw records exist.** The stock, crypto and options
  tracks each write `results/<track>/analytics/DATE.json`
  (trades, passed-over candidates with a hypothetical result,
  logged departures, what could not be worked out), a call
  log (`calls/`), a candidates file, a stamp and a trace
  (plan 40). The folders are `results/daytrade/`,
  `results/cryptotrade/` and `results/spreadtrade/`.
- **A departure has no code.** It is `time`, `step`, `did`,
  `why` in free text, so two days cannot be counted together.
- **No file looks at one day.** The weekly review (plan 38,
  ADR-0059) writes a retro for a week. The session notes have
  a failures section in two tracks and none in the third.
- **No definition, no list of mistake codes, no mistake log,
  no count of repeats** is in the repo.
- **System failures are mixed in.** The day file's `missing`
  list, a call's exit code and a note's failures section hold
  both a trader's skipped step and a script's crash.

## Design

**The smallest version first.** A prompt-only nightly task
that reads the day files would give a retro with no fixed
facts: two runs could list different breaches. So the facts
come from a script and only the opinions from a session, as
the weekly review does (ADR-0059 item 1).

**Three kinds of row, never added together** (ADR-0072
item 1):

| Kind | What it is | Found by | Marked |
|---|---|---|---|
| `process` | a rule broken, or a step or a rule-required action skipped | the script; the reviewer only with a cited record | a fact |
| `judgment` | a rule-following call the reviewer finds poor on what was known then | the reviewer | `opinion: true`, a 0 to 100 confidence |
| `missed` | a passed-over candidate whose hypothetical record ends at its target | the script | `hypothetical: true` |

**The codes** are a fixed list in `engine/retro_shapes.py`.
A code enters the list only with a detector or a reviewer
rule, one fixture it flags and one clean fixture it does not.

- Process: `hard_limit_breach` (gross), `not_flat_at_close`
  (gross), `unlogged_departure`, `order_refused`,
  `record_skipped`, `other`.
  - `hard_limit_breach`: the ledger shows a fill or a state
    past a hard limit of the pot's config.
  - `not_flat_at_close`: a position open past the track's
    flat-by time, or a spread held past its due-by date.
  - `unlogged_departure`: a call the skill requires is absent
    from the call log and no departure names its step (the
    script, from a list of required calls in
    `config/retro.yaml`); or the reviewer cites a skill step
    and the record that shows it was not followed.
  - `order_refused`: the trader's own order script refused an
    order for a rule or a limit. A refusal for the broker's or
    the market's state is an operations row.
  - `record_skipped`: a record the skill tells the trader to
    write by hand is missing (a decision file, a candidates
    line for a taken trade, a section of the session note).
- Judgment: `entry_weak`, `entry_chased`, `size_poor`,
  `exit_poor`, `signal_ignored`, `departure_reason_weak`,
  `rule_call_weak` (the ETF loop's keep-or-change call),
  `other`.
- Missed: `passed_over_winner`, with the skip reason or the
  refusal code as its `reason`.

`other` needs words. A repeating `other` is the sign a code
is missing.

**Severity** is `gross` for a hard-limit breach or a line of
the track's gross-failure list (ADR-0062 item 6, `CHARTER.md`
s5 stage 3), `normal` otherwise.

**Two parts.**

1. `scripts/daily_retro.py facts --track T --date D` reads
   the track's own records, read only, and writes
   `results/<T>/retro/D.json` (the process rows, the missed
   rows, a `to_judge` list, the passed-over table) and
   `results/<T>/ops/D.json` (the operations rows). Run twice
   on the same records it writes the same bytes.
2. A skill, `.claude/skills/daily-retro/SKILL.md`, run by a
   scheduled Claude session of its own: run `facts` for each
   track, read each `to_judge` item beside the records it
   points to, write the judgment rows to a scratch file, and
   hand it to `scripts/daily_retro.py merge`, which checks it
   and writes it into the day file. Then one pull request
   with the day's files.

**What the reviewer may and may not do.** It writes judgment
rows, and process rows of the two reviewer-found sorts
(`unlogged_departure`, `other`). `merge` refuses:

- a row whose code or kind is not in the list;
- a row that changes or removes a row the script wrote;
- an evidence pointer that does not resolve to a file and a
  key or a line of the day's records;
- a judgment row with no pointer into a record made at the
  time of the call (the decision file, the candidates line, a
  helper's answer). The result may be cited beside it, never
  alone: a judgment is about what was known then;
- words holding a number the day's records do not
  (`scripts/build_weekly_dashboard.py`'s number rule, reused).

An empty judgment list is a valid answer. A day with no
reviewer run keeps its facts and says `reviewed: false`.

**Missed winners stay hypothetical** (ADR-0072 item 8, plan
40). A missed row carries `result_r` and no dollars. Beside
the rows the day file holds, for each reason, how many
passed-over candidates ended at their target, at their stop,
otherwise, or with no result. The count of winners is never
shown without that table. No gate, loop, registry, ledger or
weekly total adds a missed row to a result.

**The trade's result, not the mistake's cost.** A process or
judgment row tied to a trade (`client_order_id`) carries that
trade's result in dollars and R, copied from the track's
records under the name `trade_result`. Nothing in the data
can say what the mistake itself cost, so no field claims to.

**Operations rows** (ADR-0072 item 5) go to
`results/<T>/ops/D.json` and nowhere else: `script_failed` (a
call log line with a failing exit), `record_missing` (a
script-written record absent), `session_missed` (a session
due and no stamp), `broker_refused`, `stale_data`, `other`.
The reviewer may add an `other` row from a note's failures
section, with its pointer. No operations row is counted in a
retro file, a repeat or a trader's figures. The cockpit's own
checks are not read: the cockpit keeps no record of them
(open question 4).

**The ETF loop** makes one keep-or-change call a day. Its
facts come from `paper-config:log/decisions.jsonl` and
`paper-ledger:ledger.jsonl`, read with `git show
origin/<branch>:<path>`: a decision line for the day, a rule
change only through the loop's fence
(`docs/specs/loop-fence.md`), a paper run for the day. It has
no skip log, so it has no missed rows. Its `to_judge` list is
the day's call with its logged reason. Its files are
`results/etf/retro/` and `results/etf/ops/`.

**Repeats** (ADR-0072 item 6). `merge` counts, for each
track, kind, code and (for missed rows) reason, the session
days with at least one row among the track's last
`window_sessions` day files (20). At `repeat_days` (3) or
more it writes a `repeats` entry in the day file: the key,
the days, the first and last date. Several rows of one code
on one day are one day. Both numbers are in
`config/retro.yaml`.

**The weekly review reads the retro files** (plan 38's
script and page): counts for each code by week and by track,
the three kinds in three separate blocks, and every repeat in
force. Each repeat is a candidate suggestion. ADR-0059's cap
of 5 stays: the weekly session takes a repeat into its 5 or
writes one line saying why not.

**The day's note.** `merge` also writes
`results/<T>/retro/D.md` from the day file alone: the rows by
kind, the passed-over table, the repeats. The same bytes on a
second run. Few words.

**The schedule.** One Claude task a day, `Daily retro
(Paper)`, cron `23 2 * * *` UTC: after the crypto flatten
(23:52 UTC), the ETF loop (00:30 UTC) and the paper run
(01:15 UTC). It reviews, for each track, every session date
that has records and no reviewed retro file, oldest first, at
most `lookback_days` (3) back, so a late pull request or a
missed night is caught up. A track with no session that day
gets no file. Its usage counts under ADR-0009.

**Stop condition** (Claude's draft; the owner may change
it): the task is switched off if its usage crowds the trading
sessions under ADR-0009, and the script's facts go on without
the reviewer.

**Decisions made upfront (do not ask).**

- The script lives apart: no trading script, loop script or
  engine module imports it, it imports no module that writes
  a ledger, and it writes only under `results/<T>/retro/` and
  `results/<T>/ops/`. A test pins all three.
- Each track's retro reads only that track's records and
  writes only that track's folders (ADR-0048 item 4).
- It reads a branch with `git show origin/<branch>:<path>`
  after a fetch; it never checks one out and never pushes
  one.
- The holdout (2024-12-03 to 2026-12-02) is not read: paper
  records start after it. A test refuses a `--date` inside
  it.
- The day's files land by a pull request from the session's
  own branch, never a push to `main`.
- The reviewer is never a trading session: no trader skill
  names `daily_retro.py`, and a test pins that.
- The retro session reads no key and calls no broker tool.
  Everything it needs is in the repo.
- The scheduled task is created only after the owner accepts
  ADR-0072 and has seen one day run by hand (45.11).

## Contracts

`results/<T>/retro/DATE.json`: `schema`, `track`, `date`,
`reviewed`, `rows`, `to_judge`, `passed_over_by_reason`,
`repeats`, `sources` (each record read, with its branch, path
and last commit), `stamp` (`engine/runstamp.py`). No time of
the run inside, so a re-run is byte-identical.

A row: `kind`, `code`, `severity`, `found_by` (`script` or
`reviewer`), `evidence` (a list of `{file, at}`), `words`
(required for `other` and for every judgment row), and where
they apply `trade`, `trade_result` (`usd`, `r`), `reason`,
`result_r`, `hypothetical`, `opinion`, `confidence`.

`results/<T>/ops/DATE.json`: `schema`, `track`, `date`,
`rows` (`code`, `found_by`, `evidence`, `words`), `sources`.

`config/retro.yaml`: `repeat_days`, `window_sessions`,
`lookback_days`, the tracks, and for each track the calls its
skill requires.

## Acceptance

- **A1** The row shapes, the three code lists and
  `config/retro.yaml` exist; the validator refuses an unknown
  kind or code, a missed row that is not `hypothetical`, a
  judgment row that is not `opinion`, and an `other` with no
  words. An entry in `docs/experiments/` records the retro.
- **A2** `scripts/daily_retro.py facts` writes the stock day
  trader's day file from fixture records: one planted fixture
  for each script-found process code is flagged with its
  code, a clean day gives zero rows, and a second run writes
  the same bytes.
- **A3** A missing or unreadable record gives that track
  `no_record` with a reason, writes no rows for it and leaves
  the other tracks whole.
- **A4** A passed-over candidate is a missed row only when its
  hypothetical record ends at its target; the row holds R and
  no dollars; the day file holds the table by reason; and a
  test shows no gate, loop, registry, ledger or weekly total
  adds a missed row to a result.
- **A5** The crypto and the options tracks get the same day
  file from their own records, with a spread held past its
  due-by date flagged.
- **A6** The ETF loop gets its day file from the decisions
  log and the paper ledger read off their branches: its
  process rows, its one `to_judge` call, no missed rows.
- **A7** Operations rows are written only to
  `results/<T>/ops/`; a test shows a failing script call, a
  missing script-written record and a missed session each
  give one, and that none is counted in a retro file or a
  repeat.
- **A8** `merge` writes valid reviewer rows into the day file
  and refuses, each with a test: an unknown code or kind, a
  changed or removed script row, a pointer that does not
  resolve, a judgment row with no decision-time pointer, and
  words with a number the day's records do not hold.
- **A9** A code on 3 of the last 20 session days gives a
  `repeats` entry and on 2 gives none; several rows on one
  day count once; both numbers come from `config/retro.yaml`.
- **A10** The day's note is built from the day file alone and
  is the same bytes on a second run.
- **A11** A test shows the script writes nothing outside the
  two folders of its track, imports no ledger-writing module,
  is imported by no trading, loop or engine file, and refuses
  a date inside the holdout.
- **A12** The skill names every command it may run, says it
  changes no rule, limit, config, skill or scheduled task,
  sends no order and reads no key, and that it is not a
  trading session; a test pins those lines and that no trader
  skill names the script.
- **A13** `scripts/session_pr_check.py` knows the retro pull
  request's files, so an incomplete one does not auto-merge
  (ADR-0071).
- **A14** The weekly file and page hold, for each track, the
  counts for each code in three separate blocks and every
  repeat in force; the week's note takes each repeat into its
  suggestions or says why not.
- **A15** One day is run by hand for all four tracks and
  shown to the owner, with the reviewer run twice on that day
  and the share of judgment rows the two runs agree on
  written in the experiment entry; then a scheduled task runs
  the skill each night, and the entry says how to stop it.

## Open questions

Each has a default the build takes; the owner may change it.

1. **Which model does the reviewer run on?** Default: the
   model the trading tasks use, named by its exact id
   (ADR-0055). A different model would be a more independent
   reviewer and a second thing to keep in step.
2. **Is a refused order a mistake?** Default: yes, a process
   row `order_refused`, when the trader's own order script
   refused it for a rule or a limit. The guard worked; the
   trader still asked for something its rules forbid.
3. **Does a repeat count days or rows?** Default: days.
   ADR-0072 item 6 says "3 times"; five rows of one code on
   one day are read as one time.
4. **Do the cockpit's red checks go in the operations log?**
   Default: not yet. The cockpit keeps no record of its
   checks; they join when it does.
5. **Does the cockpit show the mistake log?** Default: no new
   view; the weekly page carries the counts and the repeats.
6. **When does it run?** Default: 02:23 UTC every day.

## Chunks
Measure: 15 open · 0 closed · next A16

- [ ] **45.1** The row shapes, the code lists, the config and the experiment entry · S · closes A1 · needs —
  - New `engine/retro_shapes.py`, `config/retro.yaml`,
    `tests/test_retro_shapes.py`, fixtures in
    `tests/fixtures/retro/`, an entry in `docs/experiments/`.
- [ ] **45.2** The script lists the stock day trader's process mistakes · M · closes A2, A3 · needs 45.1
  - New `scripts/daily_retro.py`, `tests/test_daily_retro.py`.
- [ ] **45.3** Missed winners, hypothetical, beside the passed-over table · S · closes A4 · needs 45.2
- [ ] **45.4** The crypto and the options tracks · M · closes A5 · needs 45.2
- [ ] **45.5** The ETF loop's day file, read off its branches · M · closes A6 · needs 45.2
- [ ] **45.6** The operations log, kept apart · M · closes A7 · needs 45.2
- [ ] **45.7** The reviewer's rows are merged, and five kinds are refused · M · closes A8 · needs 45.2
- [ ] **45.8** Repeats, the day's note and the fence around the script · M · closes A9, A10, A11 · needs 45.3, 45.7
- [ ] **45.9** The reviewer's skill, and the retro pull request's completeness check · M · closes A12, A13 · needs 45.4, 45.5, 45.6, 45.8
  - New `.claude/skills/daily-retro/SKILL.md`,
    `tests/test_daily_retro_skill.py`; `docs/specs/session-pr-check.md`.
- [ ] **45.10** The weekly review shows the counts and the repeats · M · closes A14 · needs 45.8
  - `scripts/weekly_review.py`, `scripts/build_weekly_dashboard.py`,
    `.claude/skills/weekly-review/SKILL.md`.
- [ ] **45.11** One day by hand for the owner, the reviewer run twice, then the nightly task · S · closes A15 · needs 45.9
  - New `docs/scheduled-tasks/daily-retro.md` and a test of
    its cron. The task is created only after the owner
    accepts ADR-0072.
