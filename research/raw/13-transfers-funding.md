# Lane 13: Moving money and positions between Robinhood and another broker
Checked 2026-12-02. Robinhood pages are marketed "us/en" help-center pages; figures change, re-check in app.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Outgoing ACATS (full or partial) costs $100, debited from RH cash (else from outside broker if its policy allows). Fee schedule says $0 before 2026-04-04. | https://robinhood.com/us/en/support/articles/transfer-your-assets-out/ ; https://cdn.robinhood.com/assets/robinhood/legal/RHF+Fee+Schedule.pdf (latter seen only via search summary) | 85 |
| Outside broker must initiate ACATS; DTC/transfer-agent methods do not work. RH DTC no. 6769. | transfer-your-assets-out (above) | 90 |
| Full transfer: account put on hold, buying/selling and cash deposit/withdraw locked. Partial: the whole position in the affected security is frozen (incl. its options) until done; account not held. | same | 90 |
| Fractional shares and crypto cannot transfer. Full transfer sells fractionals and sends cash as a "residual" (swept roughly weekly). Partial leaves fractionals in RH. | same; https://robinhood.com/us/en/support/articles/fractional-shares/ (search summary only) | 85 |
| Options expiring within 7 business days do not transfer; margin and short positions depend on the receiving broker. | transfer-your-assets-out | 85 |
| RH page gives NO end-to-end ACATS duration and does not address cost basis. | transfer-your-assets-out | 85 |
| FINRA: carrying firm must validate or take exception within "three business days" of the instruction; no total timeframe or fee stated. (Search summaries of FINRA Notices 22-21/23-06 say one business day; an Oct 2025 FINRA Information Notice says NSCC modified ACATS. PDFs unreadable, so unresolved.) | https://www.finra.org/rules-guidance/key-topics/customer-account-transfers | 60 |
| Customer starts ACATS with the receiving firm via a Transfer Initiation Form; non-ACATS transfers are manual and slower. | same | 90 |
| Alpaca incoming ACATS: about 5-7 business days to settle; contra broker has up to 15 calendar days after settlement to send cost basis; incoming options unsupported. | https://docs.alpaca.markets/us/docs/acats-api (search summary only) | 65 |
| RH withdrawals: standard ACH free, up to $250k per withdrawal, ~1 business day (may be longer per receiving bank); wire $25, same day if before 4 PM ET; debit/RTP 1.75% (min $1, max $150), up to 30 min. Limits are per account and cumulative. | https://robinhood.com/us/en/support/articles/transfer-types/ | 85 |
| Not withdrawable: unsettled sale proceeds (equity/option proceeds settle T+1, withdrawable day 2), pending deposits, cash reserved for open orders, option collateral, margin cash below $2,000 unless margin is off. | https://robinhood.com/support/articles/withdraw-money-from-robinhood | 85 |
| Reset time of ACH limits: 7 PM ET business day (this page) vs 12 AM ET (instant). | same | 75 |
| Alpaca: ACH deposits generally held six business days before withdrawal; withdrawals only to the sending bank. Page dated Nov 2022. | https://alpaca.markets/support/deposits-and-withdraws-faqs | 55 |
| Alpaca ACH free; up to $3,000 instant funds (older learn article, search summary only). | https://alpaca.markets/learn/fund-live-trading-account | 50 |
| IRS Pub 550: wash sale = loss sale plus buying substantially identical stock within 30 days before or after; also triggered by buying for your IRA/Roth IRA; disallowed loss added to new basis; holding period carries over. | https://www.irs.gov/publications/p550 | 90 |
| IRS Pub 550: brokers report basis on 1099-B for "covered securities" (acquired after 2010). | same | 80 |

## Not found / uncertain
- IRS/FINRA statement that a broker-to-broker in-kind (ACATS) transfer is not a taxable sale: NOT FOUND in sources opened. From memory, unverified: it is non-taxable and basis/holding period carry over via the receiving broker's records.
- Current ACATS completion time in business days (FINRA 3-day vs 1-day conflict; NSCC change Oct 2025 unread). Typical 5-7 business days is only Alpaca's figure.
- Robinhood daily ACH cap on incoming deposit holds (RHF Funds Availability PDF unreadable; search summary says 5 business days after settlement, unverified).
- IBKR and Schwab funding pages: IBKR blocked (403); Schwab not fetched. NOT FOUND.
- Whether the receiving broker charges ACATS-in fees: NOT FOUND (Alpaca page did not list any).
- Whether wash-sale status survives a transfer: NOT FOUND.

## Implications for this project
- Moving the whole book is a one-time ~$100 plus days of frozen trading. Not a routine operation; choose the execution broker once.
- "Second broker for execution, Robinhood as funding account" is workable only for cash: RH ACH out is free, ~1 day, but sales proceeds need T+1 and Alpaca may hold deposits ~6 business days and returns only to the sending bank. Expect 2-3 days for each round trip, so keep a standing cash float at the execution broker.
- Do not shuttle positions between brokers on a schedule: $100 each time, per-security freezes, fractionals and crypto stay behind.
- Two brokers means a wash-sale risk across accounts: IRS counts substantially identical purchases within 30 days even in an IRA. The tax lot ledger must span every account. Simulator tax model must apply this.
- If the agent's strategy is Robinhood-only (MCP connector), skip all of this; only withdrawals matter and the limits are large.

## Tooling verdicts
- Robinhood ACH withdrawal: use, free, ~1 day.
- Robinhood wire ($25) / instant (1.75%): maybe, only for urgency; instant is costly on size.
- ACATS out: maybe, one-time $100.
- Alpaca ACH funding: maybe, free but slow hold; verify current terms.
- IBKR / Schwab funding: NOT VERIFIED.

## Plan pitch
Treat broker choice as fixed at build time and avoid recurring cross-broker movement. If a second broker is wanted for execution, fund it once with a sized cash float via ACH, and have the cockpit track settled vs unsettled cash and a consolidated cross-account lot and wash-sale ledger. Model transfer lag and the $100 fee as costs in the simulator.

## Claims that most need independent verification
1. Current ACATS timeline (FINRA 3-day vs 1-day validate step; Oct 2025 NSCC change) and real end-to-end days at Robinhood.
2. That an in-kind ACATS transfer is non-taxable with basis and holding period carried over (no IRS/FINRA primary source opened).
3. $100 outgoing fee effective after 2026-04-04 (seen through search summary of the fee schedule PDF) and Alpaca's current ACH hold (page from 2022).
