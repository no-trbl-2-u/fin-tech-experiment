# ADR-0037: Paper trading checks plumbing and gross failure

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-06
- Decided by: owner
- Supersedes: in ADR-0006 and `CHARTER.md` s5, the use of the stage-3 paper period to show the gate is beaten. The one-month minimum and the $500 first stake stay.

## Context

At 80% power, 3 months of paper data can detect only an edge of about 79% a year over SPY; 12 months about 40% a year. A Sharpe edge of 0.3 to 0.5 needs decades of daily data. A strategy with no edge passes "return at least SPY's" on 3 months of paper about 22% of the time.

## Decision

Stage 3 (paper trading, at least 1 month) passes when:

1. The plumbing works, with at least 30 paper fills so the gap between simulator and paper can be measured (`scripts/sim_gap.py`).
2. Max drawdown is at most 0.75 × SPY's over the same dates.
3. The return shortfall to SPY sits inside the tracking-error confidence interval.

The edge claim rests on the long-history replication and the forward record, not on a few months of paper. `TEST-PLAN.md` carries the power table.

## Options considered

- Keep "return at least SPY's" on paper.
- Plumbing and gross failure (chosen).
- Extend paper to 12 months.

## Evidence

- Design and research streams of `results/analysis-audit-2026-12-05/workflow-result.json` (confidence 70; the months-needed figure is an order of magnitude).
- Lo (2002), "The Statistics of Sharpe Ratios", Financial Analysts Journal 58(4).

## Consequences

- Paper can fail a broken or reckless strategy. It cannot pass a lucky one on its return alone.
- The ADR-0021 review date stays. What it judges is whether a rule passed stage 1 and the stage-3 checks above.

## What would change this

A much longer forward record, or paid data that allows intraday tests with more observations.
