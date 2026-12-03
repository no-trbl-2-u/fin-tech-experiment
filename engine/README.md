# engine

Paper-only trading engine pieces. No broker calls, no network, no orders. Shakedown only (ADR-0008).

- `ledger.py`: append-only, hash-chained JSON Lines log. `Ledger(path).append(kind, payload)`, `.verify()` -> `(ok, first_bad_seq)`, iterate for records.
- `governor.py`: pure `check(order, account_state, limits) -> Decision(allowed, reasons)`; fails closed. `load_limits(path)` validates `config/limits.yaml`.
- `../config/limits.yaml`: PLACEHOLDER limits until the charter. Only `permanent_stop_usd` is the owner's number.
- `../tests/`: pytest tests, built from the limits file values.
- Run: `python3 -m pytest tests -q` from the repo root. Needs Python 3, PyYAML, pytest.
- Not covered: detecting deleted trailing ledger records (store the last hash elsewhere).
