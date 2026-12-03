# Spec: control strategies and order runner

Code: `engine/strategies.py`. Status: draft. These are the two controls (ROADMAP build order step 5), not a chosen strategy.

## What it does

- A strategy has `target_weights(bars, ctx) -> {symbol: weight}`. `bars` is what the clock gate showed. `ctx.is_month_end` says the latest visible bar is the last session of its month (calendar knowledge from the runner).
- `BuyAndHold(symbol)`: weight 1.0.
- `TrendSMA(symbol, months=10)` (Faber rule): at a month-end close, hold (1.0) if the close is strictly above the average of the last `months` month-end closes (itself included), else cash (0.0). Fewer than `months` completed month-ends means cash. The signal is read from the last completed month-end, so it changes only at month-ends and the trade happens at the next session's open. A month still running does not count. Month-end = the last bar of the calendar month in the data (a missing final session uses the last available bar).
- `weights_to_orders` turns weights into whole-share orders (sells first), sized from last close x 1.005 so a small gap up does not overspend cash. Weights must be in [0, 1] and sum to at most 1: no shorts, no leverage.
- The backtest trades only when the target weights change, not to rebalance drift.

## Not covered

Multiple symbols per strategy, fractional shares, signal-day trading, any tuning (every parameter change is a new experiment entry, ADR-0011).

## Tests that prove it (`tests/test_strategies.py`, `tests/test_backtest.py`)

- Trend: hold above SMA, cash below, cash at equality, cash until enough month-ends, uses month-end closes and not mid-month closes, a running month does not move the signal, ignores other symbols, validates `months`.
- `test_trend_buys_next_open_after_third_month_end_and_only_after_month_ends`.
- Runner: whole shares, sells first, rejects leverage, shorts, NaN.
