---
date: 2026-12-12
---

## Add plan/35-ai-day-trading-paper-stage.md
~~~ acceptance
- **A?dt-wrap-up** A day with a live session always ends with its record
  on a pull request, whether or not the session is still running after
  the close. The session of 2026-12-11 went idle at 15:40 New York time
  while it waited for 15:55 and never ran its last steps (the final
  `pull`, `daytrade_report.py`, the session note, the Result lines of
  `docs/experiments/daytrade-paper-stage-2026-12-10.md`, the pull
  request). Two parts: the skill tells the session to arm its own
  wake-up for after the close before it waits past the last entry time,
  and never to end a turn on a background wait; and the post-close step
  of the flatten task (it already runs after 16:00 and opens a pull
  request) runs `daytrade_ledger.py pull` and `daytrade_report.py` and
  lands the day's record from the ledger alone, with a note line "no
  session note: the session did not wrap up" when
  `docs/experiments/daytrade-sessions/DATE.md` is not on any branch. A
  test pins both texts. The scheduled tasks' prompts change only on the
  owner's word.
- **A?dt-flatten-waits** `scripts/daytrade_flatten.py` does not report
  `left_open` while a sell it sent is still working and the flat-by
  window is open: it follows each sell to a final state (filled,
  cancelled, rejected) or to the window's end, whichever is first, and
  judges then. Fails first on the record of 2026-12-11 (ledger records
  35 to 62): a made-up broker whose sell of 3 shares fills 1, then 2,
  over 50 seconds gives exit 1 `left_open` today and must give exit 0
  `flattened` in one run. A run that does exit non-zero writes an alert
  record that the flatten workflow's alert job and the scheduled task
  both turn into one issue (same key the next day adds a comment), as
  the gross-failure line of DT-0001 asks.
- **A?dt-cancel-sibling** A cancel of a bracket leg that the broker
  refuses because the leg is already cancelled or closed (the other
  leg's cancel took it) is recorded as `already_closed`, not as
  `cancel failed: APIError`, and is not listed under `cancel_failed`.
  The order's status is read after a refused cancel to tell the two
  apart; a leg still open after a refused cancel stays a failure.
  Fails first on records 26, 30 and 34 of 2026-12-11.
- **A?dt-size-fresh** A `buy` that is refused `zero_qty` says the
  smallest stop distance and the largest entry price that would allow
  one share at the pot's risk right now, and the skill's sizing step
  runs `status` in the same step as the `buy` (never a figure from an
  earlier `status`). Fails first on record 14 of 2026-12-11 (risk $9.87
  read as $10).
~~~
~~~ chunks
- [ ] **35.?dt-flatten-waits** The flatten follows its sells to the end before it judges, and a non-zero exit opens an issue · M · closes A?dt-flatten-waits · needs —
  - `scripts/daytrade_flatten.py`, `tests/test_daytrade_flatten.py`,
    `.github/workflows/daytrade-flatten.yml` (fenced: the owner merges
    it), `scripts/alerts.py` only for the new kind.
- [ ] **35.?dt-cancel-sibling** A leg the broker already closed is not a failed cancel · S · closes A?dt-cancel-sibling · needs —
  - `engine/alpaca_adapter.py` or `scripts/daytrade_flatten.py`,
    whichever holds the cancel; its tests.
- [ ] **35.?dt-size-fresh** A zero-share refusal says what would fit, and the skill sizes from a fresh status · S · closes A?dt-size-fresh · needs —
  - `scripts/daytrade_order.py`, `.claude/skills/day-trader/SKILL.md`,
    `tests/test_daytrade_order.py`, `tests/test_daytrade_skill.py`.
- [ ] **35.?dt-wrap-up** The day's record lands even when the session does not wrap up · M · closes A?dt-wrap-up · needs —
  - `.claude/skills/day-trader/SKILL.md` (steps 11 and after),
    `tests/test_daytrade_skill.py`, `scripts/daytrade_report.py` only
    if it cannot run from the ledger alone; the new text of the two
    scheduled tasks' prompts is written in
    `docs/experiments/daytrade-paper-stage-2026-12-10.md` as a dated
    change and applied on the owner's word.
~~~
~~~ questions
- **Is the flatten's first pass of 2026-12-11 (exit 1, no issue opened, flat 52 seconds later) a gross failure of DT-0001?** Default: recorded as met once and repaired by 35.?dt-flatten-waits; the stage goes on. The owner's to say.
~~~

## Add plan/31-loop-plumbing.md
~~~ acceptance
- **A?start-cash-repair** The paper ledger of the daily run can
  reconcile again. D142 writes the starting-cash note only on a ledger
  with no fill, and the ledger had a fill (2026-12-08) before 31.2
  landed (2026-12-09), so every run since reports "no starting-cash
  record: cannot reconcile" (issues #185 and #229). A one-time repair
  command writes the note for a ledger that has fills and no note, only
  when every fill in the ledger is matched one for one (symbol, side,
  quantity, price) by the broker's own fill list for the slice's
  orders; the note carries `repair: true`, the count of fills checked
  and the account's cash worked back to before the first fill. Any
  unmatched fill refuses the repair and writes nothing. After it, the
  next run's reconcile reads `ok` or a real mismatch, and the two
  issues are closed with the run that shows it. The command runs in the
  `paper-run` workflow by hand dispatch, never on the schedule.
~~~
~~~ chunks
- [ ] **31.?start-cash-repair** A ledger with fills and no starting-cash note is repaired once, only when every fill matches the broker · M · closes A?start-cash-repair · needs —
  - `engine/reconcile.py` (a `repair_starting_cash`), `scripts/daily_paper_run.py`
    (a `--repair-starting-cash` flag that sends no order),
    `.github/workflows/paper-run.yml` (a dispatch input; fenced: the
    owner merges it), their tests, `docs/specs/reconcile.md`.
~~~

## Add plan/25-loop-and-paper-path-fixes.md
~~~ acceptance
- **A?paper-run-time-text** Every text that states when the paper run
  reads the rules says what `.github/workflows/paper-run.yml` says
  (01:15 UTC Tuesday to Saturday, after the daily simulation at 00:10
  UTC and the loop). Today `.claude/skills/daily-loop/SKILL.md` step 7
  and `docs/specs/daily-run.md` still say 23:43 UTC (6:43 pm EST), so
  the loop's log of 2026-12-10 and 2026-12-11 told the owner that a
  rule changed tonight trades a day late, which is not so. A test reads
  the cron from the workflow and fails when either text names another
  time.
- **A?paper-dust-order** The daily paper run sends no order whose
  notional is under a floor read from `config/paper_rules.yaml`
  (D?paper-dust-floor); it writes a `skipped_small` line in the
  decision record with the symbol, side, quantity and notional, and the
  paper watch does not flag such a day `ordered_without_change`. Fails
  first on the order for signal 2026-12-09 (sell 0.004345 QQQ, about
  $2.80).
~~~
~~~ chunks
- [ ] **25.?paper-run-time-text** The loop's skill and the daily-run spec state the paper run's real time · S · closes A?paper-run-time-text · needs —
  - `.claude/skills/daily-loop/SKILL.md`, `docs/specs/daily-run.md`,
    `tests/test_daily_loop_skill.py`.
- [ ] **25.?paper-dust-order** The paper run skips an order under the floor and says so · S · closes A?paper-dust-order · needs —
  - `scripts/daily_paper_run.py`, `config/paper_rules.yaml`,
    `scripts/paper_watch.py` if that is where the flag is made, their
    tests, `docs/specs/daily-run.md`.
~~~
~~~ questions
- **What is the smallest paper order worth sending?** Default: $10 of notional (0.5% of the $2,000 slice), set by D?paper-dust-floor; under it the holding drifts from the vol target by at most that much. The owner's to change.
~~~

## Decisions
- **D?paper-dust-floor** · 2026-12-12 · (proposed) The daily paper run skips an order under $10 of notional and records the skip. *Why:* three days of orders of a few dollars (2026-12-07 to 12-09) were flagged `ordered_without_change` and add fills that say nothing about the rule. Confidence 50: the number is the builder's; the owner's review is queued in `plan/AUDIT.md`.
- **D?start-cash-repair** · 2026-12-12 · (proposed) D142 stays (a note is never guessed), with one exception: a repair that first proves every ledger fill against the broker's fill list. *Why:* D142's reason is that a note written after fills would hide them; a repair that checks each fill hides none. Confidence 70.
- **D?lessons-plot-left-out** · 2026-12-12 · Not plotted from the 2026-12-11 lessons, each the owner's: a rule against two positions in one sector, paid market data in place of IEX, and any change to the day trader's exits or targets. *Why:* limits, money and strategy rules (`CLAUDE.md`, `CHARTER.md` s9).

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **35.?dt-flatten-waits** · the flatten follows its sells before it judges (2026-12-11 lessons).
- **35.?dt-wrap-up** · the day's record lands without the session (2026-12-11 lessons).
- **31.?start-cash-repair** · the paper ledger can reconcile again (issues #185, #229).
- **35.?dt-cancel-sibling** · a leg already closed is not a failed cancel (2026-12-11 lessons).
- **35.?dt-size-fresh** · a zero-share refusal says what would fit (2026-12-11 lessons).
- **25.?paper-run-time-text** · the loop states the paper run's real time (2026-12-11 lessons).
- **25.?paper-dust-order** · the paper run skips dust orders (2026-12-11 lessons).
~~~
