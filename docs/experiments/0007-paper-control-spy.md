# Experiment 0007: paper trading, SPY buy-and-hold control

- id: 0007
- date written: 2026-12-04 (before the first scheduled run)
- status: counts (owner said yes to scheduled paper runs with the control strategy, check-in 1, 2026-12-04)
- attempt count so far: 87 (this one included; it is a control, not a tuned strategy)

## Hypothesis

Over at least one month of scheduled paper runs, the engine runs every weekday, its ledger reconciles with the Alpaca paper account, and real paper fills cost no more than the sim assumes.

## Metric

Counted from the paper ledger (`paper-ledger` branch) and Alpaca's own records, from the first scheduled run:

- Missed weekday runs (heartbeat issues, ADR-0023 T12).
- Reconciliation differences between ledger and Alpaca (`engine/reconcile.py`).
- Fill cost per order in bps versus the prior close-to-open estimate: (fill price / open - 1) x 10,000 for buys, reversed for sells.

## Pass/fail numbers

Written before the first scheduled run. Engineering checks, not the charter's return gate: buy-and-hold is the control and cannot pass the drawdown test by design.

- Pass if, over at least 21 weekday sessions: missed runs = 0, unexplained reconciliation differences = 0, and the median fill cost <= 1.5 bps (`config/costs.yaml` half-spread 0.5 + slippage 1.0).
- Fail otherwise. A fail means the costs file or the plumbing is wrong; fix it before any candidate strategy goes to paper.

## Data window

- Live paper prices from the first scheduled run (owner sets `PAPER_RUN_ACTIVE=true`, `PAPER_EXPERIMENT=0007`) for at least 21 sessions.
- Virtual $2,000 inside the paper account (ADR-0024). Limits `config/limits.yaml`, costs `config/costs.yaml`.
- No holdout: this is live data, not history.

## Result

Filled in after the run. Leave empty before.

- Date run:
- Command:
- Numbers:
- Pass or fail:
- Notes:
