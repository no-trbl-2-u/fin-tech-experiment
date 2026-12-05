# Experiment 0019: grids and backtests show each result at base and doubled costs

- id: 0019
- date written: 2026-12-04
- status: shakedown (a change to what the grid and the backtest script report; nothing was run on market data)
- attempt count so far: 154, unchanged. No rule was tried: the doubled run is a second reading of a combination already counted, not a new combination.

## What changed

Plan 14, chunk 14.4 (closes acceptance A2). Research: `research/pitch-sweep-2026-12-04/` (published edges often vanish once real costs are applied).

- `engine/grid.py` runs each combination a second time at twice that combination's own costs, against the same frictionless benchmark. Each entry of `results` gains `stressed` (`cost_multiplier` 2, `total_return`, `max_drawdown`, `benchmark_return`, `beats_return`), `fragile` (true when the combination beats the benchmark's return at its own costs and not at twice them, false when at both, null when it does not beat at its own costs) and `costs_used` (the costs after the combination's own multiplier). `meta` gains `cost_model` (1).
- `scripts/run_backtest.py` does the same for its one rule: `stressed`, `fragile`, `costs_used` (the costs file as loaded) and `cost_model` at the top of the result file. The second run's ledger is thrown away.
- The grid's `cost_multiplier` dial now calls `engine.broker.scale_costs` in place of its own loop.
- `engine/broker.py` gains `STRESS_MULTIPLIER = 2` and `stress_mark`, which the grid and the backtest script share. `scripts/forward_sim.py` is not edited and keeps its own `STRESS_MULTIPLIER`; a test keeps the two equal.
- Contracts: `docs/specs/grid.md` and `docs/specs/backtest-metrics.md`, "Doubled costs and the fragile mark"; `docs/specs/sim-broker.md`.

## The crypto-section change

The grid's old loop scaled `half_spread_bps`, `slippage_bps` and `commission_usd` at the top of the costs file and left the `crypto:` section alone. A crypto order is charged from that section only, so on a crypto symbol the dial changed nothing. `scale_costs` scales that section too (spread, slippage and both fees). From this chunk on, a crypto grid at a multiplier other than 1 gives a lower return than the same spec gave before. US equity combinations are scaled exactly as before.

Registered grids checked on 2026-12-04, each in the spec its experiment file names and in its result file (`dials.cost_multiplier` and every result's `combo`):

| Experiment | Spec | Symbols | Multipliers run |
|---|---|---|---|
| 0003 | `docs/checkins/2026-12-04-grid.yaml` | SPY | 1, 2, 4 |
| 0004 | `docs/checkins/2026-12-04b-grid.yaml` | SPY | 1, 2, 4 |
| 0005 | `docs/checkins/2026-12-04c-grid.yaml` | SPY | 1, 2, 4 |
| 0006 | `docs/checkins/2026-12-04d-grid.yaml` | SPY | 1, 2, 4 |
| 0008 | `docs/checkins/2026-12-04e-grid.yaml` | SPY | 1, 2, 4 |
| 0009 | `docs/checkins/2026-12-04f-grid.yaml` | QQQ, IWM | 1 |
| 0010 | `docs/checkins/2026-12-04g-grid.yaml` | QQQ, IWM | 1 |
| 0011 | `docs/checkins/2026-12-04h-grid.yaml` | SPY, QQQ (IEF when out) | 1 |
| 0012 | `docs/checkins/2026-12-04i-grid.yaml` | BTC/USD, ETH/USD | 1 |
| 0013 | `docs/checkins/2026-12-04j-grid.yaml` | SPY, QQQ (IEF when out) | 1 |
| 0014 | `docs/checkins/2026-12-04k-grid.yaml` | SPY, QQQ | 1 |
| 0015 | `docs/checkins/2026-12-04l-grid.yaml` | SPY | 1 |
| 0016 | `docs/checkins/2026-12-04m-grid.yaml` | QQQ | 1 |

0012 is the only grid with a crypto symbol, and it ran at 1 only. No registered grid ran a crypto symbol at a multiplier other than 1, so no registered number rests on the old behaviour. Experiments 0001, 0002, 0007 and 0017 are not grids.

## Why

A combination can beat the benchmark by less than a small error in the assumed costs. Slippage in `config/costs.yaml` is an assumption, not a measurement, so each result is shown against a second helping of it.

## What did not change

- No registered number moved. For the same spec, bars, limits and costs, every field the grid output and the backtest result had before is byte for byte the same: checked by `tests/test_grid.py` (`test_existing_fields_are_byte_for_byte_what_the_three_key_loop_gave`, `test_costs_variant_has_the_values_the_three_key_loop_wrote`) and `tests/test_run_backtest.py` (`test_doubled_run_leaves_every_older_field_and_the_ledger_as_they_were`), and by running the code as it was before this change and as it is now on made-up bars (four grids: dials of whole and fractional multipliers, no dial, bonds when out, weekly, TSMOM, vol target, Monte Carlo, kept curves, a crypto grid at 1; and two backtests) and comparing the outputs with the new keys taken out. All were the same; the backtest ledgers differed only in their timestamps.
- `attempt_count` and `grid_size` are unchanged for the same spec (`test_doubled_run_is_not_an_attempt_and_grid_size_is_unchanged`). The count above stays 154.
- `config/costs.yaml` is not edited. With no dial, or a dial of 1, the costs a combination uses are the file's numbers exactly.
- No file in `results/` or `docs/experiments/` was rewritten, and no registered grid or backtest was re-run. Files written before this change have no `stressed`, `fragile`, `costs_used` or `cost_model`: read that as "not known", never as "not fragile".
- `scripts/build_dashboard.py`, the check-in template, `scripts/loop_scorecard.py` and `scripts/forward_sim.py` are not changed and do not read the new keys.
- The gate, `best`, the Monte Carlo view and the kept curves come from the first run, as before.

## Data

Made-up bars in tests only, the last of them dated before 2024-12-03. No network, no broker call, no real bars, and nothing loaded the holdout (2024-12-03 to 2026-12-02). The doubled run gets the same bars as the first run, cut at the tuning end, and the same holdout check (`test_holdout_check_runs_on_the_doubled_run_too`).

## Result

Nothing to report as a result: no hypothesis was tested. From the next grid or backtest that is run, each result carries the doubled run and the mark. A grid takes about twice as long to run.
