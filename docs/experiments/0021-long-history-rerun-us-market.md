# Experiment 0021: 0015 re-run with cash at the T-bill rate (SPY weekly 26 on the US market, 1927-2015)

- id: 0021
- date written: 2026-12-06 (before the run)
- status: shakedown (as 0015; only the owner decides `counts`)
- grid size: 1
- attempt count so far: 155 (154 before, plus this 1). Check-in 3: 18 of 50.
- re-runs: 0015 (plan/18 chunk 18.11, acceptance A11). 0015 and its result file stay as they are.

## Hypothesis

SPY weekly 26, the setting that looked best on 2016-2024, keeps its edge on the US market before 2016 once cash earns the T-bill rate. No parameter is changed.

## What changed from 0015

- Cash earns the 1-month T-bill rate (`data/long/rf_daily.csv`, Ken French RF) on every day it is held, in the engine (`cash_rate` in the grid spec), not as a side view. 0015 reported this only as a view (10.2%/yr).
- Warmup: the window starts 1927-07-01, one year after the file's first bar, so the 26-week signal is ready on the first scored day. 0015 started on the first bar (1926-07-01) and sat in cash for about 26 weeks while its signal filled; the benchmark was invested from day one. The bars before 1927-07-01 are read by the rule, never scored.
- Basis: unchanged, both legs total return (the same CRSP market file is the strategy's asset and the benchmark). 0015 was already on one basis.
- Gate: the gate now has a third limb (ADR-0035, since 0015 ran): CVaR95 of daily returns at most 0.75x the benchmark's. 0015's two limbs are also reported, so the move can be read limb by limb.

## Pass/fail numbers

Same gate as every grid (`CHARTER.md` s1, ADR-0019, ADR-0035): total return >= benchmark's AND max drawdown <= 0.75x benchmark's AND CVaR95 <= 0.75x benchmark's, cost multiplier 1. Benchmark: the US market series (SPY stand-in), buy and hold over the same dates, no costs.

- **Replicates** if the setting passes the gate here; **does not replicate** if it fails.
- Also reported, not gated: Sharpe, after tax at 24% (interest taxed with realised gains), by decade, the doubled-cost run (the gap-cost sensitivity, see biases), and what each change alone did (a view, not an attempt).

## Known biases (written before the run)

- Open = previous close (no intraday data), so fills happen at the signal-day close with no overnight gap. Biases **for** the trend rule, which exits after drops. Sensitivity: the doubled-cost run (2x spread and slippage) on every trade.
- T-bill interest is credited at the 1-month rate with no fee or cash drag: a money-market fund paid a little less. Small bias **for** the rule.
- The CRSP market includes small companies and is not SPY. Daily correlation with SPY over 2016-2024 is 0.99 (`data/long/us_market_daily.meta.json`).
- 1926-1952 includes Saturday sessions; loaded with `calendar: false`.

## Data

- `data/long/us_market_daily.csv`: Ken French daily factors, Mkt-RF + RF, CRSP value-weighted market with dividends (strategy asset and benchmark).
- `data/long/rf_daily.csv`: Ken French RF, simple daily rate (cash).
- Spec: `docs/checkins/2026-12-06a-grid.yaml`. Window 1927-07-01 to 2015-12-31 (tuning end set by the 2-year fence; nothing after 2015-12-31 is scored, nothing after 2024-12-02 is loaded).

## Result

Filled in after the run. Leave empty before.
