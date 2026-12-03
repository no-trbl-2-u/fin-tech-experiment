# Spec: simulated broker

Code: `engine/broker.py`, `config/costs.yaml`. Status: draft. Costs are placeholders (ADR-0008 shakedown).

## What it does

- `Broker` protocol: `submit(order) -> Fill | Rejection | Pending`, `positions()`, `cash()`, `equity()`.
- `SimBroker.submit` runs `engine.governor.check` first. A refusal is written to the ledger as `refusal` (source `governor`) and nothing trades. An accepted order is written as `order`, a fill as `fill`, a broker-side rejection (no cash, no shares, bad fill bar) as `refusal` (source `broker`).
- Fills happen at the open of the session the runner has begun (`begin_session`). An order must carry `signal_date`; the fill bar must be strictly later, else rejected. A fill never uses the bar that produced the signal.
- Cost: buys fill at open x (1 + (half-spread + slippage) bps), sells at open x (1 - ...), plus a flat commission. Values come from `config/costs.yaml`; every source there is TBD.
- Crypto costs (ADR-0023 D10, paper only): an order with `asset_class` crypto uses the `crypto:` section of `config/costs.yaml` instead: `half_spread_bps` and `slippage_bps` as above, plus a taker fee of `fee_taker_bps` x notional (25 bps; source `docs/ACCOUNT-FACTS.md`, Alpaca crypto fees, tier 1). A market order is a taker. `fee_maker_bps` (15) is validated but unused (no limit orders). Spread and slippage there are placeholders. No crypto section means crypto orders are refused. `sizing_buffer(asset_class)` reports the fraction the runner adds when sizing so an all-in buy still fits after costs.
- Fractional (ADR-0023 D12): default `SimBroker(..., fractional=True)`. Qty is rounded DOWN to 6 decimals before the governor; an order under $1 notional is refused (logged as a `refusal`, source `broker`). `fractional=False` refuses non-whole us_equity qty (back-compat). Crypto is always fractional. Positions are rounded to 9 decimals so sell-all leaves no float dust.
- Long only, cash only. Realised P&L uses average cost, net of fees.
- Tax: a flat short-term rate (`short_term_tax_rate`, marked TBD-owner; tax treatment is an owner question) applied to net positive realised P&L in `tax_report()` only. It does not change cash or equity. No loss carry-forward, wash sales or long-term rate.
- Governor account state: cumulative loss = max(0, starting cash - equity); daily loss = fall from the session-start equity; orders today = orders accepted this session.

## Not covered

Partial fills, liquidity limits, limit/stop orders, maker fills, crypto spreads measured from data, options, shorting, dividends.

## Tests that prove it (`tests/test_broker.py`)

- `test_fill_at_next_bar_open_not_signal_bar_close`, `test_order_cannot_fill_on_its_own_signal_bar`.
- `test_costs_are_deducted_both_ways` (spread, slippage, commission, realised P&L).
- `test_tax_is_reporting_only_not_cash`, `test_tax_zero_on_net_loss`.
- `test_governor_refusal_is_written_to_ledger_as_refusal`, `test_governor_position_cap_applies`, `test_permanent_stop_after_losses_refuses_buys_allows_reducing_sell`, `test_orders_today_resets_each_session`.
- `test_accepted_order_and_fill_are_logged`, `test_insufficient_cash_and_no_short`, `test_equity_marks_to_close`.
- `tests/test_fractional_crypto.py`: crypto fee and spread per asset class, no crypto costs refused, no crypto shorting, fractional round-down, under-$1 refusal, whole-shares flag, sell-all without dust, crypto backtest, skipped-order ledger notes.
- `test_costs_file_loads_and_is_marked_placeholder`, `test_bad_costs_rejected`.
