# ADR-0013: Real-money orders run unattended, with no human approval step

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

Q3 asked whether the owner approves each real order. In round 0 the owner said they do not want to be the bottleneck.

## Decision

Real-money orders run unattended from the start. The risk governor is the only check on each order. The owner's words: "we're going to lock in a strategy long before I put money into the account".

## Options considered

- Approve each order: slowest; the owner rejected being the bottleneck.
- Approve for the first live month, then unattended.
- Unattended from the start (chosen).

## Evidence

- `research/practitioner-pass.md`: Alpaca has no phone approval; any approval step would be one we build.
- `CLAUDE.md`: the owner arms live trading. This ADR does not change that.

## Consequences

- The risk governor must be tested before any real order. Its tests come from `config/limits.yaml` (ROADMAP phase 5).
- A bug can trade real money with no one watching. The $2,000 permanent stop (ADR-0005) caps the damage.
- The owner still arms live trading, once.

## What would change this

A governor failure in paper; the broker statement not reconciling with the log.
