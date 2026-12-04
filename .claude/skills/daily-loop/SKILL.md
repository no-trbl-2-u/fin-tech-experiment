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

`PY` below is `python` where `requirements.txt` is installed. On the owner's Windows PC (no venv, no `python3`) it is `uv run --no-project --with-requirements requirements.txt python`.

1. **Check the rule exists.** `docs/adr/0030-daily-self-improving-paper-loop.md` must be on `main`. If not, stop and report: the loop is not yet authorised.
2. **Today's forward simulation.** `git fetch origin daily-sim` and read the newest `forward/YYYY-MM-DD.json`. If its `last_date` is older than the last completed US session, dispatch it (`gh api -X POST repos/no-trbl-2-u/fin-tech-experiment/actions/workflows/daily-sim.yml/dispatches -f ref=main`), wait for it to finish (up to 15 minutes, check every 2), then read it. If it still fails, carry on with what exists and say so.
3. **Paper results.** `git fetch origin paper-ledger`; read `ledger.jsonl`: fills, rejections, equity since the start.
4. **Current rules and history.** `git fetch origin paper-config`. Work on that branch in its own folder `<pc>`, outside this checkout: `git worktree add -B paper-config <pc> origin/paper-config` (no such branch yet: start it empty, the way the `persist` job in `.github/workflows/daily-sim.yml` starts `daily-sim`). If `<pc>` lacks `paper_rules.yaml` or `candidates.yaml`, copy it from `config/` on `main`. Make a new, empty temp folder `<tmp>` for this run and copy `<pc>/paper_rules.yaml` to `<tmp>/before.yaml` before you edit anything. History: `<pc>/log/`.
5. **Scorecard, before deciding.** Copy the newest forward file to `<tmp>/forward.json` (`git show origin/daily-sim:forward/YYYY-MM-DD.json > <tmp>/forward.json`, in Git Bash: PowerShell's `>` rewrites it as UTF-16 and the scripts refuse it). Run `PY scripts/loop_scorecard.py --decisions <pc>/log/decisions.jsonl --forward <tmp>/forward.json --out <tmp>/scorecard.json` (no decisions file yet is an empty record, not an error) and check the exit code.
   - Exit 0: read `<tmp>/scorecard.json`. For each past change it gives the new rule's, the old rule's and SPY's return since the change and whether the change helped, then the totals and `too_few_days`.
   - Exit 2: there is no scorecard today. Write "no scorecard today" and the script's message in the log and the report, and carry on deciding without it. Never read an older scorecard file as today's. If the message names a `line N` of the decisions file, the record is corrupt: see step 7.
6. **Decide.** Keep or change `paper_rules.yaml`; add, drop or change entries in `candidates.yaml`. You may run any backtest on the tuning window (`scripts/run_grid.py`, `scripts/run_backtest.py`, `data/long/`) to support the choice. Every change needs a reason that cites numbers: forward results, paper results, the scorecard, backtests or published research (with source). Weigh how many forward days exist: a few days of data is mostly noise; say so. Allowed rule values: `engine/paper_rules.py`.
   - The scorecard is information, not a gate (ADR-0030): it never blocks a change. If you change the rule while `too_few_days` is true, say in the reason that the scorecard has under 20 forward days.
   - A replaced rule stays a candidate. When you change `paper_rules.yaml`, add the replaced rule to `candidates.yaml` as its trading keys only (`symbol`, `strategy`, and `months`, `weeks`, `vol_target` where set; no `set_on`, `set_by`, `reason`), for example `- {symbol: QQQ, strategy: buyhold, vol_target: 0.15}`. Never drop an entry that is the old or new rule of a `changed` line in `log/decisions.jsonl`: the forward simulation would stop tracking it and that change would read `not tracked`.
   - Check both files the way the daily simulation does; this must run without an error: `PY -c "import sys; sys.path.insert(0, 'scripts'); import forward_sim; forward_sim.candidates('<pc>/candidates.yaml', '<pc>/paper_rules.yaml')"`.
7. **Write the log.** First log the decision, with the script; never write or edit `log/decisions.jsonl` by hand: `PY scripts/loop_decision.py --log <pc>/log/decisions.jsonl --date YYYY-MM-DD --before <tmp>/before.yaml --after <pc>/paper_rules.yaml --reason "<one line>" --forward <tmp>/forward.json --new-rules-tried K --first-count 154`. K is how many rules you tried today (backtested or adopted) that were never tried before, 0 if none. With no forward file at all, pass `--forward-days 0` in place of `--forward`. The script works out kept or changed and the attempt count itself: the last line's count plus K; the 154 (from `docs/experiments/README.md`) only starts the first line.
   - Exit 0: written. Take the attempt count from its output.
   - Exit 10: already logged today. That is fine; leave the line as it is.
   - Exit 2 naming a `line N` of the decisions file: the record is corrupt. Report the line number, write no decision line today and leave the file for the owner. Still write the day's markdown log.
   - Any other exit 2: fix the flag it names and run it again.

   Then write `<pc>/log/YYYY-MM-DD.md`: forward table (each candidate vs SPY since 2026-12-03), paper result, the scorecard's totals (or "no scorecard today"), decision (kept or changed, from what to what), reason, attempt count (running total of distinct rules ever tried, starting at 154 from `docs/experiments/README.md`). Then commit `log/` (the day's page and `log/decisions.jsonl`), `paper_rules.yaml` and `candidates.yaml`, and push `paper-config`. The paper bot picks the rules up at its 6:43 pm EST / 7:43 pm EDT run.
8. **Dashboard.** Load the `artifact-design` guidance via the Artifact tool's quickstart, then publish one page: current rule in a sentence, a chart of every candidate's forward curve vs SPY, the paper account's curve, today's decision and reason, a table of all past decisions, attempt count, and a confidence score for the decision. Add the scorecard: a small table of past changes (date, the new rule's, the old rule's and SPY's return since the change, and helped: yes, no, `not tracked` or `not scored yet`; those two are never shown as a no or a zero), its totals (changes made, scored, helped), and, when `too_few_days` is true, a plain sentence that with under 20 forward days these numbers are mostly noise. With no scorecard today, say so in its place; never show an older one. Beginner wording, charts over words. If `paper-config:dashboard_url.txt` exists, read that artifact and update it at that URL; otherwise publish a new one and commit its URL to `dashboard_url.txt`.
9. **Report** in a few lines: rule now, changed or not, why, forward and paper numbers, the scorecard's totals or "no scorecard today", dashboard link, anything blocked. Then remove `<pc>` (`git worktree remove <pc>`) and `<tmp>`.
