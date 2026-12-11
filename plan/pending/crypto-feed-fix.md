---
date: 2026-12-11
---

## Decisions
- **D?cpt-feed-enum** · 2026-12-11 · (bug, found by the first dry crypto session) `engine/cryptotrade/data.py` passed the feed to alpaca-py as the string "us"; the client reads `feed.value`, so every quote, trade and bar call raised AttributeError and the scan ranked no coin. Fixed: `data.feed()` gives alpaca-py's `CryptoFeed` enum (the string when alpaca-py is absent). `tests/test_crypto_order.py`'s fake client now asserts `feed.value == "us"`, failing on the old code. *Why:* tomorrow's scheduled crypto session reads prices through it. Confidence 90.
