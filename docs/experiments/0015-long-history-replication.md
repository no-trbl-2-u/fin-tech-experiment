# Experiment 0015: best settings, unchanged, on data before 2016

- id: 0015
- date written: 2026-12-04 (before the run)
- status: shakedown (only the owner decides `counts`)
- grid size: 1 (part A; part B is 0016)
- attempt count so far: 150 (149 before, plus this 1). Check-in 3: 13 of 50.

## Hypothesis

The settings that looked best on 2016-2024 keep their edge on older data they were never tuned on. No parameter is changed.

- Part A: SPY weekly 26, cash when out, on the US market 1926-07-01 to 2015-12-31.
- Part B: on the Nasdaq-100 1986-01-02 to 2015-12-31: QQQ weekly 26 (cash), weekly 26 +vt15, hold +vt15, and hold for reference.

## Pass/fail numbers

Same gate as every run (`CHARTER.md` s1, ADR-0019): total return >= benchmark's AND max drawdown <= 0.75 x benchmark's, cost multiplier 1. Benchmark is the US market series (SPY stand-in) over the same dates.

- **Replicates** if the setting passes the gate here.
- **Does not replicate** if it fails. A setting that fails here should not go to the holdout.
- Also reported, not gated: Sharpe, after tax at 24%, results by decade, and a view where cash days earn the T-bill rate (`data/long/rf_daily.csv`).

## Known biases (written before the run)

- Cash earns 0% in the engine. T-bills paid about 3%/yr on average over 1926-2015 (Ken French RF). This biases **against** the trend rules, more so before 1990.
- The Nasdaq-100 series is price only (FRED); the benchmark includes dividends. Biases **against** part B, about 1%/yr recently, more in the 1980s-90s.
- Open = previous close (no intraday data), so fills happen at the signal-day close with no overnight gap. Biases **for** the trend rules, which exit after drops.
- The CRSP market includes small companies and is not SPY. Daily correlation with SPY over 2016-2024 is 0.99 (`data/long/us_market_daily.meta.json`).
- 1926-1952 includes Saturday sessions; loaded with `calendar: false` (no exchange calendar check).

## Data

- `data/long/us_market_daily.csv`: Ken French daily factors, Mkt-RF + RF, CRSP value-weighted market with dividends.
- `data/long/nasdaq100_daily.csv`: FRED NASDAQ100.
- `data/long/rf_daily.csv`: Ken French RF.
- Spec: `docs/checkins/2026-12-04l-grid.yaml` (part A). Part B is experiment 0016.

## Result

Filled in after the run. Leave empty before.

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04l-grid.yaml --experiment 0015 --out results/grid-0015.json`. Extra views: `results/analysis-long-history.json`.
- Window: 1926-07-01 to 2015-12-31 (tuning end set by the 2-year fence; no 2016+ data used).

| Setting | Return/yr | Market/yr | Max drawdown | Market drawdown | Ratio | Sharpe (market) | Time in market | Trades | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|---|---|
| SPY weekly 26 (on US market) | 9.5% | 9.7% | 45.0% | 84.1% | 0.535 | 0.85 (0.61) | 69% | 385 | fail (return) | 41.4% |

- Pass or fail: **Fail (does not replicate), narrowly.** Return 9.5%/yr vs 9.7%/yr; drawdown about half the market's.
- Reported views, not gated:
  - With T-bill interest on cash days: 10.2%/yr, which would beat the market. The 0% cash in the engine decides the result.
  - After tax at 24%: lower again (total 258,617% vs 403,199%).
  - By decade (return test and drawdown test both): passes 1920s, 1930s, 1940s, 1960s, 1970s; fails 1950s, 1980s, 1990s, 2000s, 2010s. All five decades since 1980 fail, mostly on return.
