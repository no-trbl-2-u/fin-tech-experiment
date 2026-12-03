# Spec: backtest loop and metrics

Code: `engine/backtest.py`, `engine/metrics.py`, `scripts/run_backtest.py`. Status: draft.

## Loop (`run(strategy, bars, broker, ledger, start, end)`)

Per session D: begin D (open is the fill price) -> submit orders decided at the previous close -> mark close -> record equity -> at D's close the strategy sees `gate.visible(close of D)` only and returns weights. Changed weights are logged as a `decision` and become orders for the next session. Orders pending after the last session are dropped and noted. Refused orders are not retried. Returns a list of `EquityPoint(date, equity)`.

## Metrics

Total return, CAGR (calendar days / 365.25), max drawdown (positive fraction, peak to trough), volatility (sample sd of daily returns x sqrt(252); sqrt(365) for crypto runs, which have a bar every calendar day). `compare` needs identical dates and returns strategy, benchmark and differences. It does not judge pass or fail: ADR-0007 leaves "about equal" and "clearly smaller" to the charter. The benchmark is a frictionless buy and hold of the same CSV's closes, so the strategy's costs and its first-day lag are the only differences. Metrics are before tax; the tax estimate is reported beside them. `quantstats` is not used.

## CLI

`scripts/run_backtest.py --csv --strategy buyhold|trend --start --end --out results/<name>.json [--experiment NNNN]`. With `--experiment`, the file `docs/experiments/NNNN-*.md` must exist with status `shakedown` or `counts`, else exit code 2 and nothing is written. Without it the run prints UNREGISTERED. Never overwrites existing results. Writes `<name>.json` and `<name>.ledger.jsonl`. Limits come from `config/limits.yaml` unless `--limits` is given: under the placeholder limits (10% position cap, $200 order cap) a full-weight order is refused, and the output says so.

## Not covered

Intraday runs, multiple assets, holdout enforcement (the entry records the windows; the script does not split data), checking the run window against the registered one.

## Tests that prove it

- `tests/test_backtest.py`: fill at second session's open, equity tracks holdings, window respected, trend timing, gate-only visibility, month-end flag, governor refusals logged with no trade, costs reduce equity, pending orders dropped and noted.
- `tests/test_metrics.py`: max drawdown on a hand-computed series, return/CAGR/volatility by hand, bad curves rejected, identical-date rule, benchmark scaling.
- `tests/test_run_backtest.py`: refuses unknown or template experiment, writes nothing; runs when registered; unregistered label; no overwrite; refusals reported.
