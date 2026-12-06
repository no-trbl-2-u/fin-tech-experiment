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
| 5a | Permanent stop is latched | none (the flag `permanent_stop_latched` in `account_state`, kept by `engine/safety.py`) | The flag is `true` and the order is an opening order. Reducing sells pass. The flag is optional: absent means not latched, and a value that is not `true` or `false` is `malformed: account_state`. | `permanent stop latched (ADR-0038): opening orders refused until the owner clears it` | ADR-0038 (Accepted) | `tests/test_safety.py::test_governor_refuses_opening_orders_when_the_permanent_stop_is_latched`, `test_latch_flag_must_be_a_bool` |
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
- The caller, not the governor, works out the account state. Both brokers take an optional `safety` (an `engine.safety.Safety`) and, when it is given, add the latch fields to the state (see "Latches"). It is off by default, so backtests and grids run without latches:

| Field | `SimBroker` | `AlpacaPaperBroker` |
|---|---|---|
| `cumulative_loss_usd` | starting cash minus equity, never below 0 | deposited amount minus equity, never below 0 (`tests/test_alpaca_adapter.py::test_governor_sees_account_losses`) |
| `today_loss_usd` | equity at the start of the session minus equity, never below 0 | Alpaca's `last_equity` minus equity, never below 0 |
| `orders_today` | orders that passed the governor in the current session, including ones the simulated broker then rejects; reset at each new session | ledger `order` records from this adapter dated today in UTC. The record is written before the order is sent, so an order Alpaca rejects still counts. |

In both, an order the governor refuses is not counted toward `orders_today`.

- Neither broker passes a `stop_price` to the governor: the `Order` type has no such field. So rules 9 and 10 cannot fire through either broker today. ADR-0017 expects this ("none, because buy-and-hold and the trend rule have no planned exit").

## Latches (chunk 13.4, ADR-0038)

`check` keeps no memory, so a stop that must outlive a run is kept by `engine/safety.py` and handed to `check` as a field of `account_state`.

- `Safety(ledger, limits).observe(equity, cumulative_loss_usd)` runs before each check, inside the broker's `_gov_state`. When `cumulative_loss_usd` is at or above `permanent_stop_usd` it sets the latch `permanent_stop`: a JSON file at `<ledger path>.latch-permanent_stop`, written whole or not at all, and one ledger `note` (`safety_latch_set`). It returns `{"permanent_stop_latched": <bool>}`.
- The latch does not lift when equity recovers, and a new process reads the same file. Anything at that path (a file, a folder) counts as latched.
- The owner clears it by deleting the file on the PC, the same way `config/STOP` is cleared. Nothing in the repo deletes it, and the loop never runs it. This default is queued in `plan/AUDIT.md` as `[needs-user-call]`.
- If `observe` cannot read or write what it needs it raises, and each broker turns an error while preparing the check into a refusal.
- Tests (`tests/test_safety.py`): the flag in the governor; the file set at the stop and noted once in a verifying ledger; the latch kept after a recovery and in a new process; clearing by deleting the file; a folder at the path; across two runs of the simulated broker, buys refused while latched and allowed once the file is removed.

## Pre-trade checks

Added by chunk 13.1 (`plan/13-safety-rails.md`, A3). This section describes; it adds no rule and no limit key, and it does not decide whether a missing check should be built. That is the owner's call.

A pre-trade check is a test an order must pass before it is sent. The list below is not this project's own. It is the list regulators give broker-dealers, used here as a yardstick. That rule (the SEC's market access rule, 15c3-5) binds broker-dealers, not this project; nothing here says the project must meet it.

Sources, both opened on 2026-12-04 (reference material under ADR-0001; pointed to by `research/pitch-sweep-2026-12-04/findings.json`, topic 34):

- **SEC**: staff "Responses to Frequently Asked Questions Concerning Risk Management Controls for Brokers or Dealers with Market Access", dated April 15, 2014, page modified June 6, 2014. https://www.sec.gov/files/faq-15c-5-risk-management-controls-bd.htm. Checks 1 to 8 come from its background section and questions 9 and 16.
- **FINRA**: "2026 FINRA Annual Regulatory Oversight Report", section "Market Access Rule" (no date printed on the page). https://finra.org/rules-guidance/guidance/reports/2026-finra-annual-regulatory-oversight-report/market-access-rule. Checks 9 to 11 come from its findings and effective practices.

How to read the table:

- **Governor rule** is a number from the "Rules" table above. The function is always `_check` in `engine/governor.py`, reached through `check`. Tests with no file named are in `tests/test_governor.py`.
- **Broker-side check** is a check outside the governor, with the spec that describes it.
- **Status** is one of: **covered** (a rule or a broker-side check does it, and a test proves it), **partly** (the last column says what is missing), **missing** (no code does it).
- Every "covered" and "partly" claim was checked against the code on 2026-12-04. "No test" means the code does it and nothing proves it.

| # | Pre-trade check (source) | Status | Governor rule and its test | Broker-side check, its spec and its test | What is missing |
|---|---|---|---|---|---|
| 1 | **Credit.** Refuse an order the account cannot pay for (SEC: pre-set credit threshold). | partly | None. The governor is handed `cash`, checks only that it is a number, and no rule uses it. Rule 7 caps a buy at a share of equity, not of cash. | Simulated broker: refuses with `insufficient cash` when the cost at the open is above the cash, or fills what the cash buys (`sim-broker.md`; `tests/test_broker.py::test_insufficient_cash_and_no_short`, `test_buy_with_no_affordable_qty_still_rejected`, `test_fractional_buy_short_of_cash_fills_what_cash_buys`). Alpaca adapter: none. | On the Alpaca path no code of ours compares an order with the cash before it is sent. An order the account cannot pay for goes to Alpaca, and refusing it is left to Alpaca (an error from Alpaca is logged as a refusal, source `alpaca`: `tests/test_alpaca_adapter.py::test_client_error_becomes_rejection_without_message`). The simulated broker's check runs after the `order` record is written, at the fill. |
| 2 | **Capital.** Refuse an order once losses or total exposure pass a pre-set threshold (SEC: pre-set capital threshold). | partly | Rule 5, permanent stop (`test_permanent_stop_blocks_buys_allows_reducing_sells`; `tests/test_broker.py::test_permanent_stop_after_losses_refuses_buys_allows_reducing_sell`). Rule 6, daily loss stop (`test_daily_loss_stop_pct`, `test_daily_loss_stop_legacy_usd_only`). Rule 8, cap on one position (`test_max_position_pct`). | Both brokers work out the loss figures the rules compare (table under "Where it is called from"; `tests/test_alpaca_adapter.py::test_governor_sees_account_losses`). | No cap on all positions added together (rule 8 is per symbol). The permanent stop latches only where a broker is given a `Safety` (chunk 13.4; `scripts/daily_paper_run.py` passes one). No drawdown halt (`CHARTER.md` s9, undecided). No rule for the live-stake stop of `CHARTER.md` s4 ($125 lost on the first $500, ADR-0021). |
| 3 | **Order size.** Refuse an order that is too large to be meant (SEC: erroneous orders, size). | covered | Rule 7, order size cap (`test_config_order_cap_is_100_pct_of_equity`, `test_max_order_usd`, `test_option_multiplier`). The input check refuses a qty that is not a positive finite number (`test_bad_order_fails_closed`). | Both brokers refuse an order under $1 (`sim-broker.md`, `tests/test_fractional_crypto.py::test_sim_under_one_dollar_is_refused_and_logged`; `alpaca-adapter.md`, `tests/test_fractional_crypto.py::test_adapter_refuses_fractional_under_one_dollar`). | Nothing against the source's wording. To know: the cap is a stand-in (ADR-0027, Proposed) set at 100% of equity, and reducing sells are exempt. Rule 10 (risk per trade) cannot fire through either broker, because no order carries a `stop_price`. |
| 4 | **Price.** Refuse an order whose price is far from the market (SEC: erroneous orders, price; FINRA: price thresholds that take account of the exchange's price bands). | partly | No rule. The input check refuses an `est_price` that is missing or not a positive finite number (`test_bad_order_fails_closed`, `test_missing_order_fields_fail_closed`). | Daily run: refuses to run when the newest completed bar is over 5 days old, so `est_price` is never older than that (`daily-run.md`; `tests/test_daily_paper_run.py::test_refuses_stale_bars`). Alpaca adapter: takes market orders only, so no price is ever sent (`alpaca-adapter.md`; `tests/test_alpaca_adapter.py::test_only_us_equity_and_crypto_market_orders`). | Nothing compares `est_price` with a second price (a live quote, the last trade, the exchange's bands). A wrong but positive `est_price` passes, and rules 7, 8 and 10 all size the order with it. The governor accepts `limit`, `stop` and `stop_limit` orders and reads no limit price for them (rule 9 checks only that a `stop_price`, if present, is a positive number). |
| 5 | **Too many orders in a short time.** Refuse orders past a size or count limit over a short period (SEC: erroneous orders "over a short period of time"; FINRA: excessive messaging). | partly | Rule 11, orders per day (`test_orders_per_day`; the count: `tests/test_broker.py::test_orders_today_resets_each_session`, `tests/test_alpaca_adapter.py::test_daily_order_count_comes_from_ledger`). | None beyond the count the brokers supply. | The only period is a day, and "day" differs between the brokers (difference 10). No limit per minute or per run. No limit on the dollars sent in a period: 50 orders, each up to 100% of equity, pass rules 7 and 11. |
| 6 | **Duplicates.** Refuse an order that repeats one already sent (SEC: orders that "indicate duplicative orders"). | partly | None. `check` keeps no memory (Contracts in `plan/13-safety-rails.md`), so it cannot see an earlier order. | Daily run: `--submit` refuses when any order was already logged today in UTC (`daily-run.md`; `tests/test_daily_paper_run.py::test_second_submit_same_day_refused`). | The daily run's check is one per day and belongs to that script, not to the brokers: any other caller of `submit` can send the same order twice, and so can one run that builds two identical orders. Each `submit` makes a new `client_order_id`, so Alpaca cannot spot the repeat either. The simulated broker has no duplicate check. |
| 7 | **Rules that apply before entry.** Refuse an order that breaks a regulatory requirement checked before entry (SEC, question 9: trading halts, short sales, odd lots, order protection). | partly | Rule 4, no shorting (`test_short_refused_unless_allowed`). | Alpaca adapter: a crypto sell larger than the holding is refused whatever `allow_short` says (`alpaca-adapter.md`; `tests/test_fractional_crypto.py::test_adapter_crypto_still_governor_checked_and_no_shorting`). Simulated broker: a sell with nothing held is refused through it, by rule 4 (`sim-broker.md`, "Long only"; `tests/test_broker.py::test_insufficient_cash_and_no_short`, `tests/test_fractional_crypto.py::test_sim_crypto_cannot_short`). | Short sales are the only one covered. Nothing asks whether a symbol is halted, whether the market is open, or whether the symbol can be traded in fractions; Refusing those orders is left to Alpaca (an error from Alpaca is logged as a refusal, source `alpaca`). |
| 8 | **Restricted securities.** Refuse an order in a security the account may not trade (SEC: securities the broker or customer "is restricted from trading"). | covered | Rule 2, asset class allowed (`test_asset_class_not_allowed`). Rule 3, blocked symbol (`test_real_limits_file_blocks_ant`, `test_ant_refused_however_it_is_written`, `test_ant_refused_even_when_the_block_list_lacks_it`, `test_padded_option_on_a_listed_symbol_is_blocked`). Rule 3a, option symbol recognised (`test_option_whose_underlying_cannot_be_worked_out_is_refused`). | Alpaca adapter: refuses every asset class but `us_equity` and `crypto` (`alpaca-adapter.md`; `tests/test_alpaca_adapter.py::test_only_us_equity_and_crypto_market_orders`). | Nothing against the source's wording. Known holes are already queued in `plan/AUDIT.md` ("The governor now blocks ANT in code..."): look-alike letters and a vendor prefix on an order marked as a stock. |
| 9 | **Who may send orders.** Only authorised people and systems reach the market (SEC: access restricted to "persons and accounts pre-approved and authorized"). | partly | Rule 1, live needs arming (`test_live_requires_armed`). | Alpaca adapter: will not start unless `paper` is true, both keys are set, and the limits say `mode: paper` (`alpaca-adapter.md`; `tests/test_alpaca_adapter.py::test_refuses_when_paper_is_not_true`, `test_refuses_without_both_keys`, `test_refuses_live_mode_limits_and_bad_deposit`). Daily run: the same two refusals (`daily-run.md`; `tests/test_daily_paper_run.py::test_refuses_non_paper_limits`, `test_missing_keys_refused`). | Rule 1 is a switch in the limits file, and this spec does not cover who may edit that file ("Not covered"). Anyone holding the keys can call the adapter or Alpaca directly. No live adapter exists, so rule 1 guards nothing yet. |
| 10 | **Refuse before sending, on every order.** The check blocks the order before it leaves; cancelling afterwards does not count (SEC, question 16). It covers every order type and every session (FINRA, effective practices). | partly | All rules: `check` runs before anything is sent and fails closed (`test_garbage_inputs_never_raise`, `test_invalid_limits_fail_closed_in_check`, `test_bad_state_fails_closed`). | Both brokers call `check` first and send nothing on a refusal ("Where it is called from"; `tests/test_broker.py::test_governor_refusal_is_written_to_ledger_as_refusal`, `tests/test_alpaca_adapter.py::test_governor_refusal_blocks_submit_and_writes_refusal`, `tests/test_daily_paper_run.py::test_governor_refusal_is_logged_and_not_sent`). | Cancels do not pass the governor (`alpaca-adapter.md`; `tests/test_alpaca_adapter.py::test_cancel_bypasses_governor_and_stop_flag`); they only take orders away. That the governor applies outside market hours (crypto): no test. Nothing in code makes a new broker call `check`; it holds because both brokers were written that way. |
| 11 | **Liquidity.** Refuse an order that is large next to what the symbol normally trades in a day (FINRA, effective practices: average daily volume and market impact checks). | missing | None. No rule reads volume. | None. | The whole check. Today's symbols are index ETFs, BTC and ETH, sized inside a $2,000 account (ADR-0024). |

Left out of the table, with the reason:

- **Quote controls** (SEC, question 1). The system sends orders, never quotes.
- **Automated, not manual, checks** (SEC, question 6). Every check above is code.
- **Procedures around the checks** (FINRA: each threshold's reason written down, rules for changing a threshold during the day, a yearly review, regular tests that the blocks work). These are not checks on an order. Where they stand: each limit key names its ADR in "Limit keys"; changing limits while running is in "Not covered"; the tests named in this file run on every pull request.
- **Reports after the trade** (SEC, background and question 9). Not pre-trade. The ledger and `reconcile.md` are the nearest thing.

Counted: 2 covered (3, 8), 8 partly (1, 2, 4, 5, 6, 7, 9, 10), 1 missing (11). Rules 9 and 10 are the only rules no row leans on for cover: neither broker passes a `stop_price`, so they cannot fire today.

## Stand-ins and undecided

- **Order size cap and orders per day are stand-ins.** `max_order_pct` (and its alternative `max_order_usd`) and `max_orders_per_day` take their values (100% of equity; 50 a day) from ADR-0027, which is Proposed, not Accepted. `CHARTER.md` s9 lists "maximum order size and orders per day" as not decided. Until the owner accepts ADR-0027 these are not owner limits.
- **The three added ETFs and the crypto list** (QQQ, IWM, IEF; BTC/USD, ETH/USD) rest on ADR-0029, also Proposed.
- **A drawdown halt is undecided** (`CHARTER.md` s9). A drawdown halt would stop trading after a set fall from the account's highest value. The governor has no such rule and `load_limits` accepts no key for one.

## Differences from the ADRs

Listed plainly. Items 8 and 9 were closed in code by chunk 02.4, because `CHARTER.md` s2 already decides them; nothing else here was changed, and each remaining item is for the owner to rule on.

1. (Closed by chunk 13.4, ADR-0038.) The permanent stop was not permanent in code: the governor has no memory, and both brokers compute `cumulative_loss_usd` as deposits minus current equity, so a recovery lifted it. It now latches (see "Latches" below): `check` stays pure and refuses opening orders while the flag it is handed (rule 5a) is `true`.
2. **After the permanent stop, reducing sells are still allowed.** ADR-0005 does not say either way. The code's own note calls this a judgement call, made so the system can cut risk after the stop.
3. **The daily loss stop is a percent of current equity.** ADR-0017 said "10% of equity"; ADR-0038 (2026-12-06) makes it 3%. Neither says which equity. The code uses the equity passed with the order, which already includes today's loss, not the equity at the start of the day. The stop is therefore slightly tighter than that share of the morning's value.
4. **A fixed-dollar daily stop still loads.** ADR-0017 chose a percent over a fixed dollar amount. The code still accepts `daily_loss_stop_usd` in place of the percent key.
5. **The daily stop blocks more than buys.** ADR-0024 says "new buys are blocked" and sells are allowed. The code blocks every opening order, which also covers a sell larger than the holding. With `allow_short: false` such a sell is refused anyway, so today the result is the same.
6. **The exempt list is longer than the accepted ADR.** ADR-0017 (Accepted) exempts SPY, VOO, VTI and IVV. `config/limits.yaml` also exempts QQQ, IWM, IEF, BTC/USD and ETH/USD under ADR-0029 (Proposed), and the code honours whatever the file lists.
7. **The position cap covers buys only.** ADR-0017 says "largest single position: 25% of equity". A sell is never checked against it, so a short position would have no position cap. Shorting is off (`allow_short: false`), so this has no effect today.
8. (Closed by chunk 02.4.) The symbol block was only what the file listed, and an empty list unblocked `ANT`. `ANT` is now built into the code and both limits files are tested to name it; see rule 3.
9. (Closed by chunk 02.4.) Options on a blocked symbol were caught in the compact form only; the padded form `ANT   261218C00100000` passed. Whitespace is now removed before the comparison, and an option whose underlying cannot be worked out is refused; see rules 3 and 3a.
10. **Orders per day: the day is not defined by an ADR.** ADR-0027 says "every order sent ... filled or not". The governor only compares a number it is given. The simulated broker counts per session; the Alpaca adapter counts per UTC date, not per market day.
11. **Comments name the wrong status.** Both limits files call ADR-0017 "Proposed"; `docs/adr/README.md` lists it as Accepted (the comment in `engine/governor.py` was corrected in chunk 13.1; the limits files are the owner's). The header of `config/limits.yaml` says stand-in keys are "marked PLACEHOLDER", but no key in that file carries the mark.

ADR-0022 (Accepted) sets the kill switch (disabling the workflow; the `config/STOP` flag also exists). The governor takes no part in it: it reads no flag. The stop flag is checked by the Alpaca adapter and the daily run, and is described in `stop-flag.md`.

## Not covered

A kill switch or the stop flag; cash checks (the brokers do those); limits on short positions beyond the on/off switch; open orders not yet filled (only held positions count toward the position cap and toward "reducing"); per-symbol caps other than 25% or 100%; changing limits while running (the dashboard dials of ADR-0017); who may edit `config/limits.yaml`.

## Tests that prove it

- `tests/test_governor.py`: every test named in the two tables above.
- In the callers: `tests/test_broker.py`, `tests/test_alpaca_adapter.py`, `tests/test_backtest.py`, `tests/test_daily_paper_run.py` and `tests/test_fractional_crypto.py`, as named under "Where it is called from".
- Behaviour with no test: unknown keys ignored; `.json` limits files; `allow_short` not true/false; `allowed_asset_classes` not a list; zero or negative `max_position_pct` and `daily_loss_stop_pct`; `risk_per_trade_pct` above 100; any bad value of `max_order_pct`, `max_order_usd` or `daily_loss_stop_usd`; `max_orders_per_day` as a fraction, as true/false, or as 0; `index_etf_symbols` or `risk_per_trade_pct` absent; rule 11 refusing a reducing sell; rules 5 and 6 refusing a sell larger than the holding on their own (the one test case is also refused by rule 4); the x 100 option multiplier in rules 8 and 10 (only rule 7 is tested with it); a symbol in letters that only look like the Latin ones (full-width or Cyrillic), which rule 3 does not fold.
