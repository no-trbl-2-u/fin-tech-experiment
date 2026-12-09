# fix-24.19: the simulated broker checks the fill price and the $1 minimum at the fill

What changed (`engine/broker.py`, `SimBroker.submit`):
- A fill whose open is NaN, infinite, zero or negative is refused (source `broker`); cash and positions untouched (A36).
- The $1 minimum is tested on the money moved at the fill price, after a buy has been cut to the cash at hand, and on
  an exit; it no longer reads the estimate (A37). Applies to the fractional and crypto paths as before.
- The `order` row is written only after those checks pass; an order the broker refuses leaves a `refusal` row and no
  `order` row (A38). A refused order still uses its daily slot (conservative; whether it should is the owner's, S2-H).
- A clip note for a cut buy is written only when the buy goes through.

Why: findings S2-A, S2-B, S2-D, S2-E (D32). Result: nine new tests in `tests/test_broker.py` fail on the base and pass;
the broker, fractional, options, backtest, replay and strategy tests still pass.
