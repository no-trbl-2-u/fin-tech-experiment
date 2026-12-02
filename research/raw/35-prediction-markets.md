# Lane 35 - Prediction markets as a news-signal source (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Polymarket (international) APIs: Gamma (market discovery), CLOB (book/prices/orders), Data API, WebSockets; all documented | https://docs.polymarket.com/api-reference/introduction | 90 |
| Polymarket read rate limits are IP-based: CLOB /prices-history 1,000 req/10s; Data v2 /v2/prices-history 200 req/10s; Gamma /markets 300 req/10s. Far above what a daily/minutely feature job needs | https://docs.polymarket.com/api-reference/rate-limits | 90 |
| Polymarket geoblock page lists the United States as "close-only" (no new orders) on frontend AND API for the international exchange | https://docs.polymarket.com/api-reference/geoblock | 85 |
| That page does not say whether read-only data access is allowed from restricted regions | same | 80 (that it is silent) |
| A separate CFTC-regulated "Polymarket US" exists: CFTC staff no-action relief (Sept 2025) for QCX LLC / QC Clearing LLC after $112M QCEX purchase; letter stressed it is Division-level relief only | https://sbcamericas.com/2025/09/03/cftc-ruling-polymarket-us-return/ (via search snippet; page not opened) | 55 |
| Polymarket US public API + Python/TS SDKs reportedly launched Feb 2026; Ed25519-signed requests, KYC account required for keys | https://defirate.com/news/polymarket-launches-public-api-unlocks-permissionless-liquidity/ (search snippet only, secondary) | 45 |
| State litigation vs Polymarket US reported (Michigan June 2026, New York AG Sept 2026), unresolved per secondary review | https://cryptoslate.com/prediction-markets/polymarket-us-review/ (snippet only) | 35 |
| Kalshi has REST, WebSocket, FIX APIs; demo environment; Developer Agreement required | https://docs.kalshi.com/welcome | 90 |
| Kalshi read budgets (tokens/s): Basic 200, Advanced 300, Expert 600 ...; most requests cost 10 tokens; unauthenticated public requests have separate limits | https://docs.kalshi.com/getting_started/rate_limits | 90 |
| Kalshi candlesticks endpoint: 1, 60 or 1440-minute periods, up to 5,000 periods per call; spec lists no security requirement (appears public) | https://docs.kalshi.com/api-reference/market/get-market-candlesticks | 75 |
| Kalshi splits data live vs historical; `GET /historical/cutoff`, `/historical/markets`, `/historical/trades`, candlesticks for settled markets, so a replay dataset can be pulled via API | https://docs.kalshi.com/getting_started/historical_data | 90 |
| Polymarket on-chain trade/position data is indexed and documented (Data Resources, Onchain Position Data); no dedicated bulk-history page found | https://docs.polymarket.com/llms.txt | 60 |
| Lead-lag with equities: Kalshi macro contracts: lagged dovish-Fed signal significant for crypto VOLATILITY, lead term not (authors argue against reverse causality). Volatility not returns; I could not read the body | https://arxiv.org/abs/2604.01431 (search summary; PDF body unreadable) | 40 |
| Polymarket earnings-beat contracts: market-implied beat probability classifies 68% of earnings, adds info beyond analysts; only Sep-Nov 2025, working draft | search result summary (Gomez-Cram, Guo, Jensen, Kung); paper URL not opened | 35 |
| Cross-platform: Polymarket leads Kalshi in price discovery when liquid (prediction-market prices only, not stocks) | https://papers.ssrn.com/abstract=5331995 (snippet) | 50 |
| Fed study reportedly found Kalshi beat fed funds futures for rate forecasting | https://www.fool.com/investing/2026/03/16/federal-reserve-research-kalshi-prediction-markets/ (secondary, not read) | 35 |
| 2024 election paper (Tsang & Yang) tests Polymarket price discovery only; no stock lead-lag | https://arxiv.org/html/2603.03152v2 | 90 |

## Not found / uncertain
- NOT FOUND: any peer-reviewed study showing prediction-market odds lead S&P 500 or crypto returns in a tradable way.
- NOT FOUND: Kalshi and Polymarket US terms-of-service text (API use for data-only, redistribution, retail algo use); fee schedule; whether Kalshi market-data endpoints truly need no key.
- Uncertain: current US legal status in Dec 2026 (CFTC full approval, state suits). I did not open CFTC primary sources.
- Uncertain: Polymarket historical depth/granularity (prices-history docs page not located); whether pre-resolution order-book snapshots exist (likely not; only trades/prices).
- Uncertain: whether a US resident may read international Polymarket data.

## Implications for this project
- Treat odds as a read-only FEATURE (e.g. implied probability of Fed move, recession, election, earnings beat), not a venue. Avoids the legal question of trading these contracts from Robinhood-linked identity.
- Kalshi is the cleaner US-lawful data source (CFTC-regulated, public docs, historical endpoints); Polymarket international is awkward for US users.
- Simulator: Kalshi historical candlesticks/trades give timestamped odds as known then, which suits no-lookahead replay. Contracts only exist from ~2021+, so history is short and regime-limited.
- Evidence of a stock-trading edge is thin and recent; expect the feature to be useful mainly for macro/event risk (reduce exposure around Fed/CPI/election odds shifts), which is a risk-control use.
- Cost is ~zero for data (free tiers); thin liquidity on niche markets makes odds noisy.

## Tooling verdicts
- Kalshi public market-data API: use (free; read-only; candlesticks + historical endpoints).
- Polymarket Gamma/CLOB read APIs: maybe (free, generous limits; US-access ambiguity, verify terms).
- Polymarket US API: maybe/avoid for now (KYC, litigation, secondary sourcing only).
- Trading on either as a venue: avoid (out of scope, legal/state risk).

## Plan pitch
Build a small "odds collector" that snapshots Kalshi (and optionally Polymarket) probabilities for a short list of macro-event markets every few minutes, storing raw responses with fetch timestamps. Feed them to the simulator as a time-stamped feature and test with a strict ablation: does adding odds beat the same strategy without them, versus buy-and-hold S&P 500? Start collecting now because live snapshots are the only true no-lookahead record.

## Claims that most need independent verification
1. Current US legality and access terms for Polymarket (US vs international) as of Dec 2026.
2. Whether Kalshi's market-data/historical endpoints are usable without account/KYC and what the ToS allow.
3. Reported lead-lag results (arXiv 2604.01431; earnings-beat paper) since I only saw summaries.
