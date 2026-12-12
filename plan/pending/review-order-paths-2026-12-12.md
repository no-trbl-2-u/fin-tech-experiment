---
date: 2026-12-12
---

## Decisions
- **D?review-order-paths** · 2026-12-12 · An independent review of the code that can cancel or send orders (the `sell` command, the flatten's follow, `cancel_by_id`, the starting-cash repair, the small-order floor) found no critical defect and six reproduced findings; all six are fixed, each behind a test that failed first. *Why:* `sell` is the first path by which the session itself closes a position (ADR-0062). Confidence 80.
- **D?sell-no-margin-before-flat-by** · 2026-12-12 · Open, not reproduced: `sell` checks the time once at its start, so a sell begun in the last seconds before the flat-by time can still be working when the flatten starts. The skill tells the session not to sell from five minutes before it; the script does not enforce a margin. Queue as `[needs-user-call]`.
- **D?flatten-second-sell-unmodelled** · 2026-12-12 · Open, not reproduced: the flatten sends a sell for the whole position even when an earlier `dt-` sell for the same shares is still open; the broker should refuse the second as short of available shares, but the fakes do not model that. Queue as `[needs-user-call]`.
- **D?sell-governor-two-views** · 2026-12-12 · Open, not reproduced: `sell` checks the governor on the pot's state before cancelling the legs, while the adapter checks it on the account's state at send; a difference between the two would refuse the sell after the legs are gone. Queue as `[needs-user-call]`.
- **D?repair-cash-whole-account** · 2026-12-12 · Open, not reproduced: the starting-cash repair works its figure back from the whole account's cash, which the two day-trading pots also move; a wrong figure would show as a reconcile mismatch on the next run, and the path sends no order. Queue as `[needs-user-call]`.
