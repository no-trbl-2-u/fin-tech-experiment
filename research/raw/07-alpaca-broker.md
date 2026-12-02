# Lane 07: Alpaca as execution broker (checked 2026-12-02)

## Findings
| Claim | Source URL | Conf |
|---|---|---|
| Order types: market, limit, stop, stop-limit, bracket, OCO, OTO, trailing stop. TIF equities: day/gtc/opg/cls/ioc/fok; GTC auto-cancels after 90 days | https://docs.alpaca.markets/docs/orders-at-alpaca | 90 |
| Extended hours: only limit orders, day/gtc, `extended_hours=true`; overnight 8pm-4am ET, pre 4-9:30, after 4-8pm; brackets not allowed | same | 90 |
| Fractional: USD/notional orders only `day` TIF; notional orders cannot be replaced | same | 90 |
| Options: market/limit/stop/stop-limit, day/gtc only, whole qty, no extended hours; levels 1-3 (covered/CSP, long calls/puts, spreads); multi-leg supported; enabled by default in paper, available live; assignments not on websocket (poll REST) | https://docs.alpaca.markets/docs/options-trading | 85 |
| Crypto: gtc (market, limit, stop-limit) and ioc (market, limit) | orders page above | 90 |
| Paper fills only when marketable; size not checked vs NBBO; ~10% of eligible orders get random partial fills | https://docs.alpaca.markets/docs/paper-trading | 90 |
| Paper does NOT simulate: slippage from latency, market impact, queue position, price improvement, regulatory fees, dividends | same | 90 |
| Paper starts at $100k, cannot be reset or rebalanced (make a new account + keys) | same | 90 |
| Stocks/ETFs/options: $0 commission on retail; regulatory fees pass through (TAF sells, CAT both; options ORF ~$0.02685/contract, TAF $0.00279/contract sells) | https://alpaca.markets/algotrading ; https://alpaca.markets/support/regulatory-fees (via search snippet) | 70 |
| Crypto fees: tier 1 (<$100k/30d) 0.15% maker, 0.25% taker; down to 0%/0.10% at $100M+ | https://docs.alpaca.markets/docs/crypto-fees | 90 |
| Margin rate 6.5% (5% for Elite with $100k+) | https://alpaca.markets/algotrading | 75 |
| Trading API throttle: 200 requests/min per account, HTTP 429 beyond; staff say paid plans don't change it (they affect market data) | https://alpaca.markets/support/usage-limit-api-calls ; forum via search | 75 |
| PDT eliminated: Alpaca docs say the "pattern day trader" definition is replaced by the FINRA Intraday Margin Rule; no $25k minimum, unlimited day trades; margin accounts need $2,000 equity; unmet intraday margin deficit -> call due in 2 business days, 90-day restriction | https://docs.alpaca.markets/us/docs/the-intraday-margin-rule | 80 |
| Wash-trade protection: orders that could trade against own open orders rejected (HTTP 403), also in paper | https://docs.alpaca.markets/docs/user-protection | 85 |
| No minimum deposit for US individuals; margin/shorting needs $2,000 equity; old $30k minimum applies to non-US/business | https://alpaca.markets/support/alpaca-minimum-deposit ; https://docs.alpaca.markets/us/docs/margin-and-short-selling (via search snippet) | 65 |
| US eligibility: 18+, SSN, US address, citizen/PR/valid visa (ITIN vs SSN conflicting) | https://alpaca.markets/support/requirements-alpaca-brokerage-account (snippet) | 60 |
| Official MCP server (MIT): ~60 tools covering account, orders (stock/crypto/option, single+multi-leg), positions, watchlists, stock/crypto/option data, news, corporate actions; `ALPACA_PAPER_TRADE` defaults true; `ALPACA_TOOLSETS` restricts toolsets; v2 rewrite on FastMCP; local only, uvx install, Python 3.10+ | https://github.com/alpacahq/alpaca-mcp-server | 85 |
| alpaca-py SDK: Apache-2.0, Python 3.11+, trading+data+broker clients | https://github.com/alpacahq/alpaca-py | 85 |
| Status feed shows 25 incidents Sep 23-Dec 1 2026, incl. paper env outage 24 min (Sep 23, bad release), order processing delays ~49 min (Sep 30), options order confirmations showing wrongly rejected (Nov 13), missing assigned shares (Nov 21), brief API timeouts (Oct 7, 19), fractional trading disabled during data outage (Oct 15) | https://status.alpaca.markets/history.atom | 85 |

## Not found / uncertain
- Whether PDT/intraday margin rule applies identically in paper: NOT FOUND (a forum user reported PDT errors in paper; unverified). Effective date of the rule change in Alpaca docs: NOT FOUND.
- Cash-account behaviour (settlement, good-faith violations): NOT FOUND.
- Full current Alpaca Securities fee schedule (alpaca.markets/disclosures): not opened; pricing page URL returned 404.
- Trading websocket connection limits: NOT FOUND.
- Longer-term (>10 week) outage history and uptime SLA: NOT FOUND.
- MCP server release dates/version numbers: NOT FOUND (releases section empty).
- Tax-lot/wash-sale reporting (1099-B) quality: out of scope, not checked.

## Implications for this project
- The owner wants a Robinhood account; Alpaca is a separate brokerage. It would need its own funded account, so the choice is Robinhood-only (official MCP, per brief) vs Alpaca as the execution venue. Alpaca's API/paper/MCP are far more automation-friendly and need no per-order app approval, but real-money code carries real risk.
- Paper fills are optimistic (no slippage, no queue, no fees, random 10% partials), so paper P&L must not be treated as evidence of edge. The flight simulator must add its own costs.
- 200 req/min is ample for a news-reactive swing system but not for tick-level polling; use websockets for updates.
- No PDT rule removes the main small-account constraint, but margin accounts under $2,000 are 1x cash only; use a cash/1x account to keep risk low.
- Options fee drag (ORF etc.) small, spreads dominate. Fractional trading is day-TIF market/limit only; overnight sessions are limit-only.
- Risk controls: MCP server can place real trades if paper flag is off; keep paper default, restrict `ALPACA_TOOLSETS` to read-only plus orders, and enforce limits in own code layer.

## Tooling verdicts
- Alpaca Trading API + paper account: use (for development and paper forward-testing), $0.
- alpaca-mcp-server: maybe (good for supervised agent experiments; prefer thin custom wrapper with hard limits for automation), $0.
- alpaca-py: use, $0.
- Alpaca paper results as backtest substitute: avoid (unrealistic fills).

## Plan pitch
Use Alpaca paper trading as a forward-test harness: run the same agent logic live on real data with paper money, and log every decision and the quote at decision time. Then re-score those fills in the simulator with pessimistic spread/slippage/fee assumptions, since Alpaca paper ignores them. Gate any real-money step behind a wrapper that enforces position and loss caps outside the LLM.

## Claims that most need independent verification
1. PDT fully eliminated and applicable to Alpaca live accounts (and its effective date), plus paper-account behaviour.
2. Current regulatory/options fee amounts and any other fees in the official Brokerage Fee Schedule.
3. US eligibility details (SSN/ITIN, visa) and $0 minimum.
