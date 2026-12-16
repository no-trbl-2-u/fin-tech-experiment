---
date: 2026-12-16
---

## Footguns
- **crypto-qty-step-remainder** · Alpaca's crypto quantities stop at 9 decimals while the buy's coin fee leaves more, so held, sold and account quantities differ by under 1e-9 a fill and an exact or 1e-12 comparison of coin quantities fails (daily-run refusal 2026-12-15, broker 403 on sells 2026-12-13, trades never closed in the crypto report 2026-12-15) → compare coin quantities with one QTY_STEP (1e-9) of slack for each fill, and cap a sale at the account's quantity · seen 3× · last 2026-12-16 · open
- **shared-account-other-track-prefix** · The stock and crypto day-trading pots share the daily run's paper account, so a reader that knows only its own client order id prefix counts the other pot's orders as unknown (daily run before 37.10, daytrade report `daily_ledger_unreadable` 2026-12-14 and 15) → any reader of the account's orders takes both `dt_filter.PREFIXES` out by name, never by "not mine" · seen 2× · last 2026-12-16 · open
