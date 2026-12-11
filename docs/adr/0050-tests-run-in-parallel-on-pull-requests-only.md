# ADR-0050: The tests run in parallel, on pull requests only

- Status: Proposed (owner's answer, 2026-12-10)
- Date: 2026-12-10
- Decided by: owner

## Context

The repository is private, and GitHub Actions minutes are nearly used up (owner, 2026-12-10: "we're pretty much out of action minutes"). The suite has grown to about 5,800 tests. It ran one test at a time and took 9 to 11 minutes on GitHub. It ran on every pull request push and again on every push to `main`, so each merged pull request cost at least two full runs: 31 of the 100 `tests` runs from 2026-12-03 to 2026-12-10 were pushes to `main` (GitHub Actions run list).

## Decision

- The `tests` workflow runs on pull requests only, not on pushes to `main`. This supersedes the first point of ADR-0016's decision ("and on every push to `main`"). Its other points stand.
- The suite runs in parallel (`pytest-xdist`, `-n auto`).
- The slowest tests are made faster without weakening what any test checks.

## Options considered

- Parallel tests: chosen. Locally on 4 cores, 7 min down to 2 min with the same 5,820 tests passing. On GitHub's private-repo runner (fewer cores) the gain is smaller.
- No run after a merge: chosen. Each pull request is still tested before it merges.
- Faster slow tests: chosen. The 25 slowest took about 140 s, a third of a serial run.
- Change nothing and test locally before each push: not chosen alone; it does not reduce the runs after a merge.

## Evidence

- Run counts: GitHub Actions run list for `tests.yml`, 2026-12-03 to 2026-12-10 (69 pull request, 31 push).
- Timings: `python -m pytest -q tests --durations=25` and `python -m pytest -q -n auto tests`, this repository, 2026-12-10.
- Weak point: the GitHub-side gain from `-n auto` is estimated, not measured (confidence 60).

## Consequences

- About 30% fewer runs, and shorter ones.
- Two pull requests that pass apart but break together are caught only by the next pull request's run, not at the merge.
- A test that depends on another test's leftovers now fails; such tests must be fixed, not run serially.

## What would change this

- A break on `main` that a run after the merge would have caught.
- More Actions minutes, or a public repository (more runner cores, no minute limit).
