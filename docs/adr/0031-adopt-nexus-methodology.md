# ADR-0031: Adopt the nexus methodology for building; `plan/` replaces `PLAN.md`

- Status: Accepted (owner, 2026-12-06)
- Date: 2026-12-04
- Decided by: owner
- Supersedes: rank 4 of the binding order in `CLAUDE.md` (`PLAN.md`), and its "ask the owner" rule for engineering questions.

## Context

The owner asked for nexus (`../nexus`, a methodology and template kit for building a project through an agent loop) to be onboarded onto this repo. The repo already had a signed charter, 30 ADRs, a tested Python engine, five workflows and a daily paper loop. A first attempt the same day was built on a checkout 76 commits behind and was abandoned (pull request #14); the owner asked for it to be redone on current `main`.

## Decision

Answers given through the question dialog on 2026-12-04:

1. Nexus is adopted as an overlay. Its skills, scripts and `plan/` folder are added; no engine code changes.
2. `plan/` is the build queue. `PLAN.md` is retired into it: what was built moves to `plan/CURRENT-STATE.md`, what is left becomes specs in `plan/`.
3. When no charter section or accepted ADR covers an engineering question, an agent decides, logs the decision and queues it for the owner's review. Money, limits, scope and any real-money choice are still asked.
4. Changes land as pull requests. Nothing pushes straight to `main`.
5. Nexus's guard hook is left out, so commit subjects stay free-form and the daily loop is not affected.

## Options considered

- Guard hook: leave it out (Claude's favourite, chosen); install it and switch commit style.
- `PLAN.md`: keep as a status record (Claude's favourite); retire it into `plan/` (chosen).
- Undecided engineering questions: decide, log, queue for review (Claude's favourite, chosen); stop and ask every time.
- Landing: pull requests (Claude's favourite, chosen); direct to `main`.
- Where the plan lives: inside this repo (Claude's favourite, chosen); a separate plan repo.

## Evidence

`../nexus/prompts/adopt.md`, `../nexus/playbooks/existing-project.md` and `../nexus/playbooks/owner-mode.md` at commit `014afee`. The answers as given are in `docs/interview/nexus-adoption-2026-12-04.md`.

## Consequences

- The charter, accepted ADRs and `docs/specs/` keep their rank. `agents.md` (nexus's rule book) says how work happens and never outranks `CLAUDE.md`.
- Two loops, two jobs. The daily loop (ADR-0030) changes paper rules on `paper-config`. The nexus loop builds engine code through pull requests and does not touch paper rules, limits, workflows or the sealed holdout.
- `.claude/settings.json`, the workflows and the engine are unchanged.
- The repo gains a second toolchain: Node and pnpm for the kit's scripts, beside Python.
- The kit's scripts share `scripts/` with the engine's runners.
- Engineering decisions made without asking wait in `plan/AUDIT.md` as `[needs-user-call]` rows.

## What would change this

The owner, in a new ADR. Also: the loop deciding something the owner considers theirs; the kit's upkeep costing more of the owner's hour a week than it saves; the two loops getting in each other's way.
