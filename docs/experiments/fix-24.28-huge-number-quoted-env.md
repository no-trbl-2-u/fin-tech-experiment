# fix 24.28: a huge number in a tax or AI decision file, a quoted `.env` value

What changed: `engine/tax.py` `load_rate` returns (None, "not readable") for a whole number too big for a float, instead of raising `OverflowError`. `engine/ai_trader.py` `check` refuses such a share as an `AITraderError` on `targets`, so `Replay` lists the decision as unused and does not crash. `engine/envkeys.py` returns a quoted value without its quote marks when a comment follows it (`KEY="value" # note`).

Why: audit findings S2-J, S5-J, S6-C (A52, A53, A54). No rule, limit or run changed.

Result: failing tests first (6 failed on the base), then `tests/test_tax.py`, `tests/test_ai_trader.py`, `tests/test_envkeys.py` pass (229). Tests use made-up values in tmp_path only.
