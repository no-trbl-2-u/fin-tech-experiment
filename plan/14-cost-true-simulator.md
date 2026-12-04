# 14 — The simulator tells the truth about costs

> Simulated results include what trading really costs, and the
> gap between simulation and paper is measured every day.

## Why

Research (`research/pitch-sweep-2026-12-04/`): Alpaca paper
fills skip slippage, queue position and fees, so paper results
run optimistic (topic 30). Short-term gains are taxed as
income, which raises the bar against buy-and-hold (topic 29).
Published edges often vanish once real costs are applied
(topics 23, 25). A second engine catches implementation
errors (topic 43). Checked 2026-12-04: the simulated broker
models spread and slippage (`docs/specs/sim-broker.md`);
ADR-0025 asks for pre- and after-tax reports. Specs 04
(paper matches the simulator) and 06 (QuantConnect re-run)
cover two parts of this and stay as they are.

## Design

- **Daily gap report.** For each paper fill, the price the
  simulator would have assumed against the price paper gave,
  and the running total of the difference.
- **Cost sweep.** Every forward and backtest result is also
  shown at double the assumed costs. A rule that beats SPY
  only at the base cost is marked "fragile".
- **After-tax line.** The forward table shows each candidate
  after short-term tax at a stated rate, beside SPY held.
- **Dividends.** Shared with spec 08 chunk 08.4.

Decisions made upfront (do not ask):

- No paid data. No change to the cost numbers themselves here:
  measured costs are the owner's (`plan/README.md`).

## Contracts

- `docs/specs/sim-broker.md`, `docs/specs/backtest-metrics.md`.

## Acceptance

- **A1** A daily report gives the simulated-versus-paper price
  gap per fill and in total.
- **A2** Results are shown at base and doubled costs, with a
  "fragile" mark, covered by tests.
- **A3** The forward table has an after-tax line at a stated
  rate.

## Open questions

- Which tax rate should the after-tax line use? The owner's
  own rate is private and is not asked for in chat. Default:
  a rate set in a config file the owner edits; until then the
  line is left out.

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
