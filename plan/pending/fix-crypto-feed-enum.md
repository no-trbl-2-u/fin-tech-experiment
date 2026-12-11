---
date: 2026-12-11
---

## Decisions
- **D?crypto-feed-enum** · 2026-12-11 · Engineering call (agent): `engine/cryptotrade/data.py` converts `FEED = "us"` to alpaca-py's `CryptoFeed` at call time (`_feed()`), because alpaca-py 0.45 reads `feed.value` and the plain string broke `scan`, `bars`, `quote` and `crypto_order.py`'s quote and trade reads in the 2026-12-11 dry crypto session. Log: `docs/experiments/fix-crypto-feed-enum-2026-12-11.md`. Queue as `[needs-user-call]` in `plan/AUDIT.md` for the owner's review (ADR-0031).

## Footguns
- **alpaca-enum-args** · an alpaca-py data call given a plain string where it reads `.value` (feed) raises AttributeError, and a fake client hides it → pass the alpaca-py enum and test the type the client receives · seen 1× · last 2026-12-11 · open
