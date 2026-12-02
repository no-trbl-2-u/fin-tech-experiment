# Lane 09: Tradier and TradeStation as execution brokers (checked 2026-12-02)

Note: several primary pages returned 403/404 to my fetcher (tradestation.com/pricing, TS rate-limit page, docs.tradier.com sub-pages). Some facts below come from search-engine summaries of primary pages, marked in confidence.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Tradier pricing page: Lite $0/mo ($0.35 per stock trade, $0.35 per equity/ETF option contract); Pro $10/mo ($0 stocks and equity/ETF options); Pro Plus $35/mo; assignment/exercise fee $9 (Lite/Pro), $5 (Pro Plus); index options $0.35 (Pro) | https://tradier.com/pricing | 75 (page summarised by fetch tool) |
| Tradier: API access included on all plans, no separate API fee | https://tradier.com/pricing | 75 |
| Tradier brokerage account minimum $0; accounts unfunded >60 days get limited experience; promo needs $500 deposit within 30 days | https://tradier.com/pricing | 75 |
| Tradier pricing page does NOT state what live market data is included or its cost | https://tradier.com/pricing | 70 |
| Tradier sandbox = paper trading, base on separate sandbox host; market data delayed 15 min; current docs say a Tradier brokerage/partner/advisor account is needed for API tokens (2014 launch said free open sandbox; now outdated) | https://docs.tradier.com/docs/faq , https://docs.tradier.com/docs/market-data (via search summary) | 60 |
| Tradier rate limits: standard 120/min prod, 60/min sandbox; market data 120/min prod, 60 sandbox; trading (order placement) 60/min both; per access token | https://docs.tradier.com/docs/rate-limiting (via search summary; page itself 404'd on fetch) | 60 |
| Tradier streaming of delayed data unavailable per QuantConnect (exchange restrictions) | https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/brokerages/tradier | 50 |
| TradeStation API v3 REST at api.tradestation.com/v3; stocks, options, futures under one interface; options supported | https://api.tradestation.com/docs/ | 90 |
| TradeStation has a SIM environment: https://sim-api.tradestation.com/v3, "identical" to live, fake accounts/money, fills simulated immediately; not market-realistic fills | https://api.tradestation.com/docs/fundamentals/sim-vs-live | 90 |
| TradeStation rate limit: rolling interval quota, headers report remaining; streaming has concurrent-connection limits that don't consume quota; exact numbers not obtained | https://api.tradestation.com/docs/fundamentals/rate-limiting/rate-limiting-overview (via search summary) | 50 |
| TradeStation TS GO options: $0 to ~$0.80 per contract by monthly volume; standard schedule shows $0.10 top tier with $5 ticket charge; assignment/exercise fee $14.95; $0.025 options clearing fee; stock commission presumed $0 (from memory, unverified) | https://www.tradestation.com/promo/tsgo/ , https://uploads.tradestation.com/uploads/TradeStation-Commission-Schedule.pdf (via search summary) | 40 |
| TradeStation API key requires contacting TradeStation / FAQ route; no developer page lists account requirements | https://developer.tradestation.com/llms.txt | 50 |

## Not found / uncertain
- Tradier: real-time data inclusion/cost for brokerage customers; exact options Level approvals; PDT/margin minimums ($25k PDT rule applies to margin accounts under $25k - from memory, unverified).
- TradeStation: stock commission, account minimum, market data fees (real-time may be free for funded accounts - unverified), exact API rate numbers, whether API access needs a minimum balance.
- Whether either broker offers fractional shares or news feeds via API (not checked).

## Implications for this project
- Both are real execution brokers with proper REST APIs, but the owner's goal is a Robinhood account; adding either means a second funded account and a different tax/PDT setup. Only worth it if Robinhood's agentic MCP (approval gates, limited order types) proves too restrictive.
- Tradier Pro ($10/mo, $0 commissions on stocks/options) is cheap for a small account but the fee is a fixed drag (~$120/yr); Lite pay-per-trade ($0.35) suits low-frequency strategies.
- TradeStation SIM is a free, API-identical paper environment (best for plumbing and order-flow testing), but fills are instant and unrealistic: it cannot serve as the "flight simulator" for realistic costs or future-blind replay.
- Tradier sandbox is 15-min delayed with fills against delayed data and needs a brokerage account: useful for integration tests only.
- Rate limits (Tradier 60 orders/min) are ample for a low-frequency news-reaction bot; the binding constraint is data latency, not order throughput.
- Risk controls must be built in own code (position caps, kill switch); neither API offers Robinhood-style per-order human approval.

## Tooling verdicts
- TradeStation API + SIM: maybe, as backup execution/paper venue; $0 API cost known, data fees unverified.
- Tradier API: maybe, as backup broker; $0-$10/mo.
- Tradier sandbox as simulator: avoid (delayed, no realistic cost model).
- TradeStation SIM as simulator: avoid for backtesting (instant fills); use for plumbing tests only.

## Plan pitch
Keep Robinhood MCP as primary live venue and build a broker-agnostic order interface (place/cancel/positions) in the bot. Use TradeStation SIM as a free integration-test target so the order layer is proven before real money, while the custom historical replay engine supplies realistic costs. Keep Tradier Lite as a documented fallback if Robinhood access is revoked.

## Claims that most need independent verification
1. Tradier plan prices and commissions (fetch-tool summary of the pricing page; plans may have changed).
2. TradeStation current commission schedule, account minimum and real-time data fees (pricing page returned 403).
3. Exact rate limits for both APIs (taken from search summaries).
