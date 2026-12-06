# ADR-0040: Option prices from a model checked on free quotes; fills at the far side

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner, on Claude's proposals (round 5, `docs/interview/round-5.md`)

## Context

ADR-0023 chose a simple options fill model of our own. Plan spec 05 could not be written until the owner said where option prices come from (free data only, `CHARTER.md` s3), what price an order fills at, and what happens at expiry.

## Decision

- Prices: long backtests use a model price, calculated from the underlying's price and a volatility input. Alpaca's free indicative option quotes, which start February 2024, are used to check the model.
- Fills: a simulated buy fills at the ask and a sale at the bid, plus fees. The fill point is a dashboard knob (far side, halfway, mid); far side is the default.
- Expiry: an option in the money at expiry pays its difference (times 100); one out of the money expires worth $0.
- Fees: no commission; the per-contract regulatory fees only.
- Options on ANT stay refused (ADR-0003). No option data is fetched beyond Alpaca's free feed.

## Options considered

- Prices from both, the model checked against quotes (chosen): long history and a check, most work.
- Alpaca quotes only: closest to the market, but only about 10 months fall inside the tuning window.
- Model only: decades of history, never checked; model prices tend to favour option buyers.
- Fill at the far side (chosen), halfway to it, or at mid: mid is the kindest and flatters option strategies most.

## Evidence

- Alpaca historical option data: indicative feed free, OPRA paid, history since February 2024 (docs.alpaca.markets/us/docs/historical-option-data, read 2026-12-06; confidence 90).
- Retail option spreads average about 12.6%; cheap end-of-day or mid data flatters results (`research/raw/41-options-evidence.md`; confidence 92 for the spread figure, judgement for the rest).
- Alpaca free plan: options indicative feed only (`docs/ACCOUNT-FACTS.md`; confidence 90).
- Weak: the indicative feed is a derivative of real quotes, so a model checked against it is checked against an approximation.

## Consequences

- Spec 05 can be chunked: write `docs/specs/options-fill.md`, the model price, the far-side fill with the knob, expiry settlement, then a check of model against quotes for Feb to Dec 2024.
- Option results will look worse than mid-priced backtests elsewhere. That is intended.
- The holdout stays sealed: the quote check uses no bar after 2024-12-02.

## What would change this

- Paper option fills that are consistently better than the far side (ease the knob).
- The model missing the free quotes by more than the spread (change the model or its volatility input).
- A free source of real historical option quotes.
