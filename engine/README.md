# engine

Paper-only trading engine pieces. No broker calls, no network, no orders. Shakedown only (ADR-0008).

- `ledger.py`: append-only, hash-chained JSON Lines log. `Ledger(path).append(kind, payload)`, `.verify()` -> `(ok, first_bad_seq)`, iterate for records.
- `governor.py`: pure `check(order, account_state, limits) -> Decision(allowed, reasons)`; fails closed. `load_limits(path)` validates `config/limits.yaml`.
- `data.py`: `Bar`, `load_bars_csv`, `SessionClock`, `ClockGate` (strategies see only bars known at the simulated time).
- `broker.py`: `Broker` protocol, `Order`, `Fill`, `Rejection`, `SimBroker` (next-open fills, spread and slippage, governor first, ledger writes).
- `alpaca_adapter.py`: `AlpacaPaperBroker` (paper only, keys from env, lazy alpaca-py import).
- `strategies.py`: `BuyAndHold`, `TrendSMA`, `weights_to_orders`. `backtest.py`: `run`. `metrics.py`: return, CAGR, drawdown, volatility, benchmark compare.
- `../scripts/run_backtest.py`: backtest CLI (needs a registered experiment id or prints UNREGISTERED). Specs: `../docs/specs/`.
- `../config/costs.yaml`: PLACEHOLDER costs and tax rate (TBD).
- `../config/limits.yaml`: PLACEHOLDER limits until the charter. Only `permanent_stop_usd` is the owner's number.
- `../tests/`: pytest tests, built from the limits file values.
- Run: `python3 -m pytest tests -q` from the repo root. Needs Python 3.12, `pip install -r requirements-dev.txt` (alpaca-py and exchange_calendars are optional for tests).
- Not covered: detecting deleted trailing ledger records (store the last hash elsewhere).
