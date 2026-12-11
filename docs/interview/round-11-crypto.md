# Round 11 (crypto): crypto in the day-trading track (2026-12-11)

> This file holds the crypto questions of 2026-12-11. They were first written to `docs/interview/round-11.md` (pull request 233); a later commit (66b6043, another session's round on the stock pot's limits) wrote its own round 11 over that file. The text below is restored word for word from commit 0340e0c, with the later crypto question added at the end.

Asked through the question dialog on 2026-12-11 (UTC), after the owner asked to plot "the addition of day trading crypto". Answers are the owner's, as given. All are reversible; nothing is sent to a broker by any of them.

Terms taught first: Alpaca's crypto taker fee is 0.25% per side (`config/costs.yaml`, from Alpaca's crypto-fee page, checked 2026-12-03), so a $500 position costs about $2.50 per round trip, a quarter of $10 at risk; stocks pay $0. Crypto trades 24/7: no 09:30 opening range and no 16:00 close.

| # | Question | Answer |
|---|---|---|
| 1 | Test crypto day trading on past crypto bars first, or go straight to paper with the AI session? | Past data first (Claude's favourite, confidence 70). |
| 2 | Crypto never closes. When may the day trader hold crypto? | A 24-hour day: trades around the clock, flat once a day at a fixed time. (Claude's favourite was stock hours only, confidence 65.) |
| 3 | Which coins may it trade? | First answer, typed: "Why is it only a 'pair'?" Explained: a crypto price is one coin quoted in another currency, so "BTC/USD" is Bitcoin priced in US dollars; "pair" is only the name of that quote. Asked again as "which coins (priced in US dollars)": any coin Alpaca trades against USD. (Claude's favourite was BTC and ETH only, confidence 70.) |
| 4 | Same pot as the stock day trader, or a separate pot? (No favourite: the owner's money and risk.) | A separate pot. |
| 5 | How much virtual money in the separate crypto pot? (No favourite.) | $2,000. |
| 6 | When does the 24-hour crypto day end (flat, daily limits reset)? | 00:00 UTC (Claude's favourite, confidence 65): Alpaca's daily crypto bars end then. |

## What follows

- ADR-0054 (Proposed) records these answers. Only the owner accepts it.
- Plan 36 tests a rule-based crypto day trade on past bars dated on or before 2024-12-02, after fees, the way plan 29 tested stocks. A paper stage is not plotted until that result is in and the owner decides.
- Not asked: the crypto pot's risk per trade, position cap and trade cap (plan 36 proposes the stock pot's rules, ADR-0051 and ADR-0052, as the test's defaults), and the yardstick the test is judged against (plan 36's open questions).

## Added later on 2026-12-11: the liquidity floor

Asked through the question dialog after the dry run of plan 36 (chunk 36.9, a read-only run on 2024-11-04 to 2024-11-08) found no coin eligible. Terms taught first: the floor of $250,000 median daily dollar volume was set before any bar was seen; Alpaca's own venue reports far less than the whole market. Measured from Alpaca's daily bars, October and November 2024, median dollars a day: XRP about $204k, BTC about $188k, ETH about $98k, DOGE about $43k, SOL and GRT about $16k each, every other coin under $10k. So $250k left 0 coins; $100k, 2; $50k, 3; $25k, 4; $10k, 6. Only volumes were looked at to set this, no returns of the rule.

| # | Question | Answer |
|---|---|---|
| 7 | What floor should the crypto test use? | "Top 5 by volume each day": each UTC day, the 5 coins with the largest median daily dollar volume over the 30 prior days (warm-up and 95% slot coverage kept) are eligible. |

- Recorded in `docs/experiments/intraday-crypto-test-2026-12-11.md` (Floors) before the first run; built in `engine/intraday/crypto_floors.py` (`TOP_N = 5`).

## Added later on 2026-12-11: the yardstick, and a crypto trader on paper now

Asked through the question dialog after pull request 238 (the top-5 floor) went up. Terms taught first: the charter's "beat" (return at least SPY's, largest drop at most 75% of SPY's, worst-5%-days at most 75% of SPY's, after costs, same dates); no crypto paper trader exists (the stock day-trader refuses coins, and Alpaca crypto has no bracket order, an order holding the stop and the target together); one AI session cannot watch 24 hours.

| # | Question | Answer |
|---|---|---|
| 8 | Which test decides pass or fail for the crypto test? | "SPY gate, BTC beside" (Claude's favourite, confidence 75): the charter gate against SPY decides; BTC held is shown beside and gates nothing. |
| 9 | Run the one-time past-data test (36.10) after pull request 238 merges? Then: no crypto paper session exists; what should happen? | First: "Runs after 238 merges so long as it means I can still start the crypto trader session right now as well (to test both at the same time)". Then: "36.10 + plot paper trader": run 36.10 and plan and build a crypto paper trader now. (Claude's favourite was 36.10 only, confidence 65.) |
| 10 | When should the crypto AI session run? | "Find the busiest 8 hours to run the session in. With the caveat that we'll consider hourly short sessions if usage isn't hit too hard." Measured from Alpaca hourly bars of 8 coins, 2024-06-01 to 2024-12-02: 13:00 to 21:00 UTC (08:00 to 16:00 New York) held 46.4% of the day's dollar volume. |
| 11 | How should a crypto trade exit, with no brackets? | "Resting stop + watched target" (Claude's favourite, confidence 70): a GTC stop-limit rests at the stop, the session sells at the target, a flatten sells all at 23:55 UTC. |
| 12 | Which coins may the crypto paper trader buy? | "If the cost to buy/sell (alpaca's cost) is percentage based, then yes, Any Alpaca coin. But if the cost is static, then only the top 5". Alpaca's crypto fee is a percentage (tier 1: maker 0.15%, taker 0.25%; Alpaca docs, "Crypto Fees", read 2026-12-11), so: any Alpaca USD coin. |
| 13 | The crypto pot's limits? (No favourite: the owner's money and risk.) | First: "For now, crypto will have its own, separate 2k to work with and build". Asked again: "0.5% risk, 50% cap". |

- ADR-0055 (Proposed) records answers 8 to 13; plan 37 builds the paper stage. Plan 36 open question 1 is answered by 8.
