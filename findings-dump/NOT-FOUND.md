# Not found / uncertain

Copied from each lane's `## Not found / uncertain` section. These are the known gaps.

## 01-robinhood-crypto-api.md

- Public REST API for equities/options: NOT FOUND (only MCP route, which is another lane).
- Sandbox/paper mode: NOT FOUND (absence in docs, not proof).
- Per-endpoint rate limits: docs say they differ, no table given.
- List of supported coins: dynamic via trading_pairs endpoint; no static list read.
- Actual spread size: no number published; must be measured from best_bid_ask vs estimated_price.
- Historical market data: none officially; must come from elsewhere.
- Customer Agreement text on bots/automation and API-key action granularity: not read.
- Changelog: none found at docs.robinhood.com (sitemap has only crypto, connect, trading, healthcheck pages).

## 02-robinhood-legal-terms.md

- No clause in CA, CCA or T&C that literally says "scraping" or "bots" or "reverse engineering" for the brokerage app. Unofficial API use (e.g. reverse-engineered mobile endpoints, community libraries) is therefore not named, but is disallowed by implication: CA s.29.1 consent requirement, the credential-sharing ban, and sole-discretion restriction right (s.13). Inference, confidence 70.
- Robinhood Agents Agreement and the Agentic Account agreement (customer-facing): NOT FOUND (only an internal "friday_agent_agreement.md" test doc surfaced; not customer terms).
- Whether the crypto API key product (docs.robinhood.com/crypto) has separate developer terms: not opened.
- App Use Standards page: no automation rules, no date shown.
- Exact CA section number of credential clause (shown as unnumbered paragraph before s.4.13; labelled 4.12 only by inference).

## 03-robinhood-agentic-mcp.md

- Official docs on headless/scheduled use of the MCP by an outside program: NOT FOUND. Docs list only interactive clients and say contact support for others.
- Token lifetime, refresh behaviour, rate limits, order-size caps, which trades still need approval when approvals are off: NOT FOUND.
- Claude connector directory listing for Robinhood: NOT FOUND in search (it works as a custom connector per Robinhood docs).
- Developer API docs / "Token usage billing" article: not opened (404/not retrieved).
- Whether approvals-off works on external MCP accounts for all users (rollout caveat).
- Unofficial third-party "robinhood-for-agents" (github.com/kevin1chun/robinhood-for-agents) claims headless token refresh; unverified, likely not the official MCP.

## 04-unofficial-robinhood-libs.md

- Any documented case of Robinhood locking, restricting or banning an account specifically for using robin_stocks/pyrh. Searches found only vendor warnings and generic lockout spam. This is absence of evidence, not safety.
- The text of the brokerage Customer Agreement / App Use Standards on automated access (not read).
- GitHub API data (last commit dates, fork activity): GitHub API access was blocked in this session.
- Whether Robinhood's crypto official API avoids the device-approval prompt (asked in #1619, unanswered).
- Independent evidence that pyhood is safe or reliable; it is 8 months old and single-author.

## 05-robinhood-costs-execution.md

- Rule 606 Q3 2026 figures (RHF/RHS listed Oct 30 2026 on legal page, PDFs not opened); only Q2 2026 per-venue rates read, and only April's block checked in detail.
- Exact options PFOF unit; per-contract equity-option Robinhood fee (page shows none; verify at order review).
- Whether CAT fee is currently charged in the US; whether TAF pause is extended past 2026.
- Real-world spread on crypto by coin (only the 0.96% example found); no measured slippage data.
- Non-Gold margin rate (page shows one schedule). Gold APY conflict 3.25% vs 3.6%.
- 2025 enforcement beyond 2020/2021 items: not confirmed.

## 06-robinhood-account-restrictions.md

- NOT FOUND: any Robinhood support text on "good faith violation" or free-riding rules for cash accounts. Settlement pages do not mention them.
- NOT FOUND: whether a cash account may day trade at all, or any day-trade count limits for cash accounts. The intraday-margin page is silent.
- UNCERTAIN: whether June 4, 2026 has actually taken effect for Robinhood. The cached copy of the page is future tense. The old Day Trading Risk Disclosure PDF still describes PDT (4 day trades in 5 days, $25k).
- NOT FOUND: the "instant account" definition. The accounts page lists only cash and margin. Instant Deposits is a feature, not an account type.
- NOT FOUND: numeric thresholds for options approval, position limits, and a list of order rejection reasons. The agent article says it does not cover them.
- UNCERTAIN: whether the agentic account is cash or margin, and what it can do under the new intraday rules (see implications).
- Per-state crypto availability list: only "including New York" is confirmed.

## 07-alpaca-broker.md

- Whether PDT/intraday margin rule applies identically in paper: NOT FOUND (a forum user reported PDT errors in paper; unverified). Effective date of the rule change in Alpaca docs: NOT FOUND.
- Cash-account behaviour (settlement, good-faith violations): NOT FOUND.
- Full current Alpaca Securities fee schedule (alpaca.markets/disclosures): not opened; pricing page URL returned 404.
- Trading websocket connection limits: NOT FOUND.
- Longer-term (>10 week) outage history and uptime SLA: NOT FOUND.
- MCP server release dates/version numbers: NOT FOUND (releases section empty).
- Tax-lot/wash-sale reporting (1099-B) quality: out of scope, not checked.

## 08-interactive-brokers.md

- Account minimum for individual US accounts (from memory: $0, unverified).
- Market data subscription prices (US Securities Snapshot and Futures Value Bundle, NBBO/Network A/B/C, non-professional vs professional). NOT FOUND.
- Whether paper accounts allow shorting; paper fill model (immediate? queue?). NOT FOUND.
- Exact weekly re-auth day; whether IBKR Mobile 2FA push can be satisfied unattended (it cannot, a human must approve).
- Whether Client Portal Gateway OAuth is available to individuals (docs suggest institutional only; unverified).
- Lite vs Pro API eligibility.
- PDT/cash-vs-margin interplay, Windows sleep/update handling.

## 09-tradier-tradestation.md

- Tradier: real-time data inclusion/cost for brokerage customers; exact options Level approvals; PDT/margin minimums ($25k PDT rule applies to margin accounts under $25k - from memory, unverified).
- TradeStation: stock commission, account minimum, market data fees (real-time may be free for funded accounts - unverified), exact API rate numbers, whether API access needs a minimum balance.
- Whether either broker offers fractional shares or news feeds via API (not checked).

## 10-schwab-etrade.md

- Official Schwab approval time (only user reports: "a few days"). Official Schwab rate-limit numbers. Whether Schwab's 7-day refresh limit has changed since the docs were written.
- E*TRADE rate limits, sandbox data fidelity, and whether individuals still get production keys as of Dec 2026. Developer agreement review time is NOT FOUND.
- Whether E*TRADE's individual-developer vendor demo is actually required for personal use (the page says "Vendor" demo).
- Neither developer portal could be opened directly (403).

## 11-public-webull-tastytrade.md

- Webull: market-data subscription prices; eligibility beyond US account approval; option-approval-level requirements; formal API terms of use; whether sandbox data is realistic.
- Public: sandbox (none documented), API program disclosure text, any formal ban/allowance of algorithmic trading, options-trading API gating, SDK release dates.
- tastytrade: API Terms of Service text (referenced but not opened), REST numeric rate limit, account minimums, sandbox quote delay, community SDK maturity.
- Launch dates for all three APIs; account-level agentic/approval controls comparable to Robinhood's.

## 12-crypto-exchanges.md

- Coinbase fee table from a primary page (403). Lowest tier threshold ($1K vs $10K) unresolved.
- Coinbase Advanced REST per-second limits in official docs; Coinbase minimum order sizes (per-product `base_min_size`/`quote_min_size` from Products endpoint, values not retrieved); Coinbase US availability by state and API eligibility for US retail (docs silent on region).
- Kraken actual `ordermin` values; whether API trading is open to all US states; Kraken matching-engine order rate limits.
- Kraken US-specific fee table (the Pro fees page does not say).
- Official SDK repos not examined.
- Measured spreads of Robinhood vs exchanges (not done).

## 13-transfers-funding.md

- IRS/FINRA statement that a broker-to-broker in-kind (ACATS) transfer is not a taxable sale: NOT FOUND in sources opened. From memory, unverified: it is non-taxable and basis/holding period carry over via the receiving broker's records.
- Current ACATS completion time in business days (FINRA 3-day vs 1-day conflict; NSCC change Oct 2025 unread). Typical 5-7 business days is only Alpaca's figure.
- Robinhood daily ACH cap on incoming deposit holds (RHF Funds Availability PDF unreadable; search summary says 5 business days after settlement, unverified).
- IBKR and Schwab funding pages: IBKR blocked (403); Schwab not fetched. NOT FOUND.
- Whether the receiving broker charges ACATS-in fees: NOT FOUND (Alpaca page did not list any).
- Whether wash-sale status survives a transfer: NOT FOUND.

## 14-finra-pdt.md

- Whether Robinhood has fully switched off its legacy PDT logic or is still inside the phase-in window (its pages used future tense in snippets). Test on the live account.
- Cash-account day-trading treatment under the new standards (Reg T free-riding text not re-read), and any crypto treatment: NOT FOUND in primary text.
- Notice 26-11 FAQ content not read (429).
- Whether intraday margin is available to agentic-enabled accounts at Robinhood beyond the single help-page line.
- Pre-rule consequences (90-day restriction after unmet day-trade call, $25k) were not re-verified from 4210 text; "from memory, unverified".

## 15-settlement-cash-rules.md

- Robinhood's own written good-faith-violation policy (counts, window, restriction length): NOT FOUND. Do not assume Fidelity's "3 in 12 months".
- investor.gov, FINRA notice 26-10 and ecfr.gov were blocked (403/429/redirect); Reg T text was read via Cornell mirror.
- Whether the Robinhood agentic account type is cash-only or can use margin at all: NOT FOUND (only that it is excluded from intraday margin).
- Whether the June 4, 2026 PDT repeal is already live at Robinhood for ordinary margin accounts: unverified.
- Crypto settlement beyond "proceeds available immediately": on-chain finality/withdrawal delays NOT FOUND.

## 16-irs-tax.md

- Current floor status of H.R. 10357 and S. 5616 (congress.gov bill pages returned 403; only search snippets). A search snippet said H.R. 10357 may have been reported from committee on 2026-09-16; unverified and dates conflicted. Enactment not seen.
- 2026 long-term rate bracket thresholds (not read). Net investment income tax (3.8%) not verified in this lane (from memory, unverified).
- Which index options qualify as Section 1256 (from memory: broad-based index options like SPX; unverified here). Equity options on single stocks are not 1256.
- Robinhood-specific 1099 treatment: out of lane.

## 17-algo-legality.md

- Primary text of FINRA 15-09, 16-21, the 15c3-5 adopting release and the 2024 dealer rule: PDFs unreadable or HTTP 429; only search summaries.
- The SEC insider-trading explainer page returned 404. The misappropriation/tipper-tippee theory and "material" and "nonpublic" definitions are NOT FOUND in a primary source here (from memory, unverified: the classical and misappropriation theories).
- Any SEC/FINRA statement that expressly blesses retail algo trading: NOT FOUND.
- A numeric threshold for when own-account trading becomes "dealer" or "trader" activity: NOT FOUND. The tax "trader" status is a separate topic, not examined.
- Wash-sale confusion: the tax wash-sale rule (IRC 1091) is different from the Exchange Act wash trade. Not covered here.
- Broker terms (Robinhood agreement on API/automation, pattern day trader) belong to other lanes.

## 18-regulator-warnings.md

- investor.gov alert and FINRA AI-fraud page could not be opened directly (403/429); content known only from search summaries.
- SEC primary release for TSAI/Cryptoaiml not found.
- Presto Automation SEC case: not found in search.
- No regulator text found that endorses or certifies any retail "AI trading bot"; none found addressing self-built personal bots specifically (it is not their target).
- No regulator statistic on how many retail bot buyers lose money. NOT FOUND.
- FTC primary pages for Click Profit/Air AI not opened.

## 19-lean-quantconnect.md

- Node monthly prices, US equity/options data prices (QCC credits), Benzinga news price/PIT detail: NOT FOUND (pricing pages rendered without numbers; dataset doc URLs 404'd).
- RAM needs for local LEAN on 16 GB Windows: NOT FOUND officially. From memory, unverified: Docker Desktop/WSL2 plus LEAN container for daily equity strategies is light (a few GB); minute-resolution options universes can be heavy.
- Whether LEAN has a current Robinhood plugin: no evidence; GitHub issues not opened.
- Whether current Researcher plan alone covers local use plus live nodes cost, and whether the Free plan still allows local CLI (docs say paid org required).

## 20-nautilustrader.md

- Official RAM/footprint numbers: NOT FOUND. Daily bars for a few hundred symbols should be small, but unverified.
- Whether desktop Windows 10/11 is supported: only Windows Server 2022+ is named.
- Beginner learning curve: no primary source. My judgement (unverified): steep (event-driven actors, message bus, instrument/venue/account setup, frequent API breaks).
- Any US-equity commission/SEC-fee model, borrow/short cost, tax modelling: NOT FOUND (assume custom).
- Fill-model page `/concepts/fill_models` returned 404; used /backtesting/fill-models/.
- Stock-split/dividend adjusted-data handling: not checked.

## 21-vectorbt.md

- Whether free 1.x has real walk-forward helpers. I found only `range_split`. The project changed a lot (0.2x to 1.x), so I could not tell which PRO features moved to free.
- Exact RAM figures. Only the "52% less peak memory" commit and the "scales with RAM" statement were found.
- The default fill timing in `from_signals`, and whether there is a next-bar-open option. I need the `from_signals` reference to confirm this.
- Whether the free `from_order_func` supports limit orders. The README says limit orders are PRO-only.
- Whether PRO still gets updates in the same way. I did not open the PRO docs or changelog.
- Signs of a recent ownership or governance change. Not investigated.

## 22-classic-backtesters.md

- GitHub issue trackers, commit history, open-bug counts, star counts for all four: NOT FOUND (GitHub blocked).
- ML4T Backtest (zipline successor) details, maturity, license: NOT FOUND (out of sources; only a pointer).
- backtrader Python 3.11+ compatibility: NOT FOUND (classifiers stop at 3.7; community reports of it still working on newer Python are from memory, unverified).
- Whether bt models slippage or partial fills: NOT FOUND.
- backtesting.py multi-asset/portfolio support: not shown in docs; from memory it is single-asset.

## 23-crypto-bot-platforms.md

- Jesse: price of the live plugin, supported exchange list, release cadence (all NOT FOUND; jesse.trade pages returned 403/404).
- Hummingbot: detailed backtesting docs and fee/slippage model (NOT FOUND); built-in kill switch or risk limits (NOT FOUND).
- Whether any of the three works with Robinhood Crypto: NOT FOUND for all three. Only a custom CCXT-style connector would do it, and I did not verify that CCXT supports Robinhood.
- Freqtrade dry-run internals (simulated fills from the live order book) not fetched.
- Maintainer bus factor and open-issue health: only page counts seen (Freqtrade 20 open issues, Hummingbot 64).

## 24-llm-agent-frameworks.md

- Last-commit dates and current release tags for all repos (GitHub API blocked; pages show no dates).
- Dollar LLM cost per decision: no framework publishes one. Only call counts (TradingAgents ~11 LLM + 20 tool calls per prediction). Estimate must be measured by us.
- FinAgent official code repo; FinMem independent evaluation beyond FINSABER.
- Whether TradingAgents' current backtest mode exists in the new README (page does not mention it).
- Opened-page verification of AI Hedge Fund, Vibe-Trading, Agentic Trading Lab.

## 25-llm-lookahead-bias.md

- Pitched effect sizes (Sharpe inflation) for frontier models; not read from full papers.
- Cutoff dates of ChronoBERT models were not on the abstract page.
- Whether frontier agent models (with tools/web) can be fenced at all: NOT FOUND.
- Exact training cutoff of the model to be used (stated mid-2026) is the owner's premise, not verified here.

## 26-backtest-overfitting.md

- Exact Harvey-Liu haircut table values (not extracted). Exact embargo size recommendation (AFML suggests ~1% of bars; from memory, unverified).
- Full text of Arian et al. 2024 not opened; Wikipedia "Purged cross-validation" URL returned 404.
- No source gave a hard universal DSR pass level beyond the 0.95 convention (PSR/DSR is a probability; 0.95 is analogous to 5% significance).

## 27-simulation-realism.md

- Primary-source effective-spread numbers for Robinhood specifically (equities, options): NOT FOUND. Robinhood's own Rule 605 reports (now due) are the thing to pull.
- Extended-hours (pre/after-market) spread studies: NOT FOUND. From memory, unverified: spreads are several times wider and quotes thin.
- Current 2024-2026 US spread by market-cap bucket: NOT FOUND in clean form.
- Quantified academic paper-vs-live divergence for retail equities: NOT FOUND.
- Tax cost parameters: out of lane.

## 28-rl-environments.md

- Last-commit dates for all five repos (GitHub page capture blanked them; gh API blocked in this session). Treat "maintained" as unverified beyond FinRL's own redirect to FinRL-X.
- Compute/RAM figures: NOT FOUND in a primary source. From memory, unverified: FinRL examples use stable-baselines3 PPO/A2C/DDPG on daily data for ~30 stocks; trains on CPU in minutes to hours, a 16 GB PC is plausible; GPU optional. Many seeds x walk-forward folds multiplies this.
- Whether FinRL-X/FinRL-Trading is real, mature, or just rebranding: not opened.
- Peer-reviewed live-trading evidence of RL beating buy-and-hold net of costs: NOT FOUND.

## 29-historical-price-data.md

- Official Stooq terms, quota, and adjustment method: NOT FOUND (site returned empty to fetch).
- Tiingo and EODHD delisted-stock coverage in primary docs: NOT FOUND.
- Alpha Vantage split/dividend adjustment quality and delisted coverage: not verified.
- Kaggle / Hugging Face datasets: NOT CHECKED (ran out of budget); licences vary per dataset and many are scraped from Yahoo, so treat as risky until each licence is read.
- Adjustment quality of any vendor: not tested. Needs a test against a known split/dividend case.

## 30-polygon-databento.md

- Massive options, currencies and crypto plans/prices, and the free/Basic/Starter/Developer stock tiers (with delayed data and rate limits): the fetched pricing page showed only Stocks Advanced and add-ons. It may be rendered by JavaScript. NOT FOUND for options and crypto.
- Massive rate limits, tick (trades/quotes) history depth per tier, latency figures: NOT FOUND.
- Databento: price per GB for historical data, cost of full minute-bar history for the US equity universe, which tier includes equities or OPRA live, equity history start dates, latency numbers: NOT FOUND. The tier tables on the page only detailed CME futures.
- Whether Databento Standard $199 covers US equities live: unclear.
- Crypto on Databento: not checked.

## 31-midtier-market-data.md

- Finnhub free-tier vs paid limits, WS symbol limit, history depth: official pages are JS-rendered; fetches returned no numbers. NOT FOUND from primary source.
- FMP official pricing returned 403; numbers are secondary. History depth, WS and intraday limits NOT FOUND.
- Twelve Data history depth and options coverage: NOT FOUND.
- Alpaca crypto data pricing and exact free-plan crypto limits: NOT FOUND (not checked beyond the plan table).
- A Nov 2026 independent test claims Finnhub free real-time US quotes require paid entitlement; unverified.

## 32-news-apis.md

- Benzinga direct pricing, redistribution/licence, and push-to-publication latency: NOT FOUND.
- Latency from publication for ANY vendor: NOT FOUND (no vendor publishes a figure; Massive REST says hourly update, which matters for live use).
- Alpaca current news pricing/plan gating and true history start: only a 2022 blog says 2015.
- Alpha Vantage NEWS_SENTIMENT history start, time format, daily free quota: from memory, unverified (believed ~2022 onward, `time_published` YYYYMMDDTHHMMSS, 25 req/day free).
- Finnhub plan table and news history: page returned no content; pricing NOT FOUND.
- Marketaux history depth/licence; NewsAPI/Marketaux per-article timestamp semantics: not checked.
- No source documents whether vendors silently edit/back-date articles; only Tiingo exposes an ingest timestamp.

## 33-free-public-feeds.md

- FRED API request rate limit (commonly cited as 120/min, from memory, unverified).
- GDELT per-item timestamp semantics (event date vs. date-added vs. article publish time) and whether historic GDELT is re-processed or revised after the fact; GDELT DOC API rate limits. Need to check codebook before trusting for leak-free replay.
- Earliest ALFRED vintage per series; coverage gaps before 2006.
- EDGAR acceptance-timestamp field definition (accepted datetime appears in submissions JSON and index files; not confirmed on pages opened).
- Official EDGAR RSS/Atom "latest filings" feed details and any extra limits.
- FOMC statement release time (conventionally 2:00 p.m. ET, from memory, unverified).

## 34-alt-social-data.md

- Official X, Reddit pages not readable (HTTP 402/403); X write pricing and any Reddit October 2026 change unconfirmed.
- StockTwits official API tiers/pricing: NOT FOUND.
- Form 4 filing deadline (two business days) and OpenInsider/Capitol Trades terms: not opened; from memory, unverified.
- Preis-Moat-Stanley Google Trends paper and its replications: not opened; from memory, unverified.
- Senate eFD site terms (it is known to restrict commercial reuse of data, from memory, unverified).
- Any recent (2024-26) net-of-cost out-of-sample test of congress-copy or WSB strategies: NOT FOUND.

## 35-prediction-markets.md

- NOT FOUND: any peer-reviewed study showing prediction-market odds lead S&P 500 or crypto returns in a tradable way.
- NOT FOUND: Kalshi and Polymarket US terms-of-service text (API use for data-only, redistribution, retail algo use); fee schedule; whether Kalshi market-data endpoints truly need no key.
- Uncertain: current US legal status in Dec 2026 (CFTC full approval, state suits). I did not open CFTC primary sources.
- Uncertain: Polymarket historical depth/granularity (prices-history docs page not located); whether pre-resolution order-book snapshots exist (likely not; only trades/prices).
- Uncertain: whether a US resident may read international Polymarket data.

## 36-retail-performance.md

- Exact Barber-Odean 2000 quintile numbers (my search summaries conflicted: 10.0 vs 15.3 here; "from memory, unverified" I recall 11.4 vs 17.9 for a different table). Verify in the PDF.
- Full text of Chague et al. latest version; US-specific day trader profitability (post-2010, commission-free era).
- Any large-sample study of retail API/bot account returns in the US: NOT FOUND. The OSF "bot trading" paper is review plus simulation, not real accounts.
- Survivorship and sample caveats: Brazil/Taiwan are futures/equity day traders, not slow ETF holders.

## 37-news-reaction-speed.md

- Net-of-cost returns (spread, slippage, borrow) for Heston-Sinha-style slow news strategies: NOT FOUND.
- Stock-level breakdown of where slow effects survive (size, liquidity): only the microcap point on PEAD was verified.
- Whether LLM-based news reading gives any edge beyond RavenPack-type analytics: NOT FOUND in this lane.
- Original Tetlock stale-news journal version and the Keim paper's exact title/authors not confirmed.
- Specific geopolitical-event academic studies (Caldara-Iacoviello etc.): not retrieved.

## 38-llm-prediction-evidence.md

- Independent replication of L-L&T by authors outside their group: NOT FOUND.
- Evidence of decay through 2025-2026: NOT FOUND beyond the authors' own Jan-May 2024 data point (Sharpe 1.22).
- Realistic net-of-cost study using bid-ask spreads, borrow fees for shorts, and retail execution: NOT FOUND (their cost grid is flat bps; short-leg dominance means borrowing cost matters; Robinhood retail short selling availability not checked, other lane).
- Peer-reviewed earnings-call LLM evidence: only SSRN/arXiv abstracts seen. Full text of L-L&T beyond first ~100k characters (appendices, adoption tests) not read.
- Whether intraday/overnight returns assume execution at prices a retail account could get: not verified.

## 39-momentum-trend-evidence.md

- Antonacci's own return/drawdown table (fetch 403). Faber 2018 paper text. AQR century paper numbers. Moskowitz 2012 abstract direct. Momentum-specific net-of-cost alpha from Novy-Marx/Velikov. Post-2020 live performance of ETF trend rules (2022 stock/bond joint drop, 2020 crash whipsaw): NOT FOUND, must be tested in the simulator.
- All Faber numbers are gross of tax/slippage and in-sample for 1901-2005; the rule was published 2006-07, so everything after is the true out-of-sample test.

## 40-meanreversion-crypto-evidence.md

- Full-text verification of all papers (not read in full). Post-2010 US pairs-trading study with realistic retail costs: NOT FOUND.
- Net-of-cost short-term reversal result for large caps in 2020s data: NOT FOUND.
- Robinhood crypto spread (separate from fee) and full tier table: NOT FOUND (page does not say; see rhc-fee-schedule.pdf, not opened).
- Whether the Robinhood MCP connector's crypto tools use fee tiers or the older pricing: NOT FOUND.
- Peer-reviewed crypto market-efficiency evidence for 2020s (weekend gaps, spread data): NOT FOUND.
- BIS exact loss share: NOT FOUND on the page read.

## 41-options-evidence.md

- Primary text of de Silva-So-Smith and Beckmeyer et al. not opened (abstract pages thin / 403); loss magnitudes are from secondary summaries.
- No current BXM-vs-S&P table with numbers (Cboe BXM dashboard is dynamic); PUT used instead.
- Index results are hypothetical, frictionless (no spread, tax); real SPX-option execution costs and Robinhood index-option availability/margin rules NOT checked (other lane).
- Whether early-assignment or defined-risk spreads fare better for small accounts: no primary study found.
- Israelov paper numbers (full PDF not read).
- Bogousslavsky (Boston College) reportedly finds retail option losses small despite wide spreads: mentioned in search results only, unverified; evidence is not unanimous.

## 42-index-baseline.md

- SPIVA 10/15/20-year US large-cap underperformance and survivorship detail: NOT FOUND (403s). Widely quoted figures near 85-95% are from memory, unverified.
- Annualised volatility long-run and worst drawdowns (2000-02, 2008-09, 2020, 2022): NOT FOUND in opened sources. From memory, unverified: peak-to-trough about -50% (2000-02), about -55% (2007-09), -34% (Feb-Mar 2020), -25% (2022). Compute these from data instead.
- Tax drag of holding (ETF dividend taxation, qualified dividends, long-term gains): not researched in primary sources; IRS rules belong to a tax lane.
- Damodaran arithmetic means and standard deviations not extracted.

## 43-dashboard-stacks.md

- Measured RAM for every framework on Windows: NOT FOUND in primary sources. Treat all RAM numbers as unverified; a bare Python+uvicorn app is typically tens of MB, Streamlit/NiceGUI ~100-200 MB baseline (from memory, unverified). Measure with psutil before committing.
- NiceGUI built-in authentication details, Reflex hosting/RAM, Grafana Windows RAM in practice, Postgres licence details: not verified.
- Learning-curve ratings below are my judgement, not sourced.

## 44-existing-cockpits.md

- Alpaca web dashboard panel list: NOT FOUND.
- OpenBB Workspace licence and whether any front-end is forkable: NOT FOUND (the OpenBB Platform data layer is reportedly open source, from memory, unverified).
- Hummingbot Dashboard last-commit date, and whether it is being replaced by a newer UI: NOT FOUND.
- Whether FreqUI can be pointed at a non-freqtrade backend: not checked; it is built on the freqtrade API.
- QuantConnect's kill/liquidate control: described only on a separate page I did not open.
- No screenshots were inspected; page text only.

## 45-ops-architecture.md

- Official Robinhood docs for client_order_id idempotency, rate limits, order states (docs.robinhood.com returned empty). Nothing on the Robinhood stock/options MCP's idempotency or limits was checked (other lane).
- Alpaca duplicate-ID behaviour: undocumented on pages read; must test in paper.
- FIA-vs-AI specifics: AI is mentioned only in the introduction; no AI-specific control found.
- Not opened: AWS/Azure/DigitalOcean pricing, Windows service (NSSM/sc.exe) docs, Windows Credential Manager docs, Windows Update restart behaviour. NOT FOUND within effort budget.
- Home-PC uptime/failure statistics: NOT FOUND (reasoning below is design inference).

## 46-agent-tooling-costs.md

- Cloud scheduled-task (routines) pricing and run limits: not opened (page https://code.claude.com/docs/en/routines.md not fetched). NOT FOUND.
- Whether Claude Code subscription plans can be used for unattended `-p` runs versus API key: `--bare` doc says API key required; plan rules not verified.
- Any existing MCP record/replay (VCR-style) tool: NOT FOUND in my sources. Official MCP registry and modelcontextprotocol.io were not opened.
- Maintenance dates of finance MCP servers (no last-commit dates visible); free-tier rate limits for Massive/Alpaca data not verified. Market data historical depth and "as-of" news timestamps not checked (other lanes).
- Tokens per decision are assumptions; measure with token counting endpoint.

## 47-institutional-failures.md

- What happens to resting orders during a LULD pause or MWCB halt: NOT FOUND in pages read (exchange-specific; commonly orders are kept/cancellable but verify). Reopen is by auction; the reference price after reopen is the reopening price (Nasdaq LULD FAQ snippet, not opened).
- How Robinhood handles orders, extended-hours or API behavior during halts: out of lane, not checked.
- Other post-2016 algo-malfunction SEC orders: only found a 2022 NYSE Arca/IMC disciplinary case via search, not opened. Nasdaq/Citadel-type incidents not opened.
- Doubled LULD bands in first 15 minutes: seen only in an NYSE fact-sheet snippet, not opened.
- Knight order paragraph-number citations not individually verified beyond text grep.

## 48-retail-postmortems.md

- No r/algotrading or HN first-hand threads read (blocked/empty). No verified multi-year live record from a retail US-stock algo trader with audited numbers. NOT FOUND.
- No first-hand stock-broker API change post-mortem found. NOT FOUND.
- No retail algo leverage blow-up with a bot found; leverage evidence is manual trading.
- Survivorship: people who succeed rarely post; sample is skewed to failures and to crypto micro-accounts.
- "What survivors do differently" comes from Davey secondary summaries only.

## 49-live-ai-results.md

- Official Alpha Arena leaderboard/fees/trade counts (site rate-limited); S1/S1.5 vs buy-and-hold; AI-Trader numeric tables; same-window AIEQ vs S&P 500 TR figure as of Nov 2026; any peer-reviewed analysis of Alpha Arena (the arXiv ID 2610.26324 surfaced in search resolved to an unrelated PDF; unverified).
- Alpha Arena windows (2 weeks) are far too short to infer skill; sample size per model tiny.

## 50-risk-sizing.md

- Thorp's chapter text itself (Harvard PDF redirected, Wayback rate-limited): fractional-Kelly growth/variance table and "probability of halving before doubling" NOT FOUND here. Commonly quoted (from memory, unverified): half Kelly gives about 75% of the growth with about half the variance.
- Grossman & Zhou drawdown-control (1993) and Cvitanic-Karatzas: NOT FOUND this session.
- Out-of-sample robustness of vol-managed strategies after costs (Cederburg et al. critique): from memory, unverified.
- No primary evidence that a beginner discretionary/LLM news strategy has a measurable edge, so Kelly cannot be computed; inputs must come from the simulator.

