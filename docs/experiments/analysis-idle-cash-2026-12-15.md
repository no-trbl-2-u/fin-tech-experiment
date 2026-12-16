# Analysis: what leaves money idle in the three paper tracks (2026-12-15)

Asked by the owner, 2026-12-15: what keeps money idle in each track, whether a trade an agent wanted was missed because cash sat in a position, and whether the logs are enough to say. An analysis of records already written: no rule, limit or order changed, the holdout was not read, and it is not an attempt. Paper only.

Read: `origin/paper-ledger` (36 records), `origin/daytrade-ledger` (109), `origin/crypto-ledger` (489) at 2026-12-15 19:12 UTC; `results/daytrade` and `results/cryptotrade` on `main`; the day files of 2026-12-15 in pull requests #279 and #280; QQQ day bars (IEX, adjusted) for the volatility figure. "Invested" below is the cost basis of open positions, rebuilt from the fills.

## Cause, by track

| Track | What sets the size | Evidence | Idle |
|---|---|---|---|
| Daily ETF | The rule's weight: 15% volatility target over QQQ's 21-day volatility, rounded down to a 25% step (`engine/strategies.py`, `VolTarget.scale`) | Every `decision` holds `targets: {QQQ: 0.25}`. Volatility 46.6% (closes to 2026-12-04) and 40.2% (to 2026-12-11): unrounded weight 32% and 37%, rounded to 25% | About $1,500 of $2,000, all day, every day. Of it about $250 is the rounding. Cash earns nothing (ADR-0043 is Proposed) |
| Stock day trader | The $10 risk a trade (0.5% of the pot) | 10 of 10 buys: `qty` equals `risk_qty`; `cap_qty` and `cash_qty` were always larger. Average buy $397 | Session average invested $1,497, $372, $379 (2026-12-11, 14, 15 to 19:12 UTC). Flat outside 09:35 to 15:50 New York by rule |
| Crypto day trader | The 50% cap a coin | 8 of 8 buys: `decided_by: position_cap`. The risk rule alone would have allowed $997 to $2,982 | Never above 50%. One coin at a time on every day. Trades lasted 8 to 85 minutes but one; session average invested $0, $79, $907, $991, $134 |

## Was a wanted trade missed because cash was tied up

- Daily ETF: does not apply (one symbol).
- Stock, 2026-12-11: four buys used $1,866 by 12:05 New York and sat until the flatten. Nothing was entered after. No skip log exists for that day, so what was wanted is not known (ADR-0062 followed from this day).
- Stock, 2026-12-14: 21 passed over, none for cash or the cap; hypothetical results 2 gains, sum -10.8 R. 2026-12-15: 19 passed over, none for cash or the cap; 14 with a result, 2 gains, sum -4.7 R.
- Crypto, 2026-12-14: 3 candidates logged `cap` while BTC sat 34 hours with no stop. The session note says `cap` stood for "entries stopped by a failure" (the broker refused every sell); $991 was free. The shadow book for the day: -$13.11. 2026-12-12 and 2026-12-15: none passed for cash or the cap. 2026-12-11 and 2026-12-13: no skip log.
- One refusal came from the size rule itself: SHOP, 2026-12-11, `zero_qty` ($9.87 at risk bought no whole share at $9.91 from the stop). No result is on record for it.

## Are the logs enough

Enough for the cause: each stock decision holds the three candidate sizes, each crypto decision names the binding limit, each ETF decision holds the target weight (not its inputs: plan 42). Enough for the missed-trade question only on days with a candidates file (stock 2 of 3 days, crypto 3 of 5). Not logged anywhere: a measure of idle cash. Not readable by the cockpit: the candidates and analytics files (they are on `main`; the Worker reads the ledger branches). Plotted: `plan/pending/plot-idle-cash-and-skips.md`.

## Found on the way

- The daily paper run of 2026-12-15 was refused over a coin remainder: `docs/experiments/fix-coin-remainder-2026-12-15.md`.
- The daily ledger has no starting-cash record: its three `reconcile` records are `ok: false`.
- Crypto day reports of 2026-12-13 and 2026-12-14 did not reconcile (67 and 114 differences, the sends the broker never took).

## Limits of this analysis

Three stock sessions, five crypto days and five daily runs: too few to judge a rule. Hypothetical results come from the fixed rule of `scripts/daytrade_analytics.py` and `scripts/crypto_analytics.py`, not from the session's own levels. The 2026-12-15 figures are of a day still open at the read.
