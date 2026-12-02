# Lane 08: Interactive Brokers as execution broker (checked 2026-12-02)

Note: interactivebrokers.com returned HTTP 403 to every direct fetch. IBKR claims below come from search-result summaries of official IBKR pages (URL listed, not opened) and are capped at confidence 60-70.

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| TWS API (C#, Java, VB, C++, Python) is an interface to a RUNNING TWS or IB Gateway; no headless/cloud-only mode | https://interactivebrokers.github.io/tws-api/introduction.html (opened; page says docs deprecated, moved to IBKR Campus) | 90 |
| TWS accepts up to 50 messages/sec from clients combined | same as above (opened) | 90 |
| Paper account opened from a funded, approved live account via Account Management | same as above (opened) | 85 |
| Second API route: Client Portal Web API (REST/WebSocket). Individuals must run the local Java Client Portal Gateway; calls must come from the machine that authenticated; global 10 req/s per session, 429 on excess; /iserver/orders and /iserver/trades 1 req per 5 s; session times out after 5 min without requests | https://www.interactivebrokers.com/docs/web-api/trading/usage-and-availability/pacing-limitations ; .../authentication/cpgw/limitations-of-the-client-portal-gateway.md (search summary only) | 60 |
| IBKR says TWS and Gateway are designed to restart daily; for unattended use enable "auto restart" (not auto logoff). Weekly fresh 2FA login still needed; day conflicting (IBKR page says Monday cycle; other sources say Sunday after weekend reset) | https://www.interactivebrokers.com/docs/tws-api/doc/tws-settings/daily-weekly-reauthentication (search summary only) | 55 |
| IBC (automation of login/restart) runs on Windows; auto-restarts Gateway on weekdays without re-auth; cannot satisfy card/device codes; does not work with self-updating TWS (use offline installer). IBC was RETIRED 1 Sep 2026, repo archived, support via groups.io user group | https://github.com/IbcAlpha/IBC (opened) | 85 |
| ib_async (successor of ib_insync after author Ewald de Wit died early 2024) is maintained by Matt Stancliff; Python 3.10+; asyncio; speaks IBKR protocol directly (no ibapi needed); needs TWS/Gateway with API enabled; ports 7497 TWS paper/live default, 4001 Gateway; Gateway "stable" and "latest" builds | https://github.com/ib-api-reloaded/ib_async (opened) | 90 |
| ib_async open issues are active (Nov 2026) incl. order-state bugs: rejected modification (error 439) marks live order Cancelled (#243); non-warning codes mark live order Cancelled locally (#259); concurrent requests can hang (#216); Windows import bug in protobuf generation (#246) | https://github.com/ib-api-reloaded/ib_async/issues (opened) | 85 |
| Market data defaults to paid real-time subscription; delayed data (types 3/4) free without one | ib_async README (opened) | 80 |
| Paper account: "simulated account in simulated market"; fills/execution speed may differ from live; real-time pricing may not be replicated in volatile markets; some products unsupported; mutual funds not supported; may use delayed data; permissions match live account; live data subscriptions can be shared but not used simultaneously live+paper | https://www.interactivebrokers.com/support/faq/content/limitations-paper-trading-account-35807733 ; .../market-data-considerations-paper-trading-1136176599 (search summary only) | 60 |
| Pro Fixed: $0.005/share, $1 min/order, max 1% of trade value. Pro Tiered: $0.0005-$0.0035/share by monthly volume, min about $0.35/order (plus exchange/regulatory pass-through fees). Lite: $0 commission on US exchange stocks/ETFs for eligible US residents, with 0.005/share charge if OnOpen/OnClose/outside-RTH/sub-$1 orders exceed 10% of volume | https://www.interactivebrokers.com/en/pricing/commissions-stocks.php (search summary only) | 60 |
| Whether Lite allows API trading: NOT confirmed. From memory, unverified: API/FIX is restricted to Pro | n/a | 20 |

## Not found / uncertain
- Account minimum for individual US accounts (from memory: $0, unverified).
- Market data subscription prices (US Securities Snapshot and Futures Value Bundle, NBBO/Network A/B/C, non-professional vs professional). NOT FOUND.
- Whether paper accounts allow shorting; paper fill model (immediate? queue?). NOT FOUND.
- Exact weekly re-auth day; whether IBKR Mobile 2FA push can be satisfied unattended (it cannot, a human must approve).
- Whether Client Portal Gateway OAuth is available to individuals (docs suggest institutional only; unverified).
- Lite vs Pro API eligibility.
- PDT/cash-vs-margin interplay, Windows sleep/update handling.

## Implications for this project
- IBKR is a viable programmatic alternative to Robinhood: a real, documented API plus a paper account. But it needs a long-running TWS/Gateway process plus a login; "unattended" is only semi-achievable. Expect to re-approve 2FA weekly on a phone.
- Retirement of IBC (Sep 2026) removes the standard Windows auto-login tool; fork-and-maintain risk. Design the bot to fail safe (no orders if disconnected) and alert the owner.
- ib_async has live order-state bugs (#243, #259); the bot must reconcile with account/open-order queries instead of trusting events.
- Paper fills are only approximate; do not treat paper P&L as proof. Use own simulator for cost realism (lane for simulator), paper only for plumbing tests.
- Commissions are small versus news-trading edge uncertainty, but Pro Fixed's $1 minimum matters for small orders; data fees may exceed commissions for a small account. Verify prices before committing.
- Robinhood remains the stated target account; IBKR would mean a second broker account (taxes, funding). Treat IBKR as fallback if Robinhood MCP's approval gating blocks unattended use.

## Tooling verdicts
| Tool | Verdict | Reason / cost |
|---|---|---|
| ib_async | use | Best beginner path, Python, active; $0 |
| TWS API official (ibapi) | maybe | Clunky callbacks, more boilerplate; $0 |
| IB Gateway (not TWS) | use | Lighter RAM than TWS; $0 |
| Client Portal Web API | avoid (for beginner) | Local Java gateway, 5-min session timeouts, strict pacing; $0 |
| IBC | maybe | Retired/archived, still functional; $0 |
| IBKR paper account | use | Plumbing tests only; $0 (needs funded live account) |
| IBKR market data | uncertain | Prices NOT FOUND |

## Plan pitch
Keep the trading brain broker-agnostic behind a small "execution adapter" interface with three implementations: the simulator, IBKR paper (via ib_async + Gateway) and Robinhood MCP. Use IBKR paper as a cheap integration test of order lifecycle and reconciliation before touching real money, and decide the live broker only after measuring how much unattended operation each really permits.

## Claims that most need independent verification
1. Lite vs Pro API eligibility and current commission/min-balance numbers (IBKR site blocked fetch).
2. Weekly re-authentication day/mechanism and whether unattended Gateway survives it on Windows without IBC.
3. Market data subscription prices for non-professional US equities, and whether free delayed data suffices for the strategy.
