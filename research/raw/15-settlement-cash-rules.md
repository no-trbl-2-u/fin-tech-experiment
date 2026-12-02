# Lane 15: Settlement and cash-account trading violations (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| SEC T+1 settlement compliance date was May 28, 2024; applies to most broker-dealer securities transactions (T+2 to T+1) | https://www.sec.gov/newsroom/press-releases/2023-29 | 90 |
| Robinhood: "Stocks and options take 1 trading day to settle"; cash accounts cannot use unsettled proceeds, must wait 1 trading day; margin accounts can reuse unsettled sale funds immediately | https://robinhood.com/us/en/support/articles/settlement-and-buying-power/ | 90 |
| Robinhood: crypto sale proceeds available immediately; futures marked to market and settled end of day | same as above | 85 |
| Reg T 12 CFR 220.8(b): cash account needs full payment within one payment period, else creditor must promptly cancel/liquidate (unpaid sums of $1,000 or less may be disregarded) | https://www.law.cornell.edu/cfr/text/12/220.8 (Cornell mirror of eCFR; ecfr.gov redirected) | 85 |
| Reg T 220.8(c): if a security is sold before full payment, creditor loses right to delay payment beyond trade date for 90 calendar days (the "freeze"); cancellation counts as a sale | same | 85 |
| SEC/investor.gov (via search summary, page itself returned 403): freeriding is prohibited, triggers 90-day freeze; good faith violation = buy with unsettled funds and sell before those funds settle | https://www.investor.gov/additional-resources/news-alerts/alerts-bulletins/updated-investor-bulletin-trading-cash-accounts | 60 (not opened) |
| Fidelity policy example: 3 good faith violations, 3 cash liquidation violations or 1 freeride in 12 months leads to settled-cash-only restriction. This is broker policy, not Reg T | https://www.fidelity.com/trading/faqs-trading-restrictions (search summary only) | 55 |
| FINRA/SEC replaced Pattern Day Trader rules (the $25,000 minimum and 4-in-5-days test) with an intraday margin standard; amendments effective June 4, 2026, with phase-in to Oct 20, 2027 for firms needing time | https://www.kslaw.com/news-and-insights/finra-adopts-sweeping-changes-to-margin-requirements-for-day-trading ; https://www.finra.org/rules-guidance/notices/26-10 (429, not opened) | 75 |
| Under new rule, a margin deficit may stay open up to 15 business days; if not met by day 5 as a practice, firm imposes a 90-day freeze on new debit balances/shorts | King & Spalding link above | 70 |
| Robinhood intraday margin: needs margin account and at least $2,000 equity; retirement, custodial, managed, trust and AGENTIC accounts are NOT eligible; repeated unresolved deficits can limit account to cash-available trading for 90 days; Robinhood may close positions to satisfy a deficit | https://robinhood.com/us/en/support/articles/intraday-margin/ | 85 |
| Robinhood margin: $2,000 minimum for margin; maintenance ratio 25%-100%, long options 100%; may sell positions without notice or authorization; not required to notify of margin calls | https://robinhood.com/us/en/support/articles/margin-maintenance/ and https://cdn.robinhood.com/assets/robinhood/legal/RHF%20and%20RHS%20Margin%20Disclosure%20Statement.pdf (search summary only) | 65 |
| Index options are cash-settled, European style, auto-exercised if in the money; stock/ETF options usually auto-exercised at expiry, early exercise allowed | https://robinhood.com/us/en/support/articles/index-options/ and https://robinhood.com/us/en/support/articles/expiration-exercise-and-assignment/ (search summary only) | 60 |
| Instant Deposit gives up to $1,000 immediate buying power while bank transfer takes up to 5 business days; it is good-faith, reversible, and may be withheld for options | https://robinhood.com/us/en/support/articles/instant-deposits-and-options/ | 85 |

## Not found / uncertain
- Robinhood's own written good-faith-violation policy (counts, window, restriction length): NOT FOUND. Do not assume Fidelity's "3 in 12 months".
- investor.gov, FINRA notice 26-10 and ecfr.gov were blocked (403/429/redirect); Reg T text was read via Cornell mirror.
- Whether the Robinhood agentic account type is cash-only or can use margin at all: NOT FOUND (only that it is excluded from intraday margin).
- Whether the June 4, 2026 PDT repeal is already live at Robinhood for ordinary margin accounts: unverified.
- Crypto settlement beyond "proceeds available immediately": on-chain finality/withdrawal delays NOT FOUND.

## Implications for this project
- Cash account, T+1: after selling, proceeds are unusable until next trading day. A bot must track "settled cash" separately from "buying power" and size buys only from settled cash, or it risks good faith violations and a possible restricted account.
- Round-trip frequency is capped by settlement: each dollar can be redeployed about once per trading day. Strategies with many intraday round trips are infeasible in cash; this must be enforced as a hard pre-order check in the risk layer.
- Margin is tempting (immediate reuse of proceeds, no GFVs) but a small account faces $2,000 minimum, maintenance calls, and forced liquidation with no notice. Agentic accounts reportedly cannot use intraday margin. Default recommendation: cash account, no margin.
- Simulator must model settlement: proceeds unavailable until T+1, order rejection or violation counters, and the 90-day lockout as a failure state. Crypto can be modelled as instantly reusable.
- Cockpit should show settled cash, unsettled cash, violation counter, and a kill-switch when the next buy would use unsettled funds.
- Options settle T+1 like stocks; index options are cash-settled, so same-day recycling of premium is also blocked in cash.

## Tooling verdicts
- Robinhood cash account: use (no margin risk); free.
- Robinhood margin / Gold margin: avoid for the bot until rules at agentic accounts are confirmed; Gold cost not researched.
- Instant Deposit: avoid as a bot funding source (reversible, may be withheld).
- Crypto sleeve: maybe, instant reuse of proceeds sidesteps settlement.

## Plan pitch
Build a "settlement ledger" module shared by simulator and live bot: every fill creates a cash lot with a settle date (T+1 business day, holidays aware), and the order gate refuses any buy exceeding settled cash. Run the simulator with a violation counter so strategies that would trigger GFVs score as failures. Pair with a turnover cap of roughly one full redeployment per day.

## Claims that most need independent verification
1. Robinhood's actual GFV/freeride policy and restriction length (not found).
2. Whether agentic_allowed accounts can be cash vs margin and any day-trade limits post-June 2026 repeal.
3. Investor.gov bulletin wording on freeriding/90-day freeze (read only via search summary).
