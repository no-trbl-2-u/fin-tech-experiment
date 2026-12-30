# Glossary

Plain meanings, added the first time a term comes up.

| Term | Meaning |
|---|---|
| ADR | Architecture decision record: one file per decision, in `docs/adr/`. |
| After costs | Returns with spread, slippage, fees and tax taken off. |
| Backtest | Running a strategy over past prices to see how it would have done. |
| Benchmark | What a strategy is compared with. Here an S&P 500 fund (ADR-0007). |
| Bid-ask spread | Gap between the price to buy and the price to sell. A cost on every trade. |
| Buy and hold | Buy once, never trade. The "do nothing" yardstick. |
| Index fund | A fund that holds a whole market index, such as the S&P 500. |
| Max drawdown | Largest fall from a peak before a new peak. |
| Paper trading | Trading live prices with simulated money. |
| Permanent stop | Total loss at which the experiment ends for good. $2,000 (ADR-0005). |
| Recovery maths | After a fall of L, the gain needed to get back is L / (1 - L). A 50% fall needs a 100% gain. |
| Risk-adjusted return | Return per unit of swing. Same return with smaller drops counts as better. |
| S&P 500 | Index of about 500 of the largest US companies. SPY and VOO are funds that track it. |
| Shakedown run | A run that tests the plumbing. It does not count as a result (ADR-0008). |
| Shorting | Selling borrowed shares to profit from a fall. Needs a $2,000 margin account. |
| Slippage | Difference between the expected price and the price actually filled. |
| ETF | Exchange-traded fund: one share holds a basket (stocks, bonds or gold) and trades like a stock. SPY is one. |
| Single stock | A share of one company. It swings more than a basket. |
| Fan-out | Testing many asset and strategy pairs to find what works. Each pair is one attempt (ADR-0011). |
| Holdout | The newest stretch of data, kept unseen and used once for a final check. |
| GitHub Actions | GitHub's service that runs scripts on a schedule. |
| Risk governor | Plain code outside the AI that can refuse any order that breaks a limit. |
| Stake | Money actually placed in the account. $500 first. |
| Equity | The account's current value. |
| Risk per trade | Most one trade loses if exited at its planned exit. |
| Daily loss stop | Loss in one day after which no new opening orders are placed that day. |
| Yardstick | What results are compared with. Here the S&P 500 fund only (ADR-0018). |
| Shortfall | Points a year a strategy earns below the index, after costs. |
| Drawdown ratio | Strategy's largest drop divided by the index's largest drop, same dates. |
| Pre-mortem | Imagining the project has failed, then listing why. |
| Early-warning sign | Something visible before a failure. |
| Kill criteria | Stop conditions agreed in advance. |
| Governor | Same as risk governor: code, not a person. |
| Dial | A dashboard control for one variable, such as the position cap. |
| Alpaca Connect | Alpaca's marketplace where outside apps reach an Alpaca account by OAuth, with scopes you grant. |
| OAuth scope | One permission an outside app is granted, such as read data or place orders (`trading`). |
| QuantConnect | A cloud backtesting service; used here only to re-run finalists as a cross-check (ADR-0026). |
| After-tax return | Return after subtracting tax at the dashboard's tax dial rate. Reports only. |
| Mid price | Halfway between the bid and the ask. |
| Far-side fill | A buy filled at the ask and a sale at the bid: the full spread is paid (ADR-0040). |
| Indicative feed | Alpaca's free option data: derived from the real quotes, not the quotes themselves; history from February 2024. |
| Model price | An option price calculated from the share price and expected volatility, not read from the market. |
| In the money | An option worth exercising at expiry: for a call, the share is above the strike. |
| LEAN | QuantConnect's open-source backtesting engine. |
| Cross-check gap | How far QuantConnect's result for a rule is from ours (ADR-0041). |
| Rule in force | The rule the paper account trades today. Also called the incumbent. |
| Challenger | A rule being tested to replace the rule in force. |
| Evidence bar | The test of ADR-0036 a challenger must pass before it replaces the rule in force. |
| Paired test | Judging a challenger by its daily return minus the rule in force's on the same days, not each alone. |
| No-edge data | Made-up prices with no real pattern. A good test almost never passes a rule on them. |
| Vol target | Holding less when the market swings more, to aim at a set yearly swing (15% today). |
| T-bill fund | A fund of short US government bills, such as BIL. It behaves like cash that pays interest. |
| Idle cash | The part of the sleeve a rule is not holding in anything. |
| Turnover | How often a rule trades. More trades mean more costs and, in a taxable account, more tax. |
| Sleeve | The virtual $2,000 the engine trades inside the $100,000 paper account (ADR-0024). |
| Track | One of the three lines of trading, each with its own money: the daily ETF loop, the stock day trader, the crypto day trader (ADR-0064). |
| Money put in | A track's starting $2,000 plus every top-up paid into it. Gains and losses do not change it (ADR-0064). |
| Track stop | A live track 22% below its peak goes back to paper: $440 on a fresh $2,000 (ADR-0064). |
| Peak | The highest value a track has reached. The de-risk and the track stop are measured down from it (ADR-0038, ADR-0064). |
| R | The money risked on one trade: the distance from entry to stop times the size. A trade that hits its stop loses 1R. |
| Track end | A live track worth less than half the money put into it ends for good (ADR-0064). |
| Top-up | New money the owner adds to a track: $800 a month to the best track that passes the top-up test (ADR-0064). |
| SPY money | What a track's money put in would be worth, on the same dates, held in SPY. The top-up test compares a track's value with 75% of it (ADR-0064). |
| Call | An option that gains when the share rises: the right to buy at the strike. |
| Put | An option that gains when the share falls: the right to sell at the strike. |
| Strike | The fixed share price written into an option. |
| Expiry | The day an option ends. After it the option is worth its difference from the strike, or $0. |
| Leg | One option inside a trade made of several. A spread has two legs. |
| Spread (options) | Two options on the same share bought and sold together, one of each. The bought leg caps what the sold leg can lose (ADR-0069). Not the bid-ask spread. |
| Debit spread | A spread that costs money to open. The most it can lose is the money paid. |
| Credit spread | A spread that pays money to open. The most it can lose is the gap between the strikes less the money received. |
| Assignment | The holder of an option we sold uses it, and we must sell or buy 100 shares at the strike. It can happen before expiry. |
| Mistake | In the daily retro (ADR-0072): a broken rule or a skipped step (process), a reviewer's finding that a rule-following call was poor (judgment), or a missed winner. A losing trade is not a mistake by itself. |
| Judgment mistake | A reviewer's opinion that a call was poor on what was known when it was made, though no rule was broken. Marked as opinion and counted apart from process mistakes. |
| Missed winner | A passed-over candidate whose hypothetical record ends at its target. Hindsight: it carries no dollars and is added to no result. |
| Passed-over | A candidate the trader looked at and did not take. The records keep what the same entry, stop and target would have made, marked hypothetical (plan 40). |
| Departure | Anything a trading session does other than what a step of its skill says. It must be logged at that moment with its reason (ADR-0062 item 6). |
| Operations error | A system failure, not a trader's choice: a script crash, a missed run, stale data. Logged apart from mistakes (ADR-0072). |
| Retro | A look back at what happened to find what to do differently. The weekly review has one for the week (ADR-0059); the daily retro has one for each track each day (ADR-0072). |
