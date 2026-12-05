# Experiment 0018: the forward simulation shows each rule at base and doubled costs

- id: 0018
- date written: 2026-12-04
- status: shakedown (a change to what the forward simulation reports; nothing was run on market data)
- attempt count so far: 154, unchanged. No rule was tried: the doubled run is a second reading of a rule already scored, not a new rule.

## What changed

Plan 14, chunk 14.3 (part of acceptance A2). Research: `research/pitch-sweep-2026-12-04/` (published edges often vanish once real costs are applied).

- `scripts/forward_sim.py` runs each rule a second time at twice the costs it was given, and SPY held a second time at those same doubled costs. Each entry of `results` gains `stressed` (`cost_multiplier` 2, `total_return`, `max_drawdown`, `benchmark_return`, `beats_return`) and `fragile`: true when the rule leads SPY's return at the base costs and not at the doubled ones, false when at both, null when it does not lead at the base costs.
- The forward file names the costs it used: `costs_used` (the costs file as loaded) and `cost_model` (1), at the top, just before `opens`.
- `engine/broker.py` gains `scale_costs(costs, multiplier)` and `COST_MODEL = 1`. `scale_costs` scales the spread, slippage and commission, and the crypto section's spread, slippage and both fees. The tax rate is not scaled.
- The daily loop's skill writes "fragile" beside a rule's forward result.
- Contracts: `docs/specs/loop-log.md`, "Cost sweep in the forward file"; `docs/specs/sim-broker.md`, "Scaled costs and the cost model version".

## Why

A rule that trades often can lead SPY by less than a small error in the assumed costs. Slippage in `config/costs.yaml` is an assumption, not a measurement, so the lead is shown against a second helping of it.

## What did not change

- No earlier number moved. For the same bars, limits and costs, every field the forward file had before is byte for byte the same: checked by `tests/test_forward_sim.py` (`test_the_sweep_adds_keys_and_every_field_that_existed_before_is_unchanged` and the older byte-for-byte tests), and by running the script as it was before this change and as it is now on three sets of made-up bars and comparing the files with the new keys taken out.
- `config/costs.yaml` is not edited. The base costs are the ones in that file.
- No file in `results/`, on `daily-sim` or in `docs/experiments/` was rewritten, and no registered grid or backtest was re-run. Files written before this change have no `stressed`, `fragile`, `costs_used` or `cost_model`: read that as "not known", never as "not fragile".
- The fixed baselines in the forward file are not run at doubled costs and are unchanged.
- `engine/grid.py` and `scripts/run_backtest.py` are untouched. The grid's `cost_multiplier` dial still uses its own loop, which does not scale the crypto section; moving it to `scale_costs` is chunk 14.4, which records what that changes.
- The scorecard (`scripts/loop_scorecard.py`) is not changed and does not read the new keys.

## Data

Made-up bars in tests only. No network, no broker call, no real bars, and nothing loaded the holdout (2024-12-03 to 2026-12-02).

## Result

Nothing to report as a result: no hypothesis was tested. From the next run of the daily simulation, each forward file carries the doubled run and the mark. With few forward days the mark is mostly noise, like every other forward number.
