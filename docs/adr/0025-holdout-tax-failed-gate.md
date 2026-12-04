# ADR-0025: Two-year holdout, pre- and after-tax reports, failed gate goes back one stage

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-04
- Decided by: owner

## Context

The charter draft had three OPEN fields: holdout length once tuning uses all history (Q9, ADR-0024), the tax rate in reports (Q10), and what happens after a failed stage gate. Round 4, `docs/interview/round-4.md`.

## Decision

1. The holdout is the newest 2 years of data (about 18% of ~11 years). It is fixed before tuning and is not a dashboard knob.
2. Reports show return both before tax and after tax. The after-tax rate is a dashboard dial, starting at 24% (`config/costs.yaml`). Tax never affects trades.
3. A strategy that fails a stage gate goes back one stage (paper fail to backtest, live fail to paper). The failure counts as an attempt.

## Options considered

- Holdout: 2 years (chosen, "for now"); 3 years; 40% (~4.4 years, the round 3 ratio).
- Tax: pre-tax only; 24% only; both (chosen).
- Failed gate: back one stage (chosen); back to stage 1; retire the strategy.

## Evidence

- Attempt counting and holdout: ADR-0011, ADR-0024.
- No research file sets a holdout length; the choice is a trade-off between tuning data and exam length. Weak evidence either way.
- Tax rate is a placeholder, not tax advice.

## Consequences

- Tuning window is roughly the oldest 9 years; the holdout is used once per finalist.
- The dashboard needs a second return column and a tax dial.
- A failed paper run sends work back to backtesting, not to a full restart.

## What would change this

- Holdout: a finalist whose holdout result is too short to judge, or more history becoming available.
- Tax: the owner's actual tax situation.
- Failed gate: the same strategy failing the same stage repeatedly.
