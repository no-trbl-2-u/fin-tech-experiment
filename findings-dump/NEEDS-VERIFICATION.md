# Claims flagged for independent verification

Copied from each lane's last section.

## 01-robinhood-crypto-api.md

1. No sandbox/paper mode exists.
2. Whether v1 market-maker routing remains available and how large the real spread is on liquid pairs.
3. That the Customer Agreement permits unattended bots (agreement PDF not read).

## 02-robinhood-legal-terms.md

1. Content of the Robinhood Agents Agreement and Agentic Account agreement (could add restrictions or fees beyond the CA).
2. That unofficial API use is a restriction ground (inference; no explicit text).
3. Help-center statements on supported clients and account eligibility (came via summarising fetch, not read directly).

## 03-robinhood-agentic-mcp.md

1. That approvals can really be turned off on an external MCP account and which trades still force approval.
2. That OAuth tokens can be refreshed unattended for a scheduled non-chat client (no official statement).
3. That Robinhood Agents "replaced" Agentic Trading and external MCP remains supported (secondary source, pymnts).

## 04-unofficial-robinhood-libs.md

1. Robinhood removed third-party authenticator-app MFA for API logins (single user report in #1640).
2. No reported bans for unofficial API use (absence of evidence; check Customer Agreement text).
3. pyhood's refresh-token session actually survives weeks unattended.

## 05-robinhood-costs-execution.md

1. TAF pause 2026-10-01 to 12-31 (found on US page; UK page also said it).
2. Options PFOF units and whether Robinhood charges a per-contract fee on equity options.
3. Crypto realistic spread by asset (0.96% was an example, not a guarantee).

## 06-robinhood-account-restrictions.md

1. That PDT is actually repealed and live at Robinhood (the support page wording is future tense, and the legal PDF is outdated).
2. Whether the agentic account has cash or margin status and whether any day-trade limit applies to it.
3. The 90-day cash-only limit after repeated IMD failures, and what else triggers restrictions in practice (good faith violations are undocumented).

## 07-alpaca-broker.md

1. PDT fully eliminated and applicable to Alpaca live accounts (and its effective date), plus paper-account behaviour.
2. Current regulatory/options fee amounts and any other fees in the official Brokerage Fee Schedule.
3. US eligibility details (SSN/ITIN, visa) and $0 minimum.

## 08-interactive-brokers.md

1. Lite vs Pro API eligibility and current commission/min-balance numbers (IBKR site blocked fetch).
2. Weekly re-authentication day/mechanism and whether unattended Gateway survives it on Windows without IBC.
3. Market data subscription prices for non-professional US equities, and whether free delayed data suffices for the strategy.

## 09-tradier-tradestation.md

1. Tradier plan prices and commissions (fetch-tool summary of the pricing page; plans may have changed).
2. TradeStation current commission schedule, account minimum and real-time data fees (pricing page returned 403).
3. Exact rate limits for both APIs (taken from search summaries).

## 10-schwab-etrade.md

1. Schwab's refresh-token lifetime is still exactly 7 days and cannot be extended by any approved app type (check developer.schwab.com directly).
2. Individual-developer production access at E*TRADE is currently granted and does not require the vendor demo.
3. Schwab's rate limit (120 requests per minute per app) and any per-app order limit.

## 11-public-webull-tastytrade.md

1. Public.com has no sandbox and its API program terms permit automated trading (full disclosure unread).
2. Webull US sandbox availability and individual API eligibility for options/crypto in the user's account (search-snippet based).
3. tastytrade sandbox behavior (page admits partly derived from source reading) and the API ToS on automation.

## 12-crypto-exchanges.md

1. Coinbase Advanced entry tier fee (0.40/0.60) and its volume threshold (primary page blocked).
2. Coinbase Advanced REST rate limit per second.
3. Whether US retail accounts in the owner's state can use Kraken/Coinbase API trading (state lists and API eligibility).

## 13-transfers-funding.md

1. Current ACATS timeline (FINRA 3-day vs 1-day validate step; Oct 2025 NSCC change) and real end-to-end days at Robinhood.
2. That an in-kind ACATS transfer is non-taxable with basis and holding period carried over (no IRS/FINRA primary source opened).
3. $100 outgoing fee effective after 2026-04-04 (seen through search summary of the fee schedule PDF) and Alpaca's current ACH hold (page from 2022).

## 14-finra-pdt.md

1. Robinhood has actually dropped PDT logic for the owner's own account, and whether agentic accounts get intraday buying power.
2. Cash-account behavior (good-faith/free-riding) post-change, and crypto treatment.
3. The end of the phase-in (2027-10-20) and whether other brokers still run the old rule now.

## 15-settlement-cash-rules.md

1. Robinhood's actual GFV/freeride policy and restriction length (not found).
2. Whether agentic_allowed accounts can be cash vs margin and any day-trade limits post-June 2026 repeal.
3. Investor.gov bulletin wording on freeriding/90-day freeze (read only via search summary).

## 16-irs-tax.md

1. That no crypto wash sale law was enacted in 2026 (H.R. 10357 / S. 5616 status unverified).
2. 2026 long-term capital gain thresholds and any state/NIIT overlay.
3. Whether the owner could qualify as a trader for 475(f); fact-specific, needs a CPA.

## 17-algo-legality.md

1. That no registration of any kind is required for an individual running an algo only on their own money (inferred from the statutory exclusion and FINRA's member-firm scope; consult counsel).
2. That unintentional bug-driven order patterns are not enforceable as spoofing/layering. The CFTC says intent beyond recklessness; SEC equities standards under 9(a)(2)/10(b) were not checked.
3. Current status of the Gallagher close-marking verdict and the dealer-rule vacatur appeal.

## 18-regulator-warnings.md

1. TSAI/Cryptoaiml SEC complaints (date, amounts); secondary sources only.
2. CFTC advisory date and the "SI" wording discrepancy; confirm current text.
3. FTC Click Profit/Air AI status; Air AI may have resolved since Feb 2026.

## 19-lean-quantconnect.md

1. Real monthly total (plan + nodes + equity/options/news data) for a local-only workflow.
2. Whether the free tier or Researcher is required for CLI and which data is downloadable locally and at what price.
3. Point-in-time quality of Tiingo/Benzinga timestamps (publish vs ingestion time).

## 20-nautilustrader.md

1. Desktop Windows 10/11 actually runs the 2.0 rc wheels (docs name only Windows Server 2022+).
2. Memory behaviour on realistic multi-year, multi-symbol datasets (only anecdotal threads, via mirror).
3. That no third-party community adapter exists for Robinhood/Alpaca (only the official docs and one search were checked).

## 21-vectorbt.md

1. The default fill price and timing in `from_signals` (same-bar close vs next-bar open) and whether there is a built-in guard against lookahead. This decides how inflated the results are.
2. Which walk-forward and splitting features are actually in free 1.2.x versus PRO-only.
3. The licence terms. "Apache 2.0 with Commons Clause" is from the README summary and should be read in the LICENSE file.

## 22-classic-backtesters.md

1. Actual GitHub activity/issue state of backtrader (abandoned?) and backtesting.py (blocked here).
2. That ML4T Backtest is a viable, documented successor to zipline-reloaded.
3. backtrader/bt behaviour on current Python 3.12+ and pandas 2.x (bt requires >=3.9 only per metadata).

## 23-crypto-bot-platforms.md

1. Freqtrade's licence (I believe GPL-3.0, from memory, unverified) and that no Robinhood path exists.
2. Hummingbot's actual backtesting capability and fee/slippage model.
3. Jesse's live-plugin price and exchange list.

## 24-llm-agent-frameworks.md

1. TradingAgents repo state: maintenance cadence, whether it has a real backtest mode, and the Tauric API data dependency (the fetched README differs from the paper).
2. The Alpha Illusion TradingAgents reproduction numbers (read only via a summary page).
3. Star counts and capabilities of AI Hedge Fund, Vibe-Trading and Agentic Trading Lab (from search snippets only).

## 25-llm-lookahead-bias.md

1. Effect sizes of leakage for current frontier models (only abstracts read; -67.1% figure is for small models/5 stocks).
2. ChronoBERT's claim that bias is "modest" generalises beyond news-return prediction.
3. That "Profit Mirage"/Look-Ahead-Bench conclusions hold for tool-using agents, not just prompted forecasters.

## 26-backtest-overfitting.md

1. That 0.05 PBO and 0.95 DSR are sensible gates for a small retail system (borrowed conventions, not calibrated for LLM-agent strategies).
2. The 2024 claim that CPCV beats walk-forward (abstract-level only).
3. Whether LLM memorisation leakage can be removed by masking; not covered by these papers.

## 27-simulation-realism.md

1. Size of retail price improvement and effective spread at Robinhood's wholesalers (get Robinhood Rule 605 reports directly).
2. Whether the half-penny tick rule actually took effect and how much it changed spreads for the stocks traded.
3. Crypto routing cost: official current US fee schedule (tier numbers came from a third party).

## 28-rl-environments.md

1. That no peer-reviewed study shows RL agents beating buy-and-hold net of costs live (absence of evidence from two web searches only).
2. Actual maintenance recency (last commits) of FinRL, FinRL-Meta, Gym-Trading-Env, TensorTrade.
3. Compute/RAM needs (from memory only).

## 29-historical-price-data.md

1. Tiingo/EODHD actually include delisted tickers with full history.
2. Sharadar price and licence for personal use.
3. Stooq terms and whether its prices are split/dividend adjusted.

## 30-polygon-databento.md

1. Massive plan list, prices and free tiers (page rendered only partly; check in a real browser).
2. Databento tier contents: which tier includes US equities live data, and the per-GB cost of minute OHLCV history (use the cost estimator).
3. Rebrand date (2025-10-30) and that old Polygon keys still work.

## 31-midtier-market-data.md

1. Finnhub current free/paid limits and prices (conflicting snapshots).
2. FMP plan prices, rate limits and history depth (official page blocked).
3. Alpaca free-tier SIP history restriction: "latest 15 minutes" wording should be tested with a real free key, as should the history depth for minute bars.

## 32-news-apis.md

1. Alpaca news current pricing, rate limits and true history start (only a 2022 blog supports 2015).
2. Actual end-to-end latency from publication for Alpaca/Benzinga WebSocket (unpublished by anyone).
3. Whether vendor timestamps for historical articles equal the time they were first public (backfill/edit risk), including Alpha Vantage and Finnhub details.

## 33-free-public-feeds.md

1. GDELT timestamps and revisions: that dates in the Events/GKG tables reflect when data was first available (no backfilled reprocessing), which decides leak-freedom.
2. EDGAR acceptance/dissemination timestamps in the submissions API being reliable per-filing to the second.
3. FRED API rate limit and ALFRED vintage completeness for the specific series used (e.g. 2006 onward).

## 34-alt-social-data.md

1. Current Reddit/X official API terms and prices (pages not readable here).
2. Whether congressional or insider signals retain any net-of-cost edge post-2012 (no recent study found).
3. Quiver plan limits (pricing page read via a summarizer; confirm commercial-use clause and tier contents).

## 35-prediction-markets.md

1. Current US legality and access terms for Polymarket (US vs international) as of Dec 2026.
2. Whether Kalshi's market-data/historical endpoints are usable without account/KYC and what the ToS allow.
3. Reported lead-lag results (arXiv 2604.01431; earnings-beat paper) since I only saw summaries.

## 36-retail-performance.md

1. Barber-Odean 2000 exact net returns by turnover quintile (conflicting figures).
2. Chague et al. 3.0% / 7.9% persistence figures (secondhand summary).
3. Ghosh-Li-Zhang finding that algorithmic trades outperform (unread full text, non-US setting).

## 37-news-reaction-speed.md

1. That PEAD is gone for large stocks (Martineau) versus alive (2025 papers): rerun on own data with costs.
2. Heston-Sinha: negative-news drift persisting a quarter, and whether it survives costs in a liquid universe.
3. Time-scale numbers from the RavenPack study (35.7% at 10 s), known only from a secondary summary.

## 38-llm-prediction-evidence.md

1. The decay trend (Sharpe 6.54 to 1.22) and whether it continued to zero through 2025-2026.
2. That drift returns are capturable at realistic retail prices (open/close fills, shorting access and borrow costs) rather than at idealised prices.
3. The He et al. "at least 54% persists without leakage" figure (snippet only).

## 39-momentum-trend-evidence.md

1. Faber's out-of-sample record after 2012 (6 of 8 years underperformance claim; behaviour in 2020 and 2022).
2. McLean-Pontiff 58%/26% figures in the published J. Finance version.
3. Net-of-cost size of momentum/trend in 2010s-2020s ETF data, and Antonacci's dual momentum drawdown figures.

## 40-meanreversion-crypto-evidence.md

1. Current Robinhood crypto tier table, spreads and which crypto fee schedule applies to MCP/API orders (rhc-fee-schedule.pdf).
2. Whether Liu-Tsyvinski-Wu momentum survives in 2023-2026 data and after the fees above.
3. Whether any post-2010 equity pairs result is net-positive for a retail account (Do & Faff 2012 costs paper).

## 41-options-evidence.md

1. Magnitudes of retail option losses (5-14% around earnings; $70M/$358k per day for 0DTE): secondary sources only; read the papers.
2. Long-sample PUT/S&P figures (1986-2023: 9.40% vs 9.91%): only seen in search summary; the 2007-2026 factsheet numbers are solid.
3. Cboe's 50-60% retail share of SPX 0DTE and 95% limited-risk figure: exchange estimate, method not examined.

## 42-index-baseline.md

1. SPIVA 10/15/20-year US large-cap underperformance rates and survivorship treatment (I could not open them).
2. Damodaran long-run S&P 500 geometric/arithmetic averages (derived by a summarising tool, not read directly).
3. Worst drawdown and long-run volatility numbers (from memory only).

## 43-dashboard-stacks.md

1. Real Windows RAM/CPU footprint of Streamlit vs NiceGUI vs FastAPI (measure, no primary figures found).
2. NiceGUI authentication approach and stability under long-running sessions/reconnects.
3. Streamlit fragment `run_every` behaviour when the browser tab is closed or sleeps (matters for a supervising cockpit).

## 44-existing-cockpits.md

1. Whether FreqUI or Hummingbot Dashboard actually has a kill-switch/emergency-stop control (docs pages did not mention one).
2. OpenBB Workspace licence and whether its front end can be self-hosted free for personal use.
3. Hummingbot Dashboard's current maintenance state and last commit date.

## 45-ops-architecture.md

1. Robinhood's real idempotency behaviour for client_order_id and its rate limits (third-party sources only, conflicting).
2. That Robinhood's MCP/stock order path exposes any client ID at all (not checked here).
3. FINRA 15-09 details above come from a summarised fetch, not verbatim text.

## 46-agent-tooling-costs.md

1. That the Messages Batch API can run these decision prompts (single request each) at the stated 50% discount with caching stacking, and any queue-latency limits (only the pricing page was read).
2. Cloud scheduled task (routines) limits and cost, and whether unattended `claude -p` is allowed on a subscription versus requiring an API key.
3. The Massive (Polygon) and Alpaca MCP servers' free-tier limits, historical depth and whether their news carries reliable publication timestamps for point-in-time replay.

## 47-institutional-failures.md

1. Behavior of resting and new orders at Robinhood during LULD pauses and MWCB halts (not found).
2. Exact LULD band doubling windows (opening 9:30-9:45 vs closing) per current plan amendments.
3. That the Knight "uninstall made it worse" sequence is accurately characterised (read only partially).

## 48-retail-postmortems.md

1. Quantopian R2<0.025 and trial-count effect (only summary read; check SSRN 2745220).
2. Barber et al. day-trader results (snippet only; open paper).
3. Fees+slippage cost ~54% of returns and live = 50-70% of backtest (one $33 crypto account; do not generalise to US equities).

## 49-live-ai-results.md

1. Season 1/1.5 per-model returns and "31 of 38 accounts lost money / $43k fees" (official leaderboard not read).
2. AI-Trader numeric results vs buy-and-hold (only abstract read).
3. AIEQ vs S&P 500 total return over the same dates through 2026 (undated third-party data).

## 50-risk-sizing.md

1. Kaminski-Lo stop-loss gains survive realistic costs and gaps (only abstracts/snippets seen).
2. Vol-managed portfolio benefits persist out of sample (Moreira-Muir debate).
3. The FINRA PDT replacement details and Robinhood's implementation of it.

