# fix-coin-remainder: the daily paper run is no longer refused over a coin remainder under one quantity step

What happened: the daily paper run of 2026-12-15 01:24 UTC (workflow `paper-run`, run 49437943473, issue #276) stopped in the step "Paper session" with exit 2 and `REFUSED: day-trading orders hold BTC/USD that the account does not list`. The ledger branch `paper-ledger` got the fill of the order sent on 2026-12-12 (seq 35, 36) and nothing after it: no `reconcile`, no `slice_state` note and no `decision` for the signal date 2026-12-14. No order was sent that day. Paper only.

Root cause: `engine/dt_filter.py`, `Activity.add` and `Activity.left`. The view the daily run reads takes the crypto pot's `cdt-` orders out of the account and allows a slack for the coin fee Alpaca takes from a buy (the taker fee share of each buy's quantity). Alpaca takes that fee at more decimals than an order's quantity has (9), and the pot sells its own floored quantity, so each round trip leaves under 0.000000001 of the coin in the account. The remainders add up; the view allowed one fixed 1e-9 (`_EPS`) for all of them.

The numbers, from `origin/crypto-ledger` (BTC/USD fills to 2026-12-14 23:55 UTC):

| Round trip | Bought | Sold | Fee in the coin (0.25%) | Left beyond the fee, running |
|---|---|---|---|---|
| 2026-12-11 | 0.021375148 | 0.021321710 | 0.00005343787 | 0.000000000130 |
| 2026-12-12 | 0.020654518 | 0.020602881 | 0.000051636295 | 0.000000000835 |
| 2026-12-13 to 14 | 0.020695400 | 0.020643661 | 0.0000517385 | 0.000000001335 |

Net of the orders 0.000156814, fee slack 0.000156812665, difference 0.000000001335: over 1e-9, so `left` returned the whole net and the view failed closed. The crypto session notes show the same remainders as dust rows (1.3e-10 on 2026-12-12, 8.35e-10 at its end). ETH/USD stood at 3.375e-10 after one round trip.

What changed: the slack of a symbol now also holds one quantity step (`QTY_STEP`, 1e-9, Alpaca's 9 decimals) for each crypto pot order that filled anything, buy or sell. The fee part is unchanged (buys only). A stock pot order gets no slack, as before. Nothing else in the view changed: a remainder outside the slack still fails closed. No order path, limit, config file or strategy rule changed.

Why one step an order: a buy's fee can leave a fraction of a step, and a sell floors its quantity to a step, so one order cannot leave a whole step by rounding. After 1,000 filled crypto orders the allowance is 0.000001 of a coin (about 5 cents of BTC at 46,000 dollars).

Result: `tests/test_dt_filter_crypto_pot.py` gained three tests. `test_round_trip_remainders_under_one_step_each_are_nothing_left` replays the three round trips above and failed on the base with the run's own error; `test_the_step_allowance_is_one_step_for_each_order_that_filled_and_no_more` pins that 10,000 unexplained steps still fail closed; `test_a_stock_pot_order_gets_no_step_allowance` pins the stock pot. All pass with the fix, and the other tests of the view pass unchanged.

Not done here: the run of 2026-12-15 is not re-run and no record is back-filled. Until this is on `main`, each scheduled `paper-run` is refused the same way.

Sibling checked: no other Python module holds a fee slack of this kind (`grep` for the slack and the fee share over `engine/`, `scripts/` and `cockpit/`).
