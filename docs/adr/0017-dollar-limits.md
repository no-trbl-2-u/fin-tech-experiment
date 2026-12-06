# ADR-0017: Position, per-trade and daily limits, as dashboard dials

- Status: Accepted (owner, 2026-12-04); daily stop value superseded by ADR-0038
- Date: 2026-12-03
- Decided by: owner

## Context

Round 3 set the limits the governor enforces. The owner wants each one to be a dial on the check-in dashboard.

## Decision

- Largest single position: 25% of equity. Broad index ETFs (SPY, VOO, VTI, IVV) are exempt and may reach 100%.
- Risk per trade: 0.5% of equity, measured to the trade's planned exit. It applies only to orders that have a planned exit.
- Daily loss stop: 10% of equity. Once it is reached, no new opening orders that day.
- Each limit is a dial on the dashboard. A dial change is written to `config/limits.yaml`, and the values are locked for each experiment before it runs.

## Options considered

- Position: 10%, 25% (chosen), 100%.
- Risk per trade: 0.5% (chosen, "not sure"), 1%, 2%.
- Daily stop: $10, $25, $50 offered. The owner answered "10%", then chose 10% of equity over a fixed $50.
- SPY control: exempt index ETFs (chosen); exempt only in simulation; no exemption.

## Evidence

- `research/raw/50-risk-sizing.md`: position cap 10% and risk 0.5% as rules of thumb, not validated.
- Shakedown 0001: one-fund buy-and-hold needs 100% in one ETF.

## Consequences

- Who maintains the ETF list: Claude drafted it; the owner may edit it.
- Effect of the per-trade rule on current strategies: none, because buy-and-hold and the trend rule have no planned exit.
- Size of the daily stop: $50 at $500 and $200 at $2,000. The risk research suggests 2%.
- Order size and orders-per-day caps remain placeholders.

## What would change this

Simulation by position size; the owner turning a dial (recorded per experiment).
