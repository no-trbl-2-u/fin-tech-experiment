# 05 — A simple options fill model

> The simulator can fill an option order with a simple model of
> our own.

## Why

Options are in scope for simulation and paper (ADR-0010), and
ADR-0023 chose a simple fill model of our own. The governor
knows the x100 multiplier, but `engine/broker.py` has no option
fills (checked 2026-12-04; `plan/CURRENT-STATE.md` item B).

## Design

- Write `docs/specs/options-fill.md` first, then the model.
- Options on ANT stay refused by the governor (ADR-0003).
- Prices, fills, expiry and fees follow ADR-0040 (accepted
  2026-12-06).

### Decisions made upfront (do not ask)

- The model price is Black-Scholes (European, no dividends) on
  the underlying's close, with volatility = the underlying's
  trailing 20-day realised volatility, annualised, and the rate
  from `data/long/rf_daily.csv` when the run has it, else 0.
  Early exercise is ignored: only long calls and puts are held,
  and a long American option is never worth exercising early
  without dividends, so the error is small. The quote check
  (05.5) says how small.
- The model has no bid or ask, so the far side is the model
  price times (1 + half spread) for a buy and (1 - half spread)
  for a sale. The half spread is a value in the options config,
  marked as an assumption, with the 12.6% average retail spread
  in `research/raw/41-options-evidence.md` as its first source
  (half spread 6.3%).
- The fill point is a knob in the options config: `far`
  (default), `half` (halfway between mid and far) or `mid`.
- The options config is a NEW file, `config/options.yaml`,
  written by 05.1 with the ADR-0040 values: no existing config
  file is edited. Every value is marked as a source or an
  assumption, as `config/costs.yaml` does.
- Fees: no commission; the per-contract regulatory fees Alpaca
  passes through (the builder reads Alpaca's fee page with the
  read-only docs tools and cites it in the config). Fees are
  per contract, not per share.
- One contract is 100 shares of the underlying: the governor
  already prices `us_option` notional at x100 on the per-share
  premium (`engine/governor.py`). Quantities are whole
  contracts.
- Expiry settles in cash at the difference (ADR-0040): no
  shares are delivered. Settlement uses the underlying's close
  on the expiry date; it is a ledger entry like a fill.
- Options on ANT stay refused (the governor already blocks an
  OCC symbol by its underlying).
- The quote check uses Alpaca's free indicative feed only,
  February 2024 to 2024-12-02; no bar on or after 2024-12-03 is
  read (the holdout, ADR-0039). If the free feed has daily
  option bars but no historical quotes, the check compares the
  model with the bar close and says so.

## Contracts

- `docs/specs/options-fill.md`.

## Acceptance

- **A6** The option model lands within the half spread of Alpaca's free 2024 option bars in the median, for calls and for puts, on a re-run of the 05.5 check.

## Open questions

- Answered by the owner in round 5 (2026-12-06,
  `docs/interview/round-5.md`, ADR-0040, accepted):
  - Prices: a model price for long backtests, checked against
    Alpaca's free indicative quotes (from February 2024, none
    after 2024-12-02).
  - Fills: buy at the ask, sell at the bid, plus fees; the
    fill point is a dashboard knob, far side by default.
  - Expiry: in the money pays the difference x 100; out of the
    money expires at $0. Fees: no commission, per-contract
    regulatory fees only.
- None left open.

## Chunks
Measure: 1 open · 5 closed · next A7

- [ ] **05.6** Raise the option model's volatility input to fit the market · M · closes A6 · needs —
  - `config/options.yaml` gets a volatility premium (an assumption, fitted on the 2024 check days and marked so); `engine/options.py` prices at realised volatility times (1 + premium), or plus a fixed number of points, whichever fits the calls and puts better with one number.
  - Fit on the first half of the 2024 contracts (February to June expiries), report on the second half (July to November), so the fit is not graded on its own days.
  - Re-run `scripts/fetch_option_bars.py --compare` and record it as a new experiment page beside 0024. No date after 2024-12-02.
  - If no single premium brings both calls and puts inside the half spread on the second half, say so and park for the owner (ADR-0040: change the model, not just its input).
