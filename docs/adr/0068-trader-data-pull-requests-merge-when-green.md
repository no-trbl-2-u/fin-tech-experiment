# ADR-0068: Trader data pull requests merge by themselves when their checks pass

- Status: Accepted (owner, chat, 2026-12-17: "Can we have it where the trader data PRs that get opened, auto merge?", and "GitHub workflow" chosen over the trader sessions or more pr-review runs)
- Date: 2026-12-17
- Decided by: owner

## Context

The day-trader, crypto-trader and flatten tasks open a pull request each day with only their notes and records. Under ADR-0033 a pull request gets auto-merge only from the pr-review task on the owner's PC, so these sat open (PRs #278 to #280, #286 to #288), and a cloud session's own attempt to switch auto-merge on was refused by its permission check.

## Decision

A GitHub workflow, `.github/workflows/data-automerge.yml`, switches GitHub's auto-merge (squash) on for a pull request when its author is in `.github/trusted-authors.json`, it comes from this repository, it is not a draft, it has no `plot` label, and every changed file is added or modified under a folder listed in `.github/data-automerge.json` (today the two day-trading tracks' `results/` folders and their session-note folders). The required checks still gate the merge. A later push that adds any other file switches off the auto-merge this workflow switched on.

## Options considered

- The trader sessions switch auto-merge on themselves: no new workflow, but a session's permission check refused the same call on 2026-12-16.
- Run pr-review after each session: needs the owner's PC on.
- A workflow (chosen): runs on every pull request event, a few seconds of Actions time, never checks out the pull request's code.

## Evidence

PRs #278, #279, #280 (opened 2026-12-15, merged hours later by hand); #286 and #288 open on 2026-12-17. ADR-0033 for the auto-merge rule this extends; ADR-0060 for the trusted-author list.

## Consequences

Trader data reaches `main` with no review beyond the tests. A data file is never code, so nothing it holds runs; a pull request that touches anything else waits for pr-review as before. A merge made under the run's own token starts no further workflow on `main` (GitHub's rule); none is needed for data. Both files are fenced from the build loop (`scripts/loop_fence.py`, group 3) and the workflow's text is pinned by `tests/test_cloud_loop_workflows.py`.

## What would change this

A data file that a workflow or script executes, a wrong file merged through this path, or the owner wanting to read each session's records before they land.
