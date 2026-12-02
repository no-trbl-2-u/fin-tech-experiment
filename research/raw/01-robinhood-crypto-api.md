# Lane 01: Robinhood official Crypto Trading API (checked 2026-12-02)

Note: docs.robinhood.com is client-rendered; I read the docs text from the page's own JS bundle
(https://docs.robinhood.com/_next/static/chunks/pages/crypto/trading-33691ce928a748ed0101.js, embedded OpenAPI + prose).
"Docs" below = that content, served from https://docs.robinhood.com/crypto/trading/.

## Findings
| claim | source URL | conf |
|---|---|---|
| API is crypto only, base URL trading.robinhood.com, US customers only, subject to Robinhood Crypto Customer Agreement | https://docs.robinhood.com/crypto/trading/ | 95 |
| Order types: market, limit, stop_limit, stop_loss; sides buy/sell; sized by asset_quantity or quote_amount; time_in_force gtc/gfd/gfw/gfm; client_order_id for idempotency; cancel endpoint exists | docs (bundle above) | 92 |
| Market data: best_bid_ask, estimated_price (by quantity, bid/ask/both), trading_pairs, holdings, accounts, orders list/get. NO historical candles/OHLC endpoint found in the docs | docs (bundle above) | 80 |
| Two versions: v1 (no fee tier, market-maker routing, commission-free) and v2 (fee tiers, exchange routing, needs account_number in orders). Only v2 volume counts toward tiers. No v1 deprecation timeline | https://robinhood.com/us/en/support/articles/crypto-api | 90 |
| Auth: create credential in crypto account settings on web classic (desktop browser only); you generate an Ed25519 keypair, register public key, get API key; every request sends x-api-key, x-signature, x-timestamp; timestamp valid 30 s. Key has selectable "API actions" (e.g. read-only vs trade) | docs; https://robinhood.com/us/en/support/articles/crypto-api ; https://robinhood.com/us/en/newsroom/robinhood-crypto-trading-api/ | 92 |
| Rate limit: 100 requests/min per account, bursts 300/min, token bucket, per-endpoint, values "fluctuate" with service load; 429 on excess | docs (bundle above) | 90 |
| Fees v1/market-maker routing: "No commissions"; cost is the spread (bid/ask include spread vs mid; best price across partner market makers; Robinhood gets volume rebates) | https://cdn.robinhood.com/assets/robinhood/legal/rhc-fee-schedule.pdf ; docs | 90 |
| Fees v2/exchange routing: standard (taker) 0.95% at $0-10K 30-day volume, 0.75% $10-50K, 0.25% $50-250K; reduced (maker) 0.50% / 0.35% / 0.125%. All limit orders are routed to exchange (EDX, Bitstamp) where available, so they pay these fees | fee schedule PDF (dated 2026-11-02 stamp) | 85 |
| Staking commission 25% of rewards; transfers $0 plus network fee | fee schedule PDF | 90 |
| Automation is the stated purpose: launch post advertises "automated and customizable trading strategies", 24/7 programmatic trading, sharing code. No separate automation ban in the API docs; general Customer Agreement not read by me | https://robinhood.com/us/en/newsroom/robinhood-crypto-trading-api/ (2024-05-30) | 75 |
| Official docs list no sandbox, paper or test environment; only trading.robinhood.com live server | docs (bundle above), support article | 80 |
| Crypto not FDIC or SIPC protected | support article / newsroom | 95 |
| Beyond crypto, official route for stocks/options is the Agentic Trading MCP server (launched 2026-05-27 beta, equities then options and crypto), agent.robinhood.com/mcp/trading; separate agentic account; trade-approval setting. Not a REST equities API | https://robinhood.com/newsroom/robinhood-is-now-open-to-agents/ ; https://robinhood.com/us/en/support/articles/agentic-trading-overview/ (search snippets only, pages not opened) | 60 |

## Not found / uncertain
- Public REST API for equities/options: NOT FOUND (only MCP route, which is another lane).
- Sandbox/paper mode: NOT FOUND (absence in docs, not proof).
- Per-endpoint rate limits: docs say they differ, no table given.
- List of supported coins: dynamic via trading_pairs endpoint; no static list read.
- Actual spread size: no number published; must be measured from best_bid_ask vs estimated_price.
- Historical market data: none officially; must come from elsewhere.
- Customer Agreement text on bots/automation and API-key action granularity: not read.
- Changelog: none found at docs.robinhood.com (sitemap has only crypto, connect, trading, healthcheck pages).

## Implications for this project
- Crypto API is a clean, officially sanctioned automation path with real keys, but crypto only and live-only; any test must be on real money (use tiny sizes) or a self-built simulator.
- Real cost is spread (v1) or 0.95%/0.50% fee (v2) per side: roughly 1-2% round trip. Short-horizon news trading must clear that hurdle; the simulator must model it and measure live spread.
- 100 req/min limit rules out tick-level polling; fine for minute-scale strategies.
- No history endpoint: simulator needs outside crypto data (other lanes).
- Use a trade-only key with no withdrawal ability (crypto API has no transfer endpoints; verify), keep the private key out of the repo, build a kill switch and position caps in own code since Robinhood offers none for this API.
- Order idempotency (client_order_id) and 30 s timestamp make Windows clock sync matter.

## Tooling verdicts
- Official Crypto Trading API v1/v2: maybe/use for crypto execution; $0 subscription, cost via spread/fees.
- Official Python sample (in docs, PyNaCl): use as a reference client.
- Unofficial wrappers (pyhood etc.): avoid for money, not reviewed.
- MCP agentic route: other lane.

## Plan pitch
Treat the crypto API as an optional execution adapter behind a broker-neutral interface. The same interface is backed by the simulator, which replays history with spread and fee schedules copied from the figures above. Run a few weeks of tiny live orders to calibrate real slippage against the simulator before trusting it.

## Claims that most need independent verification
1. No sandbox/paper mode exists.
2. Whether v1 market-maker routing remains available and how large the real spread is on liquid pairs.
3. That the Customer Agreement permits unattended bots (agreement PDF not read).
