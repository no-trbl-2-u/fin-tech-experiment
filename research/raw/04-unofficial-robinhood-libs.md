# Lane 04: Unofficial Robinhood API libraries (checked 2026-12-02)

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| robin_stocks (jmfernandes): PyPI latest is 3.4.0 (2025-05-18); prior 3.3.1 Jan 2025, 3.2.x Oct 2024. No PyPI release in the ~18 months since. GitHub shows no formal Releases, 295 open issues, 26 open PRs, 2.1k stars | https://pypi.org/project/robin-stocks/ ; https://github.com/jmfernandes/robin_stocks | 90 |
| Issue tracker is active with user reports through Nov 2026 (latest "get_top_100 not working", 2026-11-06), but no maintainer reply seen on the login issue; a user says a "more actively maintained" fork exists | https://github.com/jmfernandes/robin_stocks/issues | 75 |
| Login breakage cluster in 2025-26: #1640 "Programmatic Login Unavailable" (2025-12-26, open), "Log In Broken ... Again" (2025-12-11), "App validation for remote access changed" (2025-11-04), 429 on get_prompts_status (2025-08), "no notifications in app" (2025-07) | https://github.com/jmfernandes/robin_stocks/issues | 85 |
| Issue #1640 details: users report Robinhood dropped third-party authenticator-app MFA; login now needs push approval on the main device; sometimes SMS instead (inconsistent between two accounts with identical code); cached pickle usable only once (Apr 2026), so unattended 24/7 runs stopped working; workarounds are copying the bearer token from the browser or scraping Firefox local storage and re-opening the browser to refresh it | https://github.com/jmfernandes/robin_stocks/issues/1640 | 80 (user reports, not Robinhood statements) |
| Earlier login bugs: stale device token saved to the pickle; verification-workflow polling stuck at "issued" until timeout; KeyError 'detail' at login | web search summary of issues #511/#513 and PR #300 (https://github.com/jmfernandes/robin_stocks/pull/300) | 55 (search summary only, pages not opened) |
| Fork robin_stocks_v2 (DhruvaBansal00): 11 stars, 687 commits, adds an MCP server (188 tools, writes blocked by default), TOTP-secret MFA via env var, pickle session. Small, single-author, unproven | https://github.com/DhruvaBansal00/robin_stocks_v2 | 70 |
| pyhood (jamestford): first release 2026-03-16, latest 0.26.0 on 2026-11-25 (35 releases). Describes itself as "Robinhood for AI agents: stocks, options, crypto and futures". User logs in via a separate window and approves in the phone app; it saves a refresh-token session in ~/.pyhood/session.json (owner-only JSON), not the password. Page itself warns an agent with CLI access could read the session file | https://pypi.org/pypi/pyhood/json | 80 for the facts as the package states them; 20 for it working reliably (no independent test found) |
| pyrh (robinhood-unofficial): PyPI latest 2.1.2 on 2023-03-04. Looks abandoned. GitHub page not readable (access blocked) | https://pypi.org/pypi/pyrh/json | 85 for the PyPI dates |
| Endpoints covered by robin_stocks per its issue titles: stocks, options (orders, positions), crypto, banking/IRA requests, portfolios, historicals; some stopped working (load_phoenix_account Nov 2025, get_historical_portfolio Aug 2025, order_sell_trailing_stop missing account_number Jun 2026) | https://github.com/jmfernandes/robin_stocks/issues | 65 (inferred from issue titles) |
| Robinhood Terms & Conditions (Aug 2025 PDF, forum/content rules) contain no explicit clause on bots or unofficial APIs that I could find; clause (j) bars interfering with or disrupting the Service. The brokerage Customer Agreement and App Use Standards were NOT read | https://cdn.robinhood.com/assets/robinhood/legal/Robinhood%20Terms%20and%20Conditions.pdf | 60 |
| Robinhood publishes an "Agent Apps Agreement" and an "Agentic Account Agreement", which suggests an official sanctioned route for agents | https://robinhood.com/us/en/about/legal/ (index only, PDFs not read) | 60 |

## Not found / uncertain
- Any documented case of Robinhood locking, restricting or banning an account specifically for using robin_stocks/pyrh. Searches found only vendor warnings and generic lockout spam. This is absence of evidence, not safety.
- The text of the brokerage Customer Agreement / App Use Standards on automated access (not read).
- GitHub API data (last commit dates, fork activity): GitHub API access was blocked in this session.
- Whether Robinhood's crypto official API avoids the device-approval prompt (asked in #1619, unanswered).
- Independent evidence that pyhood is safe or reliable; it is 8 months old and single-author.

## Implications for this project
- Unattended operation is the core failure: login now needs phone-app approval and sessions expire in days; community fixes are browser-token scraping, which is fragile. An unofficial library cannot be the base of a 24/7 bot.
- Unofficial libraries use reverse-engineered private endpoints and the same login as the customer. Robinhood can break them or flag the account with no notice and no recourse. Use the official MCP/agent route (with its trade-approval setting) for any live order path.
- Storing credentials/session tokens (pickle or JSON files, TOTP secrets in env vars) on a Windows dev PC puts account-takeover-grade secrets at rest. Official delegated access is the better risk profile.
- For the simulator, do not use these libs for market data; use licensed/historical data sources (other lanes). Robinhood libs add risk and no replay capability.
- Cockpit design: treat broker access as swappable behind an interface so a dead library never blocks the research and simulation work.

## Tooling verdicts
- robin_stocks 3.4.0: avoid for live trading; maybe for read-only personal experiments. Free.
- robin_stocks_v2 fork: avoid (tiny, unproven). Free.
- pyhood: maybe, read-only exploration only; too young to trust with orders. Free.
- pyrh: avoid, abandoned since 2023. Free.

## Plan pitch
Do not build on unofficial clients. Put the trading agent behind a broker-adapter interface whose only live implementation is the official Robinhood connector with per-order approval on at first. Build and tune everything in the simulator, which needs no broker login at all.

## Claims that most need independent verification
1. Robinhood removed third-party authenticator-app MFA for API logins (single user report in #1640).
2. No reported bans for unofficial API use (absence of evidence; check Customer Agreement text).
3. pyhood's refresh-token session actually survives weeks unattended.
