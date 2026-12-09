# fix 24.15: trend, momentum and vol-target rules

What changed: `TrendSMA` and `TSMOM` (`engine/strategies.py`) hold cash when a calendar month inside their look-back has no bar; the look-back is counted in calendar months, not by place in the list. `VolTarget` takes `periods` (default 252) and `periods_per_year(symbol)` gives 365 for a pair; `engine/paper_rules.py`, `engine/grid.py` and `engine/baselines.py` pass it. A look-back of equal closes gives weight 0, not 1.

Why: audit findings S1-E, S1-A, S1-I (A29, A30, A31), D30. A paper or grid rule on a series with no gap and a stock symbol answers as before; only a gap, a pair or a flat look-back changes.

Result: failing tests first (5 failed), then `tests/test_strategies.py`, `tests/test_paper_rules.py`, `tests/test_baselines.py`, `tests/test_grid.py` pass. A stored paper result is not rewritten; a re-run is a new experiment.
