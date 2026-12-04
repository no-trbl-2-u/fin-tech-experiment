# ADR-0012: The news-trading idea is dropped

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The project began with the idea of trading on world news before the market reacts. Round 2 asked what role it keeps.

## Decision

Dropped. The engine uses prices only. No news feed is bought or archived.

## Options considered

Dropped (chosen); risk brake only; paper side experiment; main strategy.

## Evidence

- `research/verify/V5-strategy-edge.md` (a): macro and headline news is priced by machines in milliseconds to about 2 minutes.
- `research/verify/V5-strategy-edge.md` (b): the one credible AI-news edge is unprofitable at 0.10-0.20% per round trip and decayed from 2021 to 2024 (confidence 92).

## Consequences

- No news data cost.
- The ROADMAP note "archive the live feed as soon as a news source is chosen" no longer applies.
- ADR-0002's tension with fast news reaction is removed.

## What would change this

New evidence of a news edge that survives retail costs; the owner reopening it as a paper experiment.
