# engine

Paper-only trading engine pieces. No broker calls, no network, no orders. Shakedown only (ADR-0008).

- `ledger.py`: append-only, hash-chained JSON Lines log. `Ledger(path).append(kind, payload)`, `.verify()` -> `(ok, first_bad_seq)`, iterate for records.
- `governor.py`: pure `check(order, account_state, limits) -> Decision(allowed, reasons)`; fails closed. `load_limits(path)` validates `config/limits.yaml`.
- `data.py`: `Bar`, `load_bars_csv`, `SessionClock`, `ClockGate` (strategies see only bars known at the simulated time).
- `broker.py`: `Broker` protocol, `Order`, `Fill`, `Rejection`, `SimBroker` (next-open fills, spread and slippage, governor first, ledger writes).
- `alpaca_adapter.py`: `AlpacaPaperBroker` (paper only, keys from env, lazy alpaca-py import). Also `refresh_pending` (record fills/final status by `client_order_id`, idempotent), `cancel_stale` (bypasses governor), and a stop-flag refusal in `submit`.
- `reconcile.py`: `reconcile(ledger, broker_positions, broker_cash, tolerance)` -> `Report`; ledger kind `reconcile`. Spec: `../docs/specs/reconcile.md`.
- `stop.py`: `is_stopped(path)`, fail closed. Kill switch per ADR-0022: disabling the workflow; this flag stays available and the Alpaca adapter reads it.
- `strategies.py`: `BuyAndHold`, `TrendSMA`, `weights_to_orders` (fractional by default, 6-decimal round-down, orders under $1 skipped and reported; `fractional=False` for whole shares). `backtest.py`: `run`. `metrics.py`: return, CAGR, drawdown, volatility, benchmark compare.
- `../scripts/run_backtest.py`: backtest CLI (needs a registered experiment id or prints UNREGISTERED). Specs: `../docs/specs/`.
- `../config/costs.yaml`: PLACEHOLDER costs and tax rate (TBD). The `crypto:` section has taker 25 bps and maker 15 bps fees (sourced to `docs/ACCOUNT-FACTS.md`) and placeholder spread and slippage.
- Crypto (paper only, daily): `SessionClock(asset_class="crypto")` is 24/7, a daily bar is known at 00:00 UTC of the next day; `run_backtest.py --asset-class crypto` (symbol default `BTC/USD`, `--whole-shares` is equity-only back-compat); `fetch_bars.py --asset-class crypto`; `AlpacaPaperBroker` sends crypto as `gtc` and equity as `day` (needed for fractional), refuses crypto shorts. Specs: `../docs/specs/`.
- `../config/limits.yaml`: limits from round 3 (ADR-0017, Accepted): `max_position_pct` 25 (broad index ETFs in `index_etf_symbols` exempt, us_equity only), `risk_per_trade_pct` (only checked when an order has `stop_price`; bad stop_price is refused), `daily_loss_stop_pct` (% of equity; legacy `daily_loss_stop_usd` still loads, but both keys together is a load error). `max_order_usd` and `max_orders_per_day` are PLACEHOLDER (TBD). Changes are locked per experiment.
- `../tests/`: pytest tests, built from the limits file values.
- Run: `python3 -m pytest tests -q` from the repo root. Needs Python 3.12, `pip install -r requirements-dev.txt` (alpaca-py and exchange_calendars are optional for tests).
- Not covered: detecting deleted trailing ledger records (store the last hash elsewhere).

## Fetch, daily paper run, ledger branch

- `fetch.py` + `../scripts/fetch_bars.py`: mechanical daily-bar fetch from Alpaca market data (IEX default, adjustment all) to CSV + meta JSON; `--compare FILE` diffs against an existing CSV (e.g. to verify the hand-copied `data/raw/spy_daily.csv`). Spec: `../docs/specs/fetch.md`.
- `ledger_branch.py`: `prepare_update(old, new) -> (ok, reason)`, the append-only check before the workflow pushes the ledger to the `paper-ledger` branch (ADR-0016). No git inside.
- `../scripts/daily_paper_run.py`: one paper session, dry run by default, `--submit` for real paper orders, `--experiment` required, refuses non-paper limits. Spec: `../docs/specs/daily-run.md`.
- `../.github/workflows/paper-run.yml`: manual dispatch only (cron commented out until the owner enables it).
