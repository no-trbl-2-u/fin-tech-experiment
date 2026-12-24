# ADR-0071: A session pull request auto-merges only when its records are complete

- Status: Accepted (owner, chat, 2026-12-24: "build the session PR completeness check from #328"; the owner's comment there: "Configure this pipeline such that these session PRs have a check that everything that's needed is in the PR and then auto merged")
- Date: 2026-12-24
- Decided by: owner
- Adds one condition to ADR-0070, which otherwise stands.

## Context

Under ADR-0070 a trader session's pull request merges on green tests, and no test looks at whether its files are all there.

## Decision

Before `.github/workflows/automerge.yml` switches auto-merge on, `scripts/session_pr_check.py` checks that a session's pull request holds every file that session must land. If one is missing or broken the job fails, names it, and auto-merge stays off.

## Options considered

- A step in the auto-merge workflow (chosen): no new required check, and the owner can still merge by hand.
- A new required check on `main`: also blocks a merge by hand, and needs a change to branch protection.

The file list, and that a gap explained in the session note still merges, are engineering choices (`docs/specs/session-pr-check.md`), queued for the owner's review.

## Evidence

Run against 37 pull requests, #270 to #333: every one in today's format passes. #278 is refused; it is from before the flatten task's files were split from the session's (#291). #323 has no candidates file and passes, because its note says so.

## Consequences

- An incomplete session pull request stays open with a red `automerge` check until a push adds the file.
- The check sees only pull requests that exist. A session that opens none is not caught: the options session of 2026-12-22 left no note or records on `main`.

## What would change this

Sessions whose notes routinely excuse missing records, or a new track or record type.
