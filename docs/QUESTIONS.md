# Open questions

A question stays here until an ADR or the charter settles it.

| # | Question | Raised | Blocks | Needed to answer |
|---|---|---|---|---|
| Q1 | How are the owner's Anthropic shares kept out of the bot's reach? The owner chose "same account, code block only", but an outside agent cannot trade in the main Robinhood account at all (`docs/ACCOUNT-FACTS.md`), and the system is now being built against Alpaca (ADR-0004). | Round 0 | Nothing now | The owner's confirmation that the symbol block in ADR-0003 is enough, given the bot will not be connected to the account holding the shares. |
| Q3 | Approval mode. The owner does not want to approve every trade by phone. On Robinhood the setting is already off. On Alpaca there is no phone approval; any approval step would be one we build. | Before round 0 | Round 2 | Round 2: unattended from the start, or unattended after the test gates are passed. |
| Q4 | Is shorting in scope for version 1? It needs a margin account with $2,000 at any broker. No beginner's account of shorting was found in the research. | Round 0 follow-up | Asset scope, budget | Round 1 (budget) and round 2 (scope). |
| Q5 | Is crypto in scope, and through which venue? | Round 0 follow-up | Asset scope | Round 2. |
| Q6 | Does Alpaca's customer agreement allow AI-driven trading, and does its practice account allow shorting? | ADR-0004 | Live adapter | Phase 3: read the agreement and test in the practice account. |
| Q7 | Does "everything may change" in the tuning loop cover the risk governor's limits, and how do free tuning and the written-first test rule fit together? Claude's reading is in `spec.md` under "The tuning loop". | Pre-spec interview, 2026-12-04 | The tuning-loop spec (after version 1) | The owner's confirmation or correction of that reading. |

## Closed

| # | Question | Closed by |
|---|---|---|
| Q2 | Is Robinhood the right broker? | ADR-0004 (proposed): build against Alpaca's practice account first. |
