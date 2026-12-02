# Round 0: situation (2026-12-02)

Asked through the question dialog. Answers are the owner's, as given. Summary confirmed by the owner the same day.

| # | Question | Answer |
|---|---|---|
| 1 | What should this trading experiment achieve in its first year? | Small, steady gains. (Offered: learn first, gains second [Claude's favourite]; small, steady gains; beat the market; not sure yet.) |
| 2 | Have you owned stocks, funds or crypto before? | "I own one stock (5 in Anthropic ... because I believe in the company that made you). I also, NEVER want these stocks touched. I want to hold my ANT stocks for a long time or at least handled manually." |
| 3 | When might you need the money in this experiment back? | Never, it is spare money. |
| 4 | If this account went to zero, what would that affect in your life? | Nothing, I would be annoyed. |
| 5 | How should "never touch the Anthropic shares" be enforced? | "Same account, code block only. But at some point I want to discuss just how much of a bottleneck and things we can't do in Robinhood. If it's bad enough, we can consider another broker that fits better with what we're trying to do." (Claude's favourite was a separate account plus a code block.) |
| 6 | How much time do you want to spend on it each week? | "Early on, probably daily check-ins. Once it's running smoothly, about 1hr a week." |
| 7 | Comprehension check: what did the research say about trading on news before the market moves? | "Others are faster." Correct. |
| 8 | What next? | "Robinhood limits first, then another research pass to see what other people are doing in fin-tech." |

## Noted outside the dialog

- The owner does not want to be the bottleneck: approving every trade on a phone is too slow for what they imagine. Parked for round 2 (approval mode) and the broker-fit discussion.

## Assumed by Claude, confirmed in the playback

- None of the money is borrowed.

## Not yet asked

- What the owner did the last time something they held fell sharply. Not applicable yet: the only holding is a long-term one.
- Comprehension check on AI agents against an index fund.

## Outcome

- Proposed: ADR-0002 (goal), ADR-0003 (Anthropic shares are off limits).
- Open: Q1 and Q2 in `docs/QUESTIONS.md`.

## Follow-up the same day

After a briefing on Robinhood's limits and a nine-lane research pass (`research/practitioner-pass.md`), asked through the dialog:

| # | Question | Answer |
|---|---|---|
| 9 | Which broker should the trading system be built and tested against? | Alpaca, practice account first. (Claude's favourite. Also offered: stay on Robinhood; both; not sure yet.) Proposed as ADR-0004. |
| 10 | Save today's work to the repo? | Commit and merge it. |

The owner also asked the research pass to find a broker with MCP or API access that allows shorting, with cheaper crypto as a lesser wish.
