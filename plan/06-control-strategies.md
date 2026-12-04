# 06 — Control strategies

> Two plain strategies run end to end in the simulator and give
> every later result something to be compared with.

## Why

`ROADMAP.md` build step 5. Buy and hold, and a simple trend
rule, are the controls: an agent that cannot beat them after
costs has not earned anything. They also prove the log,
governor, broker and data layer work together. Nothing exists
today (checked 2026-12-04).

## Design

- **Package:** `src/fintech/strategies/`. A `Strategy`
  interface: given a clock-bound reader and the account, return
  orders.
- **Buy and hold.** Buys the configured symbol once and holds.
- **Trend rule.** Holds the symbol while its price is above its
  N-day average, otherwise holds cash. N is fixed in an
  experiment entry before the first run and is not tuned here.
- **Run report.** A run writes a report comparing each strategy
  with a savings rate and an index fund, after costs and tax.
- **Results count only if written down first.** A report says
  "not counted" unless an experiment entry with its hypothesis
  and pass/fail numbers existed before the run.

## Contracts

- The `Strategy` interface.
- `python -m fintech run <strategy>` and the report's fields.

## Acceptance

- **A1** Buy and hold runs over a date range in the simulator
  and its orders, fills and verdicts are all in the event log.
- **A2** The trend rule runs the same way, with N read from its
  experiment entry.
- **A3** The run report shows each strategy beside the savings
  rate and the index fund, after costs and tax, and is marked
  counted or not counted.

## Open questions

- Which symbol the controls trade, and which index fund and
  savings rate are the yardsticks (charter, `ROADMAP.md`
  phase 4).

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
