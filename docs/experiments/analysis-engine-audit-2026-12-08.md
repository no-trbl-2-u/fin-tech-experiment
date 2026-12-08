# Engine audit: defects found by independent reviewers (2026-12-08)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, code or a plan file. Asked for by the owner on 2026-12-08: verify the simulator and the decision rule the project rests on, and put every finding in one file so each can be plotted.

No rule was tried and the attempt count does not move. No real bar was loaded: every proof runs on hand-built data. The holdout stays sealed.

## Method

- `engine/` is cut into 6 slices. Each slice is read by two or three reviewers that cannot see each other's work, `plan/`, or the earlier analysis files.
- A finding is **confirmed** only when a script with a hand-known answer prints the wrong output. The scripts are in `analysis-engine-audit-2026-12-08/proofs/`. Run one with `PYTHONPATH=. python <script>` from the repo root.
- The session that wrote this file reran every proof script before listing its finding.
- Afterwards each finding is checked against `plan/` and open pull requests 109 and 110 and tagged **new** or **covered by** a chunk. The tag assumes every open chunk is built.
- Each row carries a confidence from 0 to 100 that the defect is real as stated.

## Status

| Slice | Files | Reviewers | State |
|---|---|---|---|
| S1 simulator core | `backtest.py`, `strategies.py`, `metrics.py`, `data.py` | Haiku, Sonnet, Opus | done |
| S2 execution | `broker.py`, `governor.py`, `stop.py`, `safety.py`, `tax.py` | Sonnet, Opus | running |
| S3 search and statistics | `grid.py`, `overfit.py`, `montecarlo.py`, `baselines.py`, `regime.py` | Sonnet, Opus | running |
| S4 registry and holdout | `trials.py`, `holdout.py`, `loop_log.py`, `paper_rules.py`, `idea.py`, `provenance.py` | Sonnet, Opus | running |
| S5 paper-trading path | `alpaca_adapter.py`, `ledger.py`, `ledger_branch.py`, `reconcile.py`, `sim_gap.py`, `envkeys.py` | Sonnet, Opus | running |
| S6 data, options, AI trader | `fetch.py`, `options.py`, `ai_trader.py` | Sonnet, Opus | running |

Not in scope yet: `scripts/`, the 106 merged pull requests that had no review, a clean-room rebuild of one backtest, planted-defect recall.

## Findings

One row per finding. "Reach" is whether a result or a run that exists today goes through the defect.

| Id | Where | Defect | Verdict | Found by | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|
| S1-A | `engine/strategies.py:235` | The vol target turns daily volatility into yearly with sqrt(252) on every asset. Crypto trades 365 days, so its volatility reads low and its weight high. | confirmed | Opus, Haiku | No. The grid accepts a vol target on a crypto symbol, but the candidates are SPY and QQQ. | Crypto weight about 1.2 times too high before step rounding (0.92 against 0.76 in the proof). | `pilot-opus/f1_voltarget_crypto.py`, `pilot-haiku/voltarget_ann.py` | new | 90 |
| S1-B | `engine/backtest.py:116` | In whole-share mode, a switch buy that is cut to the cash left after sells is cut to a fraction. The broker refuses it and the account stays in cash. | confirmed | Opus, Haiku | No. The grid is fractional and `run_backtest.py --whole-shares` calls `run`, not `run_multi`. | The whole position, until the targets next change. | `pilot-opus/f2_runmulti_wholeshare_cut.py`, `pilot-haiku/multi_cut.py` | new | 90 |
| S1-C | `engine/metrics.py:154`, `:227` | A curve that never falls has no Calmar figure, and a missing figure ranks last. It ranks behind a losing curve. | confirmed | Opus, Sonnet | Rare. Only a curve with zero drawdown, such as a rule that stays in cash. | One of the six rank figures for that curve. | `pilot-opus/f3_rank_calmar_none.py` | new | 90 |
| S1-D | `engine/backtest.py:72` | A buy that is refused is not sent again, because orders go out only when targets change. In whole-share mode a gap up of more than 0.5% at the first fill leaves buy-and-hold in cash for the whole run. The docstring says refused orders are not retried. | confirmed | Opus | Only `scripts/run_backtest.py --whole-shares`. Fractional runs fill what the cash buys. | Up to the whole return of the run (10,000 against about 15,500 in the proof). | `pilot-opus/f4_no_retry_gap.py` | new | 90 |
| S1-E | `engine/strategies.py:108-111`, `:156-158`; `engine/data.py:109` | Trend and momentum rules count month-ends by place in the list, and the loader does not notice a missing month. One missing month makes a 12-month lookback reach 13 months. | confirmed on gapped data | Opus | Not known. The real files were not checked for gaps. | A wrong in-or-out signal in the months after a gap. | `pilot-opus/f5_tsmom_gap.py` | new | 85 |
| S1-F | `engine/backtest.py:79`, `:143`; `engine/strategies.py:277` | Every buy is sized 0.5% (plus cost) under equity and never topped up, so a fully invested rule holds about 0.5% cash. The benchmark holds none. Documented as a design choice. | confirmed | Sonnet | Yes. Every backtest against the SPY benchmark. | About 0.5 points of total return for each +100% the market makes while invested. Does not move the drop figure. | `pilot-sonnet/t7.py` | new | 90 |
| S1-G | `engine/data.py:109-125` | The loader accepts a bar whose high is below its low, or whose close is outside the high-low range. | confirmed | Sonnet | Not known. Fills and signals use open and close only. | None unless a vendor row is corrupt. | `pilot-sonnet/t6.py` | new | 90 |
| S1-H | `scripts/daily_paper_run.py:59-69` against `engine/backtest.py:67-70` | The simulator marks Friday's close as a week-end because it knows the next session. The paper run, on Friday evening, does not: its flag turns on only when the calendar week has changed. So the paper account acts on a week-end or month-end one session after the simulator does. | confirmed | Haiku found the simulator side; the paper side was checked by the writing session | Yes. The rule in force rescales weekly. | Each weekly rescale reaches the paper account one session late; the forward simulation and the paper account will differ on those days. Size not measured: there are no fills. | `h_paper_flag_lag.py`, `pilot-haiku/final_bar_flag.py` | new | 85 |
| S1-I | `engine/strategies.py:236` | With zero measured volatility (a flat or stale price series) the vol target gives full weight. | behaviour confirmed; whether it is wrong is a design question | Haiku | Not known. | Full weight on a stale series. | `pilot-haiku/edges.py` | new | 60 |
| S1-J | `engine/data.py:141-146` | A CSV header in a different letter case passes the header check, then fails on the first row with a message that blames the row. It fails closed. | confirmed | Haiku, Sonnet | No effect on results. | A misleading error. | `pilot-haiku/run_timing_data.py`, `pilot-sonnet/t6.py` | new | 90 |
| S1-K | `engine/metrics.py:90` | A start equity of NaN passes the guard and gives NaN. | plausible, not run | Sonnet | Only with bad caller input. | None on normal runs. | none | new | 50 |
| S1-L | `engine/metrics.py:162`, `:189` | The Calmar figure uses calendar days over 365.25; its bootstrap interval uses bar count over periods per year. | plausible, not run | Sonnet | The grid's default of 252 is right for its curves. | Small, on the Calmar interval only. | none | new | 50 |

## What the reviewers checked and found correct (S1)

All three, each by its own script:

- A signal at the close of day D fills at the open of D+1. The strategy never sees D+1.
- Buys fill above the open and sells below it by the half spread and slippage; the flat fee is charged on both sides.
- Equity is marked at the close.
- The vol-target arithmetic matches a hand calculation, and mid-week it uses completed weeks only.
- Trend, momentum and dual-momentum month arithmetic is right on data without gaps, including across a year boundary.
- Total return, yearly return, largest drop, volatility, CVaR, ulcer index, time under water and after-tax return match hand values.
- The loader refuses duplicate dates, unsorted dates, NaN and a wrong header. The clock shows a bar at its known time and not before.

So no look-ahead was found in the simulator core. Confidence 75: three reviewers agree, on one slice.

## How many defects are left (S1)

Of the 8 findings confirmed by script and with an effect (A to H), 3 were found by two reviewers and 5 by one. Capture-recapture on the three pairs gives between 8 and 15 defects in the slice in total, so between 0 and 7 not yet found. Confidence 40: the counts are small, and the Sonnet and Haiku pair shared no finding, which gives no estimate at all.

## Cost (S1)

| Reviewer | Tokens | Tool calls | Minutes | Findings A to H |
|---|---|---|---|---|
| Haiku | 151,661 | 16 | 3.8 | 3 |
| Sonnet | 127,618 | 18 | 3.3 | 3 |
| Opus | 131,165 | 21 | 3.5 | 5 |

## What this cannot answer yet

- The size of S1-F and S1-H on the real 2016-2024 run and on the paper account. Both need a rerun or fills.
- Whether the real data files have a missing month (S1-E). Checking means reading the files; the tuning files may be read, the holdout may not.
- Anything outside `engine/` and `scripts/daily_paper_run.py`.

## What would show this is right

- Each confirmed row names a script anyone can rerun.
- A fix for a row should arrive with a test in `tests/` that fails before it and passes after, in CI.
- For S1-H, the first weeks of paper fills: the paper rescale date against the forward simulation's.
