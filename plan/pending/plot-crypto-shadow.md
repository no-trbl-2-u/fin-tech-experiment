---
date: 2026-12-12
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?cpt-shadow** The crypto session can keep a shadow book: a hypothetical record, for one UTC day, of the trades it would make by its own judgment alone, free of every trading rule, beside the actual trades. The owner, 2026-12-12: "I just want tomorrow's run to compare what WOULD have been if the agent made their own decisions and trades vs. the actual trades"; the owner's answers the same day: no order is sent, the book is free of all trading rules, long only and no leverage, and the comparison shows in the day's analytics and on the weekly page. One script, `scripts/crypto_shadow.py` (`buy`, `sell`, `status`), imports no order path, reads no key and writes no ledger record; the book starts each day at the real pot's equity, all cash, and fills at the last price with the taker fee. The day's analytics carry a `shadow` block (shadow result, actual result, difference) and the weekly page shows it per day; all of it is marked hypothetical. Tests show each refusal, the arithmetic with the fee, that the ledger is not written, that the script holds no broker, and the analytics and weekly blocks with and without a file.
~~~
~~~ chunks
- [ ] **37.?cpt-shadow** A shadow book records what the session would trade by its own judgment, beside the actual trades, record-only · M · closes A?cpt-shadow · needs —
  - New `scripts/crypto_shadow.py`, `engine/cryptotrade/shadow.py`,
    `scripts/crypto_analytics.py`, `scripts/weekly/coin_track.py`,
    `.claude/skills/crypto-trader/SKILL.md`, `.gitignore`, their tests.
~~~
~~~ questions
- **Should the crypto session ever trade for real by its own judgment, outside the rules?** Default: no; the shadow book is record-only. It would need a new ADR and is the owner's call after the evidence.
~~~

## Decisions
- **D?cpt-shadow-own-script** · 2026-12-12 · (proposed) The shadow book is its own script and its own file under `results/cryptotrade/shadow/`, never the pot's ledger. *Why:* the ledger is the pot's record of real paper orders and feeds its limits; a hypothetical line there could change a real refusal. Confidence 85.
- **D?cpt-shadow-fresh-daily** · 2026-12-12 · (proposed) The book starts each day at the real pot's equity, all cash, and carries nothing over. *Why:* the owner asked to compare a run with the actual trades; the same starting point each day keeps the two comparable. Confidence 65; the owner did not say.
- **D?cpt-shadow-fills** · 2026-12-12 · (proposed) Shadow fills are at the last price with the taker fee, no spread or slippage, and the record says so. *Why:* it reads only the public price the estimate already reads; it flatters the shadow, which the analytics note states. Confidence 70.
