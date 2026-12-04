# Experiment 0016: best QQQ settings, unchanged, on the Nasdaq-100 before 2016 (part B of 0015)

- id: 0016
- date written: 2026-12-04 (before the run)
- status: shakedown (only the owner decides `counts`)
- grid size: 4 (part B; part A is 0015)
- attempt count so far: 154 (150 after 0015, plus these 4). Check-in 3: 17 of 50.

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
- Spec: `docs/checkins/2026-12-04m-grid.yaml`. Same hypothesis, gate and biases as 0015; written at the same time.

- Data note added before the run: 3 NYSE-holiday rows with stale values dropped from `data/long/nasdaq100_daily.csv` (see its meta); the runner refused the spec because the benchmark has no bar on those dates.

## Result

Filled in after the run. Leave empty before.

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04m-grid.yaml --experiment 0016 --out results/grid-0016.json`. Extra views: `results/analysis-long-history.json`.
- Window: 1986-01-02 to 2015-12-31. Benchmark: US market (SPY stand-in), 10.2%/yr, max drawdown 54.6%, Sharpe 0.63.

| Setting | Return/yr | Max drawdown | Ratio | After tax total | Sharpe | Time in market | Trades | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|---|
| QQQ hold (reference) | 12.6% | 82.9% | 1.519 | 3,382% | 0.57 | 100% | 1 | fail (drawdown) | 0.0% |
| QQQ weekly 26 | 9.4% | 58.4% | 1.071 | 1,066% | 0.59 | 69% | 131 | fail (both) | 8.6% |
| QQQ weekly 26 +vt15 | 6.6% | 23.8% | 0.436 | 439% | 0.64 | 69% | 345 | fail (return) | 8.8% |
| QQQ hold +vt15 | 10.4% | 31.7% | 0.581 | 1,411% | 0.83 | 97% | 346 | **pass** | 38.0% |

(Benchmark total 1,762%.)

- Pass or fail: **QQQ weekly 26, the only 2016-2024 gate pass, does not replicate**: it lost 58% in 2000-2002, more than the market's 55%. **QQQ hold +vt15 passes** here, but failed the 2016-2024 gate on return (0014), and fails after tax here (1,411% vs 1,762%).
- Biases written before the run (price-only Nasdaq-100, 0% cash) both work against these settings. Fills at prior close work for them.
- With T-bill interest on cash days: QQQ weekly 26 10.7%/yr, weekly 26 +vt15 7.8%/yr, hold +vt15 10.6%/yr.
- Attempt count now 154 (check-in 3: 17 of 50).
