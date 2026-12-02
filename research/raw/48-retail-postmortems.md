# Lane 48 - Retail algo post-mortems (checked 2026-12-02)

Caveat: reddit.com is blocked for fetching in this environment and HN Algolia returned nothing useful, so r/algotrading and HN accounts were NOT read. Evidence below is dev.to/blog/forum anecdotes (mostly tiny crypto accounts, several self-promotional) plus two research papers. Anecdotal confidence is capped at ~55.

## Findings
| Claim | Source | Conf |
|---|---|---|
| 1 OVERFITTING/BACKTEST GAP: EMA strategy returned 491% in backtest (49 strategies tried, pick best), broke even live after ~3 months, first month all losses; author discounts live to 50-70% of backtest | https://dev.to/maymay5692/why-your-backtest-lies-i-got-491-returns-in-testing-then-broke-even-in-production-62a | 45 (anecdote, $33 account) |
| 1b Quantopian study of 888 real user algos: backtest Sharpe explains almost none of out-of-sample (R2<0.025); more backtests run = bigger IS/OOS gap | https://quantpedia.com/quantopians-academic-paper-about-in-vs-out-of-sample-performance-of-trading-alg/ (summary; paper not opened) | 75 |
| 1c Backtest-overfitting theory: more configurations tried = more likely overfit; trial count should be reported (Bailey et al.) | https://scholarworks.wmich.edu/math_pubs/40/ (abstract via search) | 70 |
| 2 COSTS: same account: backtest assumed close fills and 0.1% fee; live slippage 0.05-0.3%; author says fees+slippage ate ~54% of a high-turnover momentum strategy's returns | same dev.to link as 1 | 40 |
| 2b QuantConnect staff: live diverges from backtest via spreads (US equity data is trade-only), slippage, unmodeled broker fees, changed conditions; advice "go trade by trade". LEAN default slippage reported as zero | https://www.quantconnect.com/forum/discussion/3532/running-an-algorithm-live/ | 70 |
| 2c Alpaca staff: paper and live "aim" to be equivalent but are not; paper randomly simulates partial fills ~10% of time | https://forum.alpaca.markets/t/slippage-paper-trading-vs-real-trading/2801 | 70 |
| 3 NO EDGE / OVERTRADING: ten parallel strategies on paper, 243 trades in 4 days, 14% win rate, -$1,293, killed after 4 days; "parallel strategies = diluted failure" | https://dev.to/adamai/i-killed-my-trading-bot-after-4-days-243-trades-heres-the-data-2gga | 40 |
| 4 BUG, no input validation: parser read a "value" column as odds; bot staked $2,304 in one bet (Betfair, not stocks); a $200 stake cap would have prevented it; failed within days | https://dev.to/thughes24/building-my-first-trading-bot-and-how-it-lost-all-my-money-3dia | 55 |
| 4b BUG, concurrency: cron + manual run double-opened a position (loss doubled to $6.63) | https://dev.to/xqliu/two-losses-two-systemic-bugs-automated-trading-post-mortem-from-okx-and-hyperliquid-427l | 50 |
| 4c BUG, silent API failure: stop-loss call returned success but order was not live; all 4 historic stops had failed; position force-closed past stop. Verify orders on exchange after placing | same link as 4b | 50 |
| 5 NO CASH/STATE CHECK: grid bot bought every dip for ~4 days until cash ran out; checks sat in DB after execution | https://dev.to/cart0ne/the-day-our-bot-ran-out-of-money-1ajo | 45 |
| 6 API/PLATFORM ISSUES: Alpaca-via-QuantConnect balances diverged (API returned inaccurate values); Coinbase lacks perpetuals/funding data so planned strategy was impossible; restart-script bug looped ~40x/day | https://www.quantconnect.com/forum/discussion/7054 (from search snippet only, page not opened); https://dev.to/j_courtney_352c1c71e2e166/i-built-an-autonomous-crypto-trading-bot-here-is-what-i-learned-after-40-crashes-138c | 40 |
| 7 REGIME CHANGE: +47% backtest (trending 2023-24) vs -12% live in range-bound early 2026; author's numbers are illustrative, article sells products | https://dev.to/paarthurnax_3f967358857ce/your-backtest-says-47-your-live-account-says-12-heres-what-happened-32i1 | 30 |
| 8 LEVERAGE + EMOTION (manual, not algo): 26-year-old put ~$300k then +$100k into Alibaba calls on Robinhood, ignored family, ended <$20k in ~9 months | https://vice.com/en/article/i-lost-dollar400000-almost-everything-i-had-on-a-single-robinhood-bet | 70 (journalism, single case) |
| 8b EMOTIONAL OVERRIDE: author says he'd have quit during a 5-trade losing streak with larger money; another post blames manual overrides | link 1; summary only for override claim (https://dev.to/shaktitiwari/7-deadly-sins-of-retail-algo-trading-in-india-and-how-to-avoid-them-4a50, not opened) | 30 |
| 9 LLM DECISIONS: gold-bot author found LLM-made decisions performed poorly; winning rule-based ORB system beat 61% loss from 5-indicator system but still trailed buy-and-hold gold (+99% vs +142%), backtest only | https://dev.to/alallaqi/i-built-a-gold-trading-bot-from-scratch-heres-what-actually-works-and-what-destroyed-my-account-3pij | 35 |
| 10 BASE RATE: Taiwan day traders net of fees lost money in aggregate every year 1992-2006; <1% reliably profitable (Barber, Lee, Liu, Odean) | https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf (via search snippet; not opened) | 70 |
| Control failure at institutional scale: Knight Capital 2012 router/deploy bug, >$460M loss in 45 min, SEC cited missing controls | https://www.sec.gov/news/press-release/2013-222 (via search) | 85 |
| Long-run practitioner process (Kevin Davey): walk-forward, Monte Carlo, 6-12 month paper incubation, preset stop-trading drawdown per strategy, diversification, simple logic over ML | https://www.interactivebrokers.com/campus/ibkr-quant-news/algo-advantage-036-kevin-davey-part-i-its-all-about-process-in-algo-trading/ (403; secondary summaries only) | 35 |

Typical time-to-failure seen: hours (bad position sizing/bug), 4 days (no edge), 3-6 weeks (regime/fees), ~3 months (breakeven). Bugs and no-edge fail fast; overfit/cost drag fail slowly.

## Not found / uncertain
- No r/algotrading or HN first-hand threads read (blocked/empty). No verified multi-year live record from a retail US-stock algo trader with audited numbers. NOT FOUND.
- No first-hand stock-broker API change post-mortem found. NOT FOUND.
- No retail algo leverage blow-up with a bot found; leverage evidence is manual trading.
- Survivorship: people who succeed rarely post; sample is skewed to failures and to crypto micro-accounts.
- "What survivors do differently" comes from Davey secondary summaries only.

## Implications for this project
- Treat any backtest as an upper bound; plan on live at 50% or less of backtest, and count every config tried (trial log) in the simulator.
- Simulator must default to harsh costs (double the fee/slippage guess), never fill at the signal bar's close, and score against S&P buy-and-hold; most anecdotal "winners" still trail buy-and-hold.
- Most fast losses were plumbing, not strategy: hard-code max order size, max cash, duplicate-order locks, post-order verification (stops actually live), kill switch. Robinhood's trade-approval setting is a natural extra guard.
- Run in paper/tiny size for months, across a regime change if possible, before scaling; pre-commit a stop rule (drawdown or divergence from sim).
- Cockpit should show live-vs-sim divergence per trade, order-state reconciliation, and block manual override or at least log it.
- Avoid leverage/options in v1; the one large documented loss (Vice) was leveraged options plus emotion.

## Tooling verdicts
- QuantConnect LEAN: maybe - forum shows default zero slippage; must set realistic models. Free to open-source.
- Alpaca paper trading: maybe - not equal to live (partial fills, odd data); free.
- Freqtrade/crypto-bot blog templates: avoid as evidence of edge.
- Quantopian-style IS/OOS tests: use the method, not the tool.

## Plan pitch
Build the system as "assume it is broken until it proves otherwise": a trial counter in the simulator that penalises how many variants were tried, a sealed final-exam period opened once, and a live phase of paper then tiny real size with a pre-registered kill rule. Put every order through a single guarded gateway (size cap, cash check, dedupe lock, post-fill verification) so the bug class that killed most anecdotes cannot reach Robinhood.

## Claims that most need independent verification
1. Quantopian R2<0.025 and trial-count effect (only summary read; check SSRN 2745220).
2. Barber et al. day-trader results (snippet only; open paper).
3. Fees+slippage cost ~54% of returns and live = 50-70% of backtest (one $33 crypto account; do not generalise to US equities).
