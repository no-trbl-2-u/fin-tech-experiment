# ADR-0011: Count every attempt and keep the newest data for one final check

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

Fanning out across many assets and strategies (ADR-0010) raises the chance that one passes by luck.

## Decision

Every asset-and-strategy pair tried is recorded in the experiment register, including failures and tuning attempts. The most recent stretch of data is held back and used once, at the end, to check a finalist.

## Options considered

- Count and holdout (chosen; Claude's favourite, confidence 85).
- A fixed short list of about 5 pairs: fewer false passes, less exploration.
- Test everything freely: rejected; likely produces passes that fail live.

## Evidence

- `ROADMAP.md`, phase 6 stage 1: about 45 tries on 5 years of data can produce a good-looking result from noise.
- `CLAUDE.md`: results count only if the hypothesis and pass/fail numbers were written first.

## Consequences

- The register shows the number of attempts beside every result.
- The length of the holdout is set in the test plan (phase 6).

## What would change this

Too little data to hold any back for an asset class (for example, young crypto assets).
