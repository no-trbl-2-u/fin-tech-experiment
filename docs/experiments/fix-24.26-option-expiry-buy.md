# fix 24.26: no free option on its expiry day; a check for adjusted bars

What changed: `SimBroker.submit` (`engine/broker.py`) refuses an option buy on or after the contract's expiry date, and an option buy whose fill price is 0, below 0 or nan. Sells, marks and settlement are unchanged. `engine/options.py` gains `underlying_is_unadjusted(meta)` and `require_unadjusted(meta)`: only `adjustment == "raw"` passes.

Why: audit findings S6-G, S6-H (A48, A49), D36. On the expiry day the model price is intrinsic at the open, so a far out-of-the-money contract cost 0. No price changed, so `OPTION_MODEL` stays 2. No option runner exists yet to call the adjustment check.

Result: failing tests first (4 failed: the expiry-day buy and the three zero-price fills), then `tests/test_options_expiry.py`, `test_options_fill.py`, `test_options_price.py`, `test_broker.py` pass. `engine/broker.py` keeps its CRLF line endings.
