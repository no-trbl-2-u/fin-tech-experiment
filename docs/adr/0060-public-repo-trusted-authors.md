# ADR-0060: Make the repository public behind a trusted-author gate

- Status: Proposed
- Date: 2026-12-11
- Decided by: owner

## Context

The owner asked whether the repository needs to stay private, and said they do not mind anyone using the strategy. A public repository lets anyone open an issue, comment on one, or open a pull request. The loop's agents read issues (triage, march), and pr-review switches auto-merge on for pull requests that pass. Strangers cannot merge, because they have no write access, but the loop's own automation could merge a stranger's pull request, or act on a stranger's issue text.

## Decision

Agents read only issues, and comments on them, written by an account in `.github/trusted-authors.json`: the owner (`no-trbl-2-u`) and Claude's own accounts (`github-actions[bot]`, `claude[bot]`). A pull request from any other author waits for the owner's approving review, and the loop never auto-merges it. A pull request from the owner or from Claude merges as before.

## Options considered

- Stay private. Chosen against: the owner does not need the strategy kept secret, and Actions minutes are free and unlimited on a public repository.
- A branch rule that needs one approving review on every pull request. Chosen against: the owner cannot approve their own pull requests, and the loop's pull requests are opened from the owner's account, so every one of them would stall.
- Chosen: a required check, `author-gate` (`.github/workflows/author-gate.yml`, on `pull_request_target` so it always runs the default branch's copy), plus a hold in `scripts/pr_review_input.py`, plus an issue filter, `scripts/trust.mjs`, used by `skills/triage.md` and `skills/march.md`.
- Engineering choices made without the owner, for review: the allowlist lives in `.github/trusted-authors.json`. `loop:do` no longer lifts a stranger's issue: the owner's rule is "only my issues and Claude's". After approving a stranger's pull request, the owner re-runs `author-gate` or merges it by hand; there is no review trigger, because that event would run the pull request's own copy of the workflow. The alert workflows now look up their open alert issues by the bot author, so a stranger's issue with the same title cannot swallow an alert.

## Evidence

- Full history scan, 2026-12-11: 4,536 blobs on every branch. None of the 19 values in the owner's local `.env` appears. No token-shaped strings outside test files (the test fixtures hold made-up keys). No broker account identifiers on any branch.
- `docs/ACCOUNT-FACTS.md` records no account numbers by design.

## Consequences

- Before flipping to public: merge this, then add `author-gate` as a required check on `main` beside `tests`.
- Recommended GitHub setting: Actions, "Require approval for all external contributors", so a stranger's fork cannot run workflows (or report a check named `author-gate`) without the owner's click.
- Trading logs, paper results, ADRs and the owner's interview answers become readable by anyone.
- The repository's history becomes public for good: forks and caches keep it even if it goes private again.

## What would change this

A collaborator joining (add their login to the allowlist). A secret found in history (rotate it first). The owner wanting the paper results kept private.
