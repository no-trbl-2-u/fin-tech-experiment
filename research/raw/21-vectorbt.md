# Lane 21 - vectorbt (free) and vectorbt PRO

Checked 2026-12-02. Web fetches were summarised by a small model, so quotes are paraphrases.

## Findings
| Claim | Source | Conf |
|---|---|---|
| Free vectorbt is actively maintained. PyPI shows 1.1.0 (2026-07-05), 1.1.1 (09-26), 1.1.2 (10-09), 1.2.0 (10-19), 1.2.1 (11-11) and 1.2.2 (2026-11-28). It requires Python >=3.11 and <3.15. | https://pypi.org/pypi/vectorbt/json (queried via curl) | 90 |
| The 8 most recent commits on master are all dated 2026-11-28. They include a release bump by polakowo and community PRs. One is "perf(params): 52% less peak memory (#920)", one is "do not raise OSError for negative timestamps on Windows (#917)", and one lists "claude" as co-author. | https://github.com/polakowo/vectorbt/commits/master | 80 |
| The README calls the repo the open-source community edition of PRO. License is "Apache 2.0 with Commons Clause" (fair-code), so you cannot sell a product or service that is primarily this software. Personal use is fine. The repo shows ~110 issues and 24 PRs. | https://github.com/polakowo/vectorbt | 80 |
| PRO-only features include parallelization, portfolio optimisation, pattern recognition, limit orders, leverage, and 100+ other features. | https://github.com/polakowo/vectorbt and https://vectorbt.dev/ | 80 |
| PRO costs $25/month, $225/year, or $500 lifetime. It is a private source repo, access is a membership via GitHub Sponsors or Patreon, and use beyond using and evaluating it needs written consent. | https://vectorbt.pro/ | 85 |
| PRO lists 10+ cross-validation splitters (walk-forward, purged, rolling, expanding, combinatorial), parameter grids, chunking and caching, simulation callbacks, and Numba plus Rust backends. | https://vectorbt.pro/ | 75 |
| The free docs describe `range_split` (equal time segments, one per column) but not walk-forward. Free vectorbt is built around `Portfolio.from_signals`, which is built on `from_orders` and adds sl_stop/tp_stop. The docs say complex multi-order logic goes in `from_order_func`. | https://vectorbt.dev/ and https://vectorbt.dev/api/portfolio/base/ | 70 |
| Fees and slippage are plain constants (e.g. 0.001). `price=` can be set to Open instead of Close. The docs I read do not say how partial fills or spread are modelled. | https://vectorbt.dev/api/portfolio/base/ (first 100k of 230k chars read) | 60 |
| The core idea is that many strategy instances are packed into one multi-dimensional array and compiled with Numba. Memory scales with the number of instances you hold at once. | https://vectorbt.dev/ | 85 |
| The README says the software is for educational purposes and results are not indicative of future performance. | https://github.com/polakowo/vectorbt | 90 |

## Not found / uncertain
- Whether free 1.x has real walk-forward helpers. I found only `range_split`. The project changed a lot (0.2x to 1.x), so I could not tell which PRO features moved to free.
- Exact RAM figures. Only the "52% less peak memory" commit and the "scales with RAM" statement were found.
- The default fill timing in `from_signals`, and whether there is a next-bar-open option. I need the `from_signals` reference to confirm this.
- Whether the free `from_order_func` supports limit orders. The README says limit orders are PRO-only.
- Whether PRO still gets updates in the same way. I did not open the PRO docs or changelog.
- Signs of a recent ownership or governance change. Not investigated.

## Implications for this project
- A vectorised engine is very good at what it was built for: thousands of parameter combinations over daily or minute bars in seconds, which suits first-pass screening of rule-based ideas. It is a poor match for the final exam of an LLM agent that reads news and decides step by step. That loop is event-driven and cannot be written as array math.
- Realism limits: costs are simple fee and slippage constants. There is no order book, no real partial fills, and limit orders and leverage are PRO-only. Fine for liquid large caps on daily bars, weak for intraday or options, so use it as an optimistic upper bound.
- It does not enforce no-lookahead. Shifting signals by one bar is the user's job, and a wrong shift gives silently inflated results. Any vectorbt result should be cross-checked with a bar-by-bar engine that cannot see the future.
- Parameter sweeps are the main risk. Free vectorbt makes huge grids cheap, so overfitting is easy. The holdout and S&P 500 buy-and-hold comparison must be built outside it. PRO splitters help but cost $25/month.
- RAM: 16 GB is enough for daily data and modest grids. Large minute-bar grids will exhaust it, so chunk the runs, test the new memory improvements, and run on Windows with Python 3.11+.
- Licence: personal research use is fine. Do not turn the system into a product sold to others.

## Tooling verdicts
- vectorbt free 1.2.x: **use** as a fast screening engine and a second, independent engine to cross-check results. It is free and active.
- vectorbt PRO: **maybe**, $25/month. Only buy it once free splitting proves too limiting; one month is enough to evaluate.
- Free `from_order_func` custom loop: **maybe**. Useful for custom logic but it is slow Numba code, hard to debug, and cannot call an LLM.
- Using vectorbt as the final exam engine for the news agent: **avoid**.

## Plan pitch
Use vectorbt as a stage-1 filter. Cheap rule-based or signal-based ideas, such as news-score thresholds precomputed with timestamps, get swept across a parameter grid on the training period. Survivors then go to a slower event-driven replay that feeds the agent only data available at each moment, with full cost modelling, on an untouched exam period. Both stages are compared against buy-and-hold of an S&P 500 fund. If the two engines disagree materially on the same simple strategy, treat that as a bug to find before trusting either.

## Claims that most need independent verification
1. The default fill price and timing in `from_signals` (same-bar close vs next-bar open) and whether there is a built-in guard against lookahead. This decides how inflated the results are.
2. Which walk-forward and splitting features are actually in free 1.2.x versus PRO-only.
3. The licence terms. "Apache 2.0 with Commons Clause" is from the README summary and should be read in the LICENSE file.
