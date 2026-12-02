# Practitioner pass: what people building this actually use (2026-12-02)

Reference material only (ADR-0001). Nine Sonnet agents, one lane each. Most pages were read through a summarising fetch, so wording is paraphrase. Community posts are anecdote. Reddit and Hacker News returned almost nothing, so "what practitioners say" rests on broker forums, GitHub issues, dev blogs and a few forum retrospectives. Confidence is 0 to 100.

## 1. Brokers an agent can trade through, with shorting

| Broker | Agent access | Shorting through it | Unattended login | Practice mode | Stocks | Crypto, per side | Conf |
|---|---|---|---|---|---|---|---|
| Alpaca | Official MCP server and API | Yes. Margin account with $2,000 equity. Whole shares. Easy-to-borrow names cost nothing extra; hard-to-borrow need a paid locate and a daily fee. | Yes, API keys | Yes | $0 | 0.15% to 0.25% | 85 |
| tastytrade | Official MCP (local) and API | Yes. Margin, $2,000 | Yes, refresh token does not expire | Yes, resets daily, no market data | $0 | 1% (0.75% BTC/ETH) | 70 |
| Public.com | Official hosted MCP and API | Yes. Margin, whole shares | API key; hosted MCP unattended use undocumented | None | $0 | 0.60%, falling with volume | 70 |
| Webull | Official MCP and API | Probably. Margin, $2,000 | No: token refresh needs approval in the app every 15 days | Yes | $0 | about 1% spread | 65 |
| Interactive Brokers | Official MCP cannot place orders; API can | Yes | Partly: weekly two-factor login | Yes | $0 or $0.005/share | 0.18% | 60 |
| Tradier | API, no MCP | Yes. Margin, stock $5 or more | Probably | Delayed data | $0.35/trade or $10/month | None | 60 |
| Schwab | API, no MCP | Not checked | No: weekly manual login | None | $0 | None | 70 |
| Robinhood agent account | Official MCP only; no stock API for programs | No (long only, user reports) | Works in user reports; token about 4 days plus refresh; re-login by hand when it dies | None | $0 | about 0.95% default; 0.50% to 0.95% exchange routing | 60 |

Sources: https://docs.alpaca.markets/us/docs/margin-and-short-selling ; https://alpaca.markets/support/short-selling-fees ; https://docs.alpaca.markets/us/docs/crypto-fees ; https://github.com/alpacahq/alpaca-mcp-server ; https://github.com/tastytrade/tastytrade-mcp ; https://public.com/api/docs/templates/place-short-order ; https://github.com/webull-inc/webull-openapi-mcp ; https://docs.tradier.com/reference/trading ; https://robinhood.com/us/en/support/articles/trading-with-your-agent/ ; https://robinhood.com/us/en/support/articles/crypto-order-routing/

The $2,000 minimum for shorting is a margin rule that applies at every broker.

### What users say (anecdote)

- Alpaca: easiest API, keys-only login. Complaints: repeated API outages in 2026, practice-account resets, practice fills that flatter (simulated from quotes, no liquidity limit), some reports of worse live fills than Interactive Brokers. https://status.alpaca.markets ; https://forum.alpaca.markets/t/does-anyone-really-like-using-alpaca/4808
- Interactive Brokers: most capable, hardest to run unattended.
- Many builders end up with two brokers.
- No reports found of accounts closed for bot activity at any broker.

## 2. Robinhood agent account: reported experience

- Works: scheduled headless runs with approvals off; long stocks, single-leg options, crypto. One user placed 26 orders over ten weeks. https://snehal.ai/agent-trading-robinhood-mcp/
- Does not work: shorting, margin borrowing, multi-leg options, Robinhood's own scheduled agents ("coming soon").
- Since about November 2026, Claude's desktop Code tab refuses to place Robinhood orders, citing a rule against executing financial trades. Open bug, no reply. https://github.com/anthropics/claude-code/issues/113134
- Unknown: how long the refresh token lasts, which trades still need approval, fill quality. The agent agreement could not be opened (403).

## 3. How people wire an AI agent to a broker

| Pattern | What happens | How it holds up |
|---|---|---|
| AI proposes, code disposes | The model drafts a trade; plain code checks symbol, size, loss limits and a kill switch, then places the order through the broker's API | Most common and most robust |
| Human strategy, AI as operator | A person writes the rules; the AI runs them | Cheap and consistent; the gain is discipline, not insight |
| Fully autonomous AI | The model decides and trades | Weakest. Large live fleets showed no edge and gave back winners. https://arxiv.org/abs/2609.05663 |
| Human approves each trade | Safest; limited by delay and approval fatigue | |

Most repeated failures: a rule written in the prompt is not enforced; invented tickers and parameters; sizing that ignores volatility; crashes that leave a position unwatched; the AI client refusing to place orders. Every public AI trading experiment found ran under six months.

## 4. Live track records

- No third-party-verified live record of 12 months or more was found for a small automated trader.
- Proxies: a trend-following ETF (DBMF) returned about 8% a year from 2019 to 2026 against about 15% for the S&P 500, with a worst fall of about 20% against 34%. A trend index beat Treasury bills by about 4 points a year over 25 years, also with falls of about 20%. https://totalrealreturns.com/n/DBMF,SPY
- Backtest to live: a study of about 215 strategies found the median risk-adjusted return fell about 73% once live, and only 8% did as well live as in the backtest. https://www.cxoadvisory.com/big-ideas/live-performance-of-alternative-beta-products/
- The bar for "ahead of a savings account": about 4.2% to 4.3% a year (3-month Treasury bill, top savings accounts). Re-check on FRED.

## 5. Running unattended

- Converged setup: one small rented Linux server (about 5 to 10 euros a month), a scheduler gated by a market calendar, state in a local database reconciled with the broker at every start, stop orders held at the broker, a heartbeat ping with phone alerts, a daily-loss halt only a person can lift. Total roughly $15 to $90 a month including AI costs.
- Home PC risks: update reboots, sleep, internet drops.
- An OAuth-based MCP connection is the fragile part: tokens expire and re-login needs a browser. Broker API keys do not have this problem.
- GitHub's scheduler can run hours late or skip.

## 6. Open-source bases

| Project | Fit |
|---|---|
| Lumibot | Stocks through Alpaca, Schwab, Tradier, Webull, plus crypto; practice mode; no dashboard; small community; GPL |
| NautilusTrader | Strongest engine; stocks only through Interactive Brokers; no dashboard; steep; still on release candidates |
| freqtrade | Most proven to operate (dashboard, Telegram control, dry-run); crypto only |
| Jesse | Alpaca stocks in beta; live trading needs a paid closed plugin |
| TradingAgents, ai-hedge-fund | Research tools; neither places trades |

Whatever the base, the AI layer, risk limits, kill switch, cost model and most of the cockpit still have to be built.

## 7. Cockpits

- Recurring panels: equity against a benchmark, drawdown, positions, orders and fills, log, data freshness, AI cost per run.
- Recurring controls: pause new entries, stop, close everything, with an automatic loss-limit stop.
- Warnings: frequent profit-and-loss checking is linked to more trading and lower returns; no tool found keeps an audit trail of setting changes; a chat-app control panel must be locked to the owner.
- Cheapest credible build: engine writes to a database; a simple web page reads it; a phone chat bot sends alerts and accepts status, pause and stop.

## 8. Retrospectives (thin: few multi-year write-ups with numbers)

Most repeated lessons, by number of independent sources: backtests overstate and costs eat the edge (7); size and risk first, plan for deep falls (5); over-tuning (4); pre-committed rules beat discretion (4); start small and practise first (3); edges decay (3); bugs and missing kill switches (3). The one five-year survivor ran slow, fixed-rule systems, rarely changed settings, and sat through two falls of about 50%. Nothing was found on beginners' experience of shorting. Leverage was the usual cause of the worst losses.

## Not found

Verified small-trader live records; Reddit and Hacker News threads; shorting retrospectives; hours per week; Robinhood's agent agreement text; fee pages for Coinbase and Kraken read directly.
