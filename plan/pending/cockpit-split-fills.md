---
date: 2026-12-17
---

## Notes
- The cockpit went live on 2026-12-17: Cloudflare Access is on for all traffic of the `fin-tech-cockpit` Worker (one Allow policy, Emails = the owner's, login by Cloudflare or one-time PIN), the two paper secrets are set by the owner, and preview URLs are off. Signed out, `/`, `/api/health`, `/api/live` and `/limits.json` answer a 302 to the Access login (A21). Signed in, `/api/health` names `b7ad102`, every data route answers 200, `POST /api/live` answers 405, and `/api/real` is empty until the first daily copy. Runbook step 6 (the daily copy's connectors) was not checked.
- On the first live read the money check showed pots less account +$0.31 (pots -$105.26, account -$105.57). Not looked into here.

## Decisions
- **D?cockpit-split-fills** · 2026-12-17 · Engineering call (agent): the ledgers check adds up every ledger fill line of one broker order (quantity and dollars; price the quantity-weighted average) before it compares with the broker's order, and compares an order filled in parts in dollars to half a cent, because the broker's average price is rounded. A part's quantities adding up past the largest `cumulative_qty` of the order's lines is named `ledger_duplicate`. Seen live: the stock ledger writes one line per partial fill (SKYD 35 + 10), and the check paired only the first line, so 28 orders read as short and as duplicates. Queue as `[needs-user-call]` in `plan/AUDIT.md` for the owner's review (ADR-0031).

## Footguns
- **ledger-partial-fill-lines** · a ledger holds one fill line per partial fill, so a check or sum that takes one line per order undercounts → group a ledger's fill lines by `order_id` before comparing with the broker · seen 1× · last 2026-12-17 · open
