# Experiment 0003: SPY trend-rule grid on the tuning window

- id: 0003
- date written: 2026-12-04 (before the run)
- status: counts (set by the owner, 2026-12-04, round 4 follow-up)
- grid size: 21
- attempt count so far: 23 (0001 and 0002, plus these 21 combinations)

## Hypothesis

On SPY over the tuning window, at least one trend-rule setting (moving average of 3, 4, 6, 8, 10 or 12 months) meets the gate at cost multiplier 1.

## Metric

For each combination, over the same dates: total return and max drawdown of the strategy (after costs in `config/costs.yaml`, times the cost multiplier) and of SPY buy-and-hold (frictionless). Pre-tax for the gate; after-tax shown for reports only (ADR-0025).

## Pass/fail numbers

From `CHARTER.md` section 1 and ADR-0019: a combination meets the gate if total return >= SPY's total return AND max drawdown <= 0.75 x SPY's max drawdown.

- The hypothesis passes if any trend combination with cost multiplier 1 meets the gate.
- It fails if none does.
- Even a pass is tuning-window only. Advancing needs the owner to pick one finalist, a QuantConnect re-run (ADR-0026), then the holdout, used once.

## Data window

- Data file and source: `data/verified/spy_daily.csv`, SPY 1Day, Alpaca SIP, adjustment "all". Spot-checked 25 of 25 bars on 2026-12-04; full mechanical compare pending (workflow `verify-data`). If that compare finds differences, this result is void and the grid is re-run as a new entry (21 more attempts).
- Tuning window: 2016-01-04 to 2024-12-02.
- Holdout window (used once, at the end): 2024-12-03 to 2026-12-02.
- **Disclosure:** shakedowns 0001 (buy-and-hold) and 0002 (10-month trend) ran on 2016-01-04 to 2026-12-02, so the holdout years were seen for those two settings. A 10-month finalist would face a holdout that is not fully unseen.
- Limits: `config/limits.yaml` (ADR-0017, ADR-0027; SPY exempt from the 25% position cap). Costs: `config/costs.yaml` (half-spread measured 2026-12-04; slippage an assumption). Capital $2,000.
- Spec: `docs/checkins/2026-12-04-grid.yaml`.

## Result

Filled in after the run. Leave empty before.

- Date run: 2026-12-04
- Command: `python3 scripts/run_grid.py --spec docs/checkins/2026-12-04-grid.yaml --experiment 0003 --out results/grid-0003.json`
- Numbers (cost multiplier 1, tuning window 2016-01-04 to 2024-12-02; SPY benchmark: return 245.67%, max drawdown 33.79%):

| Setting | Return | Max drawdown | Drawdown ratio | Refused orders |
|---|---|---|---|---|
| Buy and hold | 244.21% | 33.74% | 0.998 | 0 |
| Trend 3 months | 237.95% | 33.65% | 0.996 | 15 |
| Trend 4 | 233.97% | 33.65% | 0.996 | 13 |
| Trend 6 | 228.41% | 33.66% | 0.996 | 8 |
| Trend 8 | 216.39% | 33.65% | 0.996 | 6 |
| Trend 10 | 221.49% | 33.65% | 0.996 | 8 |
| Trend 12 | 111.60% | 24.38% | 0.721 | 6 |

- Pass or fail: **Fail.** No trend setting met the gate (none matched SPY's return; only trend 12 met the drawdown test).
- Notes:
  - **Confounded by a limit.** `max_order_usd` was a fixed $2,000 (ADR-0027, Proposed) and the governor applies it to sells. Once the position grew past $2,000, every full exit was refused, for example the sell signal of 2020-02-28. Diagnostic on trend 10, cost x1 (same combination, not a new attempt): 8 refusals, all "order notional exceeds max_order_usd", all sells. So these numbers mostly measure the limit, not the trend rule.
  - Recorded as it ran. A re-run with a corrected limit is a new entry with its own attempts.
  - After-tax return (24% dial) differs from pre-tax by under 0.2 points for every setting: few sells went through.
  - Holdout untouched (tuning end 2024-12-02).
