# Spec: backtest loop and metrics

Code: `engine/backtest.py`, `engine/metrics.py`, `scripts/run_backtest.py`. Status: draft.

## Loop (`run(strategy, bars, broker, ledger, start, end)`)

Per session D: begin D (open is the fill price) -> submit orders decided at the previous close -> mark close -> record equity -> at D's close the strategy sees `gate.visible(close of D)` only and returns weights. Changed weights are logged as a `decision` and become orders for the next session. Orders pending after the last session are dropped and noted. Refused orders are not retried. Returns a list of `EquityPoint(date, equity)`.

## Metrics

Total return, CAGR (calendar days / 365.25), max drawdown (positive fraction, peak to trough), volatility (sample sd of daily returns x sqrt(252); sqrt(365) for crypto runs, which have a bar every calendar day). `compare` needs identical dates and returns strategy, benchmark and differences. It does not judge pass or fail: ADR-0007 leaves "about equal" and "clearly smaller" to the charter. The benchmark is a frictionless buy and hold of the same CSV's closes, so the strategy's costs and its first-day lag are the only differences. Metrics are before tax; the tax estimate is reported beside them. `quantstats` is not used.

## CLI

`scripts/run_backtest.py --csv --strategy buyhold|trend --start --end --out results/<name>.json [--experiment NNNN]`. With `--experiment`, the file `docs/experiments/NNNN-*.md` must exist with status `shakedown` or `counts`, else exit code 2 and nothing is written. Without it the run prints UNREGISTERED. Never overwrites existing results. An `--end` after 2024-12-02 is refused (exit 2, nothing written), and the bars are read through `engine.data.load_tuning_bars`, which returns none after that date (ADR-0039; `docs/specs/data-clock-gate.md`, "Sealed holdout"). Writes `<name>.json` and `<name>.ledger.jsonl`. Limits come from `config/limits.yaml` unless `--limits` is given: under the placeholder limits (10% position cap, $200 order cap) a full-weight order is refused, and the output says so.

## Doubled costs and the fragile mark

Chunk 14.4 of plan 14, closes acceptance A2. `scripts/run_backtest.py` runs the same rule a second time, on the same bars, window, limits and sizing, at 2 times the costs it loaded (`engine.broker.scale_costs`, `STRESS_MULTIPLIER`). The second run's ledger is written to a temporary folder and thrown away: `<name>.ledger.jsonl` holds the first run only. The result file gains four top-level keys; every key it had before is byte for byte what it was for the same inputs.

| Key | Meaning |
|---|---|
| `stressed` | An object: `cost_multiplier` (the integer `2`), `total_return` and `max_drawdown` of the second run, `benchmark_return` (the same frictionless buy and hold as `metrics.benchmark.total_return`; it pays no costs, so it is the same number) and `beats_return` (`total_return >= benchmark_return`; a tie counts as a beat). The same shape as the forward file's (`docs/specs/loop-log.md`, "Cost sweep in the forward file"). |
| `fragile` | `true` when the rule's total return is at least the benchmark's at the base costs and not at the doubled ones. `false` when at both. `null` when it is behind at the base costs. |
| `costs_used` | The costs file as loaded: the whole mapping, the `crypto:` section and the tax rate included. `costs_file` still gives the path. |
| `cost_model` | `engine.broker.COST_MODEL` (1): how the costs were applied (`docs/specs/sim-broker.md`). |

- The script prints one more line under the table: `at 2x costs: total return ... vs benchmark ...`, ending in `FRAGILE` when the mark is true.
- `fragile` is about return only. It is information: the script still judges nothing.
- Costs that cannot be used at twice their size (a crypto fee over 10,000 bps) stop the run with `BrokerError` before any file is written.
- A result file from before this chunk (`results/0001-buyhold.json`, `results/0002-trend.json`) has none of the four keys. Read that as "not known", never as "not fragile". No file in `results/` was rewritten.
- The second run is not an attempt: it is a second reading of the same rule on the same window.

## Not covered

Intraday runs, multiple assets, checking the run window against the registered one.

## Tests that prove it

- `tests/test_backtest.py`: fill at second session's open, equity tracks holdings, window respected, trend timing, gate-only visibility, month-end flag, governor refusals logged with no trade, costs reduce equity, pending orders dropped and noted.
- `tests/test_metrics.py`: max drawdown on a hand-computed series, return/CAGR/volatility by hand, bad curves rejected, identical-date rule, benchmark scaling.
- `tests/test_run_backtest.py`: refuses unknown or template experiment, writes nothing; runs when registered; unregistered label; no overwrite; refusals reported. Doubled costs: `test_result_has_the_doubled_run_the_costs_used_and_the_cost_model`, `test_doubled_run_leaves_every_older_field_and_the_ledger_as_they_were`, `test_fragile_is_true_when_the_lead_is_smaller_than_the_doubled_costs`, `test_fragile_is_false_when_the_rule_leads_at_both_cost_levels`, `test_fragile_is_null_when_the_rule_is_behind_at_the_base_costs`, `test_costs_that_cannot_be_doubled_stop_the_run_before_anything_is_written`.
