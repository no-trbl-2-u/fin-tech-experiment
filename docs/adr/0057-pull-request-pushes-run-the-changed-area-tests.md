# ADR-0057: A pull request's pushes run only the tests tied to its changed files; the full suite runs locally before every push and once on GitHub before merge

- Status: Proposed (owner's answer, 2026-12-11)
- Date: 2026-12-11
- Decided by: owner

## Context

GitHub Actions minutes are nearly used up (owner, 2026-12-10: "we're pretty much out of action minutes"). ADR-0050 made the `tests` workflow run on pull requests only and in parallel. Its third part, making the slowest tests faster, was decided but never plotted. The suite has grown to 6,818 tests. The test step took 9 min 8 s on GitHub for PR #238's push of 2026-12-11 (run of head `d5d945e`), against about 4 min locally on 4 cores. On 2026-12-11 the owner listed four ways to cut test time: no re-run when another pull request merges, parallel tests, faster slow tests, and "changed-area only", and chose to plot and build the last two now ("Plot 3 + 4, build asap").

## Decision

- On each push to a pull request, GitHub runs only the tests tied to the files the pull request changes against its base (`scripts/tests_select.py`). A change it cannot place (test setup, dependencies, the workflow, the selector itself) runs the full suite.
- The full suite runs on GitHub once before merge: when the pull request carries the label `full-tests`, every run is the full suite. The agent that opened the pull request adds the label when it asks the owner to merge; the owner may add it at any time.
- The full suite still runs locally before every push (owner, 2026-12-10, for parallel builds: tests at the end, before push).
- The slowest tests are made faster without weakening what any test checks (ADR-0050's third part, built under spec 39).

## Options considered

- Changed-area on each push, full suite on a label before merge: chosen (owner, 2026-12-11).
- Full suite on every push (ADR-0050 as built): not chosen alone; about 9 minutes a push.
- GitHub merge queue: not chosen; not known to be available on this private repository's plan (confidence 40), and it adds a run per merge.
- A nightly full run on `main`: not chosen; it spends minutes on days with no merge, and the owner chose one full run before merge.

## Evidence

- Timings: GitHub Actions run for head `d5d945e` (PR #238), test step 18:10:27 to 18:19:35 UTC; `python -m pytest -q -n 4 tests --durations=30`, this repository, 2026-12-11: the 30 slowest took 247 s.
- Weak point: the share of tests a typical push selects is estimated, not measured (confidence 50). 42 of the test files scan whole folders (glob, walk) and are run on any change in a folder they scan.

## Consequences

- Most pushes run in a few minutes; a push that touches shared code still runs most of the suite.
- A test not tied to a file by import, path or folder scan is skipped on a push that breaks it, and is caught by the local run or the labelled full run.
- An agent must add the label before asking for a merge; a pull request merged without it has had no full GitHub run (the local full run still happened).

## What would change this

- A break on `main` that a skipped test would have caught.
- More Actions minutes, or a public repository.
- The selector picking most of the suite on most pushes (no saving).
