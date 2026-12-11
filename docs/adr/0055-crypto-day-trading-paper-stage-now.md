# ADR-0055: A crypto day-trading paper stage is built now, beside the one past-data run, with its own $2,000 pot

- Status: Proposed (owner's answers, 2026-12-11)
- Date: 2026-12-11
- Decided by: owner (`docs/interview/round-11-crypto.md`, questions 8 to 13)

## Context

ADR-0054 item 1 (Proposed) put a past-data test of a crypto day-trading rule (plan 36, I-0002) before any crypto day-trading paper order. On 2026-12-11 the owner asked to run that test and, at the same time, to start a crypto trader on paper, "to test both at the same time". The stock day-trader cannot trade crypto: its decision file, order script and adapter refuse a coin, and Alpaca has no bracket order for crypto.

## Decision

1. **Paper first is no longer required.** A crypto day-trading paper stage is built now and may start before the plan 36 result is in. This replaces ADR-0054 item 1 for paper orders only; plan 36's run still happens once, as planned. Real money is untouched: the charter's gates still stand before any real crypto order.
2. **One AI session a day, in the busiest 8 hours.** A scheduled Claude session runs 13:00 to 21:00 UTC, every day, weekends included: the 8 hours with the most dollar volume on Alpaca's venue (46% of the day, measured on hourly bars of 8 large coins, 2024-06-01 to 2024-12-02). Hourly short sessions round the clock are considered later, if usage allows. As ADR-0049 item 4 did for stocks, this applies ADR-0020 item 5's change to crypto day-trading paper orders; no API key is added.
3. **Exits without brackets.** Each buy is followed by a resting GTC stop-limit sell at the stop. The session sells at the target while it runs (it cancels the stop first). A scheduled flatten cancels every crypto pot order and sells every crypto pot coin from 23:55 UTC, so the pot is flat by 00:00 UTC (ADR-0054 item 2).
4. **Any Alpaca USD coin.** Alpaca's crypto fee is a percentage of the trade (tier 1: maker 0.15%, taker 0.25%), so by the owner's rule ("percentage based: any coin; static: top 5") every tradable `<COIN>/USD` pair is allowed; stablecoins are not coins to trade here.
5. **Its own $2,000 and its limits.** The crypto pot is $2,000 of virtual money, separate from the stock pot and the daily sleeve, with its own ledger. Risk a trade 0.5% of the pot's equity; one coin at most 50% of the pot's equity; no daily trade cap; the 3% daily loss stop resets at 00:00 UTC; the drawdown latches as for the stock pot.
6. **Yardstick.** The crypto results, past and paper, are judged by the charter gate against SPY; BTC held is shown beside and gates nothing (owner, question 8).

## Options considered

- Past data first, paper after the result (ADR-0054 item 1): the owner chose both at once.
- Sessions at 00:00 UTC (where the past-data rule's range starts), or beside the stock session: the owner chose the busiest 8 hours.
- Hourly short sessions: kept for later, if the Claude usage allows.
- A stop only, no target after the session: not chosen.
- Top 5 coins by volume: the owner's rule picks any coin because the fee is a percentage.
- The past-data test's 25% cap: the owner chose 50%, as the stock pot has (ADR-0053).

## Evidence

- Alpaca crypto orders: `market`, `limit` and `stop_limit`, time in force `gtc` or `ioc`, fractional quantity (Alpaca docs, "Crypto Orders", `us/docs/crypto-orders`, read 2026-12-11; confidence 85). No bracket or OCO order is listed there.
- Alpaca crypto fees: the tier table and that the fee is charged in the asset received, so a buy's fee is taken in the coin (Alpaca docs, "Crypto Fees", `us/docs/crypto-fees`, read 2026-12-11; `config/costs.yaml`; confidence 90).
- Busiest hours: Alpaca hourly crypto bars of BTC, ETH, XRP, DOGE, SOL, LINK, AVAX and LTC against USD, 2024-06-01 to 2024-12-02 (before the holdout), close x volume by UTC hour: 13:00 to 21:00 UTC held 46.4% of the day's dollar volume; each coin's best 8-hour window started between 11:00 and 14:00 UTC. One sample of six months on one venue (confidence 60).
- The stock day-trader's code and where it refuses a coin: plan 37, "What exists".

## Consequences

- A crypto pot, its ledger branch, its order and flatten scripts and a crypto trader skill are built (plan 37). The stock day-trader is unchanged.
- Coins bought after 21:00 UTC never happen; a position open after the session has only its resting stop and the 23:55 UTC flatten.
- Two scheduled tasks a day, every day, use the owner's Claude allowance.
- Paper results are evidence of plumbing and gross failure (charter stage 3), not of an edge.
- What would change it: the plan 36 result, the first month on paper, or Claude usage that allows or forbids hourly sessions.
