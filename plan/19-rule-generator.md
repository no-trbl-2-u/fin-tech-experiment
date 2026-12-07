# 19 — The paper loop generates new candidate rules, and every try is counted

> The daily loop stops choosing only among eight hand-written
> rules: it proposes new ones near the leader, and each one it
> tries is a line in the trial registry.

## Why

Promoted by the owner via `/oversight` on 2026-12-07 from
`plan/CANDIDATES.md` (score 7.0).

- The loop chooses among 8 hand-written entries in
  `config/candidates.yaml` (buy-and-hold, weekly trend, TSMOM,
  with or without a 15% vol target). Nothing proposes new
  rules (`docs/experiments/analysis-audit-2026-12-05.md`; raw
  findings in
  `results/analysis-audit-2026-12-05/workflow-result.json`).
- The owner's goal is a loop that finds patterns and improves
  itself. Spec 18 counts and gates changes, but the pool it
  picks from stays fixed.
- Learning metric it improves: the number of distinct rules
  the loop has evidence on, with N and the Deflated Sharpe
  (ADR-0036) kept honest by the 18.1 registry.

## Design

- A generator proposes rules in two ways: parameter neighbours
  of the current leader, and new signals from the regime tags
  of 18.12. It does not write `config/candidates.yaml` (an
  owner file); it writes generated rules where the loop reads
  them on `paper-config`.
- Every generated rule that is evaluated is a line in the 18.1
  trial registry (`log/trials.jsonl`), so N grows with every
  try (ADR-0036).
- Generation and scoring stay inside the tuning window and
  never read the holdout (ADR-0039).
- A generated rule replaces the rule in force only past the
  ADR-0036 evidence bar, like any other candidate.

## Acceptance

- **A1** The loop proposes at least one rule not in
  `config/candidates.yaml` (a parameter neighbour of the leader
  or a regime-tag signal), on `paper-config`, without editing an
  owner file.
- **A2** Every generated rule that is evaluated is a line in
  `log/trials.jsonl`, and the day's N includes it.
- **A3** No generated rule reads a bar inside the ADR-0039
  holdout (2024-12-03 to 2026-12-02; forward days from
  2026-12-03 are scored like any candidate), checked by a test.
  (Wording settled by the owner at the 2026-12-07 gate.)
- **A4** The generator adds at most 3 rules a day, counted from
  its own log, so a re-run on the same day adds none past 3.
  (Owner, 2026-12-07.)
- **A5** A generated rule that underperforms the rule in force
  long enough is moved to an archive file with its date, reason
  and numbers, never deleted; its trial lines stay counted, the
  generator never proposes it again, and the archive's best
  result is shown as the floor. (Owner, 2026-12-07; "long
  enough" is a builder default, logged `[needs-user-call]`.)

## Open questions

- (none: the daily cap was answered by the owner at the
  2026-12-07 gate: 3 a day, with the archive of A5.)

## Chunks
Measure: 5 open · 0 closed · next A6

The leader is the rule in force (`paper_rules.yaml` on
`paper-config`; owner, 2026-12-07). Generated rules live in
`generated.yaml` on `paper-config`, archived ones in
`generated-archive.yaml`; the generator's log is
`log/generated.jsonl`. No chunk pushes `paper-config`: the
daily loop does, as `.claude/skills/daily-loop/SKILL.md` says.

- [ ] **19.1** The generator proposes parameter neighbours of the rule in force, at most 3 a day · M · closes A3, A4 · partial A1, A2 · needs —
  - `engine/generator.py` (pure) and `scripts/loop_generate.py`
    (given file paths, never git): neighbours step one dial of
    the rule in force (`months`, `weeks`, `vol_target` on/off or
    a step, the other of SPY/QQQ), drop any already in the
    candidates, generated or archive file, rank the rest on the
    tuning window (loader clamped at 2024-12-02) and keep the
    top ones under the day's cap.
  - Each rule it scores is a line in the trial registry
    (`engine/trials.py`, the only writer).
  - A3 test: a holdout bar handed to it raises, and its scoring
    window ends on or before 2024-12-02.
- [ ] **19.2** A regime-tag signal is a strategy type the generator can propose · M · partial A1 · needs 19.1
  - A new type in `engine/paper_rules.py`'s table that holds the
    symbol only when the benchmark's price-only regime tag
    (`engine/regime.py`) is in a set, no look-ahead (a day's tag
    from closes up to the day before).
  - The generator proposes it beside the neighbours, under the
    same cap.
- [ ] **19.3** The daily simulation and the loop score generated rules, and N counts them · M · closes A1, A2 · needs 19.1
  - `scripts/forward_sim.py` takes `--generated` and scores those
    entries like candidates; `.github/workflows/daily-sim.yml`
    copies `generated.yaml` from `paper-config` and fetches its
    symbols; every scored entry goes in the registry.
  - The daily-loop skill runs `loop_generate.py` before step 6
    and commits `generated.yaml` and `log/generated.jsonl`; a
    generated rule replaces the rule in force only through
    `loop_decision.py`'s ADR-0036 bar, like any candidate.
- [ ] **19.4** An underperforming generated rule is archived, never deleted, and the archive shows the floor · M · closes A5 · needs 19.3
  - `scripts/loop_archive.py`: a generated rule with at least 40
    forward sessions that trails the rule in force over them
    moves to `generated-archive.yaml` with date, reason and
    numbers (default 40, logged `[needs-user-call]`).
  - The forward simulation stops scoring it; its registry lines
    stay. The dashboard step shows the archive's best return as
    the floor.
