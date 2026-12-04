# ADR-0033: Pull requests are reviewed by Claude on the owner's PC and merge when green; `plot` pull requests wait for the owner

- Status: Proposed (owner's answers given 2026-12-04)
- Date: 2026-12-04
- Decided by: owner
- Supersedes: "pull requests the owner merges" in ADR-0031, except for `plot` pull requests.

## Context

The owner, 2026-12-04: "I want to have some type of PR review system in place that doesn't eat up GH minutes. Furthermore, I'd like these PRs to get merged once they're green. What we can do is introduce labels and only have certain labels not auto-merge (maybe "plot" labels, for when we plot new infrastructure)."

Terms:

- **Status check**: a pass or fail mark on a pull request. `tests` is one.
- **Auto-merge**: GitHub merges a pull request by itself once every required status check passes. It uses no Actions minutes.
- **Hold label**: a label that keeps a pull request out of auto-merge.

## Decision

Interview answers, 2026-12-04:

1. **Who reviews:** a scheduled Claude task on the owner's PC. It reads each open pull request's diff and posts a pass or fail status check named `claude-review`. It never runs the pull request's code on the PC.
2. **What merges by itself:** every pull request, once `tests` and `claude-review` pass.
3. **What waits for the owner:** pull requests with the `plot` label only. A `plot` pull request is one that adds a spec to `plan/` or changes a spec's design.
4. `main` requires both checks. The owner can still merge by hand.

## Options considered

- Reviewer: scheduled Claude on the PC (chosen; Claude's favourite, confidence 70); GitHub jobs run on the PC (they would run pull request code beside the `.env` keys); GitHub's own runners (spend minutes).
- Hold label: plot only (chosen); plot, ADRs and workflows; no favourite was given, as this is a question of risk.

## Evidence

- GitHub settings changed and read back on 2026-12-04: `main` protected with `tests` required; auto-merge allowed; the `plot` label exists.
- No evidence yet on how well a Claude review catches a bad change written by Claude. The same model writes and reviews. `tests` and the rules in `agents.md` are the independent checks.
- Reviews stop while the PC is off. Nothing then merges by itself.

## Consequences

- Building can move without the owner: build, review, merge.
- ADR drafts and new workflow files merge when green. An ADR's status still changes only by the owner's word.
- A change to `config/limits.yaml` is not held by a label: the review fails it, because `agents.md` forbids it.
- Merged closes collect in `plan/pending/` until someone settles. Who does that when merges are automatic is open (`plan/10-review-and-auto-merge.md`).
- The reviewer uses the owner's Claude subscription, not Actions minutes.

## What would change this

A bad change merging by itself; reviews that pass everything; the PC being off too often for the loop to move; the owner wanting more kinds of pull request held.
