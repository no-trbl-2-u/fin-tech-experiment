# Lane 22 - Classic Python backtesters (checked 2026-12-02)

Note: GitHub (repo pages and API) was blocked in this session (HTTP 403 / "access not enabled"), so commit/issue counts could NOT be read. Maintenance is judged from PyPI release dates and official docs only.

## Findings
| Claim | Source URL | Confidence |
|---|---|---|
| backtrader: last PyPI release 1.9.78.123 on 2023-04-19; none since (3.5+ years). Classifiers list Python 3.2-3.7 only, no requires_python | https://pypi.org/pypi/backtrader/json | 90 |
| backtrader: describes itself as live+backtest platform; live bridges are Interactive Brokers (needs IbPy from GitHub), Visual Chart, Oanda REST (old v1-style oandapy). No Robinhood/Alpaca bridge | https://pypi.org/project/backtrader/ | 85 |
| backtrader slippage: slip_perc / slip_fixed, slip_open, slip_match, slip_limit, slip_out; order types Market, Close, Limit, Stop, StopLimit; volume fillers exist | https://www.backtrader.com/docu/slippage/slippage/ | 90 |
| backtrader ticket system "is (was, actually)" used for questions; feedback pushed to a community forum (signals low issue triage) | https://pypi.org/project/backtrader/ | 70 |
| backtesting.py: v0.6.6 released 2026-07-22 (prior 0.6.5 2025-07-30, 0.6.4 2025-03-30); requires Python >=3.9. Active, slow cadence | https://pypi.org/pypi/backtesting/json | 95 |
| backtesting.py: commission (rate, (fixed,relative) tuple, or callable), constant `spread`, `trade_on_close`, `hedging`, `exclusive_orders`; market/limit/stop-limit/stop-market and SL/TP; market fills next bar open by default; all orders GTC. No explicit slippage model in docs | https://kernc.github.io/backtesting.py/doc/backtesting/backtesting.html | 85 |
| backtesting.py docs page does not cover live trading or multi-asset (single instrument per Backtest) | same URL (absence) | 60 |
| zipline-reloaded: v3.2.1 released 2026-10-25 (3.2.0 on 2026-10-18; 3.1.1 2025-07-19); requires Python >=3.11,<3.15 | https://pypi.org/pypi/zipline-reloaded/json | 95 |
| zipline-reloaded: docs say project gets bug/security/compat fixes only; new feature development moved to "ML4T Backtest", recommended for new projects | https://zipline.ml4trading.io/ | 85 |
| zipline-reloaded: data via `zipline ingest` bundles (example needs a Nasdaq Data Link key); 3.0 moved to pandas 2.x/SQLAlchemy 2.x, may break old code. Slippage/commission models not described on the landing page (from memory, unverified: has volume-share slippage and per-share commission) | https://zipline.ml4trading.io/ | 70 |
| zipline-reloaded: no built-in live trading described; older fork zipline-trader (Python 3.6/3.7, Alpaca/IB) is stale | https://zipline-trader.readthedocs.io/en/latest/ | 70 |
| bt (pmorissette): v1.4.1 released 2026-10-10 (1.4.0 2026-10-09, 1.3.0 2026-10-03, 1.2.3 2026-09-12); requires Python >=3.9. Very active recently | https://pypi.org/pypi/bt/json | 95 |
| bt: portfolio/allocation-level framework (algos for scheduling, selection, weighting, rebalancing), commissions configurable, daily-bar example with monthly rebalance; slippage, order types, intraday not documented | https://pmorissette.github.io/bt/ | 80 |

## Not found / uncertain
- GitHub issue trackers, commit history, open-bug counts, star counts for all four: NOT FOUND (GitHub blocked).
- ML4T Backtest (zipline successor) details, maturity, license: NOT FOUND (out of sources; only a pointer).
- backtrader Python 3.11+ compatibility: NOT FOUND (classifiers stop at 3.7; community reports of it still working on newer Python are from memory, unverified).
- Whether bt models slippage or partial fills: NOT FOUND.
- backtesting.py multi-asset/portfolio support: not shown in docs; from memory it is single-asset.

## Implications for this project
- None of these has a native Robinhood bridge; the simulator should be a separate component and the live agent uses the Robinhood MCP. Live-bridge features are irrelevant.
- None of them natively blocks look-ahead from an LLM or serves "news as known at the time"; the LLM-facing time gating must be our own layer wrapping any engine.
- For an LLM-in-the-loop agent making a handful of decisions per day, an event-by-event simulator written by us (~few hundred lines, daily/hourly bars, explicit spread+fee+slippage) may be simpler and more auditable than adapting a general framework.
- Cost realism: backtrader's slippage knobs are richest; backtesting.py's spread+commission-callable is simplest; bt is weak on fills (rebalance-level only).
- Windows/16 GB: all are pure Python/pandas; zipline-reloaded needs a bundle ingest and is heaviest.

## Tooling verdicts
- backtesting.py: USE (best for a simple readable single-asset sanity-check/benchmark harness; maintained 2026; free).
- bt: MAYBE/USE for buy-and-hold vs S&P 500 comparison and portfolio rebalancing baselines; actively maintained; weak execution realism. Free.
- backtrader: MAYBE - feature-rich fills, but abandoned since 2023 and Python-3.7-era metadata; avoid as a foundation. Free.
- zipline-reloaded: AVOID for beginner use - heavy bundle/data setup, maintenance-only mode, successor pointed to. Free.

## Plan pitch
Write our own thin "time-gated replay" loop (feeds the agent only data with timestamp <= now, fills at next-bar open with spread+slippage+fee from a config), and use bt or backtesting.py only to run the S&P 500 buy-and-hold baseline and to cross-check our simulator's numbers on a simple rule strategy. Differences between our loop and the library on the same rules expose bugs in either.

## Claims that most need independent verification
1. Actual GitHub activity/issue state of backtrader (abandoned?) and backtesting.py (blocked here).
2. That ML4T Backtest is a viable, documented successor to zipline-reloaded.
3. backtrader/bt behaviour on current Python 3.12+ and pandas 2.x (bt requires >=3.9 only per metadata).
