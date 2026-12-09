# Spec: data layer and clock gate

Code: `engine/data.py`. Status: draft, for owner review. Authority: spec (below ADRs and the charter).

## What it does

- `Bar` carries `known_at`, the instant the whole bar became public.
- `load_bars_csv(path)` reads `date,open,high,low,close,volume` and raises `DataError` unless dates ascend with no duplicates, prices are positive finite numbers, high is not below low (the error names the date and the CSV line) and volume is non-negative. `validate_bars` applies the same high-below-low check to any bar series.
- `SessionClock` gives a daily bar's `known_at`: that day's close. With `exchange_calendars` (XNYS) installed it uses the real session close, so early closes are right and a bar on a non-session day is an error. Without it, a flat 16:00 America/New_York. On an early-close day that is later than the truth, so it can hide data but never leak it. It cannot detect holidays.
- Crypto (ADR-0023 D10, daily): `SessionClock(asset_class="crypto")` is a 24/7 calendar. Every calendar date is a session (weekends and holidays too). A daily bar is taken to cover 00:00-24:00 UTC of its date, so `known_at` is 00:00 UTC of the NEXT day. This is a choice, not a verified fact: Alpaca's crypto daily-bar boundary has not been checked against fetched data, so check the first fetched bars. The fill bar's open is the same instant as the signal bar's `known_at`, which does not leak (the signal used only the finished bar). `load_bars_csv(..., asset_class="crypto")` builds this clock.
- `ClockGate(bars).visible(now)` returns only bars with `known_at <= now`. `bar_on(date, now)` raises `LookaheadError` for a bar not yet known. `now` must be timezone-aware.
- Strategy code receives bars only from `visible()`. The backtest runner passes nothing else.

## Sealed holdout (ADR-0039)

Code: `engine/holdout.py`, `engine/data.py` (`load_tuning_bars`), `scripts/seal_holdout.py`. Plan spec 18, chunk 18.5.

- The holdout is 2024-12-03 to 2026-12-02. Every bar dated after 2024-12-02 that a tuning file held (`data/verified/*.csv`, `data/long/*.csv`) sits in one sealed file, `data/sealed/holdout.csv`, ignored by git and kept on the owner's PC. Its first column names the file a row came from. The rows are in git history before the split. Only the owner-armed holdout script, `scripts/run_holdout.py` (not written yet), reads it.
- `scripts/seal_holdout.py` moves the rows by their date text alone: no price is parsed and nothing is scored. It prints counts only. Each tuning CSV keeps its rows to 2024-12-02 and its meta JSON gains `holdout_split` (rows sealed, rows kept, last date kept). `--rev <git revision>` rebuilds the sealed file from the files as they were at that revision, leaving the tuning CSVs alone: run it once in the owner's checkout after the split merges.
- `load_tuning_bars(path, ...)` is the loader for a backtest, a grid or an analysis: `load_bars_csv` with every bar after 2024-12-02 dropped (`engine.holdout.clamp`). It refuses a file under `data/forward/` (forward bars are never a tuning input) and a file with no bar on or before 2024-12-02. `engine/grid.py`, `scripts/run_backtest.py` and `scripts/analyze_checkin.py` use it. The idea path files a row through `scripts/loop_idea.py` and reads no bars; an idea is tested by the grid.
- `load_bars_csv` itself is not clamped: the forward path (`scripts/forward_sim.py`, bars fetched by `scripts/fetch_bars.py` into `data/forward/`) reads bars after 2026-12-02 and reads holdout-dated bars as look-back for a signal only. It scores no day before 2026-12-03 (`FORWARD_START`). `load_bars_csv` refuses any path under `data/sealed/`.
- Result files (chunk 18.6): `tests/test_results_holdout.py` fails any JSON file under `results/` (not `results/forward/`) that records an end date (`end`, `last_date`, `tuning_end`, `end_date`, or the last item of a `window` list) inside 2024-12-03 to 2026-12-02, or a start and end in one object whose span runs over those dates (`engine.holdout.holdout_hits`). The only exceptions are `results/0001-buyhold.json` and `results/0002-trend.json` (`engine.holdout.EXPOSED_RESULTS`), which are not opened; their experiment notes carry a "Holdout exposure" section (ADR-0039).
- The result-file guard also flags a start date inside the holdout (with or without an end), a holdout date held in any list (a date item, a `[date, value]` pair or an object with `date`) and a date-keyed mapping with a holdout date as a key. The used-once record is `data/holdout-used.json` (`holdout.use_once` / `first_use`): one per checkout, created exclusively, fails closed (anything at that path that is not a readable record counts as used), and not called by anything yet.
- Tests: `tests/test_holdout.py`, made-up bars only. No test reads the sealed file or a real holdout bar; `test_repo_tuning_files_hold_no_bar_after_the_cut` reads only the first column of each tuning file's last line.

## Not covered

- Intraday bars (daily only), adjusted-price lookahead (splits and dividends added later; the CSV source must say how prices are adjusted), survivorship.
- Data vendor choice.

## Tests that prove it (`tests/test_data.py`)

- `test_lookahead_read_of_future_bar_raises`: asking for a future bar fails.
- `test_gate_hides_bar_until_close`, `test_gate_visible_never_contains_future_bar`.
- `test_gate_refuses_naive_now`.
- `test_load_rejects_bad_csv` (descending, duplicate, zero, negative, NaN, bad volume, bad date, bad header, empty), `test_missing_file`.
- `test_known_at_is_1600_new_york` (winter and summer offsets).
- `test_early_close_with_exchange_calendars` (skipped when the library is absent).
- `tests/test_backtest.py::test_strategy_only_sees_bars_known_at_the_simulated_time`: the strategy's newest bar on day k is day k.
