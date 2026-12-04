---
name: daily-loop
description: Run the daily self-improving paper loop for fin-tech-experiment (ADR-0030) - read the day's forward simulation and paper results, keep or change the paper rules, log why, publish the daily dashboard. Use when a scheduled run or the owner asks for the daily loop.
---

# Daily loop (ADR-0030)

The owner's rule: simulations run at least daily and their results are used immediately to adjust and improve the paper trading. Claude changes the paper rules freely. Read `CLAUDE.md` first.

## Hard limits (never change)

- Paper only. Never place, cancel or modify orders yourself; the `paper-run` workflow does that through the governor. Never touch live trading or money.
- Never score anything on the sealed holdout, 2024-12-03 to 2026-12-02. Backtests use the tuning window (to 2024-12-02, plus `data/long/`); forward results start 2026-12-03.
- Never edit `config/limits.yaml`. Never commit keys or account numbers.
- Push only to the `paper-config` branch. Never to `main`.
- Never touch ANT.

## Steps

1. **Check the rule exists.** `docs/adr/0030-daily-self-improving-paper-loop.md` must be on `main`. If not, stop and report: the loop is not yet authorised.
2. **Today's forward simulation.** `git fetch origin daily-sim` and read the newest `forward/YYYY-MM-DD.json`. If its `last_date` is older than the last completed US session, dispatch it (`gh api -X POST repos/no-trbl-2-u/fin-tech-experiment/actions/workflows/daily-sim.yml/dispatches -f ref=main`), wait for it to finish (up to 15 minutes, check every 2), then read it. If it still fails, carry on with what exists and say so.
3. **Paper results.** `git fetch origin paper-ledger`; read `ledger.jsonl`: fills, rejections, equity since the start.
4. **Current rules and history.** `git fetch origin paper-config`. Current rules: `paper-config:paper_rules.yaml`, else `main:config/paper_rules.yaml`. History: `paper-config:log/`.
5. **Decide.** Keep or change `paper_rules.yaml`; add, drop or change entries in `candidates.yaml`. You may run any backtest on the tuning window (`scripts/run_grid.py`, `scripts/run_backtest.py`, `data/long/`) to support the choice. Every change needs a reason that cites numbers: forward results, paper results, backtests or published research (with source). Weigh how many forward days exist: a few days of data is mostly noise; say so. Allowed rule values: `engine/paper_rules.py`.
6. **Write the log.** On `paper-config`, write `log/YYYY-MM-DD.md`: forward table (each candidate vs SPY since 2026-12-03), paper result, decision (kept or changed, from what to what), reason, attempt count (running total of distinct rules ever tried, starting at 154 from `docs/experiments/README.md`). Then commit `paper_rules.yaml`, `candidates.yaml`, `log/` and push `paper-config`. The paper bot picks the rules up at its 6:43 pm EST / 7:43 pm EDT run.
7. **Dashboard.** Load the `artifact-design` guidance via the Artifact tool's quickstart, then publish one page: current rule in a sentence, a chart of every candidate's forward curve vs SPY, the paper account's curve, today's decision and reason, a table of all past decisions, attempt count, and a confidence score for the decision. Beginner wording, charts over words. If `paper-config:dashboard_url.txt` exists, read that artifact and update it at that URL; otherwise publish a new one and commit its URL to `dashboard_url.txt`.
8. **Report** in a few lines: rule now, changed or not, why, forward and paper numbers, dashboard link, anything blocked.
