# 39 — GitHub test runs are cut: each push runs the tests tied to its changes, the full suite runs once before merge, and the slowest tests are faster

> A pull request's push runs on GitHub only the tests tied to the
> files it changes. The full suite still runs locally before every
> push, and on GitHub once, when the pull request carries the
> `full-tests` label. The slowest tests get faster without losing
> any check (ADR-0050's unbuilt third part; ADR-0057).

## Why

GitHub Actions minutes are nearly used up (owner, 2026-12-10). The
test step took 9 min 8 s on GitHub for PR #238's push of
2026-12-11, about 4 min locally on 4 cores; the suite is 6,818 tests.
On 2026-12-11 the owner listed four ways to cut it (no re-run when
another pull request merges; parallel; faster slow tests;
changed-area only) and chose to plot and build the last two now:
"Plot 3 + 4, build asap" (ADR-0057, Proposed).

## What exists

- Built (ADR-0050): `.github/workflows/tests.yml` runs on
  `pull_request` only (no run on pushes to `main`, and GitHub does
  not re-run a pull request when its base moves), in parallel
  (`-n auto`). Its file id is pinned in
  `tests/test_cloud_loop_workflows.py`.
- Decided, not plotted: ADR-0050 "The slowest tests are made faster
  without weakening what any test checks."
- The 30 slowest test phases, 2026-12-11 (`-n 4 --durations=30`),
  247 s together: `test_no_live_plan_dependency` (22 s),
  `test_bar_sim` (about 62 s with two 9 s setups), `test_grid`
  (about 55 s), `test_daytrade_ledger_sync` and `test_crypto_ledger`
  (13 s each, git), `test_trials` (about 29 s),
  `test_crypto_intraday_run` (about 24 s), `test_paired_measure`
  (7 s), `test_replay_stored` (7 s setup), `test_intraday_run`,
  `test_daytrade_isolation`, `test_crypto_report` (4 to 6 s each).
- 42 test files scan whole folders (glob, walk, iterdir, listdir).

## Design

### Decisions made upfront (do not ask)

- **Selector.** `scripts/tests_select.py --base <ref>` reads
  `git diff --name-only <ref>...HEAD` and prints the test files to
  run, one per line, or the single word `ALL` with the reason on
  stderr. A test file is selected when:
  1. it changed itself;
  2. its import closure (AST, through `engine/`, `scripts/`,
     `tests/` modules, transitively) holds a changed module;
  3. its source names a changed file's repo path, or a changed
     file's name in a path-like string;
  4. it scans a folder (glob, rglob, walk, iterdir, listdir) and a
     changed file lies under a folder it names, or it scans with no
     folder the selector can read (then it always runs).
  `ALL` when a changed file is `tests/conftest.py`, a
  `requirements*.txt`, `pytest.ini`/`pyproject.toml`/`setup.cfg`,
  `.github/workflows/tests.yml` or the selector itself, or when the
  diff cannot be read. Nothing selected prints nothing and the job
  passes, saying so.
- **Workflow.** `tests.yml` runs on `pull_request` types
  `opened, synchronize, reopened, labeled`; a `labeled` event runs
  only for the label `full-tests`. With `full-tests` on the pull
  request the job runs the full suite; otherwise the selector's
  list. Checkout with the base reachable (`fetch-depth: 0`).
- **Label.** The agent that opened a pull request adds `full-tests`
  when it asks the owner to merge (`skills/next/land.md`, the
  pull-request steps); the owner may add it at any time.
- **Faster slow tests.** Allowed: module- or session-scoped
  fixtures for setup that is read-only, smaller inputs where the
  assertion does not depend on size, no sleeps or real waits,
  shared git fixtures. Not allowed: dropping an assertion, a case
  or a parameter; skipping; marking slow; loosening a tolerance.
  Each changed test is shown to still fail on the defect it
  guards (break it in memory or in a copy, as the test's own
  docstring says it guards).

### Owner steps (not chunks)

- Accept ADR-0050 and ADR-0057.
- Create the label `full-tests` on the repository if the agent's
  token cannot (it is created by the first `gh api` call that adds
  it, where allowed).

## Contracts

- `scripts/tests_select.py --base REF [--changed FILE ...]`:
  stdout test paths (repo-relative, sorted) or `ALL`; exit 0;
  exit 2 on a bad argument. `--changed` replaces the git diff (for
  tests).

## Acceptance

- **A1** `scripts/tests_select.py` selects by rules 1 to 4 and
  prints `ALL` on the listed files; tests show each rule picks the
  right file and misses an unrelated one, and that a new file under
  a scanned folder selects the scanning test.
- **A2** Replayed on the last 20 merged pull requests' changed
  files, the selector's pick for each is recorded with the share of
  the suite's test files it picks and the median share; for each
  pull request whose GitHub run failed, the failing test file is in
  its pick (read from that run's log where GitHub still keeps it).
- **A3** `tests.yml` runs the selector's list on a push and the full
  suite with `full-tests`; its file id pin and a test of its event
  types and label condition are updated; workflow-lint passes.
- **A4** `skills/next/land.md` (and any landing step that asks the
  owner to merge) adds `full-tests` first; the land-parity test
  (99.1) stays green.
- **A5** The slowest tests in `test_bar_sim`, `test_grid` and
  `test_no_live_plan_dependency` run at least 40% faster in total,
  every assertion and case kept, each shown to still fail on its
  defect.
- **A6** The slowest tests in `test_daytrade_ledger_sync`,
  `test_crypto_ledger`, `test_trials`, `test_crypto_intraday_run`,
  `test_paired_measure`, `test_replay_stored` and
  `test_intraday_run` run at least 40% faster in total, the same
  rules.
- **A7** One measured GitHub run each way: a selected push and a
  `full-tests` run, minutes recorded in the ADR-0057 evidence note
  of the close.

## Open questions

1. **Who adds `full-tests`?** Default: the agent that opened the
   pull request, when it asks for the merge.
2. **Should a pull request without `full-tests` be blocked from
   merging?** Default: no block (no required check; spec 10 is
   held); the landing step adds the label.

## Conflicts and ordering

- 39.1 before 39.2 (the workflow calls the selector).
- 39.3 and 39.4 touch different test files and run in parallel with
  39.1.
- Spec 99's footgun tests and the 99.1 land-parity test read
  `land.md`; 39.2 keeps them green.

## Chunks
Measure: 7 open · 0 closed · next A8

- [ ] **39.1** The changed-area selector, with tests and a replay on the last 20 merged pull requests · M · closes A1, A2 · needs —
  - New `scripts/tests_select.py`, `tests/test_tests_select.py`.
- [ ] **39.2** The tests workflow runs the selection on a push and the full suite with `full-tests`; landing adds the label · S · closes A3, A4 · needs 39.1
  - `.github/workflows/tests.yml`, `tests/test_cloud_loop_workflows.py`,
    `skills/next/land.md`.
- [ ] **39.3** Faster slow tests: bar_sim, grid, no_live_plan_dependency · M · closes A5 · needs —
- [ ] **39.4** Faster slow tests: ledger syncs, trials, crypto intraday run, paired measure, replay stored, intraday run · M · closes A6 · needs —
- [ ] **39.5** One measured GitHub run each way · S · closes A7 · needs 39.2, 39.3, 39.4
  - The minutes, in `plan/pending/39.5.md`.
