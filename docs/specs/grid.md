# Spec: check-in simulation grid (ADR-0020)

Code: `engine/grid.py`, `scripts/run_grid.py`. Tests: `tests/test_grid.py`. Spec format: `docs/checkins/README.md`.

- Runs every combination of strategy x dial values on the TUNING window only. tuning_end = last bar on or before (window.end minus holdout_years), and never after 2024-12-02 whatever window.end says (ADR-0039: bars are read through `engine.data.load_tuning_bars`, which clamps there). Bars after it are removed before any strategy sees them and each curve is re-checked (HoldoutError). holdout_years < 2 is refused (ADR-0019).
- Each combination is one attempt (ADR-0011). attempt_count = number of results = the "grid size: N" in the registered experiment file. Mismatch or missing = refusal. A spec that lists the same strategy entry twice, a value twice inside one entry (`months: [6, 6]`, or `[3, 6]` and `[6, 9]` in two entries), a symbol twice or a dial value twice is refused at load with `GridError` naming it, so the attempt count is the number of distinct combinations (26.23, D87); a spec without a repeat expands to the same combinations in the same order. Tests: `test_a_repeated_strategy_entry_is_refused_at_load_and_named`, `test_a_repeated_dial_value_or_symbol_is_refused_at_load`, `test_a_spec_without_a_repeat_expands_to_the_same_combinations_in_the_same_order` (`tests/test_grid.py`).
- Per combination, a limits file and a costs file variant are written to a temp dir; `config/limits.yaml` is never modified. Dials: `max_position_pct`, `daily_loss_stop_pct` (removes `daily_loss_stop_usd`), `risk_per_trade_pct`, `cost_multiplier` (scales every cost through `engine.broker.scale_costs`: half_spread_bps, slippage_bps and commission_usd, and in the `crypto:` section half_spread_bps, slippage_bps and both fees; the tax rate is not scaled. See "Doubled costs and the fragile mark").
- Metrics: total return, CAGR, max drawdown, benchmark (SPY, frictionless, same dates), dd_ratio = strategy / benchmark drawdown (null if benchmark never fell), return_diff, shortfall = max(0, benchmark return - strategy return), trades (fills), refusals.
- Gate (ADR-0019, ADR-0035): pass iff total return >= benchmark AND dd_ratio <= 0.75 AND cvar_ratio <= 0.75, where cvar_ratio is the rule's CVaR95 of daily returns over SPY's CVaR95 on the same dates (`engine.metrics.cvar`, the mean of the worst 5% of days as a loss). A missing CVaR95, or a benchmark CVaR95 that is not a positive loss, fails the limb (fail closed). Since chunk 18.4 `metrics` adds `cvar95`, `benchmark_cvar95`, `cvar_ratio` and `cvar_ok`, and `meta.gate` names the third limb. A result file from before 18.4 was judged on two limbs; `scripts/build_dashboard.py` reads such a row (no `cvr`) under the gate it ran with. The Monte Carlo view's per-path gate is still return and drawdown only: a view, not the gate. Every verdict is labelled "tuning-window only, not a pass". Return is total return over the window, not per year.
- Best = max by (gate_pass, total_return). It is a pointer for the check-in, not a selection.
- Memory: bars loaded once; one combination at a time; curves and ledgers discarded.
- Limit: refusals under the real limits (for example max_order_usd) can leave a combination in cash; check `refusals`.
- Tax (ADR-0025): each result also carries `realised_pnl`, `start_equity`, `end_equity` and `after_tax_total_return` at the default rate from `config/costs.yaml`. The output's `tax_dial` gives default, range 0–0.5 and the formula `(end_equity - rate * max(0, realised_pnl)) / start_equity - 1`, so the dashboard recomputes it for any rate. Net realised gains only; open positions untaxed (benchmark included); losses give no credit. Reports only: the gate stays pre-tax.

## Weekly signals and Monte Carlo view (ADR-0028)

- `strategies` also takes `{name: trend_weekly, weeks: [..]}`: the trend rule on completed ISO-week closes. Dashboard label `trendw<N>`. The week-end flag is lookahead-free: in backtests it comes from the next bar's ISO week; in paper runs from the run time.
- `strategies` also takes `{name: regime, regimes: [[tag, ..], ..]}` (plan/19, chunk 19.3): one combination per set of regime tags (`engine.regime.REGIMES`), the rule holding its symbol only while the tag of its own closes is in the set (`engine.strategies.RegimeFilter`, the `regime` type of `engine/paper_rules.py`). `vol_target` is taken; `out` is not. The combo's `regimes` is the sorted list. Dashboard label `regime<tag>+<tag>`. So the daily loop can backtest a generated regime rule that became the rule in use.
- Optional top-level `montecarlo: {n, block, seed}` (defaults 1000, 21, 0; `n` 1..20000 and `block` >= 1, else the spec is refused at load, as the replay would refuse it) adds a `montecarlo` block to each result: a seeded, paired circular block-bootstrap (a block starts on any day and wraps to the first, so every day is drawn equally often) of the tuning-window strategy and benchmark curves (`engine/montecarlo.py`). It reports how often the gate would still pass if the same daily returns came in another order. It is a dashboard view only, never a gate, and never sees the holdout.

## Vol-target step and rebalance (plan spec 22, chunk 22.2)

- A strategy item with `vol_target` may also set `vol_step` and `vol_rebalance`:
  - `vol_step`: a number in (0, 1] (a boolean is refused), the step the vol target rounds its scale down to. Absent means 0.25 (the `VolTarget` default).
  - `vol_rebalance`: `weekly` or `monthly`. Absent means `weekly`, which is what `VolTarget` does without the key. `monthly` changes the scale only on a calendar month's last session; the unfinished month's closes are left out of the volatility window, as `weekly` leaves out the unfinished week's (`engine.strategies.VolTarget`).
- Refused at load, each message naming the key: a bad value (zero, negative, above 1, a boolean, a string for `vol_step`, anything but `weekly` or `monthly` for `vol_rebalance`), and either key without `vol_target` on the same item.
- A combination carries `vol_step` / `vol_rebalance` only when the item sets them, so a spec that names neither expands to the same combinations in the same order, with the same result rows (`results/grid-0014.json` results[3] reproduces exactly, `tests/test_grid.py`). The `dials.strategy` label gains `+step<N>` (step x 100) and `+weekly`/`+monthly` only when set.
- An inner trend rule keeps its own cadence; the keys change only the vol target's resize.

## Bonds when out and crypto (ADR-0028)

- A trend entry may add `out: <symbol>` (e.g. `{name: trend, months: [6], out: IEF}`): when the rule says cash, the strategy holds that symbol instead (`engine.strategies.Rotate`, run by `engine.backtest.run_multi`). The out symbol needs a `csv` entry, the same asset class, and a bar on every session of the main symbol. Dashboard label `trend6>IEF`.
- A symbol with `/` (e.g. `BTC/USD`) is loaded and traded as crypto. Crypto trades every day; its curve is compared with SPY on SPY's session dates only.

## Pins (plan spec 18, chunk 18.9)

`engine/provenance.py`. Every result file `scripts/run_grid.py` writes (the symbols' CSVs and the benchmark's) since 18.9 carries four top-level keys (added, never renamed): `engine_commit` (`git rev-parse HEAD` of the checkout, or `"unknown"`), `engine_dirty` (true when `git status` lists a change under `engine/` or `scripts/`, so the code that ran is not exactly that commit; null when unknown), `limits_version` (`"sha256:<hex>"` of the limits file's bytes; `config/limits.yaml` has no version field) and `data_sha256` (path as given to the run -> sha256 of each CSV it read). A file written before 18.9 has none of them: read that as not known. No result file in `results/` was rewritten.

## Loss basket (ADR-0035; plan spec 18, chunk 18.3)

- Each entry of `results` gains `loss_basket`: `engine.metrics.basket_report` of the combination's curve against the benchmark's over the same dates (`docs/specs/backtest-metrics.md`, "Loss basket"), plus `rank`, the mean rank of the strategy's basket over the six figures among every result of the grid (1 = best). The benchmark's intervals are worked out once per date range.
- Optional top-level spec key `loss_bootstrap: {n, block, seed}` (defaults 200, 21, 0); `meta.loss_bootstrap` records what was used. A basket figure is reported, not gated; the CVaR95 limb is the verdict's (chunk 18.4).
- `scripts/build_dashboard.py` copies the basket onto each row (`cv`, `bcv`, `cvi`, `c21`, `ul`, `w21`, `tuw`, `cal`, `lr`) and the template shows a "Bad-day loss" card beside the return, drop and after-tax numbers. A result file from before 18.3 has no basket and the card is left out.

## Cash at the risk-free rate and warmup (plan spec 18, chunk 18.11)

- Optional top-level spec key `cash_rate: <path>`, a `date,rf` file of simple daily rates (`data/long/rf_daily.csv`), read by `engine.data.load_rate_csv` (clamped at 2024-12-02, refuses the sealed file and `data/forward/`). Absent: cash earns nothing and every number is as before.
- Present: in every run of every combination (the doubled-cost run too) the broker credits the cash held overnight with that session's rate before the open (`engine/broker.py`, `SimBroker(cash_rate=...)`). The benchmark is unchanged. Each result's `metrics` gains `cash_interest`; the after-tax column taxes it with the realised P&L; `meta.cash_rate` names the file; `data_sha256` pins it. A session with no rate refuses the grid.
- Warmup: bars in the CSV before `window.start` are visible to the rules but never scored (the runner steps from `window.start`). A long-history spec warms its signals by starting the window after the file's first bar.

## Doubled costs and the fragile mark

Code: `engine/grid.py` (`run_grid`, `_write_variants`), `engine/broker.py` (`scale_costs`, `stress_mark`, `STRESS_MULTIPLIER`, `COST_MODEL`; `docs/specs/sim-broker.md`). Chunk 14.4 of plan 14, closes acceptance A2. The same shape as the forward file (`docs/specs/loop-log.md`, "Cost sweep in the forward file").

### In each entry of `results`

Three keys beside `combo` and `metrics`. `metrics` itself has no new key, and `best` is as it was (`by`, `combo`, `metrics`, `verdict_label`).

| Key | Meaning |
|---|---|
| `stressed` | The same combination run a second time, on the same bars, window and limits, at 2 times its own costs (`scale_costs` of the combination's costs, so a combination at `cost_multiplier` 2 is stressed at 4 times the costs file). An object, keys in this order: `cost_multiplier` (the integer `2`: the multiplier of the second run over the first, not the dial), `total_return` and `max_drawdown` of the second run, `benchmark_return` (the same frictionless benchmark as `metrics.benchmark_total_return`; it pays no costs, so it is the same number) and `beats_return` (`total_return >= benchmark_return`; a tie counts as a beat). |
| `fragile` | `true` when `metrics.return_ok` is true and `stressed.beats_return` is false: the combination beats the benchmark's return at its own costs and not at twice them. `false` when both are true. `null` when `metrics.return_ok` is false: a combination behind at its own costs gets no mark. |
| `costs_used` | The costs this combination's first run used, as loaded from its variant file: the costs file after the combination's own `cost_multiplier`. The whole mapping, the `crypto:` section and the tax rate included. With no dial, or a dial of the whole number 1, it is the costs file exactly as loaded. |

`meta.cost_model` is `engine.broker.COST_MODEL` (2 since chunk 33.3; 1 before): how the costs were applied. The output has no new top-level key.

- The doubled run is not an attempt and not a combination. `attempt_count`, `grid_size` and the "grid size: N" an experiment file states are what they were for the same spec (ADR-0011).
- The doubled run gets the bars the first run got, cut at the tuning end, and the same check after it: a curve that touches a date after the tuning end raises `HoldoutError`.
- `fragile` is about return only. The gate (`gate_pass`), `best`, the Monte Carlo view and the kept curves all come from the first run. The mark is information, not a gate, and is labelled tuning-window only like everything else here.
- Costs that cannot be used at twice their size (a crypto fee over 10,000 bps) refuse the grid with `GridError` before that combination runs.
- Every field the output had before is byte for byte what it was for the same inputs. A grid takes about twice as long, and so do the two scripts that re-run one (`scripts/export_curves.py`, `scripts/analyze_checkin.py`).
- A result file written before this chunk has no `stressed`, `fragile`, `costs_used` or `cost_model`. Read that as "not known", never as "not fragile". `scripts/build_dashboard.py` and the check-in template do not read the new keys.
- `scripts/run_grid.py` prints one more line: `at 2x costs: N of M results fragile`.

### What changed for a crypto grid

Before this chunk the `cost_multiplier` dial had its own loop, which scaled the three top-level keys and left the `crypto:` section alone. A crypto order is charged from that section only, so on a crypto symbol the dial changed nothing: every multiplier gave the result of 1. The dial now calls `scale_costs`, which scales that section too, so a crypto combination at a multiplier other than 1 gives a different (lower) return than the same spec gave before. For a US equity symbol nothing moved: the same three numbers are scaled as before.

No registered result rests on the old behaviour. Checked on 2026-12-04, in the spec each experiment names and in `results/grid-<id>.json`: 0003, 0004, 0005, 0006 and 0008 ran multipliers 1, 2 and 4 on SPY only; 0009, 0010, 0011, 0013, 0014, 0015 and 0016 ran 1 only, on US equity symbols; 0012, the only crypto grid (BTC/USD, ETH/USD), ran 1 only. Record: `docs/experiments/0019-grid-backtest-cost-sweep.md`.

### Tests that prove it (`tests/test_grid.py`)

- `test_each_result_has_the_doubled_run_and_the_output_names_its_costs`, `test_fragile_true_false_and_null_in_one_grid`, `test_run_grid_cli_writes_the_new_keys_and_says_how_many_are_fragile`.
- `test_doubled_run_is_not_an_attempt_and_grid_size_is_unchanged`.
- `test_holdout_check_runs_on_the_doubled_run_too`, `test_no_bar_after_the_tuning_end_reaches_either_run`, `test_no_test_bar_reaches_the_holdout`.
- `test_existing_fields_are_byte_for_byte_what_the_three_key_loop_gave`, `test_costs_variant_has_the_values_the_three_key_loop_wrote`.
- `test_cost_multiplier_now_scales_the_crypto_section`, `test_crypto_costs_that_cannot_be_doubled_refuse_the_grid`.
- `tests/test_broker.py`: `test_stress_mark_is_fragile_only_when_the_lead_is_lost_at_doubled_costs`, `test_stress_mark_counts_a_tie_as_a_beat_at_both_cost_levels`, `test_stress_multiplier_is_2_and_the_forward_simulation_uses_the_same_number`.
