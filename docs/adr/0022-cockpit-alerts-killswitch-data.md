# ADR-0022: Cockpit, alerts, kill switch and data feed for the paper stage

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-03
- Decided by: owner

## Context

The engine map listed open tooling decisions T4, T6, T7 and T11.

## Decision

- **Cockpit (T6), in three stages:**
  1. The check-in artifact now.
  2. A static page in the repo later.
  3. Eventually a deployed mobile app where the owner adjusts "real-time" trading.

  The artifact's purpose, in the owner's words: to "help me see how each variable effects each result where the 'real growth' is in the engine effectiveness".
- **Alerts (T7):** one GitHub issue per alert for now. SMS later, when real money trades.
- **Kill switch (T11):** disabling the workflow in GitHub.
- **Data (T4):** the free IEX feed now. Review later; upgrade only if paper fills and IEX prices disagree.

## Options considered

- T6: artifact only; artifact plus a static page; artifact plus a Cloudflare page.
- T7: GitHub issue; email; phone push; none.
- T11: STOP flag file; disable the workflow (chosen); Alpaca cancel or close all; a one-page STOP guide.
- T4: free IEX; paid SIP (about $99 a month); free now, review later (chosen).

## Evidence

- `docs/ACCOUNT-FACTS.md`, Alpaca section: free data is IEX only; full-exchange data is about $99 a month.
- `research/raw/45-ops-architecture.md`.

## Consequences

- The paper-run workflow opens a GitHub issue on failures, refusals and reconciliation mismatches.
- Disabling the workflow stops new runs only. Open paper orders and positions stay at Alpaca. The STOP flag file is already built and stays available.
- A mobile app with live controls means limits change between runs. Each change must still be logged and locked per experiment. That is a later ADR.
- Before real money, the SMS alert channel needs its own decision (service and cost).

## What would change this

Real-money trading (SMS, a stronger kill switch); IEX prices disagreeing with fills.
