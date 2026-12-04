# ADR-0008: Build a paper-only engine now, before the charter

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

`ROADMAP.md` puts the charter (phase 4) before any build (phase 5). The owner's top priority is "getting an engine going", paper trading "maybe by tomorrow".

## Decision

Build a paper-only engine on the Alpaca practice account now: append-only log, risk governor, Alpaca paper adapter, buy-and-hold control. Runs before the charter are labelled "shakedown". They test the plumbing and do not count as results for any gate.

## Options considered

- Build now, paper only, shakedown runs (chosen; Claude's favourite, confidence 75).
- Charter first, as the roadmap says.
- Build now with results counting: rejected because a result needs pass/fail numbers written down first, and those come from the charter.

## Evidence

- `ROADMAP.md`, phase 5 build order: log and risk governor come first.
- `CLAUDE.md`: no test result counts unless its hypothesis and pass/fail numbers were written down before the run.

## Consequences

- The roadmap order changes: a shakedown engine runs in parallel with phases 3 and 4.
- The risk governor uses placeholder limits until `config/limits.yaml` holds the charter's numbers.
- No real money and no live adapter under this ADR.

## What would change this

A shakedown finding that the Alpaca practice account cannot support the design.
