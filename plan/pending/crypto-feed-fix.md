---
date: 2026-12-11
---

## Decisions
- **D?cpt-feed-enum-test** · 2026-12-11 · (bug, found independently by the first dry crypto session) `engine/cryptotrade/data.py` passed the feed to alpaca-py as the string "us", so every quote, trade and bar call raised AttributeError. Main fixed it first (02a63fd, `data._feed()`, see `plan/pending/fix-crypto-feed-enum.md`); this change keeps main's code and adds only a check: `tests/test_crypto_order.py`'s fake client asserts `feed.value == "us"` on every quote, trade and bar call, which fails on the old string. *Why:* the scheduled crypto session reads every price through it. Confidence 90.
