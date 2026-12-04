# ADR-0020: Plan: deterministic infrastructure and dial-dashboard check-ins first, AI tried on paper inside sessions

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-03
- Decided by: owner

## Context

Round 3 asked which approach is built first. The owner's first instinct, given before any options: build "everything that is deterministic first", aiming at a "simulator dashboard with knobs representing variables" for check-ins that start daily, then weekly, then monthly.

## Decision

1. Build the deterministic infrastructure first.
2. Run buy-and-hold and the trend rule as controls.
3. Check-in cycle:
   - Before each check-in, Claude runs simulations over a grid of variable combinations and saves the results.
   - During the check-in, Claude publishes a dashboard artifact. Its knobs select between the saved results, and a section says what did best and why Claude thinks so.
   - Claude asks the owner the check-in questions.
4. An AI paper trial runs inside these sessions: Claude proposes paper trades, and the governor checks them.
5. No unattended AI and no API key. This settles T8.

## Options considered

- Infrastructure and dashboard first, no AI in the loop.
- The same, plus an AI paper trial (chosen, in its in-session form).
- Pick a rules strategy now.
- Unattended AI with an API key: offered, not chosen.

## Evidence

- `research/verify/V5-strategy-edge.md` (g): no public AI agent beat buy-and-hold after costs over 6 months or more.
- `ROADMAP.md` phase 6 stage 2: AI decisions are scored only on data after the model's cutoff.
- ADR-0011: every knob combination counts as an attempt.

## Consequences

- The knobs show precomputed results; the page cannot run new simulations.
- Each check-in's grid is registered in `docs/experiments/` before it runs, and the number of attempts is shown.
- AI proposals happen only while a session is open, which fits the check-in cadence.
- Strategy choice comes later, from dashboard results.

## What would change this

A wish for daily unattended AI (needs API billing and a new ADR); dashboard results that point to one strategy.
