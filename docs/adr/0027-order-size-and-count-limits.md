# ADR-0027: A buy may be up to 100% of current equity, exits never blocked by size; at most 50 orders a day

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-04
- Decided by: owner

## Context

`CHARTER.md` section 9 left maximum order size and orders per day undecided. The placeholder $200 per order blocked a full-weight SPY buy, so no counted backtest could run.

## Decision

- Maximum order size: 100% of current equity per opening order (`max_order_pct: 100`). A sell that only reduces a position is exempt, so an exit is never blocked by size. A dashboard dial.
- Maximum orders per day: 50, counting every order sent (buys and sells, all symbols, filled or not). A safety rail, not a dial.

## Options considered

- Order size: $500, $1,000, $2,000 (chosen first). Experiment 0003 then showed a fixed $2,000 cap blocks exits once a position grows past $2,000 (8 refused sells for trend 10). Follow-up: $2,000 buys with sells exempt (chosen; experiment 0004 then showed re-entry buys refused once the account grew). Second follow-up: 100% of equity per buy (chosen), $2,000 with engine splitting, hard $2,000 exposure.
- Orders per day: 5, 20, 50 (chosen).

## Evidence

- Governor behaviour: `engine/governor.py` (both limits apply to every order, sells included).
- Position, per-trade and daily-loss limits still apply (ADR-0017).

## Consequences

- A full SPY position is one order, matching how the backtests trade.
- A looping bug can send up to 50 paper orders before the governor stops it.

## What would change this

- A live stake (smaller account), more symbols than 50 orders allow, or a looping bug in paper runs.
