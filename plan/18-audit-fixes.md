# 18 — The loop proves an edge before it changes a rule

> The daily loop tells skill from luck: every trial is counted,
> loss spikes are measured by more than max drawdown, the
> holdout is sealed by code, and a rule changes only when the
> evidence clears a stated bar.

## Why

The skeptic audit of 2026-12-05
(`docs/experiments/analysis-audit-2026-12-05.md`; raw output in
`results/analysis-audit-2026-12-05/workflow-result.json`, key
`synthesis.fixes`) found that the loop cannot tell skill from
luck:

- 154 attempts, 38 distinct rules, about 11 effective (mean
  correlation 0.70). The rule in force has Sharpe 1.085 (95% CI
  0.41 to 1.76). Its Deflated Sharpe is 0.91 at N=154 and 0.96
  at N=34, against a bar of 0.95. PBO is 0.75 to 0.85.
- On zero-edge data the grid's pick-the-best step passes the
  gate in 19 to 30% of runs. The verifier did not re-run these
  simulations: read it as an order of magnitude.
- Rule changes have no evidence bar. On null data a pure
  chaser makes about 5 switches in 20 days.
- The trial count is typed in by the model (`--first-count`,
  `--new-rules-tried`). Pruned candidates drop out, and the
  cost dials count three times.
- DSR, PBO and CSCV exist only in `scripts/analyze_checkin.py`.
  The loop scorecard does not call them, contrary to ADR-0030's
  stated consequence.
- Loss spikes are measured by max drawdown alone, which is one
  episode (March 2020 sets SPY's). CVaR95, Ulcer and worst-21d
  disagree between rules.
- The holdout is sealed by convention. `data/verified` CSVs
  hold bars to 2026-12-02. `scripts/run_backtest.py` has no
  guard. Result files 0001 and 0002 run to 2026-12-02.
- 68 stored rows (grids 0003 to 0005, 0009 and 0011) do not
  reproduce with today's engine. Result files do not pin the
  engine commit or the data.
- Long-history runs 0015 and 0016 compare a price-only index
  with a total-return market index, and cash earns nothing.
- The rule in force fails the gate's return limb on 2016 to
  2024 (221% against SPY's 246%). Its reason text does not say
  so.

The owner decided on 2026-12-06: ADR-0035 (loss spikes),
ADR-0036 (the evidence bar), ADR-0037 (the paper stage),
ADR-0038 (runtime limits; built in spec 13) and ADR-0039 (the
sealed holdout). This spec builds the engineering half of
0035, 0036 and 0039, and the audit's other engineering fixes.
Reference material only, to cite and not to act on, is in
`findings-dump/` and `research/`.

## Design

- **Trial registry.** An append-only file, `log/trials.jsonl`,
  one line per evaluation: rule JSON, window, a hash of the
  return series, the costs used, the gate numbers and the
  source (grid, forward sim, loop). Fed by `scripts/run_grid.py`,
  `scripts/forward_sim.py` and the loop's candidate scoring.
  `engine/trials.py` reads it and returns N (every line),
  distinct N (by symbol, strategy and params) and effective N
  (clustered by return correlation). Nothing is ever deleted,
  and a pruned candidate stays counted. `engine/loop_log.py`
  takes N from it, and `--first-count` and `--new-rules-tried`
  stop deciding the count.
- **`engine/overfit.py`.** DSR, PBO and CSCV moved out of
  `scripts/analyze_checkin.py` with the same numbers (check-in
  2: PBO 0.76, DSR 0.90 at N=143 and 0.96 at N=29), plus tests.
  The scorecard reports DSR as a range (at N and at N
  effective) with PBO beside every rule-change record.
- **Loss-metric basket (ADR-0035).** `engine/metrics.py` adds
  CVaR95 of daily returns, rolling-21d CVaR95, Ulcer index,
  worst-21d, time under water and Calmar. All are reported by
  the grid, the backtest and the dashboard. Only one is gated:
  the grid verdict gains a limb, "CVaR95 <= 0.75x SPY's CVaR95
  over the same dates", beside the existing "max drawdown
  <= 0.75x SPY's". Rules are ranked by the basket too. Block
  bootstrap intervals are reported on each figure.
- **Sealed holdout (ADR-0039).** Bars from 2024-12-03 on move
  to one sealed file, read only by the owner-armed holdout
  script. Every tuning and backtest loader (`engine/data.py`
  when called for a backtest or a grid, `scripts/run_backtest.py`,
  `scripts/run_grid.py`, the idea path) clamps at 2024-12-02
  (ADR-0039: "clamps the tuning window"). The forward path is
  not clamped: `scripts/fetch_bars.py` and `scripts/forward_sim.py`
  need bars from 2026-12-03 on, and read holdout-dated bars as
  look-back for a signal only. No day before 2026-12-03 is ever
  scored there. `scripts/loop_scorecard.py` reads forward files,
  not bars. A CI test fails any file in
  `results/` that ends inside 2024-12-03 to 2026-12-02, except
  the noted 0001 and 0002. The exposure of 0001 and 0002 is
  recorded in their experiment notes (ADR-0039).
- **Loop evidence gate (ADR-0036).** `scripts/loop_decision.py`
  exits 2 on a rule change unless all hold: the challenger has
  at least 60 forward sessions; the rule in force has dwelt at
  least 20 sessions; at most 1 change in the last 20 sessions;
  the challenger's Deflated Sharpe is at least 0.95 using the
  registry's N; it beats a shadow "never change" baseline; it
  is not fragile at 2x costs. An owner override flag passes it,
  and the line records the override. The shadow baseline is the
  rule in force on day one, carried forward without change, as
  one more entry in the forward file. `.claude/skills/daily-loop/SKILL.md`
  steps 6 and 7 say so.
- **Pins and reproduction.** Every `results/*.json` gains
  `engine_commit`, `limits_version` and the sha256 of each CSV
  it read. Grid-0011 is diagnosed: compare the registered IEF
  closes to today's before 2024-12-02, and re-run the SPY and
  QQQ rows that do not use IEF. The result is re-registered or
  marked non-reproducible. Grid-0011 is a shakedown
  (`counts_as_result` false), so no counted pass changes.
- **Same-basis long-history re-run.** Both legs on one price
  basis, cash and IEF-out credited at `data/long/rf_daily.csv`,
  warmup bars pre-loaded before `window.start` (never into the
  holdout), a gap-cost sensitivity for open = previous-close
  fills. Re-run 0015 and 0016 as new experiments.
- **Post-mortem and regime tags.** A price-only regime tag per
  day, and a file of the worst-N days and each drawdown
  episode, written by the loop and read by the next one.
- **Paper rule relabel.** The reason text of the rule in force
  says "risk-reduction rule, fails return limb; 0016 supporting
  only", with Sharpe given as an upper bound with its interval.

Decided upfront (do not ask):

- The holdout is not loaded by any chunk here. Tests use made-up
  bars. Only the owner-armed script reads the sealed file.
- Thresholds are the ADRs' numbers. A chunk changes none.
- A result file already in `results/` is never rewritten. A
  re-run is a new experiment with a new number.
- The CVaR figure is from daily returns, 95%, the mean of the
  worst 5% of days, as a loss (positive number).
- Runtime limits are not here. They are chunks 13.5 to 13.7.

## Contracts

- `docs/specs/loop-log.md`, `docs/specs/grid.md`,
  `docs/specs/backtest-metrics.md`, `docs/specs/fetch.md`. A
  chunk that changes a component updates its file in the same
  pull request.
- `log/trials.jsonl`: append-only, one JSON object a line,
  fields added and never renamed. `engine/trials.py` is the
  only writer.
- `engine/overfit.py`: pure functions on lists of returns, no
  file, no network.
- `scripts/loop_decision.py`: exit 0 logged, exit 2 on a change
  the evidence bar refuses (nothing written), as today for bad
  input.
- The forward file: fields added, never renamed
  (`scripts/loop_scorecard.py`, `load_forward`).
- `config/paper_rules.yaml` belongs to the daily loop. The
  owner's decision of 2026-12-06 allows the one relabel in
  chunk 18.13 and nothing else.

## Acceptance

- **A11** Experiments 0015 and 0016 are re-run on one basis
  with cash at the risk-free rate, and their notes say how the
  verdict moved.
- **A13** The rule in force reads as failing the return limb on
  the dashboard, in `config/paper_rules.yaml` and in the rules
  file on `paper-config`.

## Open questions

- How many return clusters is "effective N"? Default: average
  linkage on 1 minus correlation, cut at correlation 0.7, which
  gave about 11 in the audit. A different cut is an engineering
  call, logged in `plan/AUDIT.md` as `[needs-user-call]`
  (ADR-0031).
- Which price basis do 0015 and 0016 use? Default: total return
  on both legs. If no total-return index exists for the NDX
  leg, price-only on both, said in the note.
- The forward simulation needs look-back bars dated inside
  the holdout (the daily simulation fetches from 2025-01-01).
  Default: it keeps fetching them fresh from Alpaca into
  `data/forward/`, which is never a tuning input, and nothing
  under `data/verified/` holds a bar after 2024-12-02. An
  engineering call, logged in `plan/AUDIT.md` as
  `[needs-user-call]`.
- Where does the sealed file live? Default: `data/sealed/`,
  ignored by git, kept on the owner's PC. If the owner wants it
  committed, that is the owner's word.

## Chunks
Measure: 2 open · 11 closed · next A14

- [ ] **18.11** The long-history runs 0015 and 0016 are re-run on one basis · L · closes A11 · needs —
  - New experiment numbers; the old files stay.
  - Warmup bars are pre-loaded before `window.start`, never
    into the holdout.
- [ ] **18.13** The rule in force is labelled as failing the return limb · S · closes A13 · needs —
  - The rule in force lives on the `paper-config` branch since
    2026-12-05; `config/paper_rules.yaml` on `main` is only the
    fallback, and no chunk pushes `paper-config`. So the chunk
    changes three things: the fallback file's reason text, the
    dashboard label, and a line in
    `.claude/skills/daily-loop/SKILL.md` telling the loop to
    write the same reason on `paper-config` at its next run.
  - Edits nothing else under `config/`. Closed when one day's
    page on `paper-config` carries the label.
