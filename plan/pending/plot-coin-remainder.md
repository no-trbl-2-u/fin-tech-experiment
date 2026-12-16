---
date: 2026-12-15
---

## Add plan/37-crypto-day-trading-paper-stage.md
~~~ acceptance
- **A?coin-remainder** The daily run's view of the account (`engine/dt_filter.py`) counts as nothing left a crypto pot remainder made of each buy's coin fee plus at most one quantity step (0.000000001) for each crypto pot order that filled anything. A test replays the three BTC/USD round trips of 2026-12-11 to 2026-12-14 from the crypto ledger (0.000000001335 left beyond the fees) and the view lists no BTC and gives an account; a remainder outside that slack still fails closed, and a stock pot order gets no slack.
~~~
~~~ chunks
- [ ] **37.?coin-remainder** The daily paper run is not refused over coin remainders under one quantity step an order (#276) · S · closes A?coin-remainder · needs —
  - `engine/dt_filter.py` (`Activity.add`, `QTY_STEP`), `tests/test_dt_filter_crypto_pot.py`, `docs/experiments/fix-coin-remainder-2026-12-15.md`. No order path, limit, config or strategy rule changes.
~~~

## Notes
- Chunk 37.?coin-remainder is built in the same pull request as this plot, on the owner's word of 2026-12-15 ("Diagnose and fix via /bug"). A chunk with no number cannot be closed, so its close file follows once it is numbered. Built with no claim, on the session's own branch (a cloud session does not push the `claims` branch). Tests: `tests/test_dt_filter_crypto_pot.py`. Refs #276.

## Decisions
- **D?coin-remainder-step-an-order** · 2026-12-15 · The fee slack of the daily run's account view also holds one quantity step (1e-9) for each crypto pot order that filled anything, buy or sell; a constant (`QTY_STEP`), not a config key. *Why:* the paper run of 2026-12-15 was refused over 0.000000001335 BTC left by three round trips (`docs/experiments/fix-coin-remainder-2026-12-15.md`); the fee is taken at more decimals than a quantity has and the pot sells its floored quantity, so the remainders add up, and one order cannot leave a whole step by rounding. *Would change it:* a broker quantity step other than 9 decimals, or a remainder seen above one step an order. Confidence 80. `[needs-user-call]`
- **D?coin-remainder-asap** · 2026-12-15 · The chunk goes on the Asap lane. *Why:* until it lands, every scheduled daily paper run is refused. Confidence 90.

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **37.?coin-remainder** · the daily paper run is not refused over coin remainders under one quantity step an order (#276; owner, 2026-12-15).
~~~
