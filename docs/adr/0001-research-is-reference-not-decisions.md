# ADR-0001: Research is reference material, not decisions

- Status: Accepted
- Date: 2026-12-02
- Decided by: owner

## Context

The research pass (PR #1) produced 50 lane reports, 5 verification reports, a briefing with five plans, and a `findings-dump/` directory. It ran before any interview with the owner. It contains a file named `DECISIONS.md`, a recommended plan and a list of "decisions made by the owner" inferred from one prompt. An agent reading the repo could take any of these as settled.

## Decision

`findings-dump/` and `research/` are reference material only. Nothing in them is a decision. Binding decisions live in `CHARTER.md` and in accepted ADRs under `docs/adr/`, in the order of authority set out in `CLAUDE.md`.

## Options considered

- Delete or rewrite `findings-dump/DECISIONS.md`. Rejected: it is an accurate record of what the research session assumed, and the open-question list in it is useful.
- Leave it and rely on agents to infer its status. Rejected: the file name says the opposite.
- Keep the research unchanged and state its status in one binding place. Chosen.

## Evidence

None needed. This is a rule about process.

## Consequences

- Every choice the research session treated as made (Robinhood as broker, the plan recommendation, the simulator, the build and arm split) is open until an ADR or the charter records it. The boundaries the owner has restated since are listed in `CLAUDE.md`.
- Research claims can be cited in ADRs and specs. Many are marked partly verified or unverified; an ADR that rests on one says so.
- The research is a snapshot dated 2026-12-02. It is not updated. New findings go in new files.

## What would change this

Nothing foreseeable. A later ADR may promote a specific research finding to a decision; that is the intended route.
