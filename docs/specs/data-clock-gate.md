# Spec: data layer and clock gate

Code: `engine/data.py`. Status: draft, for owner review. Authority: spec (below ADRs and the charter).

## What it does

- `Bar` carries `known_at`, the instant the whole bar became public.
- `load_bars_csv(path)` reads `date,open,high,low,close,volume` and raises `DataError` unless dates ascend with no duplicates and prices are positive finite numbers (volume non-negative).
- `SessionClock` gives a daily bar's `known_at`: that day's close. With `exchange_calendars` (XNYS) installed it uses the real session close, so early closes are right and a bar on a non-session day is an error. Without it, a flat 16:00 America/New_York. On an early-close day that is later than the truth, so it can hide data but never leak it. It cannot detect holidays.
- Crypto (ADR-0023 D10, daily): `SessionClock(asset_class="crypto")` is a 24/7 calendar. Every calendar date is a session (weekends and holidays too). A daily bar is taken to cover 00:00-24:00 UTC of its date, so `known_at` is 00:00 UTC of the NEXT day. This is a choice, not a verified fact: Alpaca's crypto daily-bar boundary has not been checked against fetched data, so check the first fetched bars. The fill bar's open is the same instant as the signal bar's `known_at`, which does not leak (the signal used only the finished bar). `load_bars_csv(..., asset_class="crypto")` builds this clock.
- `ClockGate(bars).visible(now)` returns only bars with `known_at <= now`. `bar_on(date, now)` raises `LookaheadError` for a bar not yet known. `now` must be timezone-aware.
- Strategy code receives bars only from `visible()`. The backtest runner passes nothing else.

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
