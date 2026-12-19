# Crypto day-trading experiment CDT-0001: the AI crypto day-trader paper stage, plumbing and gross-failure check

- id: CDT-0001 (the first entry on the crypto day-trading paper list; it takes no number of the daily register and no line of the intraday list)
- date written: 2026-12-11, before any crypto paper order has been sent and before any code of the stage is built (only `config/crypto_daytrade.yaml` exists)
- status: not run. Chunks 37.2 to 37.10 of plan 37 build the stage; 37.11 runs the dry session and, on the owner's word, the first session with paper orders, then writes the two scheduled tasks, which the owner arms.
- law: spec `plan/37-crypto-day-trading-paper-stage.md`; ADR-0056 (Proposed: only the owner accepts it); ADR-0054 (Proposed: the crypto day is the UTC day, item 2); ADR-0049 item 4 (the paper stage is judged at the charter's stage 3, as the stock pot's was); `CHARTER.md` section 5, stage 3 (paper trading); the owner's answers in `docs/interview/round-11-crypto.md`, questions 8 to 13.
- kind: a paper run, not a backtest. Attempt count: none. The daily count and the intraday list (plans 29 and 36) do not move, and no rule of the daily loop changes.

Everything above "Result" is fixed now. A changed rule, limit, window or pass mark is a new dated entry.

## Hypothesis

Run on live Alpaca crypto prices and news for at least a month, the pipeline of a scheduled Claude session, one refusing order script, a resting stop on every coin held, a flatten job and a daily record sends and records every order, fill, refusal and flatten without a mismatch, without a breach of the pot's limits, and with the pot flat by 00:00 UTC every day. This is a claim about plumbing. It would be wrong if any order left by another path, any limit was passed, a coin stayed held past 00:00 UTC, or a day's record did not reconcile.

The AI's profit and loss is reported and is not tested for an edge: a month of one AI on a $2,000 pot cannot show one (ADR-0037). The charter's stage 3 is "a plumbing and gross-failure check, not an edge test".

## The pot

- **Money:** $2,000 of virtual money, apart from the stock pot ($2,000, prefix `dt-`) and the daily sleeve, inside the one Alpaca paper account.
- **Names:** every order's client order id starts with `cdt-`; every ledger record carries the broker `alpaca_paper_cdt`; the ledger travels on the branch `crypto-ledger`.
- **Counted by the pot's own fills:** positions come from the `cdt-` orders' fills, never from the account's position list (the daily sleeve may hold BTC/USD or ETH/USD).

## Limits

Read from `config/crypto_daytrade.yaml` and `config/limits.yaml`, not retyped as a rule here. The numbers in force when this entry was written:

- Risk a trade: 0.5% of the pot's equity at the stop.
- Position cap: 50% of the pot's equity in one coin.
- Trade cap: none a day (ADR-0056 item 5). Entries end with the entry window, cash, the daily loss stop, a latch or a refusal of the order script.
- Daily loss stop: 3% of the pot's equity, reset at 00:00 UTC (`config/limits.yaml`, ADR-0038).
- Drawdown latches: the de-risk and halt lines of `config/limits.yaml` (15% and 22% when this was written), measured on this pot. `config/limits.yaml` is not edited: the pot's own numbers are passed in memory, as for the stock pot.
- Long only, no leverage, paper only.

## Session hours, and why

- **Session:** one scheduled Claude session every day, weekends included, from 13:00 to 21:00 UTC (08:00 to 16:00 New York). The last entry is at 20:30 UTC. The flatten acts from 23:55 UTC, so the pot is flat by 00:00 UTC. The crypto day is the UTC day (ADR-0054 item 2).
- **Why these hours (owner, Q10):** they are the busiest 8 hours. Measured on Alpaca hourly bars of BTC, ETH, XRP, DOGE, SOL, LINK, AVAX and LTC against USD, 2024-06-01 to 2024-12-02 (before the holdout), close times volume by UTC hour: 13:00 to 21:00 UTC held 46.4% of the day's dollar volume.
- **Later, not built here:** short sessions every hour round the clock, if the owner's Claude allowance allows (Q10).

## Exits

- **Entry:** a market buy, time in force `gtc`, fractional quantity.
- **Resting stop:** when the buy's fill is recorded, the script sends a `gtc` stop-limit sell of the quantity the pot actually holds. Alpaca takes a buy's 0.25% fee in the coin, so the held quantity is the filled quantity less that 0.25%. The stop-limit's limit price is the stop less 1% (`stop_limit_band_pct`).
- **Target:** not an order. Each time the session looks it reads the latest trade; at or above the target it cancels the stop, waits for the cancel, then sells at market.
- **Flatten:** from 23:55 UTC the flatten cancels every `cdt-` order, waits for the cancels and sells every coin of the pot at market. After 00:00 UTC it only looks.
- A stop-limit that does not fill (the price fell more than 1% below the stop inside the bar) is sold by the session or the flatten.

## Coins

Any coin Alpaca lists as tradable against USD (`<COIN>/USD`), read once a session. The stablecoins DAI, PYUSD, TUSD, USDC, USDG and USDT are dropped: they are not coins to trade here. The owner's rule (Q12): any coin while Alpaca's fee is a percentage of the trade; if the fee were a fixed amount, only the top 5. This is read again if Alpaca's fee changes.

## Costs

From `config/costs.yaml`, Alpaca's crypto fee tier 1 (checked 2026-12-03): taker 0.25% a side, maker 0.15%. The pot sends market buys and market sells, so it pays the taker fee: the buy's fee in the coin, the sell's in dollars. Spread and slippage are not added: they are what the market gives, read from the fills.

## The stage 3 gate

From `CHARTER.md` section 5, stage 3, unchanged and not re-set here:

- at least 1 month on live prices;
- at least 30 paper fills;
- drawdown at most 75% of SPY's on the same dates;
- return shortfall inside the tracking-error interval.

It is a plumbing and gross-failure check, not an edge test. A failed gate goes back one stage and counts as an attempt (charter, ADR-0025).

## Yardstick

SPY on the same dates decides the gate (owner, Q8). BTC held on the same dates is reported beside it and gates nothing.

## Metric

Counted and reported, none of them scored against a gate other than the one above:

- Per day: decisions written, orders sent, refusals (each with its code), fills, exits by stop, by target and by flatten; the pot's profit and loss; SPY's and BTC's return the same UTC day.
- Fees paid, in the coin and in dollars.
- Reconcile: `cdt-` orders in the account that the ledger lacks, and the reverse; the pot's cash and coins against the account's `cdt-` fills.
- Process: sessions that failed or ended early, flatten runs that left a coin, orders without their resting stop, the session's use of the owner's allowance (read in the dry session).

## Gross-failure lines

Any one of these found in the record is a failure of the plumbing and stops the stage until the owner decides:

- A position of the pot still open past 00:00 UTC, or a flatten that exits non-zero without an issue opened.
- A buy without its resting stop for longer than one look of the session (the `refresh` step must have placed it).
- An order sent outside paper, or an order of the pot sent by a path other than `scripts/crypto_order.py` and `scripts/crypto_flatten.py`.
- A fill in the account with a `cdt-` id that the ledger lacks.
- The pot breaking a limit: risk a trade, the 50% cap, an entry while the daily loss stop or a latch was set, or the drawdown reaching the halt line.
- The stock pot, the daily loop or the paper run changed by the presence of `cdt-` orders.

No profit line is set. A negative month is reported and is not by itself a failure of the plumbing.

## Data window

- Data: Alpaca's live crypto bars, quotes, trades and news, read at the time of each session and stamped with their fetch time. No past data.
- Window: from the first session with paper orders (date not set; it waits on the owner's word) for at least a month, then the owner's call. The dry session is dated separately and is not in the window.
- Holdout (2024-12-03 to 2026-12-02): not touched and not named by any step. The hours were measured on bars up to 2024-12-02.

## Known biases

- Alpaca's venue only: its crypto prices and volumes are one venue's, not the whole market's, so thin coins can fill worse than their price suggests.
- One session covers about 46% of the day's dollar volume; the other 54% is not traded by this pot.
- The picks are an AI's, not a fixed rule: a month of them cannot be repeated or tested for an edge.
- A short month: 30 fills and one month show plumbing, not skill.
- The hours were measured on 8 large coins over 2024-06-01 to 2024-12-02; the busiest hours may have moved.
- Paper fills are not real fills: a paper market order may fill better than a real one on a thin coin.

## Result

Dry session and first live paper session run 2026-12-11 (one session, two parts). Session note: `docs/experiments/crypto-sessions/2026-12-11.md`.

- Dry session:
  - Date run: 2026-12-11, 19:22 to 19:53 UTC.
  - Allowance used: no helper; one Claude session (the owner's chat session, not the scheduled task).
  - Commands run, decisions written, refusals: ledger pull (no_branch), status and refresh clean; scan, bars and quote all failed (alpaca-py needed its `CryptoFeed` enum, not the string "us"; fixed on main by 02a63fd and PR #243). After the fix: one decision `2026-12-11-1-BTC.json`, written as a plumbing test with no setup (owner's word 19:50 UTC), `buy --dry` gave dry_run, sent false, sized by the position cap (1000 USD); `crypto_flatten.py --dry` gave dry_run. No refusal.
  - Notes: the first ledger push created `crypto-ledger` (owner allowed the push, 19:53 UTC).
- First session with paper orders:
  - Date run: 2026-12-11, live paper 19:53 to 21:00 UTC on the owner's word ("Test dry buy, then live"). No setup appeared, so no paper order was sent.
  - Orders, fills, stops placed, flatten, reconcile: none, none, none; nothing to flatten; `crypto_report.py` reconciled true, equity 2000.0. The first paper order is still to come.
  - 2026-12-12: the first paper order was sent. BTC/USD buy `cdt-2026-12-12-1-e63f2bd7` filled 0.020654518 at 48230.17 (16:15 UTC, 995.64 USD, sized by the position cap) with its resting stop placed in the same command; the stop filled at 48024.62 (seen 16:53 UTC), result -9.20 USD. Session note: `docs/experiments/crypto-sessions/2026-12-12.md`.
- Schedule:
  - Armed on: pending (waits on the owner's word)
- Month's record against the gross-failure lines and the stage 3 gate: pending

## Changes on 2026-12-12 (the owner's word)

Dated 2026-12-12, before the day's session. No limit, config value or order path is changed by this entry.

- Schedule: the task "Crypto: Trader 8h (Paper)" is armed and fires daily a few minutes before 13:00 UTC; the flatten task runs from 23:55 UTC. It was created on 2026-12-11 and last fired that day at 20:58 UTC, so the "Armed on: pending" line under Result is out of date; that line is left as it is for the owner or the next session to fill.
- Prompt of "Crypto: Trader 8h (Paper)" (not in the repo; this is its record): a wake-up paragraph is added. Whenever the session waits it first arms its own wake-up for the time it waits for, never ends a turn on a background wait, and arms one for 21:05 UTC before the last hour, then runs the End steps and lands the files by one pull request. Why: the stock session of 2026-12-11 ended on a background wait and wrote no day record. A second paragraph says the estimate logged at each check is a record only and nothing is bought or sold because of it. The final message also lists each early sale and the count of estimates.
- Dust: the pot held two fee remainders after 2026-12-11 (BTC/USD 1.3e-10 and ETH/USD 3.375e-10, no stop). `crypto_order.py status` now marks such a row `dust`, the skill says a dust row is not a position and the coin may be bought, and `crypto_estimate.py` leaves dust out. The order script already allowed a buy of a coin held only as dust; that is unchanged.
- The position cap stays 50% of equity for now (owner, 2026-12-12); ADR-0063 is Proposed and not acted on.

## 2026-12-12: the shadow book (the owner's word, record only)

Dated 2026-12-12, before the day's session. The owner asked to see, "just to learn", what the day would have been if the agent had made its own decisions and trades, beside the actual trades.

- What it is: `scripts/crypto_shadow.py` keeps a hypothetical book for the day in `results/cryptotrade/shadow/DATE.jsonl`. It starts each day at the real pot's equity, all cash. In it the session may buy and sell by its own judgment alone, free of every trading rule (any Alpaca USD coin, any size up to the shadow cash, any time, no stop or target needed). Long only, no leverage.
- What it is not: no order is sent, cancelled or changed because of it, and no real decision is made to match it. No limit, config value or order path is changed. Acting on it would need a new ADR.
- How it is read: the day's analytics carry a `shadow` block (shadow result, actual result, the difference) and the weekly page shows it per day. All of it is marked hypothetical.
- Why it proves little: the shadow fills at the last price with the taker fee and no spread or slippage, so it is flattered against the real pot; the real pot is also held back by rules the shadow is free of, which is the point of the comparison but means a better shadow day is not evidence the rules are wrong; one day, or a month, of an AI's picks cannot be tested for an edge (see Known biases).
- Prompt of "Crypto: Trader 8h (Paper)": a paragraph on the shadow book is added, and the day's shadow file is added to the files landed.

## Records per session from 2026-12-11 (plan 40, A11 and A16, crypto trader)

Added with the skill's sections "Candidates and helper answers" and "End-of-session records". Nothing here changes a trading rule, a limit or an order path: `buy`, `status`, `refresh` and `sell-target` of `scripts/crypto_order.py` and every line of `scripts/crypto_flatten.py` work as before. From a live session on, these files exist for each session day `DATE` (the UTC date), all in the track's own folder `results/cryptotrade/`: `analytics/DATE.json` (written by `scripts/crypto_analytics.py`: each trade's time in trade, exit kind, furthest move for and against in R, quote age and delays; passed-over candidates marked hypothetical; BTC/USD over the config's 13:00 to 21:00 UTC window beside the pot's own day; the day's fees), `calls/DATE.jsonl` (one line for each pot script run, written by the scripts themselves, names only), `candidates/DATE.jsonl` (each coin looked at and what became of it, with the helper answers, written through `crypto_order.py candidates add`), `stamps/DATE.json` (the commit, the skill and config hashes, the model id and task name when known) and `traces/DATE.json` (counts and times from the session's own transcript; never a message or a tool's output). The weekly review reads all five folders by default. A command that fails is said in the note as "no analytics today", "no stamp today" or "no trace today" and never stops the session or holds up a `buy`, a `sell-target` or the flatten. The dry session writes no analytics, stamp or trace; the call-log and candidate lines its scripts wrote as it ran stay. The scheduled tasks' prompts are not covered by this entry; they are changed separately. These records are data about what the session did, not a rule, a limit or evidence of an edge.

Dated 2026-12-19, departures are logged. The crypto track has the stock track's departures log: `crypto_order.py departures add --step --did --why` appends one line to `results/cryptotrade/departures/DATE.jsonl` (UTC date, git-ignored, landed by name with `git add -f`), the day's analytics carry the lines and the weekly review counts and shows them. The crypto-trader skill gained a section telling the session to log every departure from a skill step, as additions only. Logging a departure is not permission for it: no limit, config value, rule or order path changed, and the command sends nothing and reads no key.
