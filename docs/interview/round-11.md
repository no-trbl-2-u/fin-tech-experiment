# Round 11: crypto in the day-trading track (2026-12-11)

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

- ADR-0053 (Proposed) records these answers. Only the owner accepts it.
- Plan 36 tests a rule-based crypto day trade on past bars dated on or before 2024-12-02, after fees, the way plan 29 tested stocks. A paper stage is not plotted until that result is in and the owner decides.
- Not asked: the crypto pot's risk per trade, position cap and trade cap (plan 36 proposes the stock pot's rules, ADR-0051 and ADR-0052, as the test's defaults), and the yardstick the test is judged against (plan 36's open questions).
