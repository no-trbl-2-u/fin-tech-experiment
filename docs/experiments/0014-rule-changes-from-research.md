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
