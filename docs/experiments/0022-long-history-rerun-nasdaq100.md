# Experiment 0022: 0016 re-run on one price basis with cash at the T-bill rate (QQQ settings on the Nasdaq-100, 1987-2015)

- id: 0022
- date written: 2026-12-06 (before the run)
- status: shakedown (as 0016; only the owner decides `counts`)
- grid size: 4
- attempt count so far: 159 (155 after 0021, plus these 4). Check-in 3: 22 of 50.
- re-runs: 0016 (plan/18 chunk 18.11, acceptance A11). 0016 and its result file stay as they are.

## Hypothesis

The QQQ settings that looked best on 2016-2024 keep their edge on the Nasdaq-100 before 2016 once both legs are on one price basis and cash earns the T-bill rate. No parameter is changed.

Settings: QQQ hold (reference), QQQ weekly 26 (cash), weekly 26 +vt15, hold +vt15.

## What changed from 0016

- **Basis.** 0016 compared the Nasdaq-100 price index (no dividends) with the CRSP total-return market. Here both legs are price only: the benchmark is the S&P 500 price index (`data/long/sp500_price_daily.csv`, Yahoo ^GSPC, fetched 2026-12-06 with the owner's approval). The plan's default is total return on both legs; no free daily total-return Nasdaq-100 series reaches 1986 (the Nasdaq-100 Total Return index starts in 1999), so the default's fallback, price only on both, is taken. The benchmark is now the S&P 500 (SPY's index), not the whole CRSP market.
- **Cash** earns the 1-month T-bill rate (`data/long/rf_daily.csv`) in the engine, on every day it is held.
- **Warmup.** The window starts 1987-01-02. The Nasdaq-100 file starts 1986-01-02; its first year is read by the rules (26-week trend, 21-day volatility), never scored. 0016 started on the first bar and its trend rules sat in cash for about 26 weeks while the benchmark was invested.
- **Gate** has a third limb since 0016 ran (ADR-0035): CVaR95 at most 0.75x the benchmark's. The two old limbs are also reported.

## Pass/fail numbers

Same gate as every grid (`CHARTER.md` s1, ADR-0019, ADR-0035): total return >= benchmark's AND max drawdown <= 0.75x benchmark's AND CVaR95 <= 0.75x benchmark's, cost multiplier 1. Benchmark: the S&P 500 price index, buy and hold over the same dates, no costs.

- **Replicates** if the setting passes the gate here; **does not replicate** if it fails.
- Also reported, not gated: Sharpe, after tax at 24%, the doubled-cost run (the gap-cost sensitivity), and a view against the old total-return CRSP benchmark with the same cash, so the effect of each change can be read (a view, not an attempt).

## Known biases (written before the run)

- **Price only on both legs.** Neither leg earns dividends, but cash earns T-bill interest. The S&P 500 paid more dividends than the Nasdaq-100 (about 2.3%/yr against roughly 1%/yr or less, 1987-2015), so the price-only benchmark is understated by more than the strategy's asset. Biases **for** every QQQ setting against the benchmark, by about 1 to 2 points a year; the hold settings most. The trend and vol-target settings also gain from cash at the full T-bill rate while the invested part earns no dividends: biases **for** the timing settings against QQQ hold.
- Open = previous close (no intraday data), so fills happen at the signal-day close with no overnight gap. Biases **for** the trend rules. Sensitivity: the doubled-cost run.
- T-bill interest is credited with no fee: small bias **for** the timing settings.
- The Nasdaq-100 index is not QQQ (no fund fee, QQQ started 1999).

## Data

- `data/long/nasdaq100_daily.csv`: FRED NASDAQ100, price only (strategy asset).
- `data/long/sp500_price_daily.csv`: S&P 500 price index, Yahoo ^GSPC, 1985-01-02 to 2015-12-31 (benchmark). Nothing after 2015-12-31 fetched or stored; meta in `data/long/sp500_price_daily.meta.json`.
- `data/long/rf_daily.csv`: Ken French RF (cash).
- Spec: `docs/checkins/2026-12-06b-grid.yaml`. Window 1987-01-02 to 2015-12-31.

## Result

Filled in after the run. Leave empty before.
