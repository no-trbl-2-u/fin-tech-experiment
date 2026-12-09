# Experiment 0028: paper run reads week-end and month-end from the next session

- id: 0028
- date written: 2026-12-09
- status: engine fix (chunk 24.1, finding S1-H); no strategy rule changed, no grid run
- attempt count: unchanged (nothing was scored)

## What changed

`scripts/daily_paper_run.py` decided "week-end" and "month-end" from `now`: the flag turned on only once the calendar week or month had changed, so the paper account acted on a weekly rescale (or a month-end rule's step) one session after the simulator. It now asks `SessionClock.next_session` (new, `engine/data.py`) for the session after the last visible bar and compares ISO week and month, as `engine/backtest.py` does. With the XNYS calendar that is the next session; without it, the next weekday (misses a holiday on the last weekday of a week or month; a test names it).

## Why

Audit 2026-12-08, S1-H: on 15 of 15 Fridays the paper target on the Monday equalled the simulator's Friday target. A lag, not a bias.

## Effect on the paper account

The paper account acts on a rescale one session earlier than before, on Fridays for the weekly rule in force, and on the last session of a month for a month-end rule. The rule itself (`config/paper_rules.yaml`) is not changed.

## Result

Tests in `tests/test_daily_paper_run.py`: a Friday evening reads a week-end; the last weekday of a month reads a month-end; Wednesday reads neither; a Thursday holiday does not make Wednesday a week-end; over 260 made-up sessions the paper flags equal those `engine.backtest.run` hands the strategy (final bar left out). The two old tests that asserted the lag were replaced.
