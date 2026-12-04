# ADR-0014: The paper engine runs on GitHub Actions in this private repo

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The paper engine needs somewhere to run on a schedule. The hosting budget is not set (Q7).

## Decision

Scheduled runs use GitHub Actions in this repository, which stays private. Heavy runs, such as large simulations, may run on the owner's machine. A rented server or Cloudflare is considered later if speed or space becomes a problem.

## Options considered

- GitHub Actions (chosen; Claude's favourite, confidence 65, because daily strategies need no machine kept on).
- The owner's PC.
- A rented server at about $6-10 a month (`research/practitioner-pass.md` line 56).
- Making the repo public for unlimited minutes: rejected by the owner, because the strategy and trade log would be visible to anyone.

## Evidence

- GitHub's free plan gives private repos 2,000 Actions minutes a month. Claude's confidence 85, from memory, not re-checked on 2026-12-02. Daily runs use about 60.

## Consequences

- Strategies run on a schedule (daily, or a few times a day), not tick by tick.
- Alpaca paper keys are stored as GitHub Actions secrets by the owner. They never go in the repo, logs or chat.
- The log has to be committed back or stored as a run artifact. The phase 5 spec decides which.

## What would change this

Intraday strategies; running out of minutes; GitHub's terms on automated trading jobs.
