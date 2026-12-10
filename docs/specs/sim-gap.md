# Spec: the gap report (paper against the simulator)

Code: `engine/sim_gap.py` (`gap`, `gap_forward`), `scripts/sim_gap.py` (the runner), and the `opens` field `scripts/forward_sim.py` writes. Status: draft. Built by plan 14, chunk 14.1 (part of acceptance A1). The daily loop showing it is chunk 14.2.

## What it does

For each paper fill, it sets the price the simulator would have assumed against the price paper gave, and adds up the difference.

It is paper against the simulator. It is **not** a measure of live costs: Alpaca paper fills leave out slippage and fees (`research/pitch-sweep-2026-12-04/`, topic 30). The report says so itself, in its `what` field and on the runner's last line.

It is read only. It imports no broker client and not `engine/alpaca_adapter.py`, sends nothing, and writes only the report file. It changes no cost number: `config/costs.yaml` is read, never edited.

## `gap(ledger_records, opens, costs)`

- `ledger_records`: ledger records in file order, as `engine.ledger.Ledger` yields them (`docs/specs/ledger.md`). Only `kind`, `payload` and `seq` are read.
- `opens`: the forward file's `opens` (below): `{symbol: [[date, open], ...]}`.
- `costs`: `config/costs.yaml` as `engine.broker.load_costs` returns it.

Returns the report, a dict. The inputs are not changed.

### Which fills

A paper fill is a `fill` record whose payload has `broker` equal to `PAPER_BROKER` (`"alpaca_paper"`, the value of `engine.alpaca_adapter.BROKER`; a test holds the two equal). Every other record is ignored: a simulated fill (SimBroker writes no `broker` field), a fill of another broker, and every `note`, `refusal`, `decision` and `reconcile`.

A fill's order is the first `order` record with the same `client_order_id` and the same `broker`. Each fill record is one row, so an order filled in two steps gives two rows.

### Which forward file (`gap_forward`)

`gap_forward(ledger_records, forwards, costs)` takes `forwards`, a list of `(label, forward file as a dict)`. Bars are fetched with the adjustment `all`, so a dividend after a fill scales every earlier open in a later file down, and paper's price is not scaled. Each fill is therefore priced from the **earliest** forward file that holds its session, so the open is the raw open of the day the session first appeared (D71, A17).

- Files are ordered by their `last_date` (the last date of their `opens` when it is missing), then by label. For a fill, the first file in that order whose `opens` for the symbol has the session (the first date after the signal, with a date on or before the signal listed) is the one used. A file that ends before the session is passed over.
- The costs are that file's `costs_used` (A18). A file with none uses the `costs` argument (`config/costs.yaml`) and the row says so. A later edit of `config/costs.yaml` does not move a row whose file has `costs_used`. A `costs_used` that fails `validate_costs` is refused (`GapError`), naming the file.
- A fill no file holds is `no open`. `no costs` is checked as before: from the chosen file's costs, or from the `costs` argument when no file holds the session.
- `gap(ledger_records, opens, costs)` is the one-file form: it reads one `opens`, uses `costs`, and its rows have `forward_file` `null` and `costs_from` `costs file`.

### The simulated price

`SimBroker.submit`'s price rule is the definition (`docs/specs/sim-broker.md`):

1. The session is the first date in `opens[symbol]` after the order's `signal_date`.
2. `bps` is `half_spread_bps + slippage_bps` of the order's asset class: the `crypto:` section when the order's `asset_class` is `crypto`, the top-level keys otherwise.
3. A buy: `open x (1 + bps / 10000)`. A sell: `open x (1 - bps / 10000)`.

Fees and commission are not part of a price and are not compared.

### A row

| Field | Meaning |
|---|---|
| `seq` | The fill record's `seq` in the ledger. |
| `client_order_id` | The order it belongs to. |
| `symbol`, `side`, `qty` | From the fill record. `qty` is the filled quantity, never the order's sized `qty`. |
| `asset_class` | `us_equity` or `crypto`: whose costs were used. |
| `session_date` | The session the simulator would have filled in. |
| `open` | That session's open, from `opens`. |
| `sim_price` | The simulated price, rounded to 6 decimals. |
| `paper_price` | The fill record's `price`. |
| `gap_bps` | The gap as basis points of `sim_price`, rounded to 4 decimals. Same sign as `gap_usd`. |
| `gap_usd` | The gap in dollars, rounded to 6 decimals. |
| `order_qty` | The order record's sized `qty` (`null` when it is not a positive number). For a dollar order this is the quantity the order was sized at, not what was sent or filled. |
| `filled_qty_total` | The `qty` of every paper fill record of the order, summed (all steps of a partial fill), rounded to 9 decimals. The same number on each row of one order. |
| `qty_gap` | `filled_qty_total` minus `order_qty`, rounded to 9 decimals; negative when less than sized was filled. `null` when `order_qty` is. Not priced: it is not in `gap_usd` or the total. |
| `causes` | A list of tags from the fixed vocabulary `notional`, `partial`, in that order; `[]` means the ledger shows no quantity difference ("price only"). See "Cause tags". |
| `forward_file` | The label of the forward file the open (and the costs, when it has `costs_used`) came from; `null` for `gap()`. |
| `costs_from` | `costs_used` (the forward file's own) or `costs file` (`config/costs.yaml`, for a file without `costs_used`). |

### Cause tags

Added by plan 33, chunk 33.1 (D158, D159). The tags describe a row; they change no price, no `gap_usd`, no `gap_bps`, no total and no left-out entry (for the same ledger and opens those equal what they were before the tags). `schema` stays 1: fields are only added.

- `notional`: the order record's `sent_as` is `"notional"`, so the order went to Alpaca as a dollar amount and paper fills a share count the simulator does not predict (`docs/specs/alpaca-adapter.md`, "Fills of a dollar buy"). An order record with no `sent_as` (written before the adapter wrote it) gets no `notional` tag: no cause is guessed.
- `partial`: the order has two or more paper fill records (`engine.sim_gap.paper_fills_by_order` groups them by `client_order_id`), or it is a quantity order (`sent_as` is `"qty"`) whose `filled_qty_total` is below its `order_qty` by more than `QTY_TOLERANCE`, 1e-6 shares, the default `qty_tolerance` of `engine.reconcile.reconcile` (a test holds the two equal). The below-sized test is not made for a dollar order (its filled quantity differs by design) or for an order with no `sent_as` (it may have been a dollar order); two fill records count either way.
- A dollar order filled in two steps has both tags. A whole-share order filled in full has `[]`.
- A fill left out of the report has no row and so no tags.

**A tag shows what the ledger reveals, not the whole cause.** A row with `notional` can still hold a price gap that has another cause, and a row with `[]` is not proved free of one. The tags make the quantity side readable without opening the ledger; they do not apportion the gap.

### The sign

`gap_usd` is `(paper_price - sim_price) x qty` for a buy and `(sim_price - paper_price) x qty` for a sell. **A positive gap means paper cost more than the simulator assumed**: paper paid more on a buy, or got less on a sell. A negative gap means paper was kinder than the simulator.

Worked example, with `half_spread_bps` 0.5 and `slippage_bps` 1.0: a buy of 2 shares, signal 2026-12-03, open on 2026-12-04 of 200. The simulator assumes 200 x 1.00015 = 200.03. Paper paid 200.13. `gap_usd` is 0.10 x 2 = +0.20 and `gap_bps` is 0.10 / 200.03 x 10000 = +5.00.

### Fills left out

A fill that cannot be priced is listed in `left_out` with a `reason` and is not in the total. It is never counted as zero. The reasons, checked in this order:

| `reason` | When |
|---|---|
| `bad fill` | The fill's `symbol`, `side` (`buy` or `sell`), `qty` or `price` is missing or not a positive finite number. |
| `no order` | No paper `order` record has the fill's `client_order_id` (or the fill has none), or that order's symbol or side is not the fill's. |
| `no signal_date` | The order's `signal_date` is missing or not a `YYYY-MM-DD` date. |
| `no costs` | A crypto order and a costs file with no `crypto:` section. The simulator refuses that order, so there is no simulated price. |
| `no open` | `opens` has no list for the symbol, or no date after the signal's date, or no date on or before it (next paragraph). |

`opens` starts on the first forward day. When the list has no entry on or before the order's `signal_date`, it cannot show that its first later date is the session right after the signal, so the fill is left out as `no open`. A fill whose signal is the last day before the forward window is therefore always left out. This is the cautious choice; it is queued for the owner's review.

A left-out entry has `seq`, `client_order_id`, `symbol`, `side`, `qty`, `paper_price` and `reason`. A value that is itself bad is `null`.

### The report

Keys in this order:

| Field | Meaning |
|---|---|
| `schema` | 1. |
| `what` | The sentence saying this is paper against the simulator, not live costs (`engine.sim_gap.WHAT`). |
| `broker` | `"alpaca_paper"`. |
| `rows` | One row a compared fill, in ledger order. |
| `left_out` | The fills that could not be priced, in ledger order. |
| `total_gap_usd` | The sum of the rows' `gap_usd`, rounded to 6 decimals. `null` when no fill was compared: no total, never zero. |
| `fills_compared` | The count of rows. |
| `fills_left_out` | The count of `left_out`. |
| `cause_counts` | `{"notional": n, "partial": n}`: rows per tag. A row can carry two tags, so the counts do not add to `fills_compared`. Both keys are always there, 0 for none. |

An empty ledger gives empty `rows` and `left_out`, a `null` total, two zero counts and zero `cause_counts`.

### Refused input (`GapError`, a `ValueError`)

- `opens` is not an object; a symbol is not a non-empty string; a list entry is not `[date, open]`; a date is not `YYYY-MM-DD`; dates do not rise; an open is not a positive finite number.
- An open dated before 2026-12-03, the first forward day. Nothing from the holdout (2024-12-03 to 2026-12-02) is ever priced.
- `costs` fails `engine.broker.validate_costs`.
- `ledger_records` is not a list of records with a `kind` and a `payload` object.

## `opens` in the forward file

`scripts/forward_sim.py` writes a top-level `opens`: for each symbol it loaded, `[date, open]` for each of that symbol's forward days (2026-12-03 and later), from the bars already loaded. Nothing is fetched. See `docs/specs/loop-log.md`, "Opens in the forward file".

## The runner

```
python scripts/sim_gap.py --ledger <file> --forward <file or folder> [<more> ...] [--costs config/costs.yaml] --out <file>
```

| Flag | Meaning |
|---|---|
| `--ledger` | The paper ledger, JSON lines. Required. |
| `--forward` | One or more forward files from `scripts/forward_sim.py`, or folders of them; their `opens` and `costs_used` are read. Required. A folder gives its `*.json` files, without the `*.rerun-*.json` copies of a same-day rerun (D69); a file there with no `opens` (written before it was added) is skipped. A file named on its own with no `opens` is refused. |
| `--costs` | The simulator's costs file, used for a forward file without `costs_used`. Default: the repo's `config/costs.yaml`. |
| `--out` | Where the report is written, as JSON. Required. |

- **Exit 0** with a report. An empty ledger file, or one with no paper fills, gives an empty report and exit 0. Fills left out do not change the exit code.
- **Exit 2** on input it cannot read, with one line on stderr starting `sim_gap: bad input:`. That is: a ledger that is not there, is not JSON lines or fails `Ledger.verify()` (the hash chain, and the head record when one is beside it); a forward file that is not there, is not a JSON object, has no `opens` (a file named on its own, written before this chunk), has `opens` or `costs_used` that `gap_forward` refuses, a folder with no usable file, or two files with one name; a costs file that does not load. Nothing is written, and an older report at `--out` is left as it was. A reader treats exit 2 as "no gap report today", never as yesterday's report.
- The report is written whole or not at all (a temporary file in the same folder, then a rename). The same inputs give the same bytes.
- It prints the counts and the total, one line a row (ending with `causes: ` and the row's tags, or `price only`), one line a fill left out with its reason, a line with the `cause_counts`, and the `what` sentence.

## Not covered

- Showing the report in the daily loop's log page and dashboard: chunk 14.2.
- Fees. Paper fill records carry no fee, and the simulator's crypto taker fee and commission are not in its fill price.
- Quantity: tagged, not priced. A dollar buy on paper is filled for another share count than the simulator would hold (`docs/specs/alpaca-adapter.md`, "Fills of a dollar buy"). The gap is priced on the filled quantity; the row's `order_qty`, `filled_qty_total`, `qty_gap` and `causes` show the difference, and no dollar figure is put on it.
- Whether paper filled in the session the simulator assumes. A paper order filled a day late, or a crypto order filled at another hour than the daily bar's open, is still priced against the first open after its signal.
- A hole in `opens`. A missing day in the middle of a list is not seen; the next listed day is used.
- The price series. `opens` holds the opens of the bars as fetched, adjusted the way `series` says in the forward file; a paper price is never adjusted. Taking the open from the earliest file that holds the session keeps a later dividend out of the gap; a dividend between the session and that file's own fetch (the day's file is fetched the evening after) is not removed.
- Live costs. Nothing here measures them.

## Tests

`tests/test_sim_gap.py`, on a made-up ledger and made-up opens; no network, no broker call, no date inside the holdout.

- A buy and a sell with a hand-computed gap, and the total: `test_a_buy_and_a_sell_with_a_hand_computed_gap`, `test_a_positive_gap_means_paper_cost_more_than_the_simulator_assumed`, `test_the_simulated_price_is_the_one_simbroker_fills_at`, `test_each_partial_fill_of_one_order_is_its_own_row`.
- The earliest file and its costs (26.7, A17 and A18): `test_a17_the_open_comes_from_the_earliest_file_that_holds_the_session_so_a_later_dividend_does_not_move_it`, `test_a17_a_file_that_ends_before_the_session_is_passed_over`, `test_a17_each_fill_takes_its_own_files_open`, `test_a17_a_fill_no_file_holds_is_left_out_as_no_open`, `test_a18_the_costs_come_from_costs_used_of_the_file_the_open_came_from`, `test_a18_a_crypto_fill_uses_the_crypto_costs_of_costs_used`, `test_a18_a_file_without_costs_used_falls_back_to_the_costs_file_and_says_so`, `test_a18_a_costs_used_that_fails_validation_is_refused_naming_the_file`, `test_the_one_file_form_reports_where_its_costs_came_from`; the runner: `test_the_runner_takes_a_folder_and_picks_the_earliest_file_holding_the_session`, `test_the_runner_takes_several_files`, `test_the_runner_skips_a_folder_file_written_before_opens_but_refuses_a_named_one`, `test_the_runner_refuses_an_empty_folder_or_one_with_no_usable_file`.
- Cause tags (33.1, A1 to A3), on ledgers the adapter writes with its fake client: `test_a1_a_dollar_buy_filled_at_once_is_tagged_notional`, `test_a1_an_order_filled_in_two_steps_is_tagged_partial`, `test_a1_a_quantity_order_filled_for_less_than_sized_is_tagged_partial`, `test_a1_a_dollar_buy_filled_in_two_steps_has_both_tags`, `test_a1_a_whole_share_buy_filled_in_full_has_no_causes`, `test_a1_cause_counts_*`, `test_a1_an_order_record_without_sent_as_*` (hand-written records), `test_a1_the_quantity_tolerance_is_reconciles_default`, `test_a1_a_fill_left_out_has_no_tags`, `test_a1_the_helper_*`, `test_a2_*`, `test_a3_*`.
- Crypto costs: `test_a_crypto_fill_uses_the_crypto_costs`, `test_a_crypto_fill_with_no_crypto_costs_is_left_out_like_the_simulator_refuses_it`.
- Left out with the reason and out of the total: `test_a_fill_that_cannot_be_priced_is_listed_with_its_reason_and_left_out_of_the_total` (no order, no `signal_date`, no open), `test_a_signal_before_the_first_open_listed_is_not_guessed`, `test_only_left_out_fills_give_no_total_never_zero`, `test_a_malformed_paper_fill_is_left_out_not_guessed`, `test_a_fill_whose_side_or_symbol_is_not_its_orders_is_left_out`.
- Simulated fills ignored: `test_simulated_fills_are_ignored`, `test_a_ledger_of_simulated_fills_only_gives_an_empty_report`.
- Empty ledger: `test_an_empty_ledger_gives_an_empty_report`, `test_an_empty_ledger_gives_an_empty_report_and_exit_0`.
- Says what it is: `test_the_report_says_in_words_what_it_is`.
- Read only: `test_it_imports_no_broker_client_and_not_the_adapter`, `test_the_broker_name_is_the_alpaca_adapters`, `test_the_runner_only_reads_its_inputs`, `test_the_inputs_are_not_altered`.
- Refused input: `test_opens_of_another_shape_are_refused`, `test_an_open_dated_before_the_first_forward_day_is_refused`, `test_bad_costs_and_bad_records_are_refused`, `test_input_it_cannot_read_is_exit_2_and_no_report`.
- The runner: `test_the_runner_writes_the_report_gap_gives`, `test_the_runner_reads_the_repos_costs_file`, `test_the_script_runs_as_a_command`, `test_the_runner_prices_fills_from_a_forward_file_forward_sim_wrote`.

`tests/test_forward_sim.py` covers `opens` in the forward file (`docs/specs/loop-log.md`).

## The paper watch

Code: `engine/sim_gap.py` (`paper_watch`), `scripts/paper_watch.py` (the runner). Plan spec 26, chunk 26.13 (acceptance A32 to A34; finding TW-2; D90, D91). It reports only: it sends nothing, changes no rule, no limit and no threshold, imports no broker client, and writes only the file `--out` names (`<tmp>/watch.json` in the loop).

### What it does

The gap report above prices fills. The paper watch compares what the paper run aimed to hold with what the simulator held for the same rule. The forward file carries, on each rule row, `weights`: `[[date, {symbol: weight}], ...]`, the target weights after each forward session's decision, one entry for each date of the row's `curve`, read from the simulator's own `decision` records (a session without one keeps the targets before it; a session before any decision holds `{}`). The AI trader's row and the baselines have none. The key sits right after the row's tax fields (`end_equity`), so every other field is as it was and `generated` is still last. The paper watch does not recompute rules from bars.

### `paper_watch(ledger_records, forward, slice_usd=2000.0, limit_usd=40.0)`

- A paper decision is a `decision` record whose payload `source` is `daily_paper_run`. Others are ignored.
- Its rule is the forward row whose `label` equals the decision's `rules` (the label `engine.paper_rules.label` gives both). The same signal date is the entry of `weights` dated the decision's `signal_date`.
- `gap_usd` is the sum over symbols of |paper target - simulator weight| times `slice_usd` (the sizing equity of ADR-0024, $2,000), rounded to 6 decimals.
- `ordered` is true when the decision is not a dry run and has `intended_orders`. `weights_changed` is true when the rule's weights on that date differ from the session before (the first forward session is compared with `{}`).
- Flags: `gap_over_limit` when `gap_usd` is over `limit_usd` ($40, 2% of the slice; exactly $40 is not over); `ordered_without_change` when `ordered` and not `weights_changed`: paper traded on a date the rule did not move, which is what spec 25's fixed-$2,000 sizing does after a gain (`scripts/sizing_drift.py`). A flag is not evidence and stops nothing.
- A decision that cannot be compared is in `left_out`, never counted as zero, with `reason`: `no rule` (no forward row has its label, or it names no rules), `no weights` (the row has none: a forward file from before `weights`), `no session` (no entry for its signal date).
- The report: `schema`, `what`, `slice_usd`, `limit_usd`, `rows` (`seq`, `signal_date`, `rule`, `paper_targets`, `sim_weights`, `gap_usd`, `ordered`, `weights_changed`, `flags`), `left_out` (`seq`, `signal_date`, `rule`, `reason`), `flagged` (the count of rows with a flag).

### The runner

```
python scripts/paper_watch.py --ledger <paper ledger> --forward <newest forward file> --out <tmp>/watch.json
```

Exit 0 with a report (no decision gives empty lists). Exit 2 on input it cannot read (a ledger that is not there or fails `Ledger.verify()`, a forward file that is not a JSON object), one line on stderr starting `paper_watch: bad input:`, nothing written. The file is written whole or not at all, as the gap report is. The daily-loop skill, step 5 ("Paper watch"), runs it after the bar watch and names each flag in the day's page as "not evidence"; the file is not committed.

### Tests

`tests/test_sim_gap.py`: A34 on made-up files (`test_a34_a_decision_with_the_old_flags_is_flagged_on_that_friday_only`, `test_a34_the_same_week_with_the_week_end_flag_is_clean`, `test_a34_a_fixed_2000_rebalance_after_a_gain_is_flagged_though_the_weights_did_not_change`, which takes 25.3's seeded bars and $2,000 slice from `scripts/sizing_drift.py` and does not measure the sizing again); A33 (`test_a33_*`: the $40 edge, a dry run, a symbol on one side, decisions left out, the runner writes `watch.json` only, exit 2, no broker client). `tests/test_forward_sim.py`: `test_a32_*`. `tests/test_daily_loop_skill.py`: `test_26_13_*`.
