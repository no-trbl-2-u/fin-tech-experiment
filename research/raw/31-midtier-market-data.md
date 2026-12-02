# Lane 31 - Mid-tier market data APIs (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Alpaca Basic (free): equities real-time from IEX only; options "indicative" feed only; historical limited to latest 15 min of SIP-type data; 30 websocket equity symbols; 200 option quotes via WS; 200 historical calls/min | https://docs.alpaca.markets/docs/about-market-data-api | 85 |
| Alpaca Algo Trader Plus $99/mo: all US exchanges (SIP) + OPRA options; unlimited equity WS symbols; 1,000 option quotes; no historical restriction; 10,000 hist calls/min | same | 85 |
| Alpaca history: data since 2016 on both plans | same | 80 |
| Alpaca: SIP feed = 100% of market volume; IEX feed = ~2.5% of volume; IEX is the only feed usable without a subscription | https://docs.alpaca.markets/docs/historical-stock-data-1 | 90 |
| Alpaca stock stream feeds: v2/sip, v2/iex, v2/delayed_sip (15 min delay), BOATS overnight; unsubscribed feed errors at auth | https://docs.alpaca.markets/docs/real-time-stock-pricing-data | 90 |
| Alpaca Broker API (for firms, not this project): $500-$2,000/mo tiers | https://docs.alpaca.markets/docs/about-market-data-api | 75 |
| Twelve Data: Basic free = 8 credits/min, 800/day, 8 WS trial credits, real-time US equities/ETFs listed, internal non-commercial use only, no pre/post-market, no fundamentals | https://twelvedata.com/pricing | 80 |
| Twelve Data paid: Grow $29/$49/$79; Pro $99/$149/$229 (500-1,500 WS credits); Ultra $329/$499/$999 (monthly billing) | https://twelvedata.com/pricing | 85 |
| Twelve Data WS cost: 1 WS credit per subscribed symbol; 300 symbols = 300 credits (so streaming needs Pro) | https://twelvedata.com/pricing.md | 80 |
| Twelve Data: crypto real-time on all plans incl. Basic; history depth and options coverage not stated on pricing page | https://twelvedata.com/pricing | 70 |
| FMP (search-result summary of official page): Basic free; Starter $29, Premium $69, Ultimate $139/mo (about $19/$49/$99 annual); 30-day bandwidth caps 500MB/20GB/50GB/150GB | https://site.financialmodelingprep.com/api/pricing-md (page itself returned 403; figures via search snippet) | 45 |
| FMP rate limits 300/750/3,000 calls/min (Starter/Premium/Ultimate) from an FMP article snippet; free tier 250 calls/day reported only by third parties | search snippets only | 35 |
| Finnhub: third-party/snapshot data conflicting: Basic $49.99, Standard $129.99, Professional $199.99/mo; All-In-One $2,500/mo; free key ~60 calls/min personal use | https://www.finnhub.io/pricing-stock-api-market-data (search snippet; fetch gave no figures) | 30 |
| Finnhub docs confirm a 30 calls/second cap and that stock candles (historical OHLC) need a premium subscription | https://finnhub.io/docs/api | 60 |
| IEX Cloud retired 2024-08-31 (announced 2024-05-31); the IEX exchange itself continues; asset-buyer reports conflict | https://waterstechnology.com/data-management/7951882/iex-cloud-closure-forces-fintech-clients-to-seek-data-alternatives (search result summary, not opened in full) | 70 |

## Not found / uncertain
- Finnhub free-tier vs paid limits, WS symbol limit, history depth: official pages are JS-rendered; fetches returned no numbers. NOT FOUND from primary source.
- FMP official pricing returned 403; numbers are secondary. History depth, WS and intraday limits NOT FOUND.
- Twelve Data history depth and options coverage: NOT FOUND.
- Alpaca crypto data pricing and exact free-plan crypto limits: NOT FOUND (not checked beyond the plan table).
- A Nov 2026 independent test claims Finnhub free real-time US quotes require paid entitlement; unverified.

## Implications for this project
- Free IEX-only data covers ~2.5% of volume: prices/volume are not the true consolidated tape. Fine for daily-bar strategies and rough paper tests; wrong for anything depending on exact last price, volume or microstructure.
- Alpaca is the strongest fit: free tier gives IEX real-time plus history since 2016; $99/mo adds full SIP and OPRA options. One API for backtest bars and live stream, even though trading happens at Robinhood.
- For a news-reaction strategy with seconds-to-minutes latency, minute bars (SIP) suffice; the free 15-minute-delayed SIP history is enough for simulator replay, so no paid plan is needed during development.
- Simulator should use split/dividend-adjusted and unadjusted bars separately and record the feed used, so tests are not run on IEX-only volume figures by accident.
- Cost control: start at $0; upgrade to $99 only if live signals need consolidated prices. Twelve Data Pro ($99) is the alternative only if multi-market coverage is wanted.

## Tooling verdicts
- Alpaca Market Data free: USE. IEX real-time, 2016+ history, free ($0).
- Alpaca Algo Trader Plus: MAYBE. Full SIP + OPRA; $99/mo, only once live.
- Twelve Data Basic: MAYBE. 800 credits/day, backup only ($0). Grow/Pro: avoid unless needed ($29-$99).
- Finnhub: MAYBE. Good for news/fundamentals (other lanes); price limits unverified (free; paid ~$50+ unverified).
- FMP: MAYBE. Fundamentals oriented; prices secondary, official numbers unverified ($29+).
- IEX Cloud: AVOID. Dead since 2024-08-31.

## Plan pitch
Use Alpaca's free market-data API as the single price source for both the historical simulator (daily and minute bars since 2016, stored locally as parquet) and the live agent's paper phase. Tag every bar with its feed (IEX vs SIP) and fail tests that mix them. Buy the $99 SIP plan only if the final-exam results justify going live.

## Claims that most need independent verification
1. Finnhub current free/paid limits and prices (conflicting snapshots).
2. FMP plan prices, rate limits and history depth (official page blocked).
3. Alpaca free-tier SIP history restriction: "latest 15 minutes" wording should be tested with a real free key, as should the history depth for minute bars.
