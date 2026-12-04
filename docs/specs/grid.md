# Spec: check-in simulation grid (ADR-0020)

Code: `engine/grid.py`, `scripts/run_grid.py`. Tests: `tests/test_grid.py`. Spec format: `docs/checkins/README.md`.

- Runs every combination of strategy x dial values on the TUNING window only. tuning_end = last bar on or before (window.end minus holdout_years). Bars after it are removed before any strategy sees them and each curve is re-checked (HoldoutError). holdout_years < 2 is refused (ADR-0019).
- Each combination is one attempt (ADR-0011). attempt_count = number of results = the "grid size: N" in the registered experiment file. Mismatch or missing = refusal.
- Per combination, a limits file and a costs file variant are written to a temp dir; `config/limits.yaml` is never modified. Dials: `max_position_pct`, `daily_loss_stop_pct` (removes `daily_loss_stop_usd`), `risk_per_trade_pct`, `cost_multiplier` (scales half_spread_bps, slippage_bps, commission_usd).
- Metrics: total return, CAGR, max drawdown, benchmark (SPY, frictionless, same dates), dd_ratio = strategy / benchmark drawdown (null if benchmark never fell), return_diff, shortfall = max(0, benchmark return - strategy return), trades (fills), refusals.
- Gate (ADR-0019): pass iff total return >= benchmark AND dd_ratio <= 0.75. Every verdict is labelled "tuning-window only, not a pass". Return is total return over the window, not per year.
- Best = max by (gate_pass, total_return). It is a pointer for the check-in, not a selection.
- Memory: bars loaded once; one combination at a time; curves and ledgers discarded.
- Limit: refusals under the real limits (for example max_order_usd) can leave a combination in cash; check `refusals`.
- Tax (ADR-0025): each result also carries `realised_pnl`, `start_equity`, `end_equity` and `after_tax_total_return` at the default rate from `config/costs.yaml`. The output's `tax_dial` gives default, range 0–0.5 and the formula `(end_equity - rate * max(0, realised_pnl)) / start_equity - 1`, so the dashboard recomputes it for any rate. Net realised gains only; open positions untaxed (benchmark included); losses give no credit. Reports only: the gate stays pre-tax.

## Weekly signals and Monte Carlo view (ADR-0028)

- `strategies` also takes `{name: trend_weekly, weeks: [..]}`: the trend rule on completed ISO-week closes. Dashboard label `trendw<N>`. The week-end flag is lookahead-free: in backtests it comes from the next bar's ISO week; in paper runs from the run time.
- Optional top-level `montecarlo: {n, block, seed}` (defaults 1000, 21, 0) adds a `montecarlo` block to each result: a seeded, paired block-bootstrap of the tuning-window strategy and benchmark curves (`engine/montecarlo.py`). It reports how often the gate would still pass if the same daily returns came in another order. It is a dashboard view only, never a gate, and never sees the holdout.

## Bonds when out and crypto (ADR-0028)

- A trend entry may add `out: <symbol>` (e.g. `{name: trend, months: [6], out: IEF}`): when the rule says cash, the strategy holds that symbol instead (`engine.strategies.Rotate`, run by `engine.backtest.run_multi`). The out symbol needs a `csv` entry, the same asset class, and a bar on every session of the main symbol. Dashboard label `trend6>IEF`.
- A symbol with `/` (e.g. `BTC/USD`) is loaded and traded as crypto. Crypto trades every day; its curve is compared with SPY on SPY's session dates only.
