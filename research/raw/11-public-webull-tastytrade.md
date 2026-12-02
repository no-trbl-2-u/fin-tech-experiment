# Lane 11: Public.com API, Webull OpenAPI, tastytrade API (checked 2026-12-02)

## Findings
| Claim | Source | Conf |
|---|---|---|
| PUBLIC: open to all members, no approval; key in Account Settings > Security > API; personal, non-commercial use; international/corporate may be restricted | https://public.com/api | 85 |
| PUBLIC: trades stocks, ETFs, index options, single/multi-leg options, bonds, crypto; market/limit/stop/stop-limit, OCO/OTO/bracket; real-time + historical data, WebSocket order updates | https://public.com/api | 85 |
| PUBLIC: API free; stocks/ETFs/stock options $0 commission, index options $0.35/contract; crypto via API 0.60% (<$10K/mo) falling to 0.10%; options rebate $0.06-0.18 (API $0.06 tiers 1-3, $0.10 tier 4) | https://public.com/disclosures/fee-schedule (PDF), https://public.com/api | 80 |
| PUBLIC: rate limit 10 req/sec/account across all endpoints; 429 on excess | https://public.com/api/docs/faq | 90 |
| PUBLIC: NO sandbox/paper documented (FAQ and docs silent); orders are real money; preflight endpoint estimates cost but may not catch rejections | https://public.com/api/docs/faq | 75 (absence) |
| PUBLIC: official Python SDK publicdotcom-py v0.2.1, Apache-2.0, 59 stars, 153 commits, 0.x versions; hosted MCP server (OAuth) plus CLI | https://github.com/PublicDotCom/publicdotcom-py ; FAQ | 80 |
| PUBLIC: no specific automated-trading terms found; page says unauthorized access prohibited and user responsible for all API trades; "full terms in API program disclosure" not opened | https://public.com/api | 60 |
| WEBULL: US individual (retail) API needs Webull US brokerage account, apply in OpenAPI Management, review ~1-2 business days | https://developer.webull.com/apis/docs/authentication/IndividualApplicationAPI/ (search snippet), https://developer.webull.com/apis/docs/faq | 80 |
| WEBULL: trading API covers stocks, options (single+multi-leg), futures, crypto spot (24/7), event contracts, fractional; market data HTTP + MQTT streaming | https://developer.webull.com/apis/docs/ ; trade-api/overview | 85 |
| WEBULL: sandbox/paper exists: apply for sandbox App Key, auto-approved in minutes; one sandbox account per type | https://developer.webull.com/apis/docs/faq | 80 |
| WEBULL: API access no extra charge; trading fees same as app ($0 stock/option commission, reg fees pass-through, some index options $0.50/contract); market data subscriptions bought separately (price not found) | faq; https://www.webull.com/pricing | 75 |
| WEBULL: rate limits: Place/Replace/Cancel 600/60s; Preview 150/10s; Batch 150/60s; account balance/positions and order history 2/2s; instruments 60/60s | https://developer.webull.com/apis/docs/trade-api/overview | 85 |
| WEBULL: automated/quant trading listed as intended use; individual keys for owner only, run code on own machine, do not give keys to third-party platforms | https://developer.webull.com/apis/docs/faq | 85 |
| WEBULL: Python SDK (Apache-2.0, 81 stars, 23 forks, Python 3.8-3.14), no tagged releases visible; sandbox not mentioned in README | https://github.com/webull-inc/webull-openapi-python-sdk | 75 |
| WEBULL: revenue includes payment for order flow (execution quality concern) | https://www.webull.com/pricing | 80 |
| TASTY: REST/JSON Open API for equities, options, futures, futures options, crypto; 97 operations; complex orders; dry-run endpoint | https://developer.tastytrade.com/ | 85 |
| TASTY: personal OAuth app (my.tastytrade.com > Profile > API), restricted to own account, refresh token never expires, access token 15 min; third-party apps need verification | https://developer.tastytrade.com/docs/authentication/oauth2.md | 90 |
| TASTY: sandbox at api.cert.tastyworks.com; simulated fills at quote mid; resets every 24h; market-data routes return 502 in sandbox (use prod data + sandbox orders); sandbox quotes may be delayed/unreal; page derived partly from reading source, not live tests | https://developer.tastytrade.com/docs/sandbox.md | 80 |
| TASTY: REST rate limit numeric value NOT published (429, no headers); streamer 5 sessions/credential, 25K subs/session; 8-hour IP block after repeated failed logins | https://developer.tastytrade.com/docs/guides/rate-limits-and-backoff.md | 90 |
| TASTY: fees: stocks/ETFs $0; options $1 to open (cap $10/leg), $0 to close; futures $0.75-1.25; crypto 1% (BTC/ETH 0.75%) each way; plus exchange/regulatory fees | https://tastytrade.com/pricing/ | 85 |
| TASTY: official open-source MCP server (MIT, 42 stars, 37 commits, no releases); dry-run token gating, $50K notional cap default, TASTYTRADE_READ_ONLY=1; docs say token is not human approval | https://github.com/tastytrade/tastytrade-mcp | 85 |
| TASTY: has backtest API guide and OpenAPI 3.1 specs, Postman, llms.txt; no official language SDKs listed (community libs exist, not verified) | https://developer.tastytrade.com/llms.txt | 80 |

## Not found / uncertain
- Webull: market-data subscription prices; eligibility beyond US account approval; option-approval-level requirements; formal API terms of use; whether sandbox data is realistic.
- Public: sandbox (none documented), API program disclosure text, any formal ban/allowance of algorithmic trading, options-trading API gating, SDK release dates.
- tastytrade: API Terms of Service text (referenced but not opened), REST numeric rate limit, account minimums, sandbox quote delay, community SDK maturity.
- Launch dates for all three APIs; account-level agentic/approval controls comparable to Robinhood's.

## Implications for this project
- All three are real, retail-open, personal-use execution venues with official docs. They are alternatives/complements to Robinhood's MCP, not required by it. Robinhood remains the target account; these suit a second execution account or a fallback.
- Paper-trading: Webull (auto-approved sandbox, US) and tastytrade (cert env) exist; Public has none. Sandbox fills are simplified (tasty: mid fills) so they test plumbing, not realistic costs; the flight simulator must still be built separately.
- Cost: all $0 on stocks; options cheapest on Webull/Public ($0), tastytrade $1 to open. Crypto on Public API is 0.6% or less vs tastytrade 1%. PFOF at Webull/Public means hidden spread cost to model.
- Rate limits are no constraint for a low-frequency news strategy (Public 10/s, Webull 600 orders/60s).
- Risk controls: tastytrade MCP's dry-run tokens are explicitly not human approval; keep own kill switch, notional caps, read-only default in the cockpit.
- Maturity: Public SDK is 0.x and young; Webull SDK has no visible releases; tastytrade docs are the most thorough (agent-oriented, llms.txt, OpenAPI specs).

## Tooling verdicts
- tastytrade Open API: use (as sandbox/execution test bed or backup broker); best docs, sandbox, no API fee; options $1 to open.
- Webull OpenAPI: maybe-use; sandbox + $0 options + explicit quant-trading allowance; PFOF, data fees unclear, thinner docs.
- Public.com API: maybe; free, broad assets, no sandbox so every test is live; young SDK.
- Unofficial wrappers (NelsonDane/public-invest-api): avoid; deprecated.
- Monthly platform cost: $0 for all three API accesses (market-data subscriptions on Webull extra, unpriced).

## Plan pitch
Build the trading agent behind a thin broker-adapter interface with a simulated broker (from the flight simulator) as default. Use tastytrade's cert environment and Webull's sandbox as plumbing tests for order lifecycle, idempotency and error handling before any live key. Keep Robinhood live execution behind its trade-approval setting, with a cockpit kill switch.

## Claims that most need independent verification
1. Public.com has no sandbox and its API program terms permit automated trading (full disclosure unread).
2. Webull US sandbox availability and individual API eligibility for options/crypto in the user's account (search-snippet based).
3. tastytrade sandbox behavior (page admits partly derived from source reading) and the API ToS on automation.
