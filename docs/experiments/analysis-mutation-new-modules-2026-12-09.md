# Analysis: mutation run on the 11 modules the first run never mutated, 2026-12-09

An analysis, not an experiment. No rule was tried, no grid was run, no price file was read, so the attempt count does
not move (ADR-0036, ADR-0039). Plan spec 32, chunk 32.6, acceptance A7. The harness is the audit's own
(`docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/mutator.py`, seed 20261208); the stored file is not
edited. The harness is not rerun on the 20 modules of the first run.

- Date run: 2026-12-09, 14:01 to 20:32 UTC (about 6.5 hours, 2 workers).
- The run was made on commit `eb9480e049ec316ab1945084660091671c0f6c88` (main, pull request 166 merged; branch
  `pkg/32-mut-run`). 32.7 uses this to tell which survivors an open chunk has since rewritten (D154). The line numbers
  in `run.tsv` and `classify.tsv` are those of this commit.
- Where: a work folder outside the checkout. `repo/` was copied from the checkout (below); the harness edits only its
  own copies `repo_w0` and `repo_w1`.
- Files: `analysis-mutation-new-modules-2026-12-09/` holds `run.tsv` (all 1,352 points and their results, the columns of
  `full_run.tsv`), `classify.tsv` (the reading of the 362 survivors, the columns of `classify_full.tsv`), `top_gaps.md`
  (the ten worst, each run against the whole suite), `mutator-modules.diff` (the one change to the harness copy) and
  `baseline.json`.

## What changed

Nothing in the engine, scripts, config or tests of the suite. This note and its folder are the only additions, plus
`tests/test_mutation_new_modules_record.py`, which checks that the files agree with each other (it failed first, with
the note absent).

## Result

1,352 one-line changes in 11 modules. 990 killed, 362 survived: a kill rate of **73.2%** (the first run, on 20 modules,
had 78%).

| Module | Points | Killed | Survived | Kill rate | (a) harmless | (b) sev 1 | (b) sev 2 | (b) sev 3 |
|---|---|---|---|---|---|---|---|---|
| `engine/data.py` | 163 | 122 | 41 | 74.8% | 7 | 5 | 22 | 7 |
| `engine/fetch.py` | 136 | 89 | 47 | 65.4% | 10 | 20 | 17 | 0 |
| `engine/options.py` | 221 | 195 | 26 | 88.2% | 9 | 4 | 10 | 3 |
| `engine/generator.py` | 116 | 74 | 42 | 63.8% | 10 | 3 | 18 | 11 |
| `engine/loop_log.py` | 120 | 111 | 9 | 92.5% | 5 | 0 | 4 | 0 |
| `engine/regime.py` | 69 | 46 | 23 | 66.7% | 4 | 5 | 14 | 0 |
| `engine/sim_gap.py` | 110 | 101 | 9 | 91.8% | 2 | 5 | 2 | 0 |
| `engine/reconcile.py` | 69 | 57 | 12 | 82.6% | 0 | 6 | 4 | 2 |
| `engine/envkeys.py` | 60 | 44 | 16 | 73.3% | 5 | 11 | 0 | 0 |
| `scripts/build_dashboard.py` | 158 | 77 | 81 | 48.7% | 46 | 22 | 13 | 0 |
| `scripts/loop_generate.py` | 130 | 74 | 56 | 56.9% | 20 | 7 | 29 | 0 |
| **all 11** | 1352 | 990 | 362 | 73.2% | 118 | 88 | 133 | 23 |

Severity 1 is cosmetic (a figure's rounding, a message, a boundary no input reaches) and 5 is a limit or an order. No
survivor was read at 4 or 5. The 23 at severity 3 are in `engine/data.py` (7), `engine/generator.py` (11),
`engine/options.py` (3) and `engine/reconcile.py` (2): the option sell fee and the realised volatility, `sharpe()`
that ranks the generator's candidates, the broker filter and the one-share case of the reconcile, the sealed-file
refusal of the rate loader, the missing-bar lookup and the crypto session list.

One mutant timed out and counts as killed (`engine/data.py#132`, 5 times the summed baseline time).

How the survivors were read. Each was read at its line, with the function around it, by one reader (the builder; there was
no second reader). (a) means the changed line cannot change an output, or the same input is refused at a second line, or
only text changes; (b) means a wrong value, a missing refusal or an unpinned figure. **36 of the 118 (a) rows are
`scripts/build_dashboard.py` rows that are caught in CI** and are marked "caught in CI" in `classify.tsv`: see "Tests
the run could not use". Reading is a judgement, not a proof; the severity is the reader's.

## How the run was made

Work folder (names only; nothing from the checkout's `data/`, `results/forward`, `quantconnect/`, `.github/` or the
`nexus.secrets.json` file was copied):

- Copied from the checkout into `repo/`: `engine/`, `scripts/`, `tests/`, `config/`, `results/`, `docs/specs`,
  `docs/adr`, `CHARTER.md`, `.claude/`, `.gitignore`, and `docs/experiments/0001-*.md` and `0002-*.md` (the two notes that
  `tests/test_results_holdout.py` reads; without them two of its tests failed for want of a text file, and the brief wants
  that file to pass in the copy). `git init` in the copy. `__pycache__` removed.
- `mutator.py` copied from the stored harness; three changes in the copy only, saved as `mutator-modules.diff`: `MODULES` is
  the 11 modules of D155, `CAP[m]` is `10**9` so every point is run, and the stale-stage comment is gone.
  `python3 mutator.py enumerate` gave 1,352 points: `engine/data.py` 163, `fetch.py` 136, `options.py` 221,
  `generator.py` 116, `loop_log.py` 120, `regime.py` 69, `sim_gap.py` 110, `reconcile.py` 69, `envkeys.py` 60,
  `scripts/build_dashboard.py` 158, `scripts/loop_generate.py` 130.
- `baseline.json` was made again by one run of the whole suite on the unmutated copy (`pytest -q tests`, no
  network): 3,968 passed, 16 skipped, 87 failed, 2 errors, 5 minutes 25 seconds. The 89 failing tests are in
  `deselect` (as for the first run), no whole file is excluded, and `file_times` are from that run. The first run also
  deselected six slow `test_grid.py` tests; this run did not (so the grid's end-to-end tests are in the set).
- `python3 mutator.py run --workers 2` (not 3: another mutation run was going in parallel and 4 GB of free RAM had to
  be kept). A guard script stopped the workers if the available memory fell under 5 GB: it fired once, at 14:32 UTC
  (4,757 MB available, caused by the other run), and resumed them 35 seconds later (14,846 MB). The guard's own
  2-hour limit left two stretches without it (about 6 minutes after 16:14 and about 35 minutes after 18:20); free
  memory was read by hand in and near both and was never under 14 GB. One earlier reading, at about 14:12 before
  the guard was started, was 2,058 MB available for an instant (the next reading, a minute later, was 14 GB); the
  workers were not paused for it. Resumable through `results.json`; the run was not restarted.
- Python 3.13.18, pytest 9.1.1. `exchange_calendars` and `alpaca-py` are not installed here (see the limits below).

### Why no price data after 2024-12-02 is read

1. `repo/` has no `data/` directory, no `results/forward` and no `quantconnect/`. Before the run, and again after it
   (the copies the workers used, `repo_w0` and `repo_w1`, were checked as well):

   ```
   $ test ! -e repo/data && echo ok
   ok
   $ find repo -name '*.csv'
   (no output: no file at all, so none outside tests/ and results/ either)
   ```
2. The tests that need a real price file fail in the copy for want of the file, are deselected by the baseline, and are
   listed below. No real file was put back.
3. The run had no network: `unshare -n`, which leaves only a loopback interface (a connection attempt from inside gave
   `Errno 101 Network is unreachable`), and no Alpaca key: the command was `env -i PATH=... HOME=... TMPDIR=...
   unshare -n python3 mutator.py run --workers 2`, so the process saw four variables
   (`HOME`, `LC_CTYPE`, `PATH`, `TMPDIR`; the harness adds `PYTHONDONTWRITEBYTECODE` and `PYTHONHASHSEED` for each test run).
   No Alpaca key was in its environment (`env | grep -i -E 'alpaca|key|secret|token'` inside it: no line). The whole-suite checks
   of the ten worst, and the CI check of the dashboard rows, were run the same way.
4. The checkout's `git status` was clean before the run (no line) and after it (no line, taken at the end of the run, before
   any file of this note was written). The only files the work added to the checkout are this note, its folder and
   the test file.
5. `tests/test_results_holdout.py` passes in the copy: 71 passed. The results files it reads carry no date after the
   tuning end (2024-12-02).

## Tests the run could not use

89 tests fail in the unmutated copy and are deselected (`baseline.json`, `deselect`). None is a mutation result.

| File | Tests | What they needed that the copy does not hold |
|---|---|---|
| `tests/test_cloud_loop_workflows.py` | 41 | `.github/workflows/*.yml`, `.github/CLOUD_LOOP.md`, `.github/actions/`, `package.json` |
| `tests/test_build_dashboard.py` | 22 | `docs/checkins/template/dashboard.html` (20 tests), `docs/dashboard/index.html` (2) |
| `tests/test_quantconnect_port.py` | 6 | `quantconnect/spy_buyhold.py` |
| `tests/test_alerts.py` | 4 | `.github/workflows/*.yml` |
| `tests/test_replay_stored.py` | 4 | `docs/checkins/2026-12-04d-grid.yaml` and `2026-12-08a-grid.yaml` |
| `tests/test_grid.py` | 2 | **a price file** (`data/verified/qqq_daily.csv`) for one; `docs/experiments/0028-*.md` for the other |
| `tests/test_paired_paths.py` | 2 | **a price file** (`data/verified/spy_daily.csv`) |
| `tests/test_holdout.py` | 1 | **a price file**: it checks every file under `data/` and finds none |
| `tests/test_loss_basket.py` | 2 | `docs/checkins/template/dashboard.html` |
| `tests/test_grid0011_mark.py` | 1 | `docs/experiments/0011-*.md` |
| `tests/test_loop_fence.py` | 1 | `.github/workflows/tests.yml` |
| `tests/test_no_live_plan_dependency.py` | 1 | `plan/CANDIDATES.md` |
| `tests/test_pending_body_text_guard.py` | 1 | the node test runner and `plan/` files |
| `tests/test_stale_names.py` | 1 | `.github/workflows/march.yml` |

Four of the 89 need a price file; the other 85 need workflow, template, note or plan text, not data. Following
the brief, none was put back. One consequence matters for reading the table: `scripts/build_dashboard.py` has the
lowest kill rate (48.7%) mostly because 22 of its tests need the dashboard template. As a side check outside
the run (a third copy with only `docs/checkins/template/dashboard.html` added, the tests of `tests/test_build_dashboard.py`
alone, 46 pass and the 2 that need `docs/dashboard/index.html` stay deselected), the 81 survivors of that module were run once
more: **36 are killed** when the template is there. They are read as (a) with the note "caught in CI"; the other 45
stand as read. Other modules may have survivors that a test the run could not use would catch (the 41 workflow
tests, for example, touch no module of the batch, but the replay and grid tests do reach `engine/data.py` and
`scripts/loop_generate.py`), so the kill rates above are a floor.

Two further limits: the calendar paths of `engine/data.py` (rows 79, 109, 111, 112, 141, 160, 161 and the
`uses_calendar` note in `engine/fetch.py`) are reached only with `exchange_calendars`, which is a runtime
requirement but is not installed in this container (nor `alpaca-py`, so the client and request builders of
`engine/fetch.py` are not run by any test here). Those survivors are read as gaps with a note, not as proved
gaps; 32.7 should rerun them where the package is installed.

## The ten worst, run once against the whole suite

`top_gaps.md`. Each of the ten was run once against the whole suite with nothing deselected, in a copy, with the
network off: **all ten pass every test that passes unmutated** (0 new failures; the method does see a kill: a mutant
the harness had killed, `engine/data.py#0`, gave 225 new failures, the first ones in `tests/test_cash_rate.py`, in the same way). They
are in `engine/options.py` (2), `engine/generator.py`, `engine/reconcile.py` (2), `engine/data.py` (3),
`scripts/loop_generate.py` and `engine/regime.py`.

## What it means

- The 11 modules are less well pinned than the 20: 73.2% against 78%, with `scripts/build_dashboard.py` (without its
  template tests) and `scripts/loop_generate.py` (56.9%) and `engine/generator.py` (63.8%) lowest, and
  `engine/loop_log.py` (92.5%), `engine/sim_gap.py` (91.8%) and `engine/options.py` (88.2%) highest.
- No survivor is a defect today and no test needs a code change: each (b) row is a missing test, in the sense of
  D154 and D157. Nothing here touches a limit, a threshold of the evidence bar or a paper rule.
- The worst by consequence: the generator's `sharpe()` has no figure test (11 rows at severity 3), which orders the
  candidates it proposes; the option sell fee and realised volatility have none either; the reconcile's broker
  filter and one-share case are unpinned (a false match between the ledger and the broker is the case it exists
  for); the rate loader's sealed-file refusal and the missing-bar lookup in `engine/data.py` have no test.
- Spec 32's chunk 32.7 takes the survivors at severity 3 or higher (23). A survivor on a line that an open chunk
  rewrites is for 32.7 to mark "rewritten by NN.M" (D154); this run does not, because it records the commit it ran on
  and nothing else.

## How to repeat

In a work folder outside the checkout: put `mutator-modules.diff` applied to the stored `mutator.py` and `baseline.json`
there, copy the list above into `repo/`, then `python3 mutator.py enumerate` and
`unshare -n env -i PATH=$PATH HOME=$TMPDIR TMPDIR=$TMPDIR python3 mutator.py run --workers 2`.
