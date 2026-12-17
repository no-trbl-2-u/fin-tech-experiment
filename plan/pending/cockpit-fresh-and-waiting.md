---
date: 2026-12-17
---

## Notes
- A walk of the live cockpit on 2026-12-17 (Chrome, every tab) found every page grey and "stale" from about a minute after loading: a card is as fresh as its oldest input, and fees, bars, account history and the skip logs are read every 5 minutes against a 60 s live limit. Also cleaned up from that walk: the overview tiles' limit rings now name their limit, orders that never traded are faint on the tape, and four labels lost config names (`entry_open`, `--deposited-usd`, `cash_short`, a threefold "no cap").
- Not changed, seen on the walk: the stock page's slippage still holds the flatten gain (trader side, noted before); every card repeats its fetch stamp, which the spec asks for; the mobile layout was not checked.

## Decisions
- **D?cockpit-fresh-by-interval** · 2026-12-17 · Engineering call (agent), a change to 41.3's "live under 60 s, stale from 60 s, dead from 5 min" for panels read less often than once a minute: their limits start from their own interval (a 5-minute panel is stale 6 min after its read, dead at 10). While a 30-second read (live, orders) fails, every panel goes back to 60 s and 5 min, so A8 still holds. Queue as `[needs-user-call]` in `plan/AUDIT.md` (ADR-0031).
- **D?cockpit-ledger-waiting** · 2026-12-17 · Engineering call (agent), owner asked for it: the ledgers check has a fourth state, waiting, for a broker fill under 10 minutes old with no ledger line yet (the page reads ledgers through GitHub, minutes behind the trader). Older, it is red as before. Queue as `[needs-user-call]` in `plan/AUDIT.md` (ADR-0031).
