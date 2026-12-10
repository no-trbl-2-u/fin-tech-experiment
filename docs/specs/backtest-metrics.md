# Spec: backtest loop and metrics

Code: `engine/backtest.py`, `engine/metrics.py`, `scripts/run_backtest.py`. Status: draft.

## Loop (`run(strategy, bars, broker, ledger, start, end)`)

Per session D: begin D (open is the fill price) -> submit orders decided at the previous close -> mark close -> record equity -> at D's close the strategy sees `gate.visible(close of D)` only and returns weights. Changed weights are logged as a `decision` and become orders for the next session. Orders pending after the last session are dropped and noted. Refused orders are not retried. A buy the cash cannot pay at the open is not refused first: a fractional buy short of cash at the open is filled for the cash (equity and crypto) and refused only when nothing is affordable (26.11, `docs/specs/sim-broker.md`); a whole-share buy is cut to whole shares by the runner, and an option buy is refused. Returns a list of `EquityPoint(date, equity)`.

`run_multi(strategy, feeds, broker, ledger, start, end)` is the same loop over several symbols (the first is the clock). Before any order it refuses (`DataError`, naming the symbol, the date and both `known_at` values) a session whose bars do not all share one `known_at` (27.12, D109): sizing at a close reads each symbol's latest visible bar, and a feed known later than the first would be sized on a close not yet seen. Every caller today uses one clock, so no run changes; marking a later feed at its last visible close is not built.

## Metrics

Total return, CAGR (calendar days / 365.25), max drawdown (positive fraction, peak to trough), volatility (sample sd of daily returns x sqrt(252); sqrt(365) for crypto runs, which have a bar every calendar day). `compare` needs identical dates and returns strategy, benchmark and differences. It does not judge pass or fail: ADR-0007 leaves "about equal" and "clearly smaller" to the charter. The benchmark is a frictionless buy and hold of the same CSV's closes, so the strategy's costs and its first-day lag are the only differences. Metrics are before tax; the tax estimate is reported beside them. `quantstats` is not used.

## Sharpe ratio (26.25, D85; CR-F)

Written from the code; no number moves. The Sharpe ratio is the mean of the daily returns over their sample standard deviation, times the square root of the periods a year (252 in the generator's ranking metric), with no risk-free rate taken off. The returns are the simple returns of the net-of-cost equity curve, one per point (`engine/generator.py`, `sharpe`; a curve with no spread has none, `None`). Written with `compute`'s volatility (the sample sd of the same returns times the square root of the periods a year) it is the mean return times the periods a year, over that volatility. `engine/overfit.py` has its own per-period Sharpe (`sharpe(r, ann)`, the same ratio times the square root of `ann`, 1 by default), which the Deflated Sharpe works on. `docs/specs/loop-log.md` ("Scoring and ranking") ranks by the ratio defined here. Test: `tests/test_spec_readings.py::test_a46_the_generators_sharpe_is_the_mean_over_the_sd_times_root_periods_from_the_metrics_volatility`.

## Loss basket (ADR-0035; plan spec 18, chunk 18.3)

`engine/metrics.py`. Six figures of one equity curve, from its per-point (daily) returns; losses are positive numbers:

| Key | Meaning |
|---|---|
| `cvar95` | CVaR95: the mean of the worst 5% of daily returns, as a loss. k = ceil(5% of the days), at least 1. |
| `cvar95_21d` | Rolling 21-day CVaR95: the same on overlapping 21-session returns. `null` with 21 points or fewer. |
| `ulcer` | Ulcer index: square root of the mean squared drawdown from the running peak, as a fraction. |
| `worst_21d` | The lowest 21-session return (a return: -0.12 is a 12% fall). `null` with 21 points or fewer. |
| `time_under_water` | The longest run of points below the running peak, in sessions. |
| `calmar` | CAGR (calendar days, as `compute`) over max drawdown; `null` with no drawdown. |

- `basket_report(strategy, benchmark, n=200, block=21, seed=0)` gives both baskets over identical dates, `ratio_to_benchmark` (CVaR95, 21-day CVaR95, Ulcer), and `intervals`: a 90% block-bootstrap interval of each figure (circular blocks of 21 consecutive daily returns: a start on any day, wrapping to the first, drawn by `random.Random(seed)`, so every day is drawn equally often; rebuilt to the same length; Calmar in a redrawn curve uses days / 252, or 365 for crypto). `bootstrap` names n, block, seed and level.
- `basket_ranks(baskets)`: the mean rank of each basket over the six figures, 1 = best, ties share the lower rank, a `null` figure ranks last.
- Reported only. The one gated figure is CVaR95, in the grid verdict (`docs/specs/grid.md`).
- `scripts/run_backtest.py` adds `loss_basket` (the `basket_report` of the run against its benchmark) and prints one line, `loss spikes: CVaR95 ...`. A result file from before 18.3 has no `loss_basket`: read that as not known.

## Pins (plan spec 18, chunk 18.9)

`engine/provenance.py`. Every result file `scripts/run_backtest.py` writes since 18.9 carries four top-level keys (added, never renamed): `engine_commit` (`git rev-parse HEAD` of the checkout, or `"unknown"`), `engine_dirty` (true when `git status` lists a change under `engine/` or `scripts/`, so the code that ran is not exactly that commit; null when unknown), `limits_version` (`"sha256:<hex>"` of the limits file's bytes; `config/limits.yaml` has no version field) and `data_sha256` (path as given to the run -> sha256 of each CSV it read). A file written before 18.9 has none of them: read that as not known. No result file in `results/` was rewritten.

## CLI

`scripts/run_backtest.py --csv --strategy buyhold|trend --start --end --out results/<name>.json [--experiment NNNN]`. With `--experiment`, the file `docs/experiments/NNNN-*.md` must exist with status `shakedown` or `counts`, else exit code 2 and nothing is written. Without it the run prints UNREGISTERED. Never overwrites existing results. An `--end` after 2024-12-02 is refused (exit 2, nothing written), and the bars are read through `engine.data.load_tuning_bars`, which returns none after that date (ADR-0039; `docs/specs/data-clock-gate.md`, "Sealed holdout"). Writes `<name>.json` and `<name>.ledger.jsonl`. Limits come from `config/limits.yaml` unless `--limits` is given: under the placeholder limits (10% position cap, $200 order cap) a full-weight order is refused, and the output says so.

## Doubled costs and the fragile mark

Chunk 14.4 of plan 14, closes acceptance A2. `scripts/run_backtest.py` runs the same rule a second time, on the same bars, window, limits and sizing, at 2 times the costs it loaded (`engine.broker.scale_costs`, `STRESS_MULTIPLIER`). The second run's ledger is written to a temporary folder and thrown away: `<name>.ledger.jsonl` holds the first run only. The result file gains four top-level keys; every key it had before is byte for byte what it was for the same inputs.

| Key | Meaning |
|---|---|
| `stressed` | An object: `cost_multiplier` (the integer `2`), `total_return` and `max_drawdown` of the second run, `benchmark_return` (the same frictionless buy and hold as `metrics.benchmark.total_return`; it pays no costs, so it is the same number) and `beats_return` (`total_return >= benchmark_return`; a tie counts as a beat). The same shape as the forward file's (`docs/specs/loop-log.md`, "Cost sweep in the forward file"). |
| `fragile` | `true` when the rule's total return is at least the benchmark's at the base costs and not at the doubled ones. `false` when at both. `null` when it is behind at the base costs. |
| `costs_used` | The costs file as loaded: the whole mapping, the `crypto:` section and the tax rate included. `costs_file` still gives the path. |
| `cost_model` | `engine.broker.COST_MODEL` (2 since chunk 33.3; 1 before): how the costs were applied (`docs/specs/sim-broker.md`). |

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
- `tests/test_replay_stored.py` (plan/26 chunk 26.2): re-runs three stored rows (SPY buy and hold and SPY trend 10 from 0006, QQQ hold with vol target 0.2 from 0026) on their tuning windows and compares every stored metric to 1e-9. A change that moves one must list it in `tests/golden/moved.json` with the old and new figure and the `docs/experiments/` file that says why; an entry for a figure that did not move fails too.
