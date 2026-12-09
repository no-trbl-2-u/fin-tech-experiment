# Fix 24.23: a trend backtest records its look-back; the registry refuses a tuning line past 2024-12-02

What changed: `scripts/run_backtest.py` writes `months` for a trend run, which `trials.from_backtest`
already read; `trials.append` refuses a grid, backtest or loop line it would write whose window ends after
2024-12-02. A forward line, a line already stored and reading a file are not checked.

Why: audit findings S4-E and S4-J. Trend 6 and trend 10 months were one registry key, and a tuning line
could be recorded on sealed-holdout dates.

Result: tests in `tests/test_trials.py` and `tests/test_run_backtest.py` (A44, A45). Note: the repo's
`results/0001-buyhold.json` and `results/0002-trend.json` (shakedown) end 2026-12-02; a registry that does not
already hold them would now refuse them through `loop_decision --results-dir`.
