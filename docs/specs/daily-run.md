# Spec: daily paper run

Code: `scripts/daily_paper_run.py`, `.github/workflows/paper-run.yml`. Status: draft. Alpaca PAPER only (ADR-0004, ADR-0008). Real orders and money are out of scope; agents do not run it with `--submit`.

## What it does

1. Needs `--experiment ID` whose file in `docs/experiments/` has status `shakedown` or `counts` (same rule as `run_backtest.py`). Refuses if `config/limits.yaml` (or `--limits`) has `mode` other than `paper`.
2. Fetches about 420 days of daily bars (IEX by default), builds bars through the clock gate, so a partial bar for today is never seen. Refuses if the newest completed bar is over 5 days old.
3. Runs the strategy (default `buyhold` SPY; `trend` available) to get target weights; sizes orders from account equity and positions (fractional by default, ADR-0023 D12; us_equity only: the daily run has no crypto option yet).
4. Default is a dry run: read-only account calls, a `decision` record in the ledger (`dry_run: true`, intended orders), nothing sent. `--submit` sends through `AlpacaPaperBroker` (governor first). `--submit` refuses (exit code 2, nothing sent) when the STOP flag file exists or cannot be checked: its parent directory is missing or is a file, the lookup is denied, or `--stop-path` is empty (`""`, since chunk 13.2). A dry run goes on with the flag in any of these states. The flag is checked once per run; the adapter checks it again on every order, so a flag set in the middle of a run refuses the orders that are left (source `stop`) and the run still exits 0. Details: `stop-flag.md`. `--submit` also refuses when an order was already logged for the same signal bar (the `signal_date` in each `order` record; chunk 24.2, S5-C), so a second run that sees the same last bar sends nothing and says so, whether it starts before or after 00:00 UTC or on a market holiday's evening; a late run for the next bar on the same UTC date is not refused. An order whose send failed still counts. As a second layer, orders still open at the broker count in the position used for sizing (`AlpacaPaperBroker.positions`, `alpaca-adapter.md`), even when the ledger has no record of them, and the run prints them; if they cannot be listed the run refuses (exit 2). The week-end and month-end flags handed to the strategy come from the next session after the last visible bar (`SessionClock.next_session`: the next XNYS session with the calendar, the next weekday without it, which misses a holiday on the last weekday of a week or month), as in `engine.backtest.run`; the run time does not decide them.
5. Before orders it calls `broker.refresh_pending` (records late fills; never cancels). Cancelling stale paper orders happens only with `--submit --cancel-stale`.
6. Ledger default `results/paper/ledger.jsonl`. The workflow loads the stored ledger from the `paper-ledger` branch first so the hash chain continues, then the `persist-ledger` job (the only job with `contents: write`) checks the new file with `engine.ledger_branch` and pushes to `paper-ledger`, never `main`.

Workflow: `workflow_dispatch` only; the cron line is commented out until the owner enables schedules. Missing secrets: prints a notice and the run is skipped (green). Keys reach only the steps that need them, as environment variables from secrets.

## Judgement calls

`--deposited-usd` defaults to 2000 (ADR-0005 budget), used only for the cumulative-loss stop; a $100k paper account never trips it. With the placeholder `limits.yaml` (10% position, $200 per order) a buy-and-hold SPY order is refused by the governor; that is the governor working, not a bug. Dry runs also write a ledger record, so the branch shows every dispatch.

Sizing is a fixed $2,000 every day, not a slice that compounds (ADR-0024, finding P4-A, plan 25 chunk 25.3). The sizing equity is `min(account equity, 2000)`: exactly $2,000 at or above that, the account's equity below it. Orders are sized to `2000 / (close * 1.005)` shares each run, so a gain is sold back (19.9 shares at $110 on a $100,000 account: sell 1.808639) and a loss is topped up from the account (19.9 shares at $60: buy 13.267495, about $796, back to $1,990). This is not what the simulator scores, which starts a slice at $2,000, lets it compound and orders only when the target changes. Whether it should be changed is the owner's question 6 and is open; nothing here is a decision. `tests/test_daily_paper_run.py` pins today's behaviour (`test_pin_sizing_*`), `scripts/sizing_drift.py` measures the drift on seeded synthetic bars (experiment 0029: buy-and-hold orders on about 239 of 250 days fixed against 1 compounding, drawdown gap about -0.1 points on ordinary paths and +20 points with three 30% falls), and a change of sizing will flip the pins on purpose.

## Not covered

Scheduling, cancel/replace logic beyond the adapter's, notification on failure, intraday, assets other than one US equity, `trend` month-end handling on non-session edge cases, a live (non-paper) mode.

## Tests that prove it (`tests/test_daily_paper_run.py`, fake clients only)

Dry run is the default and sends nothing but logs a decision; `--dry-run` same; `--submit` goes through the adapter and ledger and the chain verifies; a second submit the same day is refused; holding the target means no orders; governor refusal is logged and nothing is sent; unregistered or draft experiment refused before any file is written; `--experiment` required; non-paper limits refused; stale bars refused; missing keys refused; trend dry run; STOP flag blocks submit only; `refresh_pending` always called and `cancel_stale` only with `--cancel-stale`.

The halt drill, `tests/test_halt_drill.py` (fake clients, made-up bars): with `--submit`, a flag that is set, has a missing parent, has a file as its parent, cannot be looked up, is a directory, or has an empty path sends nothing and exits 2; a flag set between two orders stops the second; a dry run goes on in each state.
