# Spec: bar fetch, ledger-branch check

Code: `engine/fetch.py`, `scripts/fetch_bars.py`, `engine/ledger_branch.py`. Status: draft. Mechanical only: no strategy, no orders. Reads market data with the owner's paper keys from the environment (`APCA_API_KEY_ID`, `APCA_API_SECRET_KEY`), never stored or printed.

## What it does

- `fetch_daily_bars(symbol, start, end, client=None, feed="iex", adjustment="all")` returns validated daily rows (ascending, no duplicates, positive prices). `alpaca-py` is imported only when no client is injected. A bar's date is its timestamp in America/New_York. With `asset_class="crypto"` (`--asset-class crypto`, default symbol `BTC/USD`) it uses `CryptoHistoricalDataClient.get_crypto_bars` (lazy import, no key needed), ignores feed and adjustment, and a bar's date is its UTC date; the meta JSON records `asset_class`. Client errors become `FetchError` naming only the exception type.
- `write_bars` writes `date,open,high,low,close,volume` (the format of `data/raw/spy_daily.csv`, loadable by `engine.data.load_bars_csv`) and `<name>.meta.json` (source, symbol, feed, adjustment, fetched_at_utc, first/last date, row_count). Refuses to overwrite.
- `includes_dividends(adjustment)` says whether an adjustment counts dividends in: `raw` and `split` no, `dividend` and `all` yes, anything else `None` (unknown, never true). The meaning of the four values is alpaca-py's `Adjustment` enum (`docs/api_reference/data/enums.rst` in `alpacahq/alpaca-py`, read 2026-12-04): raw is unadjusted, split is stock splits only, dividend is dividends only, all is every corporate action. The forward simulation and the scorecard use it to say which price series the benchmark is (`docs/specs/loop-log.md`, "Price series").
- `compare_csv` / `scripts/fetch_bars.py --compare FILE` (or `--compare-only A B`): lists dates only in one file and cells that differ (price tolerance 0.0051 absolute, volume exact unless `--ignore-volume`). Exit 1 on any difference. Purpose: verify the hand-copied `data/raw/spy_daily.csv` later (its meta says rows 2017-2026 were transcribed by hand; feed `sip`).
- Free plan facts (`docs/ACCOUNT-FACTS.md`): IEX only for recent data, 200 historical calls a minute. A fetch is one paginated request. The default feed is IEX, so a compare against the SIP file will show volume (and some price) differences by design; fetch with `--feed sip` only if the account allows it and the end date is 15+ minutes old.
- `engine/ledger_branch.py`: `prepare_update(old_path, new_path) -> (ok, reason)` for ADR-0016. Refuses unless the stored ledger's hash chain verifies, the new ledger's chain verifies, the stored bytes are an exact prefix of the new file, and at least one record was added. It never runs git. `python -m engine.ledger_branch OLD NEW` exits 0 (ok), 1 (refused), 3 (nothing new).

## Not covered

Pagination limits beyond what alpaca-py does, retry and rate-limit back-off, split/dividend checks, other symbols' calendars, detecting truncation of the stored ledger before the check (git history is the second witness).

## Tests that prove it

`tests/test_fetch.py` (fake client only): default feed iex and adjustment all reach the request; NY-date conversion in winter and summer; sorting, duplicate, non-positive and naive-timestamp refusals; empty result, bad arguments and error messages not leaking; missing keys refused; CSV format and meta; the existing CSV round-trips through the writer; crypto: crypto endpoint only, UTC dates, error text not leaking, CLI writes csv and meta (`tests/test_fractional_crypto.py`); compare reports mismatches, missing rows, tolerance, `--ignore-volume`; CLI exit codes and no overwrite.

`tests/test_ledger_branch.py`: first run ok; strict extension ok; equal file refused as "no new records"; shorter or divergent new ledger refused; broken remote chain refused; broken new chain refused; missing/empty/garbage files refused; CLI exit codes.
