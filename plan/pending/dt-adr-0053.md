---
date: 2026-12-11
---

## Decisions
- **D?dt-adr-0053** · 2026-12-11 · ADR-0053 (Proposed) records the owner's round-11 answers. Decided by the owner; logged here for the record.
- **D?dt-position-cap-own-line** · 2026-12-11 · `[needs-user-call]` The 50% cap is `max_position_usd: 1000` in `config/daytrade.yaml`, and `scripts/daytrade_order.py` replaces `max_position_pct` in the limits it hands to sizing and to the governor with the pot's own share (`max_position_usd / pot_usd`). `config/limits.yaml` is not edited; a test pins that every other key is passed through unchanged. Spec 35 A7's 25 shares becomes 50 (the risk line binds). *Why:* the owner chose 50% "for the day-trading pot only", and the daily track reads the same limits file. Confidence 80.
- **D?dt-catalyst-tag** · 2026-12-11 · `[needs-user-call]` A decision's `reason` starts with `catalyst: earnings`, `catalyst: other` or `catalyst: none`. It is text in an existing field, not a new field, so the decision contract and the order script do not change today. *Why:* the owner's answer said each trade is tagged; a new required field could not be tested end to end before the first session. Confidence 70. A proper field is plotted.
