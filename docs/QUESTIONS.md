# Open questions

A question stays here until an ADR or the charter settles it.

| # | Question | Raised | Blocks | Needed to answer |
|---|---|---|---|---|
| Q4 | Is shorting in scope for version 1? It needs a margin account with $2,000 at any broker. Budget is $2,000 (ADR-0005) but the first stake is $500 (ADR-0006), so shorting is out at first. Round 2: excluded "for now" (ADR-0010); owner not sure when to decide. | Round 0 follow-up | Shorting strategies | The shakedown testing shorting on Alpaca paper, then the owner's choice. |
| Q6 | Does Alpaca's customer agreement allow AI-driven trading, and does its practice account allow shorting? | ADR-0004 | Live adapter | Phase 3: read the agreement and test in the practice account. |
| Q7 | Monthly ceiling for data and hosting. | Round 1 | Paid data, rented server | The owner, "when we get there". |
| Q9 | Test window length for the gate (ADR-0019 fixes the numbers and a 2-of-5-year holdout). | Round 1 | Experiment register | Data depth per asset class; Alpaca free history starts 2016. |
| Q10 | Tax treatment for reports (placeholder 24% in config/costs.yaml). | Shakedown | Charter money section | The owner's choice. |
| Q11 | Tooling for live trading: where live keys live (T2), live runtime (T10), SMS alert service, stronger kill switch. T4, T6, T7, T11 settled for paper (ADR-0022). | Engine map | Live trading | Before the first real stake. |

## Closed

| # | Question | Closed by |
|---|---|---|
| Q2 | Is Robinhood the right broker? | ADR-0004 (proposed): build against Alpaca's practice account first. |
| Q3 | Approval mode | ADR-0013 (proposed): unattended from the start. |
| Q5 | Is crypto in scope, and through which venue? | ADR-0010 (proposed): paper only at first, on Alpaca. |
| Q1 | How are the Anthropic shares kept out of the bot's reach? | Owner gave the symbol ANT (2026-12-02). Governor blocks ANT and options on ANT (`config/limits.yaml`). The bot is never connected to the account holding the shares (ADR-0004). |
| Q8 | Which yardstick rules? | ADR-0018 (proposed): S&P 500 only. |
