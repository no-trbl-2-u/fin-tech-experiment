# Lane 12: US crypto exchange APIs (Coinbase Advanced Trade, Kraken) as alternative execution venue
Checked 2026-12-02. Many official pages returned 403/404 to my fetcher; gaps marked.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Coinbase Advanced Trade sandbox exists: static/mocked responses, no auth, base `https://api-sandbox.coinbase.com/api/v3/brokerage/`; docs say only Accounts and Orders endpoints (tables also list Portfolios/Perpetuals - inconsistent). Errors triggered via `X-Sandbox` header. Not a market simulator (fixed canned data). | https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/sandbox | 90 |
| Coinbase private REST requires CDP JWT auth; keys scoped view/trade/transfer. | https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/rest-api.md | 85 |
| Coinbase Advanced WebSocket: 8 per second per IP for connections and unauthenticated messages. | https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/websocket/websocket-rate-limits.md | 85 |
| Coinbase Advanced REST per-second limit: NOT confirmed in primary source. Third-party/changelog hints: 30 req/s per IP (changelog July 2023), private ~30/s per user. The generic Coinbase App API doc says 10,000 requests/hour per key (different product; 429 `rate_limit_exceeded`). | https://docs.cloud.coinbase.com/advanced-trade/docs/changelog (seen only in search snippet); https://docs.cdp.coinbase.com/coinbase-app/api-architecture/rate-limiting.md | 40 |
| Coinbase Advanced entry spot fee tier: 0.40% maker / 0.60% taker per several secondary sources (rechecked Nov 2026 by skrumble, Oct 2026 by coinchoose); threshold stated as $0-$10K by most, conflicting sources say <$1K at higher rates. Coinbase fee pages 403'd to me. | https://help.coinbase.com/en/coinbase/trading-and-funding/advanced-trade/advanced-trade-fees (blocked); https://skrumble.com/learn/coinbase-fees/ | 55 |
| Kraken Pro spot Tier 1 ($0+ 30-day volume): maker 0.40% / taker 0.80%; Tier 2 ($2.5K+): 0.30% / 0.60%. Stablecoin/FX/pegged pairs symmetric 0.20% at Tier 1. Page does not say US-specific. | https://www.kraken.com/pro/fees | 80 |
| Kraken Spot REST rate limit: per-API-key counter, max 15 (Starter, decays 0.33/s), 20 (Intermediate 0.5/s, Pro 1/s); ledger/trade-history calls cost 2, others 1; AddOrder/CancelOrder use a separate matching-engine limiter (not described on that page). | https://docs.kraken.com/api/docs/guides/spot-rest-ratelimits | 90 |
| Kraken Spot sandbox ("UAT"): on request via an Account Manager, isolated keys, mirrors production stack; no self-service. Futures demo is self-service (demo-futures.kraken.com) but resets periodically and is derivatives only. Spot AddOrder has `validate=true` dry-run flag. | https://docs.kraken.com/home/guides/quickstart ; https://docs.kraken.com/api/docs/rest-api/add-order | 80 |
| Kraken serves US clients except New York and Maine residents; page silent on whether API trading is allowed for US (not stated). | https://support.kraken.com/articles/quick-start-for-clients-in-the-united-states | 80 (states) / 0 (API) |
| Kraken minimum order sizes: per-pair `ordermin` returned by AssetPairs endpoint; actual values not retrieved. | https://docs.kraken.com/api/docs/rest-api/add-order | 70 (mechanism) |
| Robinhood crypto (market-maker route) is spread-based: fills at bid/ask; example $100 buy with 0.96% buy spread, Robinhood keeps $0.95 of it; as of June 15, 2026 RH receives $0.95 per $100 notional from its market maker. | https://robinhood.com/us/en/support/articles/crypto-order-routing/ | 90 |
| Robinhood exchange-routed orders: percentage fee 0.00%-0.95% by 30-day routing volume; Tier 1 is 0.50% reduced (maker-like) / 0.95% standard; market/stop pay standard; limit orders resting on Bitstamp can get reduced fee. | same URL | 90 |
| Robinhood's disclosed exchange-route Tier 1 (0.95% standard / 0.50% reduced) vs Kraken Tier 1 0.80% taker / 0.40% maker: comparable at entry volume; Kraken/Coinbase fees fall with volume, and exchange spreads are narrower than a market maker's spread on liquid pairs (spread not measured here). | derived from the two pages above | 55 |
| 24/7 trading: crypto venues trade continuously (general fact, not tied to a page I retrieved). | from memory, unverified | 50 |

## Not found / uncertain
- Coinbase fee table from a primary page (403). Lowest tier threshold ($1K vs $10K) unresolved.
- Coinbase Advanced REST per-second limits in official docs; Coinbase minimum order sizes (per-product `base_min_size`/`quote_min_size` from Products endpoint, values not retrieved); Coinbase US availability by state and API eligibility for US retail (docs silent on region).
- Kraken actual `ordermin` values; whether API trading is open to all US states; Kraken matching-engine order rate limits.
- Kraken US-specific fee table (the Pro fees page does not say).
- Official SDK repos not examined.
- Measured spreads of Robinhood vs exchanges (not done).

## Implications for this project
- Execution venue: Robinhood MCP is the stated broker; a crypto exchange is only a fallback for crypto, and adds a second custody/tax/API-key surface. Crypto is a weak fit for a "news edge" thesis on a stocks-focused account, so treat as optional.
- Cost: at beginner volumes both exchanges charge ~0.4-0.8% per side at entry tier, similar to Robinhood's exchange route (0.50-0.95%); Robinhood's market-maker route embeds spread (example 0.96%). Round trips cost roughly 1-2% anywhere; high-frequency crypto trading is uneconomic without a large edge.
- Simulator: Coinbase sandbox is static mock data, useless for strategy replay; Kraken Spot UAT is gated. Backtests must use historical data with the fee tiers above plus a spread/slippage model.
- Risk controls: 24/7 markets mean no market close and no halts; the agent needs hard position limits, kill switch, and loss caps running all hours, plus a cockpit that alerts at night. Limit/maker orders cut fee roughly in half.
- Rate limits are not binding for a low-frequency agent (Kraken counter ~15 calls burst, decays ~1 per 3 s at Starter).

## Tooling verdicts
- Coinbase Advanced Trade API: maybe - well-documented, JWT auth, free; sandbox only for plumbing tests. $0/mo.
- Kraken Spot API: maybe - clear rate-limit docs, `validate` dry-run; Spot UAT gated; excluded NY/ME. $0/mo.
- Coinbase sandbox: use for integration testing only.
- Using either for equities strategy testing: avoid - irrelevant.

## Plan pitch
Keep Robinhood as the single live venue for v1. Build the simulator with a pluggable cost model whose crypto profile mirrors the disclosed tiers (Robinhood 0.50/0.95% exchange route, Kraken 0.40/0.80%), so a second venue can be added later by implementing one execution adapter. Use the Coinbase sandbox purely to test order-lifecycle code paths.

## Claims that most need independent verification
1. Coinbase Advanced entry tier fee (0.40/0.60) and its volume threshold (primary page blocked).
2. Coinbase Advanced REST rate limit per second.
3. Whether US retail accounts in the owner's state can use Kraken/Coinbase API trading (state lists and API eligibility).
