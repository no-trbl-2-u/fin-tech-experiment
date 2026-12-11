---
date: 2026-12-11
---

## Add plan/35-ai-day-trading-paper-stage.md
~~~ acceptance
- **A?iex-gap** After each session, a report compares what the session
  saw on IEX with the full tape read later from Alpaca's free delayed
  feed, for every symbol it wrote a decision for: the opening range
  (high, low), the trigger bar's close and volume, and each fill's price
  against the tape's range in that minute. It writes the gaps to the
  day's record and a running total, sends nothing, and says "no tape"
  for a symbol it could not read. No paid feed is used (`CHARTER.md` s3,
  ADR-0053 item 4). A test with a fake of both feeds pins the numbers.
- **A?size-refusals** The day's record counts the setups that were not
  taken for size: each `zero_qty`, `position_cap` and `cash_short`
  refusal with its symbol, price and stop distance, and the scan
  candidates whose price was above the position cap when scanned. The
  scan accepts a `--max-price` and a `--max-spread-pct` floor so a
  candidate that cannot fit is not read at all; the session takes both
  from `status`, never from memory.
- **A?catalyst-field** A decision file has a `catalyst` field (`earnings`,
  `other`, `none`); the order script refuses a decision without it, and
  the day's record splits decisions, fills and profit and loss by it
  (ADR-0053 item 2). The tag at the start of `reason` (D?dt-catalyst-tag)
  is read for the days before the field existed.
- **A?slippage** The day's record gives, for each entry and exit, the
  price asked for (the decision's entry, the stop, the target), the
  price filled and the gap in dollars and in R, and the day's and the
  running total. An exit by the flatten is marked. Nothing is scored
  against a gate.
- **A?one-call-entry** One command builds a decision's price inputs in a
  single call: the opening range or the named level, the trigger bar,
  the 1-minute bars, a fresh quote, and the stop and target the skill's
  rule gives, each stamped with its fetch time. The session still
  writes the reason and the decision file and still runs `buy`. The
  time from the trigger bar's close to the `buy` is in the day's record.
- **A?first-day-read** The first sessions' records are read against the
  gross-failure lines of the experiment entry and the open items of
  ADR-0051 and ADR-0053 (ledger branch push from a cloud session,
  bracket, flatten, reconcile, earnings-day losses above the planned
  risk), and each is written into the entry as seen, not seen or failed.
~~~
~~~ chunks
- [ ] **35.?catalyst-field** A decision names its catalyst, and the day's record splits by it · S · closes A?catalyst-field · needs —
  - `engine/daytrade/decision.py` (`KEYS`), `scripts/daytrade_order.py`,
    `engine/daytrade/report.py`, the skill's step 8, their tests.
  - Contract first: the other chunks' records read this field.
- [ ] **35.?size-refusals** The record counts setups lost to size, and the scan skips what cannot fit · M · closes A?size-refusals · needs —
  - `engine/daytrade/data.py` (scan floors), `scripts/daytrade_data.py`,
    `engine/daytrade/report.py`, the skill's step 3.
- [ ] **35.?slippage** The record shows asked against filled, in dollars and in R · M · closes A?slippage · needs —
  - `engine/daytrade/report.py`, `tests/test_daytrade_report.py`.
- [ ] **35.?iex-gap** A report measures IEX against the delayed full tape for the day's symbols · M · closes A?iex-gap · needs 35.?slippage
  - New `scripts/daytrade_tape_gap.py`; the delayed feed's name and its
    delay are checked against Alpaca's documentation before it is
    written, and the entry says what was found.
- [ ] **35.?one-call-entry** One command returns everything a decision's prices need · M · closes A?one-call-entry · needs —
  - `scripts/daytrade_data.py` (a `setup` command), the skill's steps 5
    to 8. It reads; it decides nothing and sends nothing.
- [ ] **35.?first-day-read** The first sessions are read against the gross-failure lines and the untested items · S · closes A?first-day-read · needs —
  - `docs/experiments/daytrade-paper-stage-2026-12-10.md`.
~~~
~~~ questions
- **How wide may the scan's spread floor be?** Default: a spread above
  10% of the planned risk is skipped, the same share the order script
  allows the ask to sit above the entry. The owner may set it.
- **Is the delayed full tape free on the account's plan?** Default: the
  chunk checks first; if it is not, A?iex-gap is reported as blocked
  and the owner is asked (a paid feed needs an ADR).
~~~

## Add plan/29-intraday-orb-test.md
~~~ acceptance
- **A?batch-2** A second batch of at most 6 other intraday setups is run
  once on the same past 5-minute bars, costs, risk settings and dates as
  the first (ADR-0053 item 3). Each version is one line on the same
  intraday attempt list, the pass mark's Deflated Sharpe uses all lines
  on that list (at most 12), the holdout is not read, and the versions
  are written down in the experiment entry before the run. The result
  is written into its own entry with the first batch's numbers beside it.
- **A?batch-2-written** The second batch's versions (each a rule in
  words with its entry, stop, target and flat time), its pass mark and
  its count correction are in an experiment entry, and the owner has
  struck or kept each version, before any of them is run.
~~~
~~~ chunks
- [ ] **29.?batch-2-spec** The second batch's versions and pass mark are written down before any is run · S · closes A?batch-2-written · needs 29.10
  - New `docs/experiments/intraday-batch-2-<date>.md`: up to 6 setups,
    each a rule in words with its entry, stop, target and flat time.
    The owner picks or strikes versions before the run.
- [ ] **29.?batch-2-run** The second batch is replayed, scored with the full attempt count and reported · L · closes A?batch-2 · needs 29.?batch-2-spec
  - `engine/intraday/` (new entry rules beside the opening range),
    `scripts/intraday_run.py`, their tests. The replay, costs, sizing
    and scorer of the first batch are reused unchanged.
~~~
~~~ questions
- **Which setups go in the second batch?** Default: Claude proposes six
  in 29.?batch-2-spec (for example gap continuation, a reclaim of the
  volume-weighted average price, a first pullback, a prior-day-high
  break, an opening-range fade, a late-day range break) and the owner
  strikes or swaps any before the run.
~~~

## Decisions
- **D?dt-limits-plot** · 2026-12-11 · (proposed) The work to loosen the day-trading stage's limits (round 11, ADR-0053) joins spec 35 and spec 29 as additions, not a new spec: both own the surfaces. Latency and costs were not asked about; they are plotted as measurement and one read-only helper command, with no rule change. Session length and usage are in the workers plot. *Why:* extend before you add (`skills/plot.md`).
