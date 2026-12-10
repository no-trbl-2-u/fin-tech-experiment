# Spec: intraday opening-range test on past data

Code: `engine/intraday/`. Status: draft, for owner review. Authority: spec (below ADRs and the charter). Plan spec 29 (`plan/29-intraday-orb-test.md`); ADR-0047; experiment entry `docs/experiments/intraday-orb-test-2026-12-08.md` (I-0001). Past data only: nothing dated after 2024-12-02.

## Clock (chunk 29.2)

Code: `engine/intraday/clock.py`. Tests: `tests/test_intraday_clock.py`.

- Times are New York wall-clock `datetime.time` values. A 5-minute bar is named by its start; its close is the start plus 5 minutes.
- `slots(close)` lists the session's bar starts: 09:30 to 15:55 (78 slots) on a 4:00 pm close, 09:30 to 12:55 (42) on a 1:00 pm close. `slot_index(t, close)` is a bar's position from 0; a time off the 5-minute grid, before 09:30 or at or after the close is refused, so a 13:00 or later bar on a 1:00 pm close is not a slot. `close` is 16:00 or 13:00 only.
- `entry_window(close)` is the earliest and latest close time of a trigger bar: 09:45 to 15:30, with the latest moved earlier by the gap to the close (12:30 on a 1:00 pm close; entry-table row 6). `trigger_allowed(bar_start, close)` judges the bar's close, both ends inclusive: the bar starting 09:40 may trigger, the one starting 15:30 may not.
- `flat_time(close)` is the bar whose open ends every trade: 15:55, or 12:55 on a 1:00 pm close.
- `range_slots(minutes)` gives the opening-range bar starts for 5, 15 or 30 minutes; any other length is refused.
- `day_clock(day, close=None)` bundles slots, window and flat time for one session; the close comes from the calendar when not given.
- Calendar (D127): `session_close(day)`, `early_closes(first, last)` and `require_calendar()` use `exchange_calendars` (XNYS), imported only inside those functions. A non-session day is refused. Without the package they raise `ClockError`, and the run calls `require_calendar()` first, so it refuses to start without it. Slot arithmetic needs no calendar; the calendar tests use `pytest.importorskip`.

## Scan stage 2 (chunk 29.4, hardened in 29.12)

Code: `engine/intraday/scan.py`. Tests: `tests/test_intraday_scan.py`.

- Stage 2 gaps from the 09:30 bar's open over the prior close. A name whose gap there is zero or below is dropped even when its daily gap was positive, counted in `stage2(...).dropped["gap"]` (with `no_bar` and `no_volume`), and its slot is not refilled, so fewer than 3 picks can come back. Ranks are over the survivors only.
- Relative volume (D?hd-relvol-denominator): the 09:30 bar's volume over one 78th of the mean daily volume of the 20 prior sessions. It is not the mean of the prior 5-minute bars: the scan may read no 5-minute bar but the day's 09:30 bar (A7), and a test pins the daily mean.
- The look-ahead tests change every 5-minute bar from 09:35 to 15:55 and the next day's bar, and assert the fixtures differ there.

## Replay exit order (chunk 29.5, hardened in 29.12)

Code: `engine/intraday/sim.py`. Tests: `tests/test_intraday_sim.py`.

- D?hd-exit-order: a bar's open is checked before its range. An open below the stop fills at the open (`gap_stop`); an open at or above the target fills at the target, even when the bar's low reaches the stop; only a bar that opens between the two applies "stop first" (the stop fills at the stop when the low reaches it, else the target when the high reaches it). The flat bar follows the same open-first order. One test per case.
- The two replay look-ahead tests change every bar after the cutoff (the exit, the entry bar's open) and assert the fixtures differ at each of them.

## Attempt list (chunk 29.7, D124)

Code: `engine/intraday/attempts.py`. Tests: `tests/test_intraday_attempts.py`.

- One append-only file, `results/intraday/attempts.jsonl` (any other path is refused): one line per version per run, with the fields of `engine.trials.FIELDS` and `source: "intraday"`, `run: "I-0001"`, `key` the version's name, `rule` the version's dials and cost multiplier. `engine.trials.check` refuses that source (pinned by a test), so a line cannot enter `log/trials.jsonl`; `engine/trials.py` is not edited and nothing here reads or writes the daily registry.
- `append_run(path, results)` takes results that each carry a bool `attempt` (no default). A result with `attempt: false` (the 0.25% risk runs) writes no line. A version already on the list for the run, or named twice, is refused with nothing written; the module has no function that rewrites or removes a line. A window ending after 2024-12-02 is refused.
- `count(path)` is the number of lines: the N of the Deflated Sharpe. `read(path)` re-checks every line and refuses a last line with no newline.
- The result files under `results/intraday/` sit in a folder `trials.from_results_dir` does not enter, so the daily registry, `trials.counts` and `loop_decision.registry_lines` do not change (tested byte for byte, A12).

## Data intake (chunk 29.1, D123, D125)

Code: `engine/intraday/intake.py`, command `scripts/intraday_fetch.py`. Tests: `tests/test_intraday_intake.py`, `tests/test_gitignore.py`. Output: `data/intraday/` (git-ignored); bars and manifest live there, results later go to `results/intraday/`.

- Refused before any client is built or called (A1): an end after 2024-12-02 (`engine.holdout.TUNING_END`), a timeframe other than `5Min` or `1Day`, a feed other than `sip` unless the owner's flag (`--allow-feed FEED`, equal to `--feed`) names it, an output folder outside `data/intraday/` (symlinks resolved), a symbol that is not 1 to 5 capital letters, a start after the end, a data file that already exists. Missing keys stop the run before a client exists (`engine/envkeys.py` only; alpaca-py is imported lazily).
- Probe (A2, D123): the first client call is one request for SPY 5-minute bars of 2024-11-26 on the requested feed. Refused (any exception, only its type is kept) or empty: the answer goes to `manifest.json`, `ProbeRefused` is raised, the command exits 2, and nothing else is fetched on any feed; there is no fallback to IEX. Served: one more request (limit 1, from 2016-01-01) records the first date that returns SPY 5-minute bars; then the files are fetched. Adjustment is split-only (D118).
- 5-minute file `<SYMBOL>_5min.csv`: `datetime,open,high,low,close,volume`, `datetime` the bar start in New York wall-clock ("2024-11-25 09:30"), 09:30 to 15:55 starts only, and 09:30 to 12:55 on a 1:00 pm close day (the close comes from `engine/intraday/clock.py` and the XNYS calendar; pre- and after-hours bars and bars at or after an early close are dropped at fetch and counted in the meta notes). Daily file `<SYMBOL>_1day.csv`: the `engine/fetch.py` format. Each has `<name>.meta.json` (symbol, feed, adjustment, timeframe, first and last bar, row count, fetch time, `csv_sha256`).
- `manifest.json`: the probe (date, request, feed, answer, bars, time), `first_5min_date` per symbol, and per file its sha256, rows, first and last. `verify_folder` checks each listed file against it.
- Validation, on write and on every load, fails closed: strictly ascending, finite positive prices, high not below low, volume not negative, on the 5-minute grid, 09:30 to 16:00 only (bar starts 09:30 to 12:55 on a 1:00 pm close day, so a bar from 13:00 on fails the load; the known days in the window are 2023-11-24, 2024-07-03 and 2024-11-29, and 2024-12-24 is past the cutoff and refused), a symbol that fully matches 1 to 5 capital letters (`"SPY\n"` is refused), nothing dated after 2024-12-02, the meta file present, its sha256 and row count equal to the file's.
- No order path is imported; the only calls are bar reads.

## Universe (chunk 29.3, D117)

- `engine/intraday/universe.py`, `scripts/intraday_universe.py`. One read-only call, `get_all_assets` (class `us_equity`, no status given, so active and inactive), through an injected client; no other client method is used. Filters in order, each asset counted once at the first that drops it: asset class, exchange (NYSE, NASDAQ, AMEX), plain ticker (1 to 5 capital letters, a full match), duplicate symbol. A ticker listed twice keeps the active row, else the inactive one, so the file is the same whatever the order of Alpaca's list; the rule text in the file (`duplicate_rule`) says so. The command checks for a second draw and an `--out` outside `results/intraday/` first, before it reads `.env` or a key or builds a client (a test with client factories that fail if called, and a guard on the key readers, proves it).
- `results/intraday/universe-<date>.json` holds the rule, the counts dropped by each filter, the date drawn, the sorted symbols, the bias statement (`BIAS_STATEMENT`, repeated word for word in the experiment entry; a test compares them), the delisted check and a sha256 over every other field. `verify_file` fails closed on a mismatch. A second universe file, of any date, is refused: the list is drawn once.
- The delisted check (`--check-delisted`, run with the owner's keys in 29.10, not in CI) records for SHLD, JCP, TWTR, SIVB and BBBY whether Alpaca lists them (any class or exchange), and whether a daily and a 5-minute SIP bar are served in the year before the delisting year. Errors are recorded by type only.

## The run (chunk 29.10, A16)

Code: `scripts/intraday_run.py`. Tests: `tests/test_intraday_run.py`. One command: `python3 scripts/intraday_run.py --account 2000 --risks 0.5 0.25`; `--dry-run` (with `--start`, `--end`, `--max-days`, `--max-symbols`) smoke-tests a short window.

- Order of steps: refusals (flags, calendar, a second run, keys), the SIP probe (refused or empty: stop, exit 2, nothing fetched, no other feed; there is no feed flag), the universe (an existing `universe-*.json` is reused, else drawn once with the delisted check and written; a dry run keeps it in memory), daily bars in multi-symbol batches (10 names a request), stage 1 for every scored day, 5-minute bars (one multi-symbol request a day, for that day's 20 stage-1 names), the replay of six versions, the scorer, the outputs. Account size and risk have no default.
- Cache: `data/intraday/` (git-ignored): one `<SYMBOL>_1day.csv` per symbol in the intake's format, `5min-days/<date>.csv` (a day's bars for its stage-1 names, with a meta file and sha256, re-validated by the intake's rules on load), `stage1-I-0001.jsonl` (the 20 names a day with their prior rows, under a key of the inputs), and the intake's `manifest.json` (probe, first date, files, symbols without bars, day bundles). A dry run uses `data/intraday/dry-run/<start>_<end>/`. A second invocation fetches only what is missing. Requests are paced under 180 a minute (a response of several pages is charged for each page) and a failed request is retried three times, then the run stops with exit 3 and can be started again.
- The scan is the 29.4 code: `scan.stage1` is called once per (symbol, day) with the symbol's own daily rows (so the full universe never sits in memory), the day's top 20 by gap are kept in the scan's own order, and `scan.stage2` ranks them from the 09:30 bars. Nothing is reimplemented.
- Accounts: each (version, risk, cost kind) is its own virtual account. A day's trades are sized in entry order from the equity and cash at that moment (an exit at an open frees its cash for an entry at the same open), through `sim.plan_order` and the governor with the limits file, as in 29.6. The governor's other fields are kept as `engine.safety` keeps them: the peak, de-risk on at 15% below it and off at 10%, the drawdown halt and the permanent stop latched once tripped; `daily_stop` and `halt` count the orders refused for those reasons. The 5-minute marks (positions at the bar's close, entry costs paid) feed the intraday drawdown.
- Outputs, real run only, in this order: `results/intraday/universe-<date>.json`, `manifest-I-0001.json` (probe, window, hashes of every stored file), `report-I-0001.json` (the scored experiment, the plain-cost comparison runs, the scan counts, pins), then `attempts.jsonl` (six lines: the 0.5% risk runs at 1x costs). The run refuses to start when any of the last three exists: the test is run once. The Deflated Sharpe's N is the list's length before the run plus six.
- A dry run writes nothing under `results/intraday/`.
