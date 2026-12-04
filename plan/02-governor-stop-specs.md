# 02 — Specs for the governor and the stop flag

> The two components that can refuse an order each have a
> written contract in `docs/specs/`.

## Why

`docs/specs/` ranks above the plan (`CLAUDE.md`), and every
other engine component has a spec there. The governor and the
stop flag do not (checked 2026-12-04; `plan/CURRENT-STATE.md`
milestone 2). They are the parts a later live adapter leans on
most.

## Design

- **Describe, do not decide.** Each spec is written from the
  code, its tests, `config/limits.yaml` and the ADRs it cites
  (ADR-0003, ADR-0013, ADR-0017, ADR-0022, ADR-0024). Where the
  code and an ADR disagree, the spec says so and a
  `[needs-user-call]` row is filed; the code is not changed
  here.
- **Shape.** Same sections as the existing specs in
  `docs/specs/`. Each rule lists its limit key, what it checks,
  and the test that covers it.
- **Stand-ins are marked.** `max_order_usd` and
  `max_orders_per_day` are named as placeholders pending
  ADR-0027 (proposed). A drawdown halt is listed as undecided
  (`CHARTER.md` s9).
- **No code changes.** Docs only.

## Contracts

- `docs/specs/governor.md` and `docs/specs/stop-flag.md`.

## Acceptance

- **A1** `docs/specs/governor.md` covers every rule in
  `engine/governor.py` and every key `load_limits` accepts,
  each with its source ADR and its test.
- **A2** `docs/specs/stop-flag.md` covers `engine/stop.py`,
  where the flag is read, and the kill switch of ADR-0022.

## Open questions

(None.)

## Chunks
Measure: 2 open · 0 closed · next A3

- [ ] **02.1** Governor spec written from code, tests and
  ADRs · S · closes A1 · needs —
- [ ] **02.2** Stop-flag spec, after the Windows fix · S ·
  closes A2 · needs 01.1
