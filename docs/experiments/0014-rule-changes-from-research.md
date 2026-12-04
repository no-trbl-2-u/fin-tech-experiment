# Experiment 0014: three rule changes from published research

- id: 0014
- date written: 2026-12-04 (before the run)
- status: shakedown (only the owner decides `counts`)
- grid size: 6 (3 rules x SPY, QQQ)
- attempt count so far: 149 (143 before, plus these 6). Check-in 3: 12 of 50.

## Hypothesis

One of three published rules, with the paper's own parameters and no tuning, meets the gate on SPY or QQQ:

1. Volatility-targeted holding: hold, scaled by min(1, 15% / realised 21-day vol), rounded down to 25% steps, re-sized weekly. Source: Moreira & Muir (2017), "Volatility-Managed Portfolios", Journal of Finance 72(4).
2. Time-series momentum: hold when the 12-month return is positive, else cash, checked monthly. Source: Moskowitz, Ooi & Pedersen (2012), "Time Series Momentum", Journal of Financial Economics 104(2).
3. Weekly 26 trend (0010 setting) with the same volatility scaling as rule 1.

## Pass/fail numbers

- Gate (`CHARTER.md` s1, ADR-0019): total return >= SPY's AND max drawdown <= 0.75 x SPY's, cost multiplier 1.
- Holdout candidate only if it also passes after tax at 24% (return after tax >= SPY's 245.67%, SPY untaxed as held).
- Sharpe (daily, annualised, rf 0) reported, not gated.
- QQQ hindsight disclosure as 0010: QQQ was picked after seeing its 2016-2024 run.

## Data window

2016-01-04 to 2024-12-02 (tuning window). Holdout untouched. Spec `docs/checkins/2026-12-04k-grid.yaml`.

## Result

Filled in after the run. Leave empty before.

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04k-grid.yaml --experiment 0014 --out results/grid-0014.json`
- Numbers (cost multiplier 1; SPY: return 245.67%, max drawdown 33.79%, Sharpe 0.88). Sharpe from the daily curve via `scripts/analyze_checkin.py` `rerun` (returns checked equal to the stored result):

| Setting | Return | Max drawdown | Ratio | After tax (24%) | Sharpe | Time in market | Trades | Refusals | Gate | MC gate pass |
|---|---|---|---|---|---|---|---|---|---|---|
| SPY hold +vt15 | 183.22% | 19.23% | 0.569 | 153.29% | 1.07 | 98% | 67 | 2 | fail (return) | 12.4% |
| SPY tsmom 12 | 121.96% | 33.79% | 1.000 | 109.97% | 0.68 | 75% | 7 | 0 | fail | 0.6% |
| SPY weekly 26 +vt15 | 136.40% | 14.15% | 0.419 | 113.80% | 1.04 | 76% | 56 | 2 | fail (return) | 10.3% |
| QQQ hold +vt15 | 221.21% | 17.89% | 0.529 | 173.18% | 1.09 | 98% | 116 | 1 | fail (return) | 32.0% |
| QQQ tsmom 12 | 274.96% | 28.36% | 0.839 | 243.11% | 0.88 | 76% | 5 | 0 | fail (drawdown) | 5.3% |
| QQQ weekly 26 +vt15 | 189.45% | 13.38% | 0.396 | 147.43% | 1.09 | 77% | 111 | 1 | fail (return) | 27.8% |

- Pass or fail: **Fail.** No setting met both tests.
- Notes:
  - Volatility scaling did what the paper says: higher Sharpe (1.04-1.09 vs SPY 0.88) and drawdowns cut to 13-19%. It cannot meet the return test because it never holds more than 100% (no borrowing) and holds less in calm-to-choppy weeks.
  - TSMOM 12 on SPY sold late and bought late around 2020 and 2022; worst of the six.
  - The 6 refusals are the 100% position cap (ADR-0029 exemption cap) refusing a weekly top-up to 100% when the estimated price made the order a fraction over equity. The account stayed at its previous weight for that week. Not fixed here: changing sizing after seeing results would be tuning. Effect is small and lowers return.
  - Attempt count now 149 (check-in 3: 12 of 50).
