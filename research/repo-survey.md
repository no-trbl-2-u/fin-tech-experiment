# Open-source survey: what to reuse for the paper-only shakedown engine

Date: 2026-12-02. Status: reference material only (ADR-0001). It decides nothing. A tooling ADR must pick the stack.

## How this was checked

- GitHub repo pages read with a summarising fetch tool (stars rounded, from the page).
- Release dates, licenses and Python versions read from the PyPI JSON API (https://pypi.org/pypi/NAME/json) on 2026-12-02.
- GitHub pages did not show commit dates. "Maintained" below rests on PyPI release dates. Where a package is not on PyPI, I say "not verified".
- The `gh` CLI and the GitHub API were blocked in this session, so no exact star counts or commit dates.
- RAM was not measured. "Weight" is the download size and the known dependencies. Measure on the owner's machine before choosing.
- Conflict found: a search snippet said Lumibot is MIT. The GitHub page and PyPI metadata both say GPL-3.0. I trust the two direct sources.

## Survey table

Build-order components: 1 log, 2 risk governor, 3 simulated broker, 4 clock-gated data, 5 control strategies, 6 AI component, 7 cockpit vs index, 8 live adapter.
Alpaca paper: yes / no / plugin.

| Project | What it does | Covers | Alpaca paper | License | Last release (PyPI) / stars | Pitfalls | Weight | Conf. | URL seen |
|---|---|---|---|---|---|---|---|---|---|
| alpaca-py | Official Alpaca SDK: orders, account, market data, streaming. `TradingClient(paper=True)` | 8 (adapter), data source for 4 | Yes (it is Alpaca's own) | Apache-2.0 | 0.45.0, 2026-11-05 / ~1.6k | Pre-1.0, API may change. Alpaca outages (see practitioner-pass). Free data is IEX only (not verified here) | Wheel 0.2 MB. Needs pandas/pydantic-style deps (not verified) | 85 | https://github.com/alpacahq/alpaca-py ; https://pypi.org/project/alpaca-py/ |
| alpaca-mcp-server | Official MCP server so an AI can call Alpaca | 6/8 (AI tool access) | Yes | MIT (PyPI) | 2.4.1, 2026-11-04 / stars not verified | It lets an AI place orders. Must sit behind our governor, never direct | Small (not measured) | 70 | https://github.com/alpacahq/alpaca-mcp-server (named in practitioner-pass; PyPI metadata read) |
| alpaca-trading-api-python (old SDK) | Old Alpaca SDK | none | yes | not verified | not verified | Replaced by alpaca-py. Page returned 404 in my fetch. Do not use | - | 40 | https://github.com/alpacahq/alpaca-trading-api-python (404 in fetch) |
| Lumibot (Lumiwealth) | Strategy framework: backtest and live, 12 brokers incl. Alpaca, built-in AI agent runtime | 3, 4 (partly), 5, 8 | Yes, built in | **GPL-3.0** | 4.6.116, 2026-12-02 (daily releases) / ~2.3k | GPL ties our code if we distribute. Backtest data defaults to Yahoo (adjusted-price, survivorship issues). Its own fill and slippage model not verified. Ships a hosted product (BotSpot) and pushes OpenAI use. Churn: 100+ releases | Wheel 38.7 MB plus a large dependency tree. Python 3.10+ | 75 | https://github.com/Lumiwealth/lumibot ; https://pypi.org/project/lumibot/ |
| backtrader | Event-driven backtester, classic | 3, 5 | No built-in (IB, Oanda, VisualChart only). Old third-party plugin, not verified | **GPL-3.0** | 1.9.78.123, 2023-04-19 / ~23.9k | Effectively unmaintained since 2023. Python 3.12+ breakage likely (not verified). Easy to introduce lookahead with indicators misuse | Light | 80 | https://github.com/mementum/backtrader |
| backtesting.py | Small, simple single-asset backtester with plots and stats | 3 (basic), 5, 7 (stats) | No | **AGPL-3.0** | 0.6.6, 2026-07-22 / ~9.3k | AGPL is the strictest license here. Single asset only. Fills at next bar open (simple). Slippage not modelled except via commission | Wheel 0.2 MB, light (bokeh for plots) | 80 | https://github.com/kernc/backtesting.py |
| vectorbt (open source) | Vectorised research and backtests on numpy/numba. Very fast for parameter sweeps | 5, 7 (research only) | No | Apache-2.0 **with Commons Clause** (not OSI-open, no resale) | 1.2.2, 2026-11-28 / ~10k | Fast sweeps invite over-tuning (our 45-tries rule). Vectorised code hides lookahead easily. Not a live or event engine. PRO features are paid | Heavy: numba, plotly. Slow first import | 70 | https://github.com/polakowo/vectorbt |
| NautilusTrader | Professional event-driven engine in Rust and Python, same code for backtest and live | 1-5 in principle, 8 | No Alpaca adapter on the integrations page | LGPL-3.0 (+MPL-2.0 for one optional feature) | 1.231.0, 2026-08-02 / ~32k. v2 is in release-candidate | Steep learning curve for a beginner. Python 3.12-3.14 only. No Alpaca adapter, so we would write one | **Very heavy**: wheels 156-189 MB, Rust runtime | 80 | https://github.com/nautechsystems/nautilus_trader |
| QuantConnect LEAN | Full engine (C#, Python), cloud platform and local CLI | 1-5, 7, 8 | Yes (Lean.Brokerages.Alpaca); docs say backtests have **no slippage for Alpaca orders**; CLI needs a paid org tier | Apache-2.0 | `lean` CLI 1.0.234, 2026-11-18 / ~22.8k | Needs Docker and .NET. Strategy runs inside their framework. Paid tier for local live. Zero-slippage default flatters results | **Heavy** (Docker image, GBs, not measured) | 70 | https://github.com/QuantConnect/Lean ; https://www.quantconnect.com/docs/v2/lean-cli/live-trading/brokerages/alpaca |
| zipline-reloaded | Maintained fork of Quantopian's Zipline, bundle-based, pipeline API | 3, 4 (bundles are daily bars), 5 | No (needs a bundle of data and a custom broker) | Apache-2.0 | 3.2.1, 2026-10-25 / ~2k | Maintainers say only bug and compat fixes now; they steer new work to ML4T Backtest. Data-bundle setup is painful for a beginner. Python 3.11-3.14 | Wheel 5-12 MB, pandas stack | 75 | https://github.com/stefan-jansen/zipline-reloaded |
| bt (pmorissette) | Allocation and rebalancing backtester built from small "algos". Good for buy-and-hold and monthly trend rules | 5, 7 | No (backtest only) | **MIT** | 1.4.1, 2026-10-10 / ~3.0k | Daily-bar, weight-based. Not an order-level engine, so poor fit for component 3 (spread, tax). Uses ffn for stats | Wheel 0.6-1.4 MB, light | 80 | https://github.com/pmorissette/bt |
| freqtrade | Crypto bot with dry-run, hyperopt, lookahead-analysis tool | 3, 5, 8 (crypto only) | No (crypto exchanges only) | **GPL-3.0** | 2026.11, 2026-11-30 / ~57.5k | Wrong asset class (ADR scope is US stocks/ETFs). Useful as a design example: its `lookahead-analysis` and "protections" ideas. Needs Python 3.12+ | Moderate (TA-Lib etc.) | 85 | https://github.com/freqtrade/freqtrade |
| FinRL | Reinforcement-learning trading research (Stable-Baselines3) | 6 (research) | Data source, "basic" Alpaca live (page says) | MIT | 0.3.7, 2024-04-12 on PyPI / ~17.2k | "Classic" repo is education only; authors point to FinRL-X. RL on small data overfits. Heavy torch dependency | **Heavy** (torch, gym) | 75 | https://github.com/AI4Finance-Foundation/FinRL |
| TradingAgents (TauricResearch) | Multi-agent LLM "trading firm" (LangGraph): analysts, debate, trader, risk agents | 6 (idea source) | Page says it "does not place trades" | Apache-2.0 | not on PyPI under that name; releases not verified / ~124k stars (page figure) | Research toy. No backtest shown on the page. LLM knows the past, so date-fenced backtests leak (our stage-2 rule). Costs API money per run | Moderate; LangGraph, LLM keys | 65 | https://github.com/TauricResearch/TradingAgents |
| ai-hedge-fund (virattt) | Educational LLM "hedge fund" with paper mode and a backtester | 6 (idea source) | No. Its own README says it makes no real trades | MIT | not verified / ~65k | Needs paid data API (Financial Datasets). "Educational only." Same LLM-memory leak issue | Moderate | 65 | https://github.com/virattt/ai-hedge-fund |
| quantstats | Tearsheets: returns, drawdown, Sharpe, **benchmark compare** (e.g. vs SPY), HTML report | 7 (reporting) | n/a | Apache-2.0 | 0.0.86, 2026-09-27 / stars not verified | Pre-1.0. Pulls benchmark from Yahoo by default (we should pass our own SPY series). Matplotlib, pandas | Wheel 0.1 MB, light | 75 | https://pypi.org/project/quantstats/ (PyPI only; GitHub page not opened) |
| pyfolio-reloaded | Maintained fork of Quantopian pyfolio: drawdown tables, tearsheets | 7 | n/a | Apache-2.0 | 0.10.3, 2026-12-02 / not verified | Needs matplotlib, seaborn. Overlaps quantstats | Light-moderate | 65 | https://pypi.org/project/pyfolio-reloaded/ |
| empyrical-reloaded | Small functions: max drawdown, Sharpe, alpha/beta vs benchmark | 7 | n/a | Apache-2.0 | 0.7.3, 2026-11-16 / not verified | None known. Also easy to write ourselves | Tiny | 70 | https://pypi.org/project/empyrical-reloaded/ |
| exchange_calendars | Exchange holidays, open/close times, early closes (XNYS) | 4 | n/a | Apache-2.0 | 4.13.4, 2026-11-29 / not verified | Calendar can be wrong for future ad-hoc closures. Cross-check with Alpaca `get_calendar` | Wheel 0.2 MB | 80 | https://pypi.org/project/exchange_calendars/ |
| pandas_market_calendars | Similar calendars, built on exchange_calendars ideas | 4 | n/a | MIT | 5.7.0, 2026-11-26 / not verified | Same | Wheel 0.2 MB | 75 | https://pypi.org/project/pandas-market-calendars/ |

Not covered, not checked: Jesse, NautilusTrader alternatives such as ml4t-backtest (MIT, 0.2.2, 2026-11-27, PyPI only, very young), hftbacktest, Alpaca's example repos. Practitioner-pass already lists Jesse.

## License notes (plain)

- GPL-3.0 (Lumibot, backtrader, freqtrade): if we ship code that includes it, our code must also be GPL. Using it privately on the owner's machine is fine. Risk is mostly if the project is ever shared or sold.
- AGPL-3.0 (backtesting.py): same, and it extends to network use. Avoid as a dependency unless the repo stays private.
- LGPL (Nautilus): safe as a library import.
- Commons Clause (vectorbt): free to use, cannot be sold as a product.
- MIT / Apache-2.0 / BSD: no problem.
- This is a summary, not legal advice.

## Do built-in risk controls replace our governor? No.

- Lumibot, LEAN, Nautilus and freqtrade have some stop-loss, max-position or "protections" features. I did not verify the details for each (not verified).
- They live inside the same process and the same strategy code the AI will influence. Our rule is a governor in plain code we control, reading `config/limits.yaml`, able to refuse any order.
- A framework control can be turned off by a strategy author or changed by a library update. Ours cannot be bypassed if every order path goes through it.
- So: build the governor ourselves (small). It is a pure function: `check(order, account_state, limits) -> allow | refuse(reason)`. Frameworks may be used for extra checks, never as the only check.
- Same logic applies to the append-only log. A framework's log is not append-only or hash-chained by design. Build ours.

## Recommended stack (small, Python)

Language is not decided. All good options here are Python, which is the practical default.

| # | Component | Recommendation | Why | Conf. | What would change it |
|---|---|---|---|---|---|
| 1 | Append-only log | **Build ourselves (small).** JSON lines file or SQLite with insert-only table, each row hashes the previous one | Tiny. No library fits the "every decision, order, fill" rule. Needed before anything else | 85 | Owner wants a database server. Not likely |
| 2 | Risk governor | **Build ourselves (small).** | Rule: plain code we control. See above | 95 | Nothing in this survey |
| 3 | Simulated broker (spread, slippage, tax) | **Build ourselves (small).** A broker interface with two implementations: sim and Alpaca paper | Frameworks either ignore slippage (LEAN on Alpaca), or use their own tax-less models. Tax needs the owner's rules (Q in docs/QUESTIONS.md). Daily bars make this about 200 lines | 75 | If tax and spread modelling grows (shorting, options), adopt NautilusTrader's fill model and write an Alpaca adapter |
| 4 | Data layer with clock gate | **Build the gate ourselves; reuse `alpaca-py` for fetching and `exchange_calendars` for session times.** Cache bars to Parquet or CSV with a "known at" stamp | The gate is the safety property. No framework guarantees it for us. Alpaca `get_calendar` can cross-check holidays | 80 | A paid data vendor with point-in-time data |
| 5 | Control strategies | **Build ourselves (small).** Buy-and-hold and 10-month SMA are about 30 lines each on monthly closes. Optional cross-check: run the same rules in `bt` (MIT) and compare | Using a big framework for two rules adds weight and hidden lookahead. A second implementation catches our own bugs | 80 | Many strategies or portfolio rebalancing. Then adopt `bt` (light, MIT) |
| 6 | AI component (later) | **Reuse ideas only.** Study TradingAgents and ai-hedge-fund for prompt layout and agent roles. Do not import. AI only proposes; the governor decides | Neither places real trades, neither is a tested edge, and both leak past knowledge in backtests (stage-2 rule) | 70 | A framework showing a verified post-cutoff edge. None found |
| 7 | Cockpit vs index | **Reuse `quantstats` or `empyrical-reloaded` for metrics; build a small page ourselves.** Feed it our own SPY series | Max drawdown and benchmark compare are solved, light, Apache-2.0. Verify numbers against a hand calculation once | 75 | quantstats pre-1.0 breaks; then write the 20 lines of drawdown code |
| 8 | Live adapter | **Reuse `alpaca-py`** for the paper adapter now. Robinhood adapter is a later decision (ADR-0004) | Official, Apache-2.0, small, supports `paper=True`. Wrap it behind our broker interface so the governor sits in front | 85 | Alpaca terms ban automated or AI trading, or outages (ADR-0004 triggers) |

Short form: **alpaca-py + exchange_calendars + quantstats (or empyrical-reloaded) + pandas, and our own log, governor, sim broker, clock gate and two strategies.** Optional: `bt` as a cross-check.

## Why not a full framework?

- Lumibot is the closest fit (Alpaca paper, backtest, live). Costs: GPL-3.0, daily release churn, big dependency tree, and its fill and risk behaviour sits outside our control. Good for reading its Alpaca broker code, not for depending on.
- NautilusTrader is the best engineering but the heaviest (about 170 MB wheel, Python 3.12+), has no Alpaca adapter, and is a steep climb for a beginner.
- LEAN needs Docker, .NET and a paid tier for local live use.
- backtrader is unmaintained (2023) and GPL. backtesting.py is AGPL and single-asset.
- A frameworks-first approach also makes the clock-gate and log guarantees harder to show in tests.

## Pitfalls to remember (for the specs)

- Lookahead: using today's close for a 10:00 decision; adjusted prices that include later dividends or splits; indicators computed on the full series then indexed. Our gate test should try to read future bars and expect failure.
- Fills: Alpaca paper fills come from quotes with no liquidity limit and flatter results. LEAN's Alpaca backtests have no slippage. Our sim must add spread and slippage on purpose.
- Survivorship: Yahoo-fed frameworks (Lumibot default) use today's tickers. Not a problem for SPY alone, a problem for stock picking.
- Over-tuning: vectorbt makes thousands of runs cheap. Respect the tuning cap in ROADMAP phase 6.

## Open items (not verified)

- Exact commit dates and star counts (GitHub API blocked).
- Lumibot's and LEAN's actual fill and risk-control behaviour; backtrader's Alpaca plugin status.
- RAM at run time for any package.
- Whether Alpaca's free data (IEX feed) is enough for SPY 10-month trend. Check with `alpaca-py` docs before ADR.
- Alpaca terms on automated and AI trading (ADR-0004 weak point).

## Sources

- https://github.com/alpacahq/alpaca-py
- https://github.com/Lumiwealth/lumibot
- https://github.com/mementum/backtrader
- https://github.com/kernc/backtesting.py
- https://github.com/polakowo/vectorbt
- https://github.com/nautechsystems/nautilus_trader
- https://github.com/QuantConnect/Lean
- https://github.com/stefan-jansen/zipline-reloaded
- https://github.com/pmorissette/bt
- https://github.com/freqtrade/freqtrade
- https://github.com/AI4Finance-Foundation/FinRL
- https://github.com/TauricResearch/TradingAgents
- https://github.com/virattt/ai-hedge-fund
- https://www.quantconnect.com/docs/v2/lean-cli/live-trading/brokerages/alpaca
- PyPI JSON pages, read 2026-12-02: https://pypi.org/pypi/{alpaca-py,lumibot,backtrader,backtesting,vectorbt,nautilus_trader,lean,zipline-reloaded,bt,freqtrade,finrl,quantstats,pyfolio-reloaded,empyrical-reloaded,exchange_calendars,pandas_market_calendars,alpaca-mcp-server}/json
