# Lane 32 - Commercial financial news APIs (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Alpaca news: single provider Benzinga; REST history "back to 2015"; real-time via WebSocket; was free beta in 2022 (article dated 2022-02-07, may be stale); rate limit 200/min free, 10,000/min Unlimited | https://alpaca.markets/blog/introducing-news-api-for-real-time-fiancial-news | 60 (old post) |
| Alpaca news REST fields: `created_at`, `updated_at`, `symbols`, headline/summary/content; start/end RFC-3339; `sort` is by updated date; limit 1-50/page; history depth NOT stated in the reference; no latency or licence terms | https://docs.alpaca.markets/us/reference/news-3 | 85 |
| Alpaca real-time news available over WebSocket | https://docs.alpaca.markets/docs/historical-news-data | 75 |
| Benzinga WebSocket news stream: wss://api.benzinga.com/api/v1/news/stream, token auth, actions created/updated/deleted, `replay` returns last 100 cached messages; article `created`/`updated` in RFC-2822-style string with offset, message `timestamp` in ISO | https://docs.benzinga.com/ws-reference/data-websocket/get-news-stream | 85 |
| Benzinga own pricing/licence/latency: NOT published in pages I could open (FAQ says contact sales) | https://docs.benzinga.com/introduction/faq | 70 |
| Massive (ex-Polygon) news: `GET /v2/reference/news`, `published_utc` RFC3339 UTC with gte/lte filters, per-ticker `insights` sentiment, `tickers` tags; history all years on paid Stocks plans, 2 years on Basic, records from 2016-06-22; page says data updated hourly | https://massive.com/docs/rest/stocks/news | 85 |
| Massive Stocks Advanced $199/mo, "individual use only"; Benzinga news is a separate add-on $99/mo per dataset | https://massive.com/pricing | 80 |
| Tiingo: Starter free, Power $30/mo, business $50/mo; licence "internal use only" (personal use; no displaying/sharing); News API gives 3 months of queryable history (up to 15 years via sales); which tier includes news unclear | https://www.tiingo.com/about/pricing | 75 |
| Tiingo news has `publishedDate` (from source; falls back to crawl time) AND `crawlDate` (Tiingo's own ingest time, always set); large gap = backfilled. This is the best leak-check field found. No news websocket documented | https://www.tiingo.com/documentation/news | 85 |
| Marketaux: Free $0 (25 req/day, 3 articles/request), Basic $29, Standard $49, Pro $99, Pro 50K $199 /mo; history depth and commercial terms not on pricing page | https://www.marketaux.com/pricing | 85 |
| NewsAPI.org: Developer free $0 (100/day, 1 month history, 24h delay, dev/test only); Business $449/mo (5 yrs, real-time); Advanced $1,749/mo; no full article text | https://newsapi.org/pricing | 85 |
| Alpha Vantage premium: $49.99-$249.99/mo for 75-1200 req/min; API key free; NEWS_SENTIMENT section could not be read in the 816k-char doc | https://www.alphavantage.co/premium/ ; https://www.alphavantage.co/documentation/ | 70 (prices), 0 (news details) |
| Finnhub: real-time news stream for US/Canada stocks is Premium; free tier reportedly ~1 year company news (third-party only); one user reports the news websocket delivered no real-time items | https://www.finnhub.io/docs/api ; search results (third-party) | 40 |

## Not found / uncertain
- Benzinga direct pricing, redistribution/licence, and push-to-publication latency: NOT FOUND.
- Latency from publication for ANY vendor: NOT FOUND (no vendor publishes a figure; Massive REST says hourly update, which matters for live use).
- Alpaca current news pricing/plan gating and true history start: only a 2022 blog says 2015.
- Alpha Vantage NEWS_SENTIMENT history start, time format, daily free quota: from memory, unverified (believed ~2022 onward, `time_published` YYYYMMDDTHHMMSS, 25 req/day free).
- Finnhub plan table and news history: page returned no content; pricing NOT FOUND.
- Marketaux history depth/licence; NewsAPI/Marketaux per-article timestamp semantics: not checked.
- No source documents whether vendors silently edit/back-date articles; only Tiingo exposes an ingest timestamp.

## Implications for this project
- Replay leakage risk: a vendor `published` time is the source's claim, not when it became available to you. Prefer vendors that also give an ingest time (Tiingo `crawlDate`) or archive the live stream yourself from day one (own timestamped archive is the only leak-proof history).
- Historical replay candidates: Alpaca/Benzinga (2015+) and Massive (2016+) are deepest at hobbyist prices; Massive's stated hourly update makes it poor for live use.
- Licences are mostly personal/internal use; fine for a private bot, but do not show or share data in a public dashboard.
- Free tiers (Marketaux 3 articles/request, NewsAPI 24h delay, Tiingo 3 months) are too shallow for backtests and too slow for a news-reaction edge.
- Budget: roughly $0-50/mo for live; $0-200/mo for deep history. Do not pay for premium latency until the news-edge thesis shows signal in replay.

## Tooling verdicts
- Alpaca News API (Benzinga content): use (live + history) - cheapest deep archive and WebSocket; confirm current plan/price. $0-? (unverified)
- Massive/Polygon news: maybe (history) - clean `published_utc` and tags, but hourly updates; $199/mo Advanced plan not necessary just for news (news in all plans, even Basic with 2 yrs).
- Benzinga direct: maybe - best live latency likely, pricing opaque, enterprise-style.
- Tiingo News: maybe - best timestamp hygiene; $30/mo; short history.
- Marketaux: avoid for replay, maybe for cheap live tagging; $0-99/mo.
- NewsAPI.org: avoid - $449/mo for production, not finance-specific.
- Alpha Vantage: maybe for cheap sentiment experiments; unverified details; $0-50/mo.
- Finnhub: maybe - unclear entitlements; verify before paying.

## Plan pitch
Start recording a live news stream (Alpaca WebSocket) into a local append-only store stamped with your own receive time, from day one. Backfill history from Alpaca or Massive, but in the simulator release each article at max(vendor time, ingest time where available) plus a safety delay, and test whether news has any edge on that data before building more.

## Claims that most need independent verification
1. Alpaca news current pricing, rate limits and true history start (only a 2022 blog supports 2015).
2. Actual end-to-end latency from publication for Alpaca/Benzinga WebSocket (unpublished by anyone).
3. Whether vendor timestamps for historical articles equal the time they were first public (backfill/edit risk), including Alpha Vantage and Finnhub details.
