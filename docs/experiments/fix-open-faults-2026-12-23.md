# fix-open-faults: four faults of the paper tracks, found 2026-12-22

Paper only. No limit, config file or strategy rule changed. One exit rule of the options pot changed on the owner's word (row 2).

| # | Track | Fault | Cause | Fix |
|---|---|---|---|---|
| 1 | Day trader | Flatten `read_failed` on 2026-12-21 and 2026-12-22; RBLX and RIVN held overnight (#285) | The order read began five days back to the minute and cut a buy from its later sell (AMD, 2026-12-16), so the pot looked net short | `engine/alpaca_adapter.py`: read again from 10, 20, 40, 80 days back on a net short; stocks, crypto and spreads alike. Still fails closed |
| 2 | Options | The session of 2026-12-22 died a minute after its entry; nothing watched the target or the stop | It waited on a scheduler that lives in its own process and ended its turn | Prompt and skill: wait in the foreground in one turn. `scripts/spread_guard.py` also closes at the target or the stop (owner, 2026-12-23) |
| 3 | Options | The one stock decision refused `bars_unavailable` (AMZN); any stock would be | Daily bars were asked for up to the present with no feed; the free plan serves the whole market's bars only 15 minutes old or more (`docs/ACCOUNT-FACTS.md`) | `engine/spreadtrade/quotes.py`: SIP, ending 16 minutes back |
| 4 | Buy and hold | Reconcile 19.2 to 19.3 high every day since 2026-12-18 (#289) | The starting-cash repair of 2026-12-16 ran before crypto sale fees were taken out of the account's cash; 19.37 of fees went into the note | `engine/reconcile.py`: the repair may correct its own note. The note itself is written by one hand-run of the `paper-run` workflow |

## Evidence

- Row 3: IEX was not used because it carries a few percent of the volume. AMZN, 2026-12-14 to 2026-12-22, close x volume a day: 9.4 to 23.7 billion dollars on SIP, 0.27 to 0.44 billion on IEX, against a floor of 0.5 billion. On IEX the floor would refuse one of the most traded stocks.
- Row 4: replayed on a copy of the `paper-ledger` (7 fills, the cash of 2026-12-22 01:18 UTC). Before: 19.21 apart. The correction writes 99,999.62 for 99,980.41. After: agrees within the $1.00 tolerance.
- Row 3's cause is inferred: the refusal kept only the error's type (`APIError`). The rule is Alpaca's own (market data FAQ). Confidence 85. The first stock decision after this lands confirms it.

## Result

Pending: the flatten of 2026-12-23 (15:50 New York), the first options session under the new prompt, the first stock spread decision, and the reconcile after the note is corrected.

## Known and not fixed here

- On an early close (2026-12-24, 13:00) the options guard does not act; that day's session is the only closer (`docs/specs/options-schedule.md`).
- The day trader's report says `daily_ledger_unreadable` on days with an options order: `osp-` orders are not named as another pot's there.
- The day trader's report reads one window from midnight five days back and could show a false `position_mismatch` after an overnight hold.
