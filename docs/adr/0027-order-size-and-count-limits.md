# ADR-0027: One order may be the whole $2,000; at most 50 orders a day

- Status: Proposed
- Date: 2026-12-04
- Decided by: owner

## Context

`CHARTER.md` section 9 left maximum order size and orders per day undecided. The placeholder $200 per order blocked a full-weight SPY buy, so no counted backtest could run.

## Decision

- Maximum order size: $2,000 (the whole virtual account). A dashboard dial.
- Maximum orders per day: 50, counting every order sent (buys and sells, all symbols, filled or not). A safety rail, not a dial.

## Options considered

- Order size: $500, $1,000, $2,000 (chosen).
- Orders per day: 5, 20, 50 (chosen).

## Evidence

- Governor behaviour: `engine/governor.py` (both limits apply to every order, sells included).
- Position, per-trade and daily-loss limits still apply (ADR-0017).

## Consequences

- A full SPY position is one order, matching how the backtests trade.
- A looping bug can send up to 50 paper orders before the governor stops it.

## What would change this

- A live stake (smaller account), more symbols than 50 orders allow, or a looping bug in paper runs.
