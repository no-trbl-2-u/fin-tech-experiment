# Spec: simulated broker

Code: `engine/broker.py`, `config/costs.yaml`. Status: draft. Cost model version: `COST_MODEL` = 1 (see "Scaled costs and the cost model version"). The cost numbers are engineering estimates, not owner decisions; each is marked in `config/costs.yaml` as a source or an assumption.

## What it does

- `Broker` protocol: `submit(order) -> Fill | Rejection | Pending`, `positions()`, `cash()`, `equity()`.
- `SimBroker.submit` runs `engine.governor.check` first. A refusal is written to the ledger as `refusal` (source `governor`) and nothing trades. An order is written as `order` only once the broker's own checks at the fill have passed (so an order the broker refuses leaves a `refusal` row and no `order` row), a fill as `fill`, a broker-side rejection (no cash even for the smallest clipped buy, no shares, bad fill bar, a fill price that is not a positive finite number, money moved under $1) as `refusal` (source `broker`). A broker-refused order still uses a daily order slot (conservative; 24.19, D32).
- Fills happen at the open of the session the runner has begun (`begin_session`). An order must carry `signal_date`; the fill bar must be strictly later, else rejected. A fill never uses the bar that produced the signal.
- Cost: buys fill at open x (1 + (half-spread + slippage) bps), sells at open x (1 - ...), plus a flat commission. Values come from `config/costs.yaml`, where each one is marked `SOURCE` or `ASSUMPTION` (checked 2026-12-04): `half_spread_bps` 0.5 is measured (Alpaca SIP quotes for SPY, a small sample, SPY only), `commission_usd` 0 is sourced (`docs/ACCOUNT-FACTS.md`), and `slippage_bps` 1.0 is an assumption, not measured. No chunk of plan 14 changes those numbers: measured costs are the owner's.
- Crypto costs (ADR-0023 D10, paper only): an order with `asset_class` crypto uses the `crypto:` section of `config/costs.yaml` instead: `half_spread_bps` and `slippage_bps` as above, plus a taker fee of `fee_taker_bps` x notional (25 bps; source `docs/ACCOUNT-FACTS.md`, Alpaca crypto fees, tier 1). A market order is a taker. `fee_maker_bps` (15) is validated but unused (no limit orders). Spread and slippage there are placeholders. No crypto section means crypto orders are refused. `sizing_buffer(asset_class)` reports the fraction the runner adds when sizing so an all-in buy still fits after costs.
- Fractional (ADR-0023 D12): default `SimBroker(..., fractional=True)`. Qty is rounded DOWN to 6 decimals before the governor; the money moved is tested against $1 at the fill price (a buy cut to the cash at hand and an exit included; an exit under $1 stays refused, as Alpaca does) and refused under it (logged as a `refusal`, source `broker`). `fractional=False` refuses non-whole us_equity qty (back-compat). The backtest runner (`engine/backtest.py`, `run` and `run_multi`) cuts each whole-share buy to the whole shares the cash at hand pays for at the session's open plus modelled costs, so a gap up or a switch does not get the buy refused (24.18, D31); the fractional path is unchanged. Crypto is always fractional. Clipping (26.11, D84; `cost_model` unchanged, as the price and fee rules are): a fractional buy short of cash at the open is filled for the cash (equity and crypto) and refused only when nothing is affordable. An equity buy gives up the flat commission first and fills `floor((cash - fee) / price)` to 6 decimals; a crypto buy solves for the taker fee, which is a share of the notional, and fills the largest 6-decimal qty with `qty x price x (1 + fee_taker_bps / 10,000)` not over the cash, so the cash left is under the cost of one more step. Either way the fill is written with a `note` carrying `clipped_buy`, `filled_qty` and the reason `cash short at the open`, and no refusal is counted; the $1 minimum then applies to the clipped notional. Nothing affordable (the cash does not pay one 6-decimal step, or does not cover the flat fee) is the refusal `insufficient cash`. Whole-share (`fractional=False` equity) and option buys are never clipped: they are refused when the cash falls short. Positions are rounded to 9 decimals so sell-all leaves no float dust.
- Long only, cash only. Realised P&L uses average cost, net of fees.
- Tax: a flat short-term rate (`short_term_tax_rate` in `config/costs.yaml`: since ADR-0025 the default of the tax dial, no longer "TBD-owner") applied to net positive realised P&L in `tax_report()` only. See "Which tax rate is used where". It does not change cash or equity. No loss carry-forward, wash sales or long-term rate.
- Governor account state: cumulative loss = max(0, starting cash - equity); daily loss = fall from the session-start equity; orders today = orders accepted this session.

## Cash at the risk-free rate (plan spec 18, chunk 18.11)

- Off by default (`cash_rate=None`): cash earns nothing, as before.
- `SimBroker(..., cash_rate={date: simple daily rate})`: the first `begin_session` of each new date after the first credits the cash held overnight (if positive) with that date's rate, before any fill. Positions earn nothing extra. A date with no rate raises `BrokerError`.
- `interest` is the total credited. With `cash_rate` set, `tax_report()` taxes `realised_pnl + interest` and adds an `interest` key; without it the report is unchanged.
- Tests: `tests/test_cash_rate.py`.

## Scaled costs and the cost model version

Chunk 14.3 of plan 14 (part of acceptance A2).

- `scale_costs(costs, multiplier)` returns a copy of a costs mapping with every cost multiplied by `multiplier`: `half_spread_bps`, `slippage_bps` and `commission_usd`, and, in the `crypto:` section when there is one, `half_spread_bps`, `slippage_bps`, `fee_taker_bps` and `fee_maker_bps`. `short_term_tax_rate` is not scaled: it is a reporting rate, not a cost. Any other key is carried over as it is.
- The input is not altered and shares nothing with the copy (the `crypto` mapping is copied too). A multiplier of 1 gives an equal copy. A whole-number multiplier keeps whole numbers whole (25 bps doubled is 50).
- It raises `BrokerError` when the costs do not pass `validate_costs`, or when the multiplier is not a finite number, 0 or more (a boolean and text are refused). 0 is allowed and gives no costs. The copy is not checked again: a crypto fee scaled past 10,000 bps is refused later, by `SimBroker`.
- Who calls it: `scripts/forward_sim.py`, for the second run of each rule and of the benchmark at twice the costs (`docs/specs/loop-log.md`, "Cost sweep in the forward file"). Since chunk 14.4, `engine/grid.py` too: its `cost_multiplier` dial calls this helper in place of its own three-key loop, so the dial now scales the `crypto:` section as well (`docs/specs/grid.md`, "What changed for a crypto grid"), and the grid and `scripts/run_backtest.py` use it for their own doubled run (`docs/specs/grid.md` and `docs/specs/backtest-metrics.md`, "Doubled costs and the fragile mark").
- `STRESS_MULTIPLIER` is the integer `2`: the multiplier of the second run in the grid and the backtest script. `scripts/forward_sim.py` holds the same number under the same name; a test keeps the two equal. `stress_mark(total_return, benchmark_return, stressed_total_return, stressed_max_drawdown, stressed_benchmark_return, multiplier)` returns the `stressed` object and the `fragile` mark of one result, in the forward file's shape: a rule beats its benchmark when its total return is at least the benchmark's (a tie counts); fragile is true when it beats at the base costs and not at the scaled ones, false when at both, null when not at the base costs.
- `COST_MODEL` is an integer, `1`. It numbers how costs are applied: the price and fee rules of `SimBroker.submit` above. Any later change to those rules raises it by one. A change to a number in `config/costs.yaml` does not: outputs record the numbers themselves as `costs_used`. An output writes the version as `cost_model`. A result with no `cost_model` is from before 14.3; its model is "not known", which is not the same as 1 checked.

## Which tax rate is used where

Chunk 14.5 of plan 14 (part of acceptance A3). There are two rates. Neither changes cash, equity, a fill or the gate: tax is reporting only (ADR-0025), and the rule is the same everywhere: the rate times net realised gains, open positions untaxed, a net realised loss gives no credit (`engine.metrics.after_tax_return`).

| Rate | Where it is written | Who reads it | What it is for |
|---|---|---|---|
| The dial default | `short_term_tax_rate` in `config/costs.yaml` (ADR-0025 point 2) | `SimBroker.tax_report()`, `engine/grid.py` (`after_tax_total_return` and `tax_dial.default`), `scripts/run_backtest.py`, the check-in dashboard's tax dial | Grids, backtests and the check-in dashboard. A starting point for a dial the reader can move. |
| The forward rate | `short_term_tax_rate` in a file named with `--tax`; the owner's is `config/tax.yaml`, made from `config/tax.example.yaml` | `engine.tax.load_rate`, called by `scripts/loop_scorecard.py --tax` only | The after-tax line of the daily scorecard (`docs/specs/loop-log.md`, "After tax in the scorecard"). |

- The forward rate never falls back to the dial default. With no forward rate there is no after-tax line.
- `scripts/forward_sim.py` applies no rate. It writes each run's `realised_pnl` (from `SimBroker.realised_pnl`), `start_equity` and `end_equity`, and the scorecard does the sum. `costs_used` in the forward file still shows the dial default, because the costs file holds it; nothing in the forward path uses that number.
- `scale_costs` scales neither rate.
- `engine.tax.load_rate(path)` returns `(rate, None)`, the rate a float from 0 to 1, or `(None, reason)`. A missing file is no rate (`there is no tax file`). A file that is there but wrong is no rate with the reason: not YAML or not readable, not a mapping, no `short_term_tax_rate`, not a number (text, a number in quotes, nothing, `true`), or not from 0 to 1 (a percentage such as 30 for 30% is refused; it is written 0.3). It never raises for a bad file, and a reason never repeats what the file holds. The path is always given: no code names `config/tax.yaml` as a default.
- `config/tax.example.yaml` documents the file. Its value is the placeholder `WRITE-YOUR-RATE-HERE`, which `load_rate` refuses as not a number. No chunk creates `config/tax.yaml` or writes a rate; the owner does. Whether that file is committed is the owner's open question in plan 14.
- The forward rate is written to the scorecard file. It is not printed by `loop_scorecard.py`, not logged, and not repeated in chat.
- Tests (`tests/test_tax.py`): a made-up rate in a temporary file. `test_load_rate_reads_a_number_from_0_to_1`, `test_a_missing_file_is_no_rate`, `test_a_file_that_is_there_but_wrong_is_no_rate_with_the_reason`, `test_every_reason_is_a_sentence_of_its_own_and_none_repeats_what_the_file_holds`, `test_a_folder_in_place_of_the_file_is_no_rate`, `test_the_example_file_as_it_ships_is_refused_and_holds_no_number`, `test_no_chunk_ships_the_owners_file_and_nothing_reads_it_by_default`.

## Not covered

Partial fills (beyond the one clip of a fractional buy to the cash), liquidity limits, limit/stop orders, maker fills, crypto spreads measured from data, shorting, dividends. Options (`asset_class: us_option`) are filled by the option model when `SimBroker(..., options=...)` is given: `docs/specs/options-fill.md`.

## Tests that prove it (`tests/test_broker.py`)

- `test_fill_at_next_bar_open_not_signal_bar_close`, `test_order_cannot_fill_on_its_own_signal_bar`.
- `test_costs_are_deducted_both_ways` (spread, slippage, commission, realised P&L).
- `test_tax_is_reporting_only_not_cash`, `test_tax_zero_on_net_loss`.
- `test_governor_refusal_is_written_to_ledger_as_refusal`, `test_governor_position_cap_applies`, `test_permanent_stop_after_losses_refuses_buys_allows_reducing_sell`, `test_orders_today_resets_each_session`.
- `test_accepted_order_and_fill_are_logged`, `test_insufficient_cash_and_no_short`, `test_equity_marks_to_close`.
- `tests/test_fractional_crypto.py`: crypto fee and spread per asset class, no crypto costs refused, no crypto shorting, fractional round-down, under-$1 refusal, whole-shares flag, sell-all without dust, crypto backtest, skipped-order ledger notes.
- `test_costs_file_loads_and_is_marked_placeholder`, `test_bad_costs_rejected`.
- Scaled costs: `test_scale_costs_doubles_every_cost_and_leaves_the_tax_rate`, `test_scale_costs_returns_a_copy_and_never_alters_its_input`, `test_scale_costs_without_a_crypto_section_adds_none`, `test_scale_costs_on_the_repo_costs_file_scales_what_the_broker_charges`, `test_scale_costs_refuses_a_multiplier_that_is_not_a_number_0_or_more`, `test_scale_costs_refuses_costs_it_cannot_read`, `test_cost_model_is_an_integer_starting_at_1`.
- The doubled run's mark: `test_stress_mark_is_fragile_only_when_the_lead_is_lost_at_doubled_costs`, `test_stress_mark_counts_a_tie_as_a_beat_at_both_cost_levels`, `test_stress_multiplier_is_2_and_the_forward_simulation_uses_the_same_number`.
