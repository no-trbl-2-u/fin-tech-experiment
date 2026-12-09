# Spec: stop flag

Code: `engine/stop.py`. Status: draft. Written from the code, its tests and the ADRs on 2026-12-04; it describes what the code does and decides nothing. Chunk 13.2 (`spec 13, plan/ARCHIVE.md`, 2026-12-04) made the empty path fail closed and added the halt drill, `tests/test_halt_drill.py`. The kill switch is set by ADR-0022 (Accepted) and `CHARTER.md` s4.

Words used here:

- **Stop flag**: a file. While it exists, or cannot be checked, the Alpaca adapter and the daily run send no new orders. Default place: `config/STOP`.
- **Kill switch**: the owner's way to stop trading. ADR-0022 chose "disabling the workflow in GitHub". `CHARTER.md` s4 adds "also the `config/STOP` flag".
- **Fail closed**: when the flag cannot be checked, the answer is "stopped".
- **Read site**: a place in the code that looks at the flag.
- **Set / clear**: create the file / remove the file.

## What it does

- `is_stopped(path)` (`engine/stop.py`) returns `True` or `False`. It is the whole module: one function, no state, no writing, no network.
- It answers `False` ("not stopped") only when both hold: nothing exists at `path` (a broken symlink there is something: it answers `True`, since chunk 24.20), and the parent of `path` exists and is a directory. A bare file name's parent is the current directory.
- Every other case answers `True` ("stopped"): the file exists; the parent is missing; the parent is a regular file; permission is denied; `path` is empty (`""` or `b""`); `path` is `None` or another value that is not a path; any other error. The function never raises.
- Only existence counts. The content is never read, so an empty file is enough. A directory at the path also counts as set, and so does a symlink to a folder, a symlink loop and a broken symlink (fails closed on every OS).
- An empty path answers `True` (since chunk 13.2). The function refuses it by name, before any lookup: the lookup of `""` fails as "not found" and the parent would then fall back to the current directory, which read as "not stopped" before. This follows the standing decision in `plan/bearings.md` ("The stop flag fails closed on every OS"). No caller passes `""` by default. What an empty path means at each read site is in "A stop path that is empty or not given" below.

### Where the file is

- Default: `config/STOP` under the repo root. `DEFAULT_STOP_PATH` in `engine/alpaca_adapter.py` builds it from the module's own location, so it does not depend on the current directory. Test: `tests/test_alpaca_adapter.py::test_default_stop_path_is_config_stop`.
- `AlpacaPaperBroker(..., stop_path=...)` and `scripts/daily_paper_run.py --stop-path` take another path. `scripts/alerts.py --stop-path` has no default: without the option it does not look. An empty path given to any of the three counts as a flag that cannot be checked.
- The file is not in the repo today (`git ls-files config` lists five YAML files and no `STOP`), and `.gitignore` does not ignore it.

### Where it is read

There are three read sites. No code writes, creates or removes the flag.

| # | Read site | When | Flag set | Flag cannot be checked |
|---|---|---|---|---|
| 1 | `AlpacaPaperBroker.submit` (`engine/alpaca_adapter.py`) | First line of every `submit`, before the adapter's own checks and before the governor. | Nothing is sent. A `refusal` record goes to the ledger with source `stop` and the reason `stop flag is set (or unreadable): no new orders`. `submit` returns a `Rejection`. Removing the file lets the next `submit` through. | Fail closed: same refusal, through `is_stopped`. A `stop_path` of `""` or `None` refuses every order the same way. |
| 2 | `run` in `scripts/daily_paper_run.py` | Once per run, after the bars are fetched and the broker is built, before earlier orders are followed up. | With `--submit`: the run ends with `REFUSED: STOP flag is set (<path>); refusing to submit` and exit code 2. Nothing is written to the ledger, and the steps after it do not run: `refresh_pending`, `cancel_stale`, the `decision` record. Without `--submit` (dry run): the flag changes nothing; the run goes on and sends nothing, as a dry run always does. | Fail closed for `--submit`: same refusal, through `is_stopped`, for a missing parent, a parent that is a file, a permission error and `--stop-path ""`. The message says "is set" either way (for `""` the brackets are empty). A dry run goes on. |
| 3 | `main` in `scripts/alerts.py` | Once, when the alert is built. | The summary gets `stop_flag: true`, the alert gets the kind `stop-flag`, and the issue body gets a "STOP flag is present" section. The body always names `config/STOP`, whatever path was given. | Fail closed, through `is_stopped` (since chunk 02.3): a flag that cannot be checked is reported as set, `--stop-path ""` included (since chunk 13.2). Without `--stop-path` it does not look. |

Who passes which path:

- `.github/workflows/paper-run.yml`, job `run`: calls `scripts/daily_paper_run.py` with no `--stop-path`, so the default `config/STOP` in the checked-out branch is used. The run passes the same path on to the adapter (`stop_path` in `run`), so sites 1 and 2 read the same file.
- `.github/workflows/paper-run.yml`, job `alert`: calls `scripts/alerts.py --stop-path config/STOP` in its own fresh checkout.
- The adapter checks again on every order, so a flag set in the middle of a run stops the orders that are left. The daily run checks once. Such a run does not end `REFUSED`: each order that is left gets a `refusal` record with source `stop` and a `rejected by stop` line, the orders sent before the flag stay sent, and the exit code is 0. The alert job then reports the refusals and the flag.

### A stop path that is empty or not given

Checked for every caller in chunk 13.2. "Before" is the code before that chunk.

| Caller | Not given | Empty (`""`) before | Empty (`""`) now |
|---|---|---|---|
| `is_stopped(path)` | `None` answers `True`. Unchanged. | `False`. | `True`. |
| `AlpacaPaperBroker(stop_path=...)` | Left out: the default `config/STOP`. `None`: every `submit` refused with source `stop`. Unchanged. | Every `submit` went on to the governor: the check was off. | Every `submit` refused with source `stop`. The adapter's code did not change; it follows `is_stopped`. |
| `scripts/daily_paper_run.py --stop-path` | Left out: the default `config/STOP`. `run` called from code with `stop_path=None`: `--submit` refused. Unchanged. | `--submit` went ahead, and the adapter it built did not check either. | `--submit` ends `REFUSED`, exit code 2, nothing sent. A dry run goes on, as with any flag. The script's code did not change, only its note. |
| `scripts/alerts.py --stop-path` | Left out: the flag is not checked, on purpose. Unchanged. | Treated as left out: not checked, no `stop-flag` alert. | Reported as set: `stop_flag: true` and the `stop-flag` kind. The script now skips the check only when the option is left out. |

- The `paper-run` workflow passes `config/STOP` to the alerts script and nothing to the daily run, so no scheduled run is affected.
- A path of spaces only is not empty: it is looked up like any other name.

What does not read the flag:

- The governor (`engine/governor.py`; see `governor.md`).
- The simulated broker (`engine/broker.py`), and so backtests, grids and the daily forward simulation (`scripts/run_backtest.py`, `engine/grid.py`, `scripts/forward_sim.py`).
- `AlpacaPaperBroker.cancel_stale` and `refresh_pending` (`engine/alpaca_adapter.py`). A cancel goes through with the flag set; the code's note says a cancel can only reduce risk. Test: `tests/test_alpaca_adapter.py::test_cancel_bypasses_governor_and_stop_flag`.
- The other workflows (`tests.yml`, `daily-sim.yml`, `verify-data.yml`, `heartbeat.yml`) and the skills in `.claude/skills/`: none names the flag.

### What the flag does not do

- It does not cancel open orders, close positions or touch the account. ADR-0022 says the same of disabling the workflow: "Open paper orders and positions stay at Alpaca."
- It does not latch and keeps no record. Set means the file exists now; clear means it does not.
- It stops only code that goes through read sites 1 and 2.

### On Windows

- Before commit `5d6baee` (chunk 01.1, 2026-12-04) the function treated only "file not found" as "not stopped". A flag path whose parent is a regular file raises "not a directory" on Linux but "file not found" on Windows, so on Windows that case read as "not stopped".
- Since that commit the parent is checked by itself (`os.stat` of the parent must be a directory), so the answer is the same on every OS. A missing parent, which read as "not stopped" on every OS before, now reads as "stopped" too.
- The six stop tests listed below passed on the owner's Windows PC (Python 3.14) on 2026-12-04. The halt drill (`tests/test_halt_drill.py`, chunk 13.2) passed there the same day.

## The kill switch (ADR-0022)

- ADR-0022 (Accepted), T11: the kill switch is "disabling the workflow in GitHub". The stop flag was an option considered and not the one chosen. Under Consequences: "The STOP flag file is already built and stays available."
- `CHARTER.md` s4: "Kill switch: Disabling the workflow in GitHub; also the `config/STOP` flag."
- Disabling the workflow is a GitHub setting. Nothing in this repo does it, checks it or tests it. The comment at the top of `.github/workflows/paper-run.yml` names it as the kill switch.
- If `paper-run` is disabled while the repository variable `PAPER_RUN_ACTIVE` is still `true`, the weekly heartbeat (`.github/workflows/heartbeat.yml`) opens an issue when no run is seen for 8 days, and its text asks whether the workflow is disabled.
- The kill criteria of `CHARTER.md` s6 (ADR-0021: the review date, the two early warnings, missed runs) and the loss stops of s4 (permanent, daily, live-stake) are separate from the flag. No code sets the flag when one of them is met, and none of them reads it. The loss stops that exist in code are governor rules (`governor.md`).
- ADR-0022 names "a stronger kill switch" for real money as a later decision. `docs/QUESTIONS.md` Q11 holds it.

## Setting and clearing by hand

No ADR says who may create or remove the flag; see "Stand-ins and undecided". This is only how the code responds.

- **On a PC, for runs started on that PC.** Set (PowerShell, from the repo root): `New-Item -ItemType File config\STOP`. Clear: `Remove-Item config\STOP`. In Git Bash: `touch config/STOP` and `rm config/STOP`. This file is local. It has no effect on GitHub Actions.
- **For the `paper-run` workflow.** Each job checks the repo out fresh, so the workflow sees the flag only when `config/STOP` is committed on the branch the workflow runs from (`main` for scheduled runs). Setting it means a commit that adds the file reaching `main`; clearing it means a commit that removes it. `agents.md` says how a change lands on `main`. Disabling the workflow, the kill switch ADR-0022 chose, needs no commit.
- **What a set flag looks like in the workflow.** A run with submit on fails (exit code 2), and the `alert` job opens or comments on an issue with the kinds `failure` and `stop-flag`. A dry run succeeds, and the `alert` job still raises `stop-flag`.
- **To check:** `python -c "from engine.stop import is_stopped; print(is_stopped('config/STOP'))"` from the repo root.

## Stand-ins and undecided

- **Who may create and remove the flag.** No ADR, charter section or spec says. `CHARTER.md` s8 gives the owner the limits and the arming of live trading, and does not mention the flag.
- **A stronger kill switch for real money** (ADR-0022 "What would change this"; `docs/QUESTIONS.md` Q11).
- **Whether a stop should also cancel open orders or close positions.** ADR-0022 lists "Alpaca cancel or close all" as an option not chosen for the paper stage.
- **A drawdown halt** (`CHARTER.md` s9) is undecided and has no tie to the flag in code.

## Differences from the ADRs

Listed plainly; nothing here was changed. Each is for the owner to rule on. The governor's own differences, the permanent stop that does not latch among them, are in `governor.md` and in `plan/AUDIT.md` ("The permanent stop does not latch", "Eight smaller gaps between the governor and its ADRs"); they are not repeated here.

1. (Closed by chunk 13.2: the notes in `engine/stop.py` and `engine/alpaca_adapter.py`, and `docs/specs/alpaca-adapter.md`, now say ADR-0022 chose the kill switch and `CHARTER.md` s4 adds the flag.) Before: **Code comments say the design is not chosen.** `engine/stop.py` and `engine/alpaca_adapter.py` both say "the owner has not chosen the kill-switch design". `docs/specs/alpaca-adapter.md` and `spec 13, plan/ARCHIVE.md` say the same. ADR-0022 is Accepted and chose disabling the workflow. `engine/README.md` already cites ADR-0022.
2. (Closed by chunk 13.2: both notes, `docs/specs/alpaca-adapter.md` and `engine/README.md` now name the three readers.) Before: **Comments list the wrong readers.** `engine/alpaca_adapter.py` says of the flag "nothing else reads it yet". `engine/stop.py` names two readers. There are three: the adapter, the daily run and the alerts script.
3. **The charter's second kill switch needs a commit to work in the workflow.** `CHARTER.md` s4 lists the `config/STOP` flag beside disabling the workflow. In GitHub Actions the flag is seen only when the file is committed on the branch the run checks out. A file made on the owner's PC stops runs on that PC only. Neither the charter nor ADR-0022 says this.
4. **Disabling the workflow does not stop a run started elsewhere.** ADR-0022: "Disabling the workflow stops new runs only." `scripts/daily_paper_run.py --submit` run by hand on a machine that has the paper keys does not go through the workflow. Only the flag (read sites 1 and 2) stands in its way.
5. (Closed by chunk 02.3: the alert now reads the flag through `is_stopped` and fails closed.)
6. **With the flag set, a submit run does no follow-up.** `docs/specs/alpaca-adapter.md` says cancels bypass the stop flag because they only reduce risk, and that holds for `cancel_stale` called directly. But `scripts/daily_paper_run.py --submit` ends at the flag check, before `refresh_pending` and `cancel_stale`. So while the flag is set, the scheduled run records no late fills and cancels no stale orders. A dry run still calls `refresh_pending`. No ADR says which is wanted.
7. **A stop in the daily run leaves no ledger record.** The adapter writes a `refusal` record with source `stop`. The daily run's own check writes nothing: the only traces are the `REFUSED` line, the failed job and the alert issue. ADR-0022 says the workflow "opens a GitHub issue on failures, refusals and reconciliation mismatches"; a stop in the daily run reaches the issue as a failure plus the `stop-flag` kind, not as a refusal.
8. (Closed by chunk 13.2: `is_stopped("")` answers `True`, and `--stop-path ""` refuses a submit run and is reported by the alert. Queued for the owner's review in `plan/AUDIT.md`.) Before: **An empty path reads as "not stopped".** `is_stopped("")` answers `False`, though the module's note says anything but "absent with a real parent directory" is `True`. `--stop-path ""` on the daily run would switch the check off for that run and its adapter.

## Not covered

Disabling or enabling the workflow (a GitHub setting); cancelling orders or closing positions; any latch or record of when the flag was set and by whom; a stop for the simulated broker, backtests or the forward simulation; a stop reason or message inside the file; a time-limited stop; the governor's loss stops (`governor.md`); a kill switch for real money.

## Tests that prove it

- `tests/test_alpaca_adapter.py::test_unreadable_stop_flag_counts_as_stopped`: `is_stopped` itself. Absent flag with a real parent is `False`; `None` is `True`; parent is a file is `True`; parent missing is `True`; a bare name is `False` when absent and `True` when present; and with every lookup raising a permission error, `submit` is refused.
- `tests/test_alpaca_adapter.py::test_stop_flag_refuses_new_orders`: with the flag set, `submit` returns a `Rejection` with source `stop`, nothing reaches the client, the last ledger record is a `refusal`; after the flag is removed, `submit` works again.
- `tests/test_alpaca_adapter.py::test_cancel_bypasses_governor_and_stop_flag`: a cancel goes through with the flag set.
- `tests/test_alpaca_adapter.py::test_default_stop_path_is_config_stop`: the default path ends in `config/STOP`.
- `tests/test_daily_paper_run.py::test_stop_flag_blocks_submit_but_not_dry_run`: with the flag set, `--submit` exits 2, prints `STOP` and sends nothing; a dry run exits 0.
- `tests/test_alerts.py::test_stop_flag`: a summary with the flag set gives a `stop-flag` alert. `tests/test_alerts.py::test_cli_summary_mode_and_bad_input` feeds `stop_flag: true` through `--summary`. The `test_cli_stop_flag_*` tests run `--stop-path` with the flag present, absent, and impossible to check, in both modes.
- `tests/test_alerts.py::test_cli_empty_stop_path_is_reported`: `--stop-path ""` gives a `stop-flag` alert in both modes. `test_cli_without_stop_path_never_checks_the_flag` still holds: an omitted option is not checked.
- The halt drill, `tests/test_halt_drill.py` (chunk 13.2; `spec 13, plan/ARCHIVE.md` A4). Each case runs `scripts/daily_paper_run.py` end to end through `main` with made-up bars and a fake trading client; the flag and the ledger are in a temporary folder.
  - `test_clear_flag_lets_the_order_through`: the same run with a clear flag sends its one order, so the cases below are not empty.
  - With `--submit`, each ends `REFUSED` with `STOP` in the message and exit code 2, sends nothing and logs no `order` record: `test_flag_set_before_the_run_sends_nothing`, `test_flag_whose_parent_is_missing_sends_nothing`, `test_flag_whose_parent_is_a_file_sends_nothing`, `test_flag_that_cannot_be_checked_sends_nothing` (every lookup of the flag and of its parent raises a permission error), `test_directory_at_the_flag_path_sends_nothing`, `test_empty_stop_path_sends_nothing`.
  - `test_flag_set_between_two_orders_stops_the_second`: the fake client sets the flag as it takes the first of two orders. One order is sent; the second is refused by the adapter with a `refusal` record of source `stop`; the run prints `rejected by stop` and exits 0; the ledger chain verifies. The run's one order is split in two for this, because one strategy on one symbol gives one order.
  - `test_dry_run_goes_on_and_sends_nothing`: a dry run exits 0 and sends nothing with the flag set, its parent missing, a directory at the path, and an empty path.
  - `test_adapter_refuses_every_order_with_an_empty_or_missing_stop_path`: the adapter by itself, with `stop_path` `""` and `None`.
- `engine/stop.py` by itself, in the same file, the `test_is_stopped_*` tests: `False` only for an absent flag in a real directory (path object, text, bare name); `True` for an empty file, a directory at the path, a missing parent, a parent that is a file, `""` and `b""`, values that are not a path (`None`, numbers, a list, a name with a NUL), a permission error on every lookup, a permission error on the parent only, and any other error (never raises).
- The drill does not pin differences 6 and 7 (no follow-up and no ledger record on a stopped submit run): they wait for the owner.
- Behaviour with no test: that the daily run writes nothing to the ledger and skips `refresh_pending` and `cancel_stale` when stopped (differences 6 and 7, left unpinned on purpose); `refresh_pending` with the flag set; that the workflow's two jobs read the same committed file; a real permission error from the operating system (the tests make the lookup raise); disabling the workflow.
