# ADR-0026: Finalists are re-run on QuantConnect as an independent backtest

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-04
- Decided by: owner

## Context

The Alpaca Connect research pass (2026-12-03, artifact "Alpaca Connect Picks") found QuantConnect the only listed app that could help show an edge: a second, independent backtester. Round 4, `docs/interview/round-4.md`.

## Decision

Only a finalist, before it faces the holdout, is re-run on QuantConnect as a backtest. QuantConnect is not linked to the Alpaca account and never places orders. No other Connect app gets `trading` scope.

## Options considered

- Finalists only (chosen): checks our code where it matters, little extra work.
- Every check-in grid: most checking, roughly double the work.
- Skip: least work; a bug in our backtester could pass unnoticed.

## Evidence

- QuantConnect's Alpaca integration: alpaca.markets/blog/elevate-your-trading-with-the-new-alpaca-and-quantconnect-integration (confidence 75).
- OAuth scopes, including `trading`: docs.alpaca.markets/docs/oauth/guide (confidence 85).
- QuantConnect pricing: not verified. The owner reports the plans are expensive.

## Consequences

- A finalist's rules must be portable to QuantConnect (Python, LEAN).
- Differences in fill and cost models are expected; a large gap in return or drawdown blocks the finalist until explained.
- Cost: whatever QuantConnect plan the backtest needs. Not yet checked.

## What would change this

- QuantConnect's cost for a backtest exceeding what the owner will pay.
- It being unable to model our costs closely enough to compare.
