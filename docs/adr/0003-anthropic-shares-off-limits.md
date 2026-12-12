# ADR-0003: The owner's Anthropic shares are off limits

- Status: Superseded by ADR-0061 (owner, 2026-12-12)
- Date: 2026-12-02
- Decided by: owner

## Context

The owner holds 5 Anthropic shares and wants them held long-term or handled by hand. In the owner's words: "I also, NEVER want these stocks touched."

## Decision

No part of this system buys, sells, lends, pledges or otherwise acts on the owner's Anthropic shares. The risk governor refuses any order for that symbol, in simulation and live. The existing holding is not counted as capital the system can use.

## Options considered

How the rule is enforced is not settled (Q1 in `docs/QUESTIONS.md`):

- Same account, code block only. The owner's choice.
- Separate agentic account plus the code block. Claude's favourite: two independent locks.
- Separate account only.

## Evidence

`research/verify/V1-robinhood-permissions.md`, claim b (confidence 88): Robinhood says an outside agent can place trades only in a dedicated, self-funded agentic account. If that holds, the same-account option does not exist and the separation comes for free. To confirm in phase 3.

## Consequences

- The symbol block is built and tested with the risk governor, before any strategy.
- The block is by symbol, so the system also cannot trade that stock in its own account. This is intended.
- Holds for any broker.

## What would change this

Only the owner, in a new ADR.
