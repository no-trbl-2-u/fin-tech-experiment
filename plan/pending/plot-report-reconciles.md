---
date: 2026-12-16
---

## Notes
- Built on the owner's word of 2026-12-16 ("figure it out, fix it, merge it") after the failures of 2026-12-14 to 2026-12-16; log `docs/experiments/fix-report-reconciles-2026-12-16.md`. No chunk number; the close follows once it is numbered.

## Decisions
- **D?dt-report-skips-crypto-pot** · 2026-12-16 · The day-trading report counts the crypto pot's orders and does not look them up in the daily ledger or call them foreign. *Why:* the flatten run exited 1 with `daily_ledger_unreadable` on 2026-12-14 and 15 over `cdt-` orders alone; the crypto pot reconciles its own orders. *Would change it:* a third track in the account. Confidence 85. `[needs-user-call]`
- **D?crypto-not-received-is-refused** · 2026-12-16 · The crypto report treats a send whose `order_final` says `not_received` as refused. *Why:* 114 such sends made the report of 2026-12-15 unreconciled; `engine/reconcile.py` already treats them so for the daily ledger. *Would change it:* Alpaca listing an order after a `not_received` final. Confidence 85. `[needs-user-call]`
- **D?crypto-trade-closes-within-a-step** · 2026-12-16 · A crypto trade closes when what was sold is within one quantity step (1e-9) a sale of what was held; its stop is its own. *Why:* a floored sale left 5e-10 and the trade stayed open across days, so the report and analytics of 2026-12-15 paired the wrong fills. *Would change it:* a broker quantity step other than 9 decimals. Confidence 80. `[needs-user-call]`
