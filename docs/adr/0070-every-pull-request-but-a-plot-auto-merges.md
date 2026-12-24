# ADR-0070: Every pull request except a plot merges by itself when its checks pass

- Status: Accepted (owner, chat, 2026-12-24: "ALL PRs should auto merge except plot PRs"; asked whether changes to `CHARTER.md` and `config/limits.yaml` should wait, the owner chose "Auto-merge everything")
- Date: 2026-12-24
- Decided by: owner
- Supersedes: ADR-0068 (the trader data folders), and in ADR-0033 the `claude-review` pass as a condition for merging. ADR-0033's definition of a plot stands.

## Context

ADR-0068's workflow switched auto-merge on only for files in four listed folders. The options track's folders were not on the list, so its records pull requests (#328, #329) sat open and green. Every other pull request depended on the pr-review task on the owner's PC. No `claude-review` status is on #298, #328 or #329, so that task did not reach them.

## Decision

`.github/workflows/automerge.yml` switches GitHub's auto-merge (squash) on for every pull request from an author in `.github/trusted-authors.json`, from this repository, into `main`, that is not a draft and not a plot. A plot is what `scripts/pr_hold.py` holds (ADR-0033 point 3) or what carries the `plot` label; the workflow labels it and the owner merges it. The required checks (`tests`, `author-gate`) still gate every merge.

## Options considered

- Add the options folders to the list: fixes two pull requests a day, and the next new folder breaks it again.
- Every pull request but a plot (chosen).
- The same, but holding `CHARTER.md` and `config/limits.yaml` too: recommended by the agent, not chosen by the owner.

## Evidence

#328 and #329: `automerge`, `tests` and `author-gate` green, auto-merge never switched on. #298: auto-merge on, stopped by a merge conflict.

## Consequences

- Nothing but the tests stands between a trusted author's code and `main`. pr-review becomes optional: a failing review still switches auto-merge off if the pull request is still open.
- A pull request that changes `CHARTER.md` or `config/limits.yaml` merges with no act by the owner. The merge alone is then no evidence that the owner signed a charter change or set a limit; that needs the owner's word in an ADR or in chat. The rule that agents never edit `config/limits.yaml` (`agents.md`) is unchanged.
- A pull request from any other author still waits for the owner (ADR-0060).
- A merge conflict still stops a merge; no workflow resolves one.
- A merge made with the run's own token starts no further workflow, so `pr-flow` does not run for it. A build-loop claim is then released by `claims prune`, not by the merge.

## What would change this

A bad change merging by itself, or the owner wanting more kinds of pull request held.
