---
date: 2026-12-17
---

## Notes
- The cockpit went live on 2026-12-17: Cloudflare Access is on for all traffic of the `fin-tech-cockpit` Worker (one Allow policy, Emails = the owner's, login by Cloudflare or one-time PIN), the two paper secrets are set by the owner, and preview URLs are off. Signed out, `/`, `/api/health`, `/api/live` and `/limits.json` answer a 302 to the Access login (A21). Signed in, `/api/health` names `b7ad102`, every data route answers 200, `POST /api/live` answers 405, and `/api/real` is empty until the first daily copy. Runbook step 6 (the daily copy's connectors) was not checked.
- On the first live read the money check showed pots less account +$0.32, and the crypto figures said they could not be trusted. Both were the page's reading, not the traders': no real fee row matched a fill, and held coins were rounded to 8 decimals where the broker counts 9.
- Open, on the trader side: `scripts/daytrade_flatten.py` records the position's average entry as a flatten's `est_price`, so the page's slippage on a flatten holds the trade's gain. The track's total is right.

## Decisions
- **D?cockpit-split-fills** · 2026-12-17 · Engineering call (agent): the ledgers check adds up every ledger fill line of one broker order (quantity and dollars; price the quantity-weighted average) before it compares with the broker's order, and compares an order filled in parts in dollars to half a cent, because the broker's average price is rounded. A part's quantities adding up past the largest `cumulative_qty` of the order's lines is named `ledger_duplicate`. Seen live: the stock ledger writes one line per partial fill (SKYD 35 + 10), and the check paired only the first line, so 28 orders read as short and as duplicates. Queue as `[needs-user-call]` in `plan/AUDIT.md` for the owner's review (ADR-0031).
- **D?cockpit-live-fee-rows** · 2026-12-17 · Engineering call (agent): fee rows are read in the shape Alpaca sends. A coin fee has `net_amount` 0 and its fee in `qty` at `price`; a `CFEE` goes to the nearest fill in time (its `date` is a settlement date); a daily `FEE` has no symbol and is split by size over the day's stock sales (`REG`) or all its stock trades (`CAT`), across tracks. Queue as `[needs-user-call]` in `plan/AUDIT.md` (ADR-0031).
- **D?cockpit-money-allowance** · 2026-12-17 · Engineering call (agent), a change to A17's "red when a difference is not zero" for the money check only: the broker books whole cents, so a difference up to 1 cent times the square root of the number of fills passes; the difference and the allowance are always shown. Queue as `[needs-user-call]` in `plan/AUDIT.md` (ADR-0031).

## Footguns
- **alpaca-coin-fee-net-zero** · an Alpaca `CFEE` row for a fee taken in the coin has `net_amount` 0, so a sum over `net_amount` misses it → value it as `qty` times `price`, and match it by `created_at`, not `date` · seen 1× · last 2026-12-17 · open
- **ledger-partial-fill-lines** · a ledger holds one fill line per partial fill, so a check or sum that takes one line per order undercounts → group a ledger's fill lines by `order_id` before comparing with the broker · seen 1× · last 2026-12-17 · open
