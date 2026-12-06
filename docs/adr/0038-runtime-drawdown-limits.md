# ADR-0038: Runtime drawdown limits

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner
- Supersedes: the daily loss stop value (10%) in ADR-0017 and ADR-0024. Settles "a drawdown halt" in `CHARTER.md` s9, and the held question in plan chunk 13.4 (the permanent stop latches).

## Context

The 10% daily stop is 20 times the 0.5% per-trade risk. It met SPY or QQQ only once in 9 years. There was no halt on a fall from peak, and the permanent stop did not latch.

## Decision

- **Daily loss stop: 3% of equity.** When hit, new buys are blocked for the day; sells are still allowed.
- **De-risk at 15% below the equity peak.** Exposure is cut to 50% of the rule's target, until equity is back within 10% of the peak.
- **Halt at 22% below the equity peak.** All buys are blocked; sells are allowed. The halt stays until the owner clears it. 22% is below the gate's ceiling of 25.3% (0.75 × SPY's 33.8% drawdown over 2016-2024).
- **The permanent stop ($2,000 of real losses, ADR-0005) latches** until the owner clears it.

All four live in `config/limits.yaml` and are enforced by the governor.

## Options considered

- Halt at 22%, de-risk at 15%, daily stop 3-4%, latched (chosen; daily stop 3%, de-risk to 50%).
- Keep the current limits.
- Values set by the owner.

## Evidence

- Design stream of `results/analysis-audit-2026-12-05/workflow-result.json`: the 10% stop met one day in 9 years; the gate's drawdown ceiling is 25.3%.
- How often SPY fell 3% or more in a day over 2016-2024 was estimated, not measured (confidence 60).

## Consequences

- The value change applies to paper runs from the next session. It is logged as a limit change in `docs/experiments/`.
- De-risk, halt and the latch need governor code and tests (plan spec 13). Until that code ships, only the 3% stop is enforced.

## What would change this

Too many false trips in paper, or a measured cost from de-risking that outweighs the drawdown saved.
