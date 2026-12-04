# ADR-0005: Adopt the nexus methodology; its rules govern agents

- Status: Proposed
- Date: 2026-12-04
- Decided by: owner

## Context

The owner asked for nexus (`../nexus`, a methodology and template kit for building a project through an agent loop) to be onboarded onto this repo. The repo had no `spec.md` and no charter, and was partway through the phase 2 interview. Four choices were put to the owner through the question dialog before anything was written.

## Decision

1. Onboard through nexus's pitch path: a short pre-spec interview writes `spec.md`, then the kit is adopted.
2. Where nexus's rules and this repo's `CLAUDE.md` disagree, nexus's defaults govern agents. The rule book is now `agents.md`; `CLAUDE.md` is a pointer to it.
3. Changes land as pull requests (nexus's contributor mode). Nothing pushes straight to `main`.
4. The plan lives inside this repo (`plan/`).

Stated by the owner in the same session: the loop may change anything from what it learns, "the nexus harness, the rules engine, everything", except that a new law for the ADRs is run past the owner first.

## Options considered

- Path: adopt now with the plan drawn from `ROADMAP.md` (Claude's favourite); pitch path, spec first (chosen); wait until phase 5.
- Authority: repo rules on top (Claude's favourite); nexus defaults on top (chosen).
- Landing: pull requests (Claude's favourite, chosen); direct to `main`.
- Topology: inside this repo (Claude's favourite, chosen); a separate plan repo.

## Evidence

`../nexus/prompts/pitch.md`, `../nexus/prompts/adopt.md` and `../nexus/playbooks/owner-mode.md` at commit `014afee`. The answers as given are in `docs/interview/pre-spec-2026-12-04.md`.

## Consequences

- Agents decide engineering questions and log them, in place of asking. Questions that outlive a run wait in `plan/AUDIT.md` as `[needs-user-call]` rows.
- Kept from the old `CLAUDE.md`, now in `agents.md` rules 6, 7 and 10: no real orders or money moved by agents, no credentials in the repo, the Anthropic-share block, results written down before they count, research as reference only, ADRs as the owner's laws, and money and risk questions asked only through the interview.
- `spec.md` exists before the charter. It lists what the charter and interview still have to settle and does not fill those gaps.
- `ROADMAP.md` phases 2 to 4 (interview, account checks, charter) still run. Phase 5's `PLAN.md` and `docs/specs/` are replaced by `plan/` and its specs.
- Two toolchains: Python for the system, Node and pnpm for the kit.

## What would change this

The owner, in a new ADR. Also: the loop deciding something the owner considers theirs, or the kit's upkeep costing more of the owner's hour a week than it saves.
