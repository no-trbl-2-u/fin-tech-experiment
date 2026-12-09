# fix-24.18: whole-share backtests buy after a gap up and after a switch

What changed: `engine/backtest.py` `run` and `run_multi` cut a whole-share (`fractional=False`, us_equity) buy to
`floor(cash / (open * (1 + modelled costs)))` at the fill session, noted in the ledger. Before, `run` sized at the
signal close with a 0.5% allowance, so a gap up over it got the whole buy refused and never retried (BuyAndHold sat
in cash); `run_multi` cut a switch buy to a 6-decimal fraction the whole-share broker then refused.

Why: findings S1-B, S1-D (acceptance A34, A35; D31).

Result: tests `test_whole_share_buy_and_hold_buys_after_gap_up_a35`, `test_whole_share_switch_buy_cut_to_whole_shares_a34`
fail on the base and pass. The fractional path is untouched (`test_fractional_backtest_unchanged_by_gap_a35`, and
the existing fractional tests). The cut subtracts the flat commission (via `SimBroker.commission()`) from cash before sizing; the sizing buffer covers spread and slippage.
