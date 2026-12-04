# Decision records

One file per decision. Copy `0000-template.md`, take the next number, and set the status to Proposed. Only the owner accepts an ADR. Accepted ADRs are not edited; a new ADR supersedes an old one.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-research-is-reference-not-decisions.md) | Research is reference material, not decisions | Accepted |
| [0002](0002-goal-small-steady-gains.md) | The goal is small, steady gains | Proposed (yardstick superseded by 0018 if accepted) |
| [0003](0003-anthropic-shares-off-limits.md) | The owner's Anthropic shares are off limits | Proposed |
| [0004](0004-build-against-alpaca-practice-account.md) | Build and test against Alpaca's practice account first | Proposed |
| [0005](0005-budget-and-permanent-stop.md) | Budget $2,000, refills at the owner's discretion, permanent stop at $2,000 lost | Proposed |
| [0006](0006-first-live-stake.md) | First live stake $500, after at least one month of paper trading | Proposed |
| [0007](0007-index-fund-gate.md) | No real money until the system matches the S&P 500 with smaller drops | Proposed |
| [0008](0008-paper-engine-before-charter.md) | Build a paper-only engine now, before the charter | Proposed |
| [0009](0009-ai-usage-budget.md) | AI usage up to about half the owner's weekly Claude allowance | Proposed |
| [0010](0010-simulate-every-asset-class.md) | Simulate and paper-trade every asset class except shorting; real money only where the gate passes | Proposed |
| [0011](0011-count-attempts-and-holdout.md) | Count every attempt and keep the newest data for one final check | Proposed |
| [0012](0012-news-idea-dropped.md) | The news-trading idea is dropped | Proposed |
| [0013](0013-unattended-real-orders.md) | Real-money orders run unattended, with no human approval step | Proposed |
| [0014](0014-runs-on-github-actions.md) | The paper engine runs on GitHub Actions in this private repo | Proposed |
| [0015](0015-engine-stack.md) | Engine stack is a small Python core of our own plus four light libraries | Proposed |
| [0016](0016-github-ledger-branch-and-protection.md) | Tests gate every merge to main; the paper-run log lives on its own branch | Proposed |
| [0017](0017-dollar-limits.md) | Position, per-trade and daily limits, as dashboard dials | Proposed |
| [0018](0018-index-yardstick-only.md) | The S&P 500 test is the only yardstick | Proposed |
| [0019](0019-gate-numbers.md) | Gate numbers: match the S&P 500, with at most 75% of its largest drop | Proposed |
| [0020](0020-plan-infrastructure-and-dashboard.md) | Plan: deterministic infrastructure and dial-dashboard check-ins first, AI tried on paper inside sessions | Proposed |
| [0021](0021-kill-criteria-and-review.md) | Stake stop, review date and early-warning signs | Proposed |
| [0022](0022-cockpit-alerts-killswitch-data.md) | Cockpit, alerts, kill switch and data feed for the paper stage | Proposed |
| [0023](0023-engineering-choices-round-3.md) | Fractional shares, stored price data, weekly heartbeat, daily crypto, simple options model | Proposed |
| [0024](0024-paper-size-window-daily-stop-attempt-cap.md) | Paper size $2,000, all available history, daily stop blocks buys, 50 attempts per check-in | Proposed |
| [0025](0025-holdout-tax-failed-gate.md) | Two-year holdout, pre- and after-tax reports, failed gate goes back one stage | Proposed |
| [0026](0026-quantconnect-finalist-crosscheck.md) | Finalists are re-run on QuantConnect as an independent backtest | Proposed |
