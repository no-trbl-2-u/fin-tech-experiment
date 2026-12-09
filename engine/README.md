# engine

Paper-only trading engine pieces. No broker calls, no network, no orders. Shakedown only (ADR-0008).

- `ledger.py`: append-only, hash-chained JSON Lines log. `Ledger(path).append(kind, payload)`, `.verify()` -> `(ok, first_bad_seq)`, iterate for records. Each append also writes a head record beside the file (`<ledger>.head`: last `seq` and hash); `verify()` fails a ledger cut short beside its head record, and `.tail_state()` -> `"checked"`, `"unchecked"` (no head record) or `"failed"`. Spec: `../docs/specs/ledger.md`.
- `governor.py`: pure `check(order, account_state, limits) -> Decision(allowed, reasons)`; fails closed. `load_limits(path)` validates `config/limits.yaml`.
- `data.py`: `Bar`, `load_bars_csv`, `SessionClock`, `ClockGate` (strategies see only bars known at the simulated time).
- `broker.py`: `Broker` protocol, `Order`, `Fill`, `Rejection`, `SimBroker` (next-open fills, spread and slippage, governor first, ledger writes).
- `alpaca_adapter.py`: `AlpacaPaperBroker` (paper only, keys from env, lazy alpaca-py import). Also `refresh_pending` (record fills/final status by `client_order_id`, idempotent), `cancel_stale` (bypasses governor), and a stop-flag refusal in `submit`.
- `reconcile.py`: `reconcile(ledger, broker_positions, broker_cash, tolerance)` -> `Report`; ledger kind `reconcile`. Spec: `../docs/specs/reconcile.md`.
- `sim_gap.py` + `../scripts/sim_gap.py`: the gap report. `gap_forward(ledger_records, forwards, costs)` prices each paper fill as `SimBroker.submit` would have, with the open and `costs_used` of the earliest forward file that holds the session (`gap` is the one-file form) (the open after the signal, moved by half spread and slippage) and lists the difference per fill and in total; a positive gap means paper cost more. Paper against the simulator, not live costs. Read only. Spec: `../docs/specs/sim-gap.md`.
- `stop.py`: `is_stopped(path)`, fail closed. Kill switch per ADR-0022: disabling the workflow; `CHARTER.md` s4 adds this flag beside it. Three readers: the Alpaca adapter, `scripts/daily_paper_run.py` and `scripts/alerts.py`.
- `strategies.py`: `BuyAndHold`, `TrendSMA`, `weights_to_orders` (fractional by default, 6-decimal round-down, orders under $1 skipped and reported; `fractional=False` for whole shares). `backtest.py`: `run`. `metrics.py`: return, CAGR, drawdown, volatility, benchmark compare.
- `../scripts/run_backtest.py`: backtest CLI (needs a registered experiment id or prints UNREGISTERED). Specs: `../docs/specs/`.
- `../config/costs.yaml`: PLACEHOLDER costs and tax rate (TBD). The `crypto:` section has taker 25 bps and maker 15 bps fees (sourced to `docs/ACCOUNT-FACTS.md`) and placeholder spread and slippage.
- Crypto (paper only, daily): `SessionClock(asset_class="crypto")` is 24/7, a daily bar is known at 00:00 UTC of the next day; `run_backtest.py --asset-class crypto` (symbol default `BTC/USD`, `--whole-shares` is equity-only back-compat); `fetch_bars.py --asset-class crypto`; `AlpacaPaperBroker` sends crypto as `gtc` and equity as `day` (needed for fractional), refuses crypto shorts. Specs: `../docs/specs/`.
- `../config/limits.yaml`: limits from round 3 (ADR-0017, Accepted): `max_position_pct` 25 (broad index ETFs in `index_etf_symbols` exempt, us_equity only), `risk_per_trade_pct` (only checked when an order has `stop_price`; bad stop_price is refused), `daily_loss_stop_pct` (% of equity; legacy `daily_loss_stop_usd` still loads, but both keys together is a load error). `max_order_usd` and `max_orders_per_day` are PLACEHOLDER (TBD). Changes are locked per experiment.
- `../tests/`: pytest tests, built from the limits file values.
- Run: `python3 -m pytest tests -q` from the repo root. Needs Python 3.12, `pip install -r requirements-dev.txt` (alpaca-py and exchange_calendars are optional for tests). On Windows, follow "Run the gate on Windows" below.
- Not covered: a ledger with no head record that was cut short (`tail_state()` says `"unchecked"`; the `paper-ledger` branch holds the file alone), and a ledger whose file and head record were both removed or rewritten (`../docs/specs/ledger.md`, Limits).

## Fetch, daily paper run, ledger branch

- `fetch.py` + `../scripts/fetch_bars.py`: mechanical daily-bar fetch from Alpaca market data (IEX default, adjustment all) to CSV + meta JSON; `--compare FILE` diffs against an existing CSV (e.g. to verify the hand-copied `data/raw/spy_daily.csv`). Spec: `../docs/specs/fetch.md`.
- `ledger_branch.py`: `prepare_update(old, new) -> (ok, reason)`, the append-only check before the workflow pushes the ledger to the `paper-ledger` branch (ADR-0016). No git inside.
- `../scripts/daily_paper_run.py`: one paper session, dry run by default, `--submit` for real paper orders, `--experiment` required, refuses non-paper limits. Spec: `../docs/specs/daily-run.md`.
- `../.github/workflows/paper-run.yml`: manual dispatch only (cron commented out until the owner enables it).

## Run the gate on Windows

The gate is `pnpm verify`. It checks the plan, then runs the tests. The tests need Python packages. They go in a folder named `.venv` inside the repo, so nothing is installed into the system Python. Git ignores that folder.

Open PowerShell in the repo root. Checked on Windows 11 with Python 3.14 (CI uses 3.12; both pass).

**Once.** Make the `.venv` folder:

```powershell
python -m venv .venv
```

**In every new PowerShell window.** Tell this window to use the Python in `.venv`:

```powershell
$env:Path = "$PWD\.venv\Scripts;$env:Path"
```

**Once, and again when `requirements-dev.txt` changes.** Install the packages (run the line above first):

```powershell
python -m pip install -r requirements-dev.txt
```

**Run the gate:**

```powershell
pnpm.cmd verify
```

A green run ends with a line like `326 passed`. The gate is two commands, and each can be run alone. The plan check:

```powershell
pnpm.cmd plan:check
```

The tests:

```powershell
pnpm.cmd test:run
```

Notes:

- Type `pnpm.cmd`, not `pnpm`. On this PC PowerShell does not allow scripts (its execution policy is Restricted), so plain `pnpm` stops with "running scripts is disabled". For the same reason `.venv\Scripts\Activate.ps1` does not work here; the `$env:Path` line does the same job. No setting on the PC needs to change.
- If the tests stop with `No module named pytest`, this window is not using `.venv`. Run the `$env:Path` line again.
- To start over, delete the `.venv` folder and repeat the steps.
