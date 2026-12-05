# Open questions

A question stays here until an ADR or the charter settles it.

| # | Question | Raised | Blocks | Needed to answer |
|---|---|---|---|---|
| Q4 | Is shorting in scope for version 1? It needs a margin account with $2,000 at any broker. Budget is $2,000 (ADR-0005) but the first stake is $500 (ADR-0006), so shorting is out at first. Round 2: excluded "for now" (ADR-0010); owner not sure when to decide. Round 4: stays parked until a buy-only strategy passes stage 1; later an on/off switch in simulation only. | Round 0 follow-up | Shorting strategies | The shakedown testing shorting on Alpaca paper, then the owner's choice. |
| Q6 | Does Alpaca's customer agreement allow AI-driven trading on the owner's own account? Re-checked 2026-12-04: self-directed, API trading is a stated service, no ban found (confidence 80). Paper shorting documented. Still open: whether an AI-run program is a "third party" needing a POA. | ADR-0004 | Live adapter only (paper unaffected) | A written answer from Alpaca support, asked by the owner before any live stake. See `docs/ACCOUNT-FACTS.md`. |
| Q7 | Monthly ceiling for data and hosting. | Round 1 | Paid data, rented server | The owner, "when we get there". |
| Q11 | Tooling for live trading: where live keys live (T2), live runtime (T10), SMS alert service, stronger kill switch. T4, T6, T7, T11 settled for paper (ADR-0022). | Engine map | Live trading | Before the first real stake. |
| Q-AUD-1 | How is "least loss spikes" measured? Max drawdown only (today), CVaR95 (daily and 21-day) as main test with max drawdown as ceiling, Ulcer index, or pass 2 of 3. Recommended: CVaR95 as main test, max drawdown as ceiling, Ulcer reported. | Audit 2026-12-05 | Gate, ranking | The owner's choice; evidence in `docs/experiments/analysis-audit-2026-12-05.md`. |
| Q-AUD-2 | Evidence bar for daily rule changes. Recommended: at least 60 forward days, a 20-session dwell, at most 1 change per 20 sessions, a DSR bar, an owner override, and a "never change" shadow baseline. Partly supersedes ADR-0030. | Audit 2026-12-05 | Daily loop | The owner's choice, then an ADR. |
| Q-AUD-3 | What must paper trading prove? 3 months detects only about 79%/yr excess over SPY. Recommended: paper checks the plumbing and gross failure; the edge claim rests on long history plus the forward record. Touches ADR-0006 and ADR-0021. | Audit 2026-12-05 | Stage 3, review date | The owner's choice, then an ADR. |
| Q-AUD-4 | Accept or reject the Proposed ADRs 0027-0031 and 0033. | Audit 2026-12-05 | Doc consistency | The owner. |
| Q-AUD-5 | Is the holdout still unspent? Result files for 0001 and 0002 span 2024-12-03 to 2026-12-02 for SPY hold and SPY trend. Recommended: move the holdout bars to a sealed file and record the exposure. | Audit 2026-12-05 | Holdout use | The owner. |
| Q-AUD-6 | Runtime drawdown limits before any live adapter. Recommended: halt at 22% or less from peak, de-risk at 15%, a daily stop of 3-4% that cuts exposure, and a latched permanent stop. Supersedes ADR-0017 values. | Audit 2026-12-05 | Live | The owner (CHARTER s9). |

## Closed

| # | Question | Closed by |
|---|---|---|
| Q9 | Holdout length with all-history windows | ADR-0025 (accepted): newest 2 years, fixed. |
| Q10 | Tax treatment for reports | ADR-0025 (accepted): show pre-tax and after-tax; rate is a dial, starts at 24%. |
| Q2 | Is Robinhood the right broker? | ADR-0004 (accepted): build against Alpaca's practice account first. |
| Q3 | Approval mode | ADR-0013 (accepted): unattended from the start. |
| Q5 | Is crypto in scope, and through which venue? | ADR-0010 (accepted): paper only at first, on Alpaca. |
| Q1 | How are the Anthropic shares kept out of the bot's reach? | Owner gave the symbol ANT (2026-12-02). Governor blocks ANT and options on ANT (`config/limits.yaml`). The bot is never connected to the account holding the shares (ADR-0004). |
| Q8 | Which yardstick rules? | ADR-0018 (accepted): S&P 500 only. |
