# Experiment 0020: daily loss stop 10% -> 3% (ADR-0038)

- id: 0020
- date written: 2026-12-06
- status: shakedown (a limit change, not a strategy run; no new attempt)
- attempt count so far: 154

## What changed

`config/limits.yaml`: `daily_loss_stop_pct` 10 -> 3 (ADR-0038). Applies to paper runs from the next session, including the daily loop (0017).

## Why

At 10%, the stop met SPY or QQQ only once in 9 years, so it never acted. The owner chose 3% on 2026-12-06 (`docs/experiments/analysis-audit-2026-12-05.md`).

## Not yet enforced

The de-risk at 15% below peak (to 50% exposure), the halt at 22% (latched) and the latched permanent stop need governor code (plan spec 13). Until it ships, only the 3% value is live.

## Result

No run. Tuning-window grid results (0003-0016) used 10% and are not re-run; the stop did not bind in them at 10% or, for SPY/QQQ daily moves, rarely at 3% (estimated, confidence 60). Re-check when the next grid runs.
