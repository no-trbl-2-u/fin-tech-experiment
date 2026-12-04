# Spec: risk governor

Code: `engine/governor.py`, `config/limits.yaml`. Status: draft. Written from the code, its tests and the ADRs on 2026-12-04; it describes what the code does and decides nothing. Chunk 02.4 then changed the blocked-symbol rule (rules 3 and 3a below), as `CHARTER.md` s2 requires. The governor is the order check of ADR-0013 (Accepted) and `CHARTER.md` s4.

Words used here:

- **Governor**: plain code, not a person and not the AI, that can refuse any order (`docs/GLOSSARY.md`).
- **Fail closed**: when anything is missing, malformed or broken, the answer is "refused".
- **Equity**: what the account is worth now (cash plus positions). The caller supplies it.
- **Notional**: the dollar size of an order: qty x `est_price`, x 100 for `us_option`.
- **Reducing sell**: a sell whose qty is no larger than the qty held of that symbol. It can only shrink a holding.
- **Opening order**: every other order: any buy, and any sell larger than the qty held.

## What it does

- `check(order, account_state, limits)` returns `Decision(allowed, reasons)`. `allowed` is true only when `reasons` is empty. It reads no file, calls no network and keeps no memory between calls: the answer depends only on the three arguments.
- `check` never raises. Any error inside it becomes a refusal with the reason `governor error, refused: <error type>: <message>`.
- `load_limits(path)` reads a limits file and validates it. A path ending in `.json` is read as JSON; anything else as YAML. A missing file, bad syntax, a missing YAML library or any invalid key raises `LimitsError`. There is no default and no fallback: without a valid file there are no limits to pass to `check`.
- `check` validates `limits` again on every call (`validate_limits`), so a limits mapping that was changed or built in memory gets the same checks as the file. Invalid limits refuse the order.

### Order of checks

1. **Limits are validated.** Invalid: refused with `governor error, refused: LimitsError: ...`.
2. **Inputs are validated**, in this order, and the first failure stops the check with that single reason:
   - `order` and `account_state` must both be mappings: `malformed input`.
   - `symbol` a non-blank string: `malformed: symbol`.
   - `side` is `buy` or `sell`: `malformed: side`.
   - `asset_class` a non-empty string: `malformed: asset_class`.
   - `order_type` is one of `market`, `limit`, `stop`, `stop_limit`: `malformed: order_type`.
   - `qty` a positive finite number: `qty must be a positive number`.
   - `est_price` a positive finite number: `missing or invalid est_price`.
   - `account_state`: `positions` a mapping of finite numbers; `equity` a finite number, zero or more; `cash`, `cumulative_loss_usd` and `today_loss_usd` finite numbers; `orders_today` a whole number, zero or more. Otherwise `malformed: account_state`.
   - `true` and `false` never count as numbers. Text such as `"1"` is not a number. Extra fields are ignored.
3. **The rules below all run**, in the order of the table, and every broken rule adds its reason. One refusal can carry several reasons.

The qty held is looked up in `positions` under the symbol as written, then under the symbol trimmed at both ends and in capitals; not found means 0. (Rule 3 compares the symbol differently: with every whitespace character removed.)

### Rules

Each rule adds one refusal reason. "Test" names are in `tests/test_governor.py` unless a file is given.

| # | Rule | Limit key | Refuses when | Refusal reason | ADR | Test |
|---|---|---|---|---|---|---|
| 1 | Live needs arming | `mode`, `armed` | `mode` is `live` and `armed` is not `true`. Applies to every order. | `live mode refused: not armed` | ADR-0013 (Accepted) | `test_live_requires_armed` |
| 2 | Asset class allowed | `allowed_asset_classes` | The order's `asset_class` is not in the list. The match is exact (case matters). | `asset class not allowed: <class>` | ADR-0010 (Accepted) | `test_asset_class_not_allowed` |
| 3 | Blocked symbol | `blocked_symbols`, plus `ANT` built into the code | The blocked set is the list plus `ANT`. `ANT` is always in it (`ALWAYS_BLOCKED` in the code), whatever the limits hold, an empty list included. Before comparing, every whitespace character (spaces, tabs, line ends, at the ends or inside) is removed from the symbol and from each list entry, and both are put in capitals. Refused when (a) the symbol is in the blocked set; or (b) the symbol is an OCC option contract (1 to 6 letters or dots, 6 digits, `C` or `P`, 8 digits) whose leading letters are in the set, which covers the padded form `ANT   261218C00100000` as well as the compact `ANT261218C00100000`; or (c) the symbol starts with letters that are in the set, followed by any character that is not a letter (`ANT261218C100`, `ANT_...`, `ANT.W`, `ANT/USD`). The asset class does not matter. Applies to buys and to every sell, a reducing sell included. A longer ticker that only starts with or contains a blocked one (`ANTX`, `PLANT`, an option on `ANTS`) is not blocked. | `symbol blocked (ADR-0003): <symbol>` | ADR-0003 (Accepted), `CHARTER.md` s2 | `test_real_limits_file_blocks_ant`, `test_shakedown_limits_file_blocks_ant`, `test_ant_refused_however_it_is_written`, `test_ant_refused_even_when_the_block_list_lacks_it`, `test_padded_option_on_a_listed_symbol_is_blocked`, `test_block_does_not_catch_other_tickers`, `test_padded_option_on_an_unblocked_symbol_still_passes`, `test_blocklist_case_insensitive`, `test_blocklist_covers_options_on_blocked_underlying`, `test_blocklist_does_not_catch_longer_tickers` |
| 3a | Option symbol is recognised | none | The `asset_class` is `us_option` and the symbol, with whitespace removed and in capitals, is not an OCC option contract as in rule 3 (b). The underlying cannot be worked out, so rule 3 cannot be applied; the order is refused. An option on a symbol that is not blocked, written in the compact or the padded form, passes this rule. Orders of any other asset class are not checked by it. | `option symbol not recognised, underlying unknown: <symbol>` | none (a code safeguard for rule 3) | `test_option_whose_underlying_cannot_be_worked_out_is_refused`, `test_padded_option_on_an_unblocked_symbol_still_passes`, `test_stock_orders_are_not_asked_for_an_option_symbol` |
| 4 | No shorting | `allow_short` | A sell larger than the qty held, while `allow_short` is `false`. | `would create or increase a short; shorting not allowed` | ADR-0010 (Accepted) | `test_short_refused_unless_allowed` |
| 5 | Permanent stop | `permanent_stop_usd` | `cumulative_loss_usd` is at or above the key, and the order is an opening order. Reducing sells pass. | `permanent stop reached (ADR-0005): only position-reducing sells allowed` | ADR-0005 (Accepted) | `test_permanent_stop_blocks_buys_allows_reducing_sells`; in a broker: `tests/test_broker.py::test_permanent_stop_after_losses_refuses_buys_allows_reducing_sell` |
| 6 | Daily loss stop | `daily_loss_stop_pct` or `daily_loss_stop_usd` | `today_loss_usd` is at or above the stop, and the order is an opening order. Reducing sells pass. With the `_pct` key the stop is that percent of the equity passed in with this order (the current equity, not the equity at the start of the day). With the `_usd` key it is that dollar amount. | `daily loss stop reached: opening orders refused` | ADR-0017, ADR-0024 (both Accepted) | `test_daily_loss_stop_pct`, `test_daily_loss_stop_legacy_usd_only` |
| 7 | Order size cap | `max_order_pct` or `max_order_usd` | The notional is above the cap, and the order is an opening order. Reducing sells are exempt, so an exit is never refused for size. With `_pct` the cap is that percent of current equity; with `_usd` it is that dollar amount. Exactly at the cap passes. | `order notional exceeds max_order_pct of equity` or `order notional exceeds max_order_usd` | ADR-0027 (Proposed) | `test_config_order_cap_is_100_pct_of_equity`, `test_max_order_usd`, `test_reducing_sell_is_exempt_from_max_order_usd`, `test_buy_over_max_order_usd_still_refused_when_holding`, `test_option_multiplier` |
| 8 | Position cap | `max_position_pct`, `index_etf_symbols`, `crypto_exempt_symbols` | Buys only. Refused when equity is zero, or when (qty held + qty) x `est_price` (x 100 for `us_option`) is above the cap percent of equity. The whole resulting position is valued at this order's `est_price`. The cap is `max_position_pct`, or 100 for an exempt symbol. Exempt means: `asset_class` is `us_equity` and the symbol is in `index_etf_symbols`, or `asset_class` is `crypto` and the symbol is in `crypto_exempt_symbols`. A listed symbol under any other asset class is not exempt. | `resulting position exceeds max_position_pct of equity` | ADR-0017 (Accepted); the crypto list and three of the ETFs rest on ADR-0029 (Proposed) | `test_max_position_pct`, `test_index_etf_exempt_from_position_cap_but_not_others`, `test_crypto_exempt_symbols_only_for_crypto`; in a broker: `tests/test_broker.py::test_governor_position_cap_applies` |
| 9 | Stop price is sane | none | The order has a `stop_price` field that is not a positive finite number. Applies to every order that carries the field. | `invalid stop_price` | none (a code safeguard for rule 10) | `test_bad_stop_price_refused` |
| 10 | Risk per trade | `risk_per_trade_pct` | Only when the order carries a valid `stop_price`, is an opening order, and the key is present. Refused when qty x the gap between `est_price` and `stop_price` (x 100 for `us_option`) is above the key's percent of equity. No `stop_price` means no check. Reducing sells are not checked. | `planned loss (qty x \|est_price - stop_price\|) exceeds risk_per_trade_pct of equity` | ADR-0017 (Accepted) | `test_risk_per_trade` |
| 11 | Orders per day | `max_orders_per_day` | `orders_today` is at or above the key. Applies to every order, reducing sells included, so this rule can refuse an exit. | `max_orders_per_day reached` | ADR-0027 (Proposed) | `test_orders_per_day`; the count itself: `tests/test_broker.py::test_orders_today_resets_each_session`, `tests/test_alpaca_adapter.py::test_daily_order_count_comes_from_ledger` |

Across the rules: bad inputs and bad limits are covered by `test_bad_order_fails_closed`, `test_missing_order_fields_fail_closed`, `test_bad_state_fails_closed`, `test_missing_state_keys_fail_closed`, `test_garbage_inputs_never_raise` and `test_invalid_limits_fail_closed_in_check`. Several reasons on one refusal: `test_reasons_accumulate`. A plain order under the real file passes: `test_baseline_allowed`.

### Limit keys

These are all the keys `load_limits` checks. A key not in this table is ignored without error (no test covers that).

| Key | Needed? | Must be | In `config/limits.yaml` | ADR | Test of the validation |
|---|---|---|---|---|---|
| `permanent_stop_usd` | yes | a number above 0 | 2000 | ADR-0005 (Accepted) | `test_load_limits_fail_closed` (missing; not a number), `test_config_values_per_adrs` (value) |
| `mode` | yes | `paper` or `live` | `paper` | ADR-0013 (Accepted) | `test_load_limits_fail_closed` (missing; `yolo`) |
| `armed` | yes | `true` or `false`, not text | `false` | ADR-0013 (Accepted) | `test_load_limits_fail_closed` (missing; text), `test_live_requires_armed` |
| `allow_short` | yes | `true` or `false`, not text | `false` | ADR-0010 (Accepted) | `test_load_limits_fail_closed` (missing only). A value that is not true/false: no test. |
| `allowed_asset_classes` | yes | a list of non-empty text; may be empty | `us_equity`, `crypto`, `us_option` | ADR-0010 (Accepted) | `test_load_limits_fail_closed` (missing only). Not a list: no test. |
| `blocked_symbols` | yes | a list of non-empty text; may be empty, and `ANT` is blocked all the same (rule 3) | `ANT` | ADR-0003 (Accepted) | `test_load_limits_fail_closed` (missing; text instead of a list); the real files name `ANT`: `test_real_limits_file_blocks_ant`, `test_shakedown_limits_file_blocks_ant` |
| `max_position_pct` | yes | a number above 0, at most 100 | 25 | ADR-0017 (Accepted) | `test_load_limits_fail_closed` (missing; 500). Zero or negative: no test. |
| `index_etf_symbols` | no; absent means no exempt ETFs | a list of non-empty text | SPY, VOO, VTI, IVV, QQQ, IWM, IEF | ADR-0017 (Accepted) for the first four; ADR-0029 (Proposed) for QQQ, IWM, IEF | `test_load_limits_fail_closed` (text instead of a list). Absent key: no test. |
| `crypto_exempt_symbols` | no; absent means no exempt crypto | a list of non-empty text | BTC/USD, ETH/USD | ADR-0029 (Proposed) | `test_load_limits_fail_closed` (text instead of a list); absent key loads: `test_shakedown_limits_still_load` |
| `risk_per_trade_pct` | no; absent means rule 10 never runs | a number above 0, at most 100 | 0.5 | ADR-0017 (Accepted) | `test_load_limits_fail_closed` (0). Above 100, and the absent key: no test. |
| `daily_loss_stop_pct` | exactly one of this and the next | a number above 0, at most 100 | 10 | ADR-0017 (Accepted) | `test_both_or_neither_daily_stop_key_refused`, `test_load_limits_fail_closed` (101). Zero or negative: no test. |
| `daily_loss_stop_usd` | exactly one of this and the previous | a number above 0 | not used | none; the code calls it "legacy" | `test_daily_loss_stop_legacy_usd_only`, `test_both_or_neither_daily_stop_key_refused`. A bad value: no test. |
| `max_order_pct` | exactly one of this and the next | a number above 0, at most 100 | 100 | ADR-0027 (Proposed) | `test_both_or_neither_order_cap_key_refused`. A bad value (zero, negative, above 100, text): no test. |
| `max_order_usd` | exactly one of this and the previous | a number above 0 | not used (used in `config/limits.shakedown.yaml`) | ADR-0027 (Proposed) | `test_both_or_neither_order_cap_key_refused`. A bad value: no real test; see the note below. |
| `max_orders_per_day` | yes | a whole number, 0 or more, not true/false. 0 refuses every order. | 50 | ADR-0027 (Proposed) | `test_load_limits_fail_closed` (missing; -1). A fraction, true/false, and 0: no test. |

Loading as a whole: a missing file, broken YAML and a file that is not a mapping are covered by `test_load_limits_fail_closed`. The second limits file loads: `test_shakedown_limits_still_load`. Reading a `.json` file: no test.

Note on `max_order_usd`: `test_load_limits_fail_closed` sets `max_order_usd` to text and expects an error. It gets one, but for a different reason: the test file already has `max_order_pct`, so the error is "exactly one of the two keys". The "must be a positive number" check for an order cap is not exercised by any test.

### Where it is called from

- `check` has two callers. `SimBroker.submit` (`engine/broker.py`) and `AlpacaPaperBroker.submit` (`engine/alpaca_adapter.py`) both call it before anything is sent, write a refusal to the ledger with source `governor`, and treat an error while preparing the call as a refusal too. Tests: `tests/test_broker.py::test_governor_refusal_is_written_to_ledger_as_refusal`, `tests/test_alpaca_adapter.py::test_governor_refusal_blocks_submit_and_writes_refusal`, `tests/test_backtest.py::test_governor_refusals_in_a_run_are_logged_and_no_trade_happens`, `tests/test_daily_paper_run.py::test_governor_refusal_is_logged_and_not_sent`, `tests/test_fractional_crypto.py::test_adapter_crypto_still_governor_checked_and_no_shorting`.
- Each broker runs its own checks before the governor (the simulated broker rounds qty down and refuses an order under $1; the Alpaca adapter checks the stop flag, takes only `us_equity` and `crypto` market orders, and refuses a fractional order under $1 and a crypto sell larger than the holding). An order refused there never reaches the governor. See `sim-broker.md` and `alpaca-adapter.md`.
- Cancels do not go through the governor (`alpaca-adapter.md`, `cancel_stale`).
- `load_limits` is called by `engine/grid.py`, `scripts/run_backtest.py`, `scripts/forward_sim.py` and `scripts/daily_paper_run.py`. Each loads the file once and hands the result to a broker.
- The caller, not the governor, works out the account state:

| Field | `SimBroker` | `AlpacaPaperBroker` |
|---|---|---|
| `cumulative_loss_usd` | starting cash minus equity, never below 0 | deposited amount minus equity, never below 0 (`tests/test_alpaca_adapter.py::test_governor_sees_account_losses`) |
| `today_loss_usd` | equity at the start of the session minus equity, never below 0 | Alpaca's `last_equity` minus equity, never below 0 |
| `orders_today` | orders that passed the governor in the current session, including ones the simulated broker then rejects; reset at each new session | ledger `order` records from this adapter dated today in UTC. The record is written before the order is sent, so an order Alpaca rejects still counts. |

In both, an order the governor refuses is not counted toward `orders_today`.

- Neither broker passes a `stop_price` to the governor: the `Order` type has no such field. So rules 9 and 10 cannot fire through either broker today. ADR-0017 expects this ("none, because buy-and-hold and the trend rule have no planned exit").

## Stand-ins and undecided

- **Order size cap and orders per day are stand-ins.** `max_order_pct` (and its alternative `max_order_usd`) and `max_orders_per_day` take their values (100% of equity; 50 a day) from ADR-0027, which is Proposed, not Accepted. `CHARTER.md` s9 lists "maximum order size and orders per day" as not decided. Until the owner accepts ADR-0027 these are not owner limits.
- **The three added ETFs and the crypto list** (QQQ, IWM, IEF; BTC/USD, ETH/USD) rest on ADR-0029, also Proposed.
- **A drawdown halt is undecided** (`CHARTER.md` s9). A drawdown halt would stop trading after a set fall from the account's highest value. The governor has no such rule and `load_limits` accepts no key for one.

## Differences from the ADRs

Listed plainly. Items 8 and 9 were closed in code by chunk 02.4, because `CHARTER.md` s2 already decides them; nothing else here was changed, and each remaining item is for the owner to rule on.

1. **The permanent stop is not permanent in code.** ADR-0005 says the experiment "stops for good" at $2,000 lost. The governor has no memory. It refuses opening orders only while the `cumulative_loss_usd` it is handed is at or above the limit. Both brokers compute that as deposits minus current equity, so if equity recovers, the number drops and buys are allowed again. Nothing latches the stop.
2. **After the permanent stop, reducing sells are still allowed.** ADR-0005 does not say either way. The code's own note calls this a judgement call, made so the system can cut risk after the stop.
3. **The daily loss stop is a percent of current equity.** ADR-0017 says "10% of equity" and does not say which equity. The code uses the equity passed with the order, which already includes today's loss, not the equity at the start of the day. The stop is therefore slightly tighter than 10% of the morning's value.
4. **A fixed-dollar daily stop still loads.** ADR-0017 chose a percent over a fixed dollar amount. The code still accepts `daily_loss_stop_usd` in place of the percent key.
5. **The daily stop blocks more than buys.** ADR-0024 says "new buys are blocked" and sells are allowed. The code blocks every opening order, which also covers a sell larger than the holding. With `allow_short: false` such a sell is refused anyway, so today the result is the same.
6. **The exempt list is longer than the accepted ADR.** ADR-0017 (Accepted) exempts SPY, VOO, VTI and IVV. `config/limits.yaml` also exempts QQQ, IWM, IEF, BTC/USD and ETH/USD under ADR-0029 (Proposed), and the code honours whatever the file lists.
7. **The position cap covers buys only.** ADR-0017 says "largest single position: 25% of equity". A sell is never checked against it, so a short position would have no position cap. Shorting is off (`allow_short: false`), so this has no effect today.
8. (Closed by chunk 02.4.) The symbol block was only what the file listed, and an empty list unblocked `ANT`. `ANT` is now built into the code and both limits files are tested to name it; see rule 3.
9. (Closed by chunk 02.4.) Options on a blocked symbol were caught in the compact form only; the padded form `ANT   261218C00100000` passed. Whitespace is now removed before the comparison, and an option whose underlying cannot be worked out is refused; see rules 3 and 3a.
10. **Orders per day: the day is not defined by an ADR.** ADR-0027 says "every order sent ... filled or not". The governor only compares a number it is given. The simulated broker counts per session; the Alpaca adapter counts per UTC date, not per market day.
11. **Comments name the wrong status.** `engine/governor.py` and both limits files call ADR-0017 "Proposed"; `docs/adr/README.md` lists it as Accepted. The header of `config/limits.yaml` says stand-in keys are "marked PLACEHOLDER", but no key in that file carries the mark.

ADR-0022 (Accepted) sets the kill switch (disabling the workflow; the `config/STOP` flag also exists). The governor takes no part in it: it reads no flag. The stop flag is checked by the Alpaca adapter and the daily run, and is to be described in `docs/specs/stop-flag.md` (not yet written).

## Not covered

A drawdown halt; any latch that keeps a stop tripped; a kill switch or the stop flag; cash checks (the brokers do those); limits on short positions beyond the on/off switch; open orders not yet filled (only held positions count toward the position cap and toward "reducing"); per-symbol caps other than 25% or 100%; changing limits while running (the dashboard dials of ADR-0017); who may edit `config/limits.yaml`.

## Tests that prove it

- `tests/test_governor.py`: every test named in the two tables above.
- In the callers: `tests/test_broker.py`, `tests/test_alpaca_adapter.py`, `tests/test_backtest.py`, `tests/test_daily_paper_run.py` and `tests/test_fractional_crypto.py`, as named under "Where it is called from".
- Behaviour with no test: unknown keys ignored; `.json` limits files; `allow_short` not true/false; `allowed_asset_classes` not a list; zero or negative `max_position_pct` and `daily_loss_stop_pct`; `risk_per_trade_pct` above 100; any bad value of `max_order_pct`, `max_order_usd` or `daily_loss_stop_usd`; `max_orders_per_day` as a fraction, as true/false, or as 0; `index_etf_symbols` or `risk_per_trade_pct` absent; rule 11 refusing a reducing sell; rules 5 and 6 refusing a sell larger than the holding on their own (the one test case is also refused by rule 4); the x 100 option multiplier in rules 8 and 10 (only rule 7 is tested with it); a symbol in letters that only look like the Latin ones (full-width or Cyrillic), which rule 3 does not fold.
