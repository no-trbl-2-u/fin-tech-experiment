# Experiment 0017: daily self-improving paper loop

- id: 0017
- date written: 2026-12-04
- status: counts (ADR-0030: results count; no pre-registration)
- attempt count so far: 154 at the start; the loop logs the running count in `paper-config:log/`.

## What it is

The `paper-run` workflow trades the rules in `paper-config:paper_rules.yaml` (start: `config/paper_rules.yaml`, QQQ hold + vol target 15%) on the Alpaca paper account as a virtual $2,000. Each weekday the daily loop (`.claude/skills/daily-loop`) reads the forward simulation (`daily-sim` branch) and paper results, and keeps or changes the rules. Every change and its reason is logged in `paper-config:log/`.

## How it is judged

Same gate as everything (`CHARTER.md` s1), on data no rule has been tuned on: forward days from 2026-12-03 and the paper account. Charter stage 3 asks for at least 1 month of paper trading on live prices.

## Result

Running. See `paper-config:log/` and the daily dashboard.
