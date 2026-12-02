# Lanes 21-50

Output file for lane NN: /home/user/fin-tech-experiment/research/raw/<the filename given in the lane>.

## LANE 21 - file: 21-vectorbt.md
vectorbt (open source) and vectorbt PRO as a fast research backtester.
Sources: github.com/polakowo/vectorbt (source, issues), vectorbt.dev, vectorbt.pro pricing/docs.
Answer: what vectorised backtesting is good and bad at, realism limits (fills, intraday, event-driven news logic), parameter sweep and walk-forward features, maintenance status of the free version, PRO price, RAM use, fit as a second independent engine to cross-check results.

## LANE 22 - file: 22-classic-backtesters.md
Classic Python backtesters: backtrader, backtesting.py, zipline-reloaded, bt.
Sources: each project's GitHub repo (commits, issues, releases) and official docs.
Answer: for each: maintenance status in 2026, Python version support, realism (commissions, slippage, order types), ease for a beginner, live-trading bridges, known bugs or abandoned state. Rank them for use as a simple, readable simulator.

## LANE 23 - file: 23-crypto-bot-platforms.md
Open-source crypto bot platforms with built-in backtesting: Freqtrade, Hummingbot, Jesse (engine side; their UIs are another lane).
Sources: each project's GitHub repo and official docs.
Answer: for each: backtest and hyperparameter optimisation features, dry-run (paper) mode, look-ahead-bias detection tools, supported exchanges (any path to Robinhood crypto, Coinbase, Kraken), built-in risk protections, maintenance status, what design patterns are worth copying even if we trade stocks.

## LANE 24 - file: 24-llm-agent-frameworks.md
Open-source LLM trading-agent frameworks.
Sources: GitHub repos and their papers (arxiv.org) for TradingAgents (TauricResearch), FinRobot, FinGPT, FinMem, FinAgent, and any 2026 successor with real traction.
Answer: for each: architecture (roles, memory, tools), how they backtest, reported results and how credible the evaluation is (period length, look-ahead leakage, costs included?), LLM cost per decision, maintenance status, what is reusable for an agent whose "instructions and skills" we tune in a simulator.

## LANE 25 - file: 25-llm-lookahead-bias.md
Look-ahead bias when backtesting LLM-driven trading (the model has memorised the future relative to the simulated date).
Sources: arxiv.org and SSRN papers on LLM look-ahead bias / memorisation in finance, chronologically consistent or time-stamped LLMs (e.g. ChronoBERT/ChronoGPT, "Time Machine GPT", StoriesLM), entity masking/anonymisation methods, benchmarks designed to avoid leakage (live or post-cutoff benchmarks).
Answer: how big the bias is, proven mitigation methods (test only on dates after the model's training cutoff, anonymise tickers/dates, point-in-time data, forward paper trading), their limits, and a concrete protocol for validly testing an LLM agent on history given a model whose training cutoff is mid-2026.

## LANE 26 - file: 26-backtest-overfitting.md
Statistics of backtest overfitting.
Sources: primary papers (SSRN/arxiv/journals) by Bailey, Borwein, Lopez de Prado, Zhu (Probability of Backtest Overfitting, Deflated Sharpe Ratio, "Pseudo-Mathematics and Financial Charlatanism"), Harvey & Liu ("Backtesting", "...and the Cross-Section of Expected Returns"), walk-forward and combinatorial purged cross-validation references.
Answer: why tuned backtests mislead, how many trials inflate results, the practical procedures (train/validation/final-exam split, walk-forward, purging/embargo, deflated Sharpe, minimum backtest length), and a beginner-usable set of pass/fail gates with thresholds from the literature.

## LANE 27 - file: 27-simulation-realism.md
Making simulated fills realistic for small retail orders.
Sources: academic papers on retail execution costs and price improvement (e.g. Schwarz, Barber, Huang, Jorion, Odean "The 'Actual Retail Price' of Equity Trades"), SEC staff reports on equity market structure, papers on bid-ask spreads/slippage by market cap and time of day, studies of paper-trading versus live divergence.
Answer: realistic spread and slippage assumptions for liquid large caps, small caps, ETFs, options and crypto; effects at the open/close and after hours; why paper trading overstates results; concrete default parameters for a simulator's cost model.

## LANE 28 - file: 28-rl-environments.md
Reinforcement-learning trading environments and their evidence.
Sources: GitHub repos and papers for FinRL / FinRL-Meta, gym-trading-env, gym-anytrading, TensorTrade; peer-reviewed or arxiv critiques of deep RL trading results.
Answer: maintenance status, what "training an agent in a market gym" really involves, compute/RAM needs, evidence that RL agents hold up out-of-sample and live, common failure modes, whether RL is appropriate for this beginner project versus tuning prompts/rules in a replay simulator.

## LANE 29 - file: 29-historical-price-data.md
Free and low-cost historical price data for the simulator.
Sources: official sites/docs/terms for Stooq, Yahoo Finance terms plus the yfinance GitHub repo and issues, Alpha Vantage, Tiingo (prices only), EODHD, Nasdaq Data Link, Kaggle/Hugging Face datasets with clear licences.
Answer: for each: history depth, granularity (daily/minute), split/dividend adjustment quality, delisted-stock coverage (survivorship bias), rate limits, licence/terms for personal use, price, reliability. Recommend a starter data stack under $50/month and explain survivorship bias in one line.

## LANE 30 - file: 30-polygon-databento.md
Professional-grade market data vendors: Polygon.io (check whether it has been renamed, e.g. Massive) and Databento.
Sources: each vendor's official pricing pages, docs, status pages and official client repos.
Answer: plan tiers and prices for an individual, real-time versus delayed, history depth for stocks/options/crypto, minute and tick data, latency, licence limits for personal use, official MCP servers if any, which tier is the minimum useful one for this project.

## LANE 31 - file: 31-midtier-market-data.md
Mid-tier market data APIs (prices only, not news): Alpaca Market Data, Finnhub, Twelve Data, Financial Modeling Prep; also confirm the status of IEX Cloud.
Sources: each vendor's official docs and pricing pages.
Answer: free-tier limits, paid prices, real-time feed type (IEX-only versus full SIP consolidated tape and why that matters), history depth, websocket streaming, rate limits, options/crypto coverage.

## LANE 32 - file: 32-news-apis.md
Commercial financial news APIs.
Sources: official docs and pricing for Benzinga APIs, Alpaca News API, Tiingo News, Polygon/Massive news endpoint, Finnhub news, Marketaux, NewsAPI.org, Alpha Vantage news sentiment.
Answer: for each: price, delivery latency from publication, websocket/push availability, depth of historical archive, whether each article carries a reliable publication timestamp (essential for replaying news in a simulator without future leakage), ticker tagging, licence terms. Recommend the best option for (a) live use and (b) historical replay.

## LANE 33 - file: 33-free-public-feeds.md
Free primary public feeds: GDELT, SEC EDGAR (APIs, RSS, full-text search, fair-access limits), FRED / ALFRED (vintage, point-in-time economic data), BLS/BEA/Fed release calendars.
Sources: gdeltproject.org docs, sec.gov developer pages, fred.stlouisfed.org and alfred.stlouisfed.org API docs, official agency release schedules.
Answer: access methods, update latency, rate limits, timestamp quality, historical depth, point-in-time (vintage) support, and how each can feed both a live agent and a leak-free historical news/event replay.

## LANE 34 - file: 34-alt-social-data.md
Alternative and social data: Reddit API, X/Twitter API, StockTwits, Google Trends, congressional trading disclosures (House/Senate disclosure sites, Quiver Quantitative, Capitol Trades), insider Form 4 data (OpenInsider, EDGAR).
Sources: each platform's official API pricing/terms pages; peer-reviewed or SSRN papers on whether these signals predict returns after costs (WallStreetBets studies, congressional trading performance studies, insider-trade studies).
Answer: access cost and terms in 2026, data delay (e.g. congressional 45-day disclosure lag), and the evidence for and against each as a tradable signal.

## LANE 35 - file: 35-prediction-markets.md
Prediction markets as a world-news signal source: Polymarket and Kalshi.
Sources: docs.polymarket.com, Kalshi API docs, their terms for US users, CFTC statements, academic papers on prediction-market accuracy and on lead/lag between prediction markets and financial markets.
Answer: API access and cost, historical data availability for replay, US legal status in 2026, evidence that prediction-market odds move before or after stocks/crypto, practical ways to use odds as an input feature rather than a trading venue.

## LANE 36 - file: 36-retail-performance.md
Academic evidence on how retail traders and day traders actually perform.
Sources: primary papers (SSRN, journals, NBER): Barber & Odean ("Trading Is Hazardous to Your Wealth"), Barber, Lee, Liu, Odean (Taiwan day traders), Chague, De-Losso, Giovannetti (Brazil day traders), Barber, Huang, Odean, Schwarz (Robinhood attention-induced trading), plus any 2023-2026 study on retail algorithmic or API traders.
Answer: the share who profit after costs, how persistent winners are, what behaviours drive losses, whether automation changes outcomes, and base rates this project should assume.

## LANE 37 - file: 37-news-reaction-speed.md
How fast news gets priced into markets, and whether slow traders can still profit from it.
Sources: primary academic papers (SSRN, journals, NBER): Tetlock on news and returns, studies of high-frequency reaction to macro announcements and earnings, machine-readable news studies (RavenPack-based), post-earnings-announcement drift and its decay (e.g. Martineau "Rest in Peace Post-Earnings Announcement Drift"), slow-diffusion and underreaction studies, studies on geopolitical news.
Answer: reaction time scales (milliseconds to days) by news type, which slower effects (hours to weeks) are documented as surviving costs and in which stocks, and a plain verdict on the "react to world news before the market" thesis for someone with seconds-to-minutes latency.

## LANE 38 - file: 38-llm-prediction-evidence.md
Academic evidence that LLMs can predict stock returns from news/text.
Sources: primary papers (SSRN/arxiv/journals): Lopez-Lira & Tang ("Can ChatGPT Forecast Stock Price Movements?") and its later versions, follow-up and replication papers, studies on decay of the effect as LLM adoption grows, studies on LLM earnings-call or filing analysis, critiques. (Look-ahead-bias methodology is another lane; note it only briefly.)
Answer: reported effect sizes, where the effect concentrates (small caps, negative news, overnight), whether it survives transaction costs and realistic delays, whether it has decayed through 2024-2026, and what kind of strategy design the evidence supports.

## LANE 39 - file: 39-momentum-trend-evidence.md
Evidence for slow, rules-based momentum and trend strategies usable in a small account.
Sources: primary papers: Jegadeesh & Titman, Moskowitz/Ooi/Pedersen (time-series momentum), Faber (tactical asset allocation), Antonacci (dual momentum), Daniel & Moskowitz (momentum crashes), McLean & Pontiff (post-publication decay), Novy-Marx & Velikov (trading costs of anomalies), AQR research papers.
Answer: historical returns and drawdowns versus buy-and-hold, how much survives costs and publication, crash risk, turnover and tax drag, and whether ETF-based trend/rotation is a sensible low-frequency baseline strategy for the bot.

## LANE 40 - file: 40-meanreversion-crypto-evidence.md
Evidence for mean-reversion, pairs trading and crypto-specific strategies.
Sources: primary papers: Gatev, Goetzmann, Rouwenhorst (pairs trading) and later decay studies (Do & Faff), short-term reversal literature and its cost sensitivity, Liu & Tsyvinski and Liu, Tsyvinski, Wu on crypto risk factors and momentum, studies on crypto market efficiency and on crypto retail trader outcomes (e.g. BIS bulletin).
Answer: whether these effects persist after costs for a retail account in 2020s data, crypto-specific risks (24/7, gaps, spreads on Robinhood-like venues), and a verdict on each family.

## LANE 41 - file: 41-options-evidence.md
Evidence on retail options trading and systematic option-selling.
Sources: Cboe index methodology and performance pages (BXM buy-write, PUT put-write), primary papers on retail options losses (Bryzgalova, Pasquariello, Zhu; de Silva, Smith, So "Losing is Optional"; Beckmeyer et al. on 0DTE), Israelov/AQR papers on covered calls, OCC/Options Industry Council material on assignment risk.
Answer: how retail option buyers fare, how covered-call/put-write indexes compare with the S&P 500, 0DTE findings, tail risks for a small account, and whether options belong in version 1 of this project.

## LANE 42 - file: 42-index-baseline.md
The "do nothing" baseline: buy and hold an S&P 500 index fund.
Sources: S&P Dow Jones Indices SPIVA scorecards (latest US report), S&P 500 total-return data from S&P/official fund pages (SPY/VOO/IVV fact sheets with expense ratios), Vanguard research on lump-sum versus dollar-cost averaging, Damodaran historical returns data (NYU Stern), Bessembinder ("Do Stocks Outperform Treasury Bills?").
Answer: long-run and recent annualised returns, volatility and worst drawdowns, share of professional funds beating the index over 1/5/10/20 years, cost and tax efficiency of holding, and exactly how the simulator should compute this benchmark (total return, same cash flows, same dates).

## LANE 43 - file: 43-dashboard-stacks.md
Technology stacks for the cockpit dashboard (general-purpose frameworks only; existing trading UIs are another lane).
Sources: official docs and GitHub repos for Streamlit, Plotly Dash, NiceGUI, Reflex, Grafana, Next.js/React with TradingView Lightweight Charts, FastAPI + websockets, SQLite/DuckDB/Postgres/TimescaleDB for storage.
Answer: for each: fit for a single-user local cockpit with live updates, charts, forms to tune parameters, an emergency stop button and authentication; RAM footprint on a 16 GB Windows PC; learning curve; licence. Recommend two stacks: fastest-to-build and most robust.

## LANE 44 - file: 44-existing-cockpits.md
Existing trading cockpits and their UI/feature design (UI side only; engines are other lanes).
Sources: official docs, screenshots and repos for Freqtrade FreqUI, Hummingbot Dashboard, QuantConnect live/backtest result pages, OpenBB Workspace, Ghostfolio, TradingView strategy tester, Composer.trade, Alpaca dashboard.
Answer: which panels and controls recur (equity curve vs benchmark, open positions, order log, risk limits, kill switch, backtest comparison, parameter editor, alerts), what a beginner-friendly cockpit must show, which open-source UI could be reused or forked and under what licence, and a proposed panel list for our cockpit.

## LANE 45 - file: 45-ops-architecture.md
Operational architecture for an unattended trading bot.
Sources: broker API best-practice docs (idempotency keys/client order IDs, order state handling, rate-limit handling), FIA "Best Practices for Automated Trading Risk Controls and System Safeguards", FINRA Regulatory Notice 15-09, cloud/VPS provider pricing pages, Windows Task Scheduler / service documentation, secrets-management docs.
Answer: where to run it (home Windows PC versus small VPS; cost and failure modes), scheduling, order state machine and idempotency, append-only audit log, reconciliation against broker records, secrets handling, alerting, heartbeat/dead-man switch, and a standard list of pre-trade risk checks and kill-switch designs.

## LANE 46 - file: 46-agent-tooling-costs.md
LLM agent tooling for the trading agent itself.
Sources: Anthropic docs (platform.claude.com / docs.claude.com: Claude Agent SDK, Agent Skills, MCP connector, tool use, prompt caching, batch API, pricing page), Claude Code docs on scheduled/headless runs and remote MCP servers, modelcontextprotocol.io, official MCP registry and GitHub for finance-related MCP servers (market data, news, broker).
Answer: ways to run an agent on a schedule without a chat window, how "instructions and skills" are packaged and versioned so a simulator can swap them, how MCP tools can be mocked/replayed in a simulator, current model prices and estimated LLM cost per trading decision and per backtest of 1,000 decisions, finance MCP servers worth using.

## LANE 47 - file: 47-institutional-failures.md
Institutional automated-trading disasters and the controls they led to.
Sources: SEC administrative order on Knight Capital (2013), SEC/CFTC joint report on the May 6 2010 flash crash, SEC orders on other algo malfunctions, exchange rule pages on Limit Up-Limit Down and market-wide circuit breakers.
Answer: root causes of each incident, the specific controls that would have prevented them, how LULD halts and circuit breakers behave (what a bot sees during a halt), and a translated checklist of controls for a one-person bot.

## LANE 48 - file: 48-retail-postmortems.md
First-hand post-mortems from retail algorithmic traders. Forums and blogs are the primary source for this lane.
Sources: reddit.com/r/algotrading, Hacker News threads, personal blogs and GitHub READMEs where individuals document a bot that lost money, broke, or underperformed; QuantConnect and Alpaca community forums.
Answer: the 8-10 most common failure causes with at least one linked first-hand account each (overfitting, costs, bugs, API changes, emotional override, data errors, regime change, leverage), typical time-to-failure, what survivors say they would do differently, and what the few credible long-running successes have in common. Mark anecdotal confidence accordingly.

## LANE 49 - file: 49-live-ai-results.md
Public live track records of AI/LLM-driven trading.
Sources: Nof1 Alpha Arena official site and results (all seasons), AI-Trader / other live LLM trading benchmarks (official leaderboards, repos, papers), AI-managed ETF records (e.g. AIEQ fund page and performance versus S&P 500), documented public experiments giving an LLM real money, any 2026 academic evaluation of these.
Answer: how LLM agents performed with real or live-simulated money versus buy-and-hold, variance between runs, fees and overtrading effects, what behaviours hurt most, and what this implies for expected results and guardrails.

## LANE 50 - file: 50-risk-sizing.md
Position sizing and risk-of-ruin mathematics.
Sources: primary papers and texts: Kelly (1956), Thorp on the Kelly criterion in practice, MacLean/Thorp/Ziemba, papers on fractional Kelly and estimation error, volatility targeting (Moreira & Muir; Harvey et al.), drawdown-based risk control literature, stop-loss effectiveness studies (e.g. Kaminski & Lo).
Answer: beginner-usable rules for per-trade risk, max position size, max portfolio exposure, daily/weekly loss limits and drawdown-based shutdown; what the evidence says about stop-losses; why over-betting ruins even a real edge; recommended default limits with their sources and the parameters the cockpit should expose.
