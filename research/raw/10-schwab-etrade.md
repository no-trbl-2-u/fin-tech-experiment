# Lane 10: Schwab Trader API and E*TRADE API (checked 2026-12-02)

Note: developer.schwab.com, developer.etrade.com (getting-started, FAQ), schwab.com/pricing and us.etrade.com pricing returned 403/503 to my fetcher. Several rows rely on search-result summaries of those pages, so confidence is capped.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| Schwab: two-step approval. Developer account goes to pending review, then a separate "Trader API - Individual" request goes to pending review, then you register an app. Individual = own self-directed brokerage account only. | https://www.quantvps.com/blog/schwab-api-thinkorswim-guide (secondary, quotes Schwab) | 60 |
| Schwab app approval: apps show "Approved - Pending" until manually approved, usually "within a few days" (user reports). Any app config change needs a fresh approval. | https://schwab-py.readthedocs.io/en/latest/auth.html ; https://github.com/alexgolec/schwab-py/issues (#71) | 75 |
| Schwab access token ~30 min, auto-refreshed. Refresh token hard-expires at 7 days; library can't extend it; must delete the token file and redo browser OAuth login. easy_client defaults max_token_age to 6.5 days. | https://schwab-py.readthedocs.io/en/latest/auth.html | 90 |
| Headless workarounds: manual copy/paste OAuth flow, build the token on a browser machine and copy it over, custom token storage (e.g. S3). None avoid the weekly human login. | https://schwab-py.readthedocs.io/en/latest/auth.html | 85 |
| Schwab has no paper trading. The sandbox only checks that calls are well-formed (maintainer statement, issue #172). | https://github.com/alexgolec/schwab-py/issues/172 | 80 |
| Schwab rate limit: no official figure found. Wrappers cite 120 requests/min with HTTP 429 beyond that. Per-app "order limit" per minute is set at registration and schwab-py suggests 120. | https://github.com/tylerebowers/Schwabdev (rate-limit figure came from a search summary, not confirmed on the page); https://www.quantvps.com/blog/schwab-api-thinkorswim-guide | 50 |
| Schwab fees: $0 online stock/ETF commissions, options $0.65/contract; broker-assisted adds $25. No API fee found. | https://www.schwab.com/node/14936 (search summary only) | 70 |
| E*TRADE: separate sandbox and production keys. Sandbox key takes "a few business days", production "not much longer". Live key needs an API Developer Agreement and User Intent Survey, then a short vendor demo with Product and Legal teams before activation. An individual key works only with your own account. The callback URL is registered by secure message to Customer Service. | https://developer.etrade.com/support (search summary; page itself 403) | 65 |
| E*TRADE token: OAuth 1.0a. Access token expires at midnight US Eastern. It goes inactive after 2 hours without calls and can be reactivated with Renew Access Token, but an expired token cannot be renewed. After expiry the user must log in again. This means a daily manual login. | https://apisb.etrade.com/docs/api/authorization/renew_access_token.html | 92 |
| E*TRADE fees: $0 stocks/ETFs, options $0.65/contract ($0.50 at 30+ trades per quarter) plus regulatory fees. No API fee found. | https://us.etrade.com/what-we-offer/pricing-and-rates (search summary) | 70 |
| E*TRADE sandbox exists (apisb.etrade.com). Whether it returns realistic data or behaves like paper trading is unverified. | https://apisb.etrade.com/docs/api/authorization/renew_access_token.html (shows sandbox host only) | 40 |

## Not found / uncertain
- Official Schwab approval time (only user reports: "a few days"). Official Schwab rate-limit numbers. Whether Schwab's 7-day refresh limit has changed since the docs were written.
- E*TRADE rate limits, sandbox data fidelity, and whether individuals still get production keys as of Dec 2026. Developer agreement review time is NOT FOUND.
- Whether E*TRADE's individual-developer vendor demo is actually required for personal use (the page says "Vendor" demo).
- Neither developer portal could be opened directly (403).

## Implications for this project
- The project's target broker is Robinhood. Schwab and E*TRADE are only fallbacks, and both have authentication friction that conflicts with an unattended bot.
- Schwab needs a human browser re-login at least every 7 days (a sure weekly interruption). E*TRADE needs one every day (midnight ET), which is worse. A "fully unattended" bot is not realistic on either without a human in the loop or brittle login automation (which may breach terms).
- Neither offers a real paper-trading account, so the simulator must be built independently. Schwab's sandbox is syntax-only.
- Costs are commission-free for stocks and ETFs on both and equal for options ($0.65/contract). Execution cost is spread and slippage, which the simulator must model.
- If a supervised (human re-logs weekly) setup is acceptable, Schwab is the more workable of the two. Weekly re-login can be a calendar ritual surfaced in the cockpit with a token-age warning.

## Tooling verdicts
- Schwab Trader API (Individual) via schwab-py: maybe. Capable and free, but weekly re-login and no paper mode. $0/month.
- schwabdev (tylerebowers): maybe. Alternative wrapper with auto token refresh and streaming. $0.
- E*TRADE API: avoid unless needed. Daily re-login, a gated production key, and uncertain individual access. $0 (no API fee found).

## Plan pitch
Keep Robinhood as the primary execution venue. Design the broker layer behind an interface so Schwab can be swapped in later if needed. If it is, build a token-age monitor in the cockpit that warns 24 hours before the 7-day expiry and blocks new orders when the token is stale, so the bot fails safe rather than silently.

## Claims that most need independent verification
1. Schwab's refresh-token lifetime is still exactly 7 days and cannot be extended by any approved app type (check developer.schwab.com directly).
2. Individual-developer production access at E*TRADE is currently granted and does not require the vendor demo.
3. Schwab's rate limit (120 requests per minute per app) and any per-app order limit.
