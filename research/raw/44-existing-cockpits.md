# Lane 44: Existing trading cockpits (UI side). Checked 2026-12-02

## Findings
| claim | source URL | confidence |
|---|---|---|
| FreqUI has login, trade view (start/stop bot, optional force entry/exit), multi-bot dashboard, wallet balance chart (incl. unrealized P&L), plot configurator, settings (notifications, themes), backtesting view that runs and compares results (webserver mode only) | https://www.freqtrade.io/en/stable/freq-ui/ | 85 |
| FreqUI docs page does not mention a kill switch; closest is start/stop bot and force-exit | same | 75 |
| FreqUI licence GPL-3.0; Vue + Nuxt UI + Vite + TypeScript; 1.1k stars; talks to the freqtrade REST API (CORS config needed); Docker standalone on port 3000 | https://github.com/freqtrade/frequi | 85 |
| Hummingbot Dashboard: Apache-2.0, Python/Streamlit (port 8501), deploy/manage multiple bots, backtest and optimize (Optuna), paper/live deploy, performance monitoring, credential management, auth off by default | https://github.com/hummingbot/dashboard | 75 (stack partly inferred from file list) |
| QuantConnect live results: Strategy Equity chart, Drawdown chart, Benchmark chart (SPY by default), Holdings tab (positions and cash), Orders tab (CSV download), Logs tab (filter, download). Stop/manual orders are on a separate "Algorithm Control" page | https://www.quantconnect.com/docs/v2/cloud-platform/live-trading/results | 80 |
| TradingView Strategy Report Overview: performance chart with cumulative PnL and Buy and Hold line, Sharpe/Sortino, profit factor, commissions, expectancy, drawdown/run-up periods and duration, ROI histogram, win/loss donut, capital and margin usage | https://www.tradingview.com/support/solutions/43000681733-strategy-tester/ | 85 |
| Composer: no-code visual editor or AI-made "symphonies", backtest and compare to a benchmark (SPY examples), automated execution through its own brokerage; paper trading not mentioned | https://www.composer.trade/ | 70 |
| Ghostfolio: AGPL-3.0, Angular + NestJS + Postgres + Prisma + Redis, Nx monorepo; portfolio performance (ROAI), charts, static risk analysis, experimental MCP server, PWA, dark mode. It is a portfolio tracker, not a trading cockpit | https://github.com/ghostfolio/ghostfolio | 80 |
| OpenBB Workspace: widget-based dashboards (shared parameters like ticker/date sync all widgets), AI agents, on-prem or private cloud deploy. Open-source status and licence NOT stated on the page; pricing sent to pro.openbb.co | https://docs.openbb.co/workspace | 55 |
| Alpaca paper trading is free, resettable, with real-time data, and open to anyone with an email; the page lists no dashboard panels | https://docs.alpaca.markets/docs/trading-api | 80 |

## Not found / uncertain
- Alpaca web dashboard panel list: NOT FOUND.
- OpenBB Workspace licence and whether any front-end is forkable: NOT FOUND (the OpenBB Platform data layer is reportedly open source, from memory, unverified).
- Hummingbot Dashboard last-commit date, and whether it is being replaced by a newer UI: NOT FOUND.
- Whether FreqUI can be pointed at a non-freqtrade backend: not checked; it is built on the freqtrade API.
- QuantConnect's kill/liquidate control: described only on a separate page I did not open.
- No screenshots were inspected; page text only.

## Implications for this project
- Panels that recur across every tool: equity curve with a benchmark line (QC, TradingView, Composer), drawdown, open positions, order log, text log, backtest-vs-backtest comparison, parameter/plot editor, notifications. The benchmark line is already the norm, which fits our S&P comparison requirement.
- Gaps in existing tools that we must add: a visible kill switch and risk limits (not documented in FreqUI or QC results pages), a per-order approval inbox (Robinhood trade approval), a "no lookahead" and out-of-sample exam badge, and an explicit cost breakdown (spread, slippage, fees, tax).
- Licence matters for forking. FreqUI (GPL-3.0) and Ghostfolio (AGPL-3.0) are copyleft, which is fine for a private personal tool but forces source release if you ever distribute or host it for others. Hummingbot Dashboard is Apache-2.0 (permissive) but Streamlit-based and tied to Hummingbot.
- FreqUI's front end is tied to the freqtrade REST API, so reuse is only practical if the engine is freqtrade or we imitate its API. Freqtrade is crypto-first; a Robinhood stock engine would need our own backend anyway.
- On a 16 GB Windows PC, a light stack (own small web app, or Streamlit) is cheaper than running Postgres, Redis and Nx like Ghostfolio.

## Tooling verdicts
- FreqUI: maybe. Best-designed bot cockpit and a good layout reference. Forking only makes sense with a freqtrade-compatible API. $0.
- Hummingbot Dashboard: maybe. Permissive licence and quick to prototype in Python, but crypto-oriented. $0.
- QuantConnect results pages: use as a design reference only. Cloud pricing was not checked.
- TradingView Strategy Report: use as a metrics-layout reference. Cost not checked.
- Composer: avoid as a base (closed, own brokerage), but a good reference for beginner-friendly benchmark comparison.
- Ghostfolio: maybe, only as a read-only portfolio tracker. AGPL, heavy stack. $0 self-hosted.
- OpenBB Workspace: maybe. Widgets-and-linked-parameters model is a good pattern, but licence unknown.
- Alpaca paper: out of lane, noted only as a free paper-trading reference.

## Plan pitch
Build a small own cockpit (Streamlit or similar, local, read-only toward the broker by default) with five tabs: Overview (equity vs S&P buy-and-hold, drawdown, today's P&L), Positions and Orders, Simulator (run list, side-by-side comparison, a locked "final exam" result that shows once), Settings (parameter editor with change history, risk limits), and Safety (big kill switch, daily loss cap, pending-approval inbox, alert feed). Copy FreqUI's layout ideas rather than its code to avoid copyleft and API coupling.

## Claims that most need independent verification
1. Whether FreqUI or Hummingbot Dashboard actually has a kill-switch/emergency-stop control (docs pages did not mention one).
2. OpenBB Workspace licence and whether its front end can be self-hosted free for personal use.
3. Hummingbot Dashboard's current maintenance state and last commit date.
