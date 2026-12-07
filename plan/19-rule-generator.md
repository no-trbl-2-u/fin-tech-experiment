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
- **A3** No generated rule reads a bar on or after 2024-12-03
  (ADR-0039), checked by a test.

## Open questions

- How many rules a day the generator may add, given each one
  lowers the Deflated Sharpe of every rule (an engineering
  default, logged as `[needs-user-call]`).

## Chunks
Measure: 3 open · 0 closed · next A4

Not chunked yet.
