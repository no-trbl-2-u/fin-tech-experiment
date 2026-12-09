# The ten worst gaps of the run on the 11 new modules, each run once against the whole suite

One reader (the builder of 32.6) read the 362 survivors in `classify.tsv`. These are the ten that would do the
most harm if the code were wrong, with the test that would catch each. A reading, not a proof. The highest
severity found was 3 (23 rows); none is 4 or 5. The tenth is a severity 2 chosen because it changes a figure
the loop reads.

Each was then run once against the whole suite with nothing deselected (as `verify_high.tsv` did for the first
run): `python -m pytest -q tests` in a copy of the work folder's `repo/`, with no network and no key, the
one mutant applied. The unmutated copy fails 89 tests for want of files (the list is in `baseline.json`); a mutant counts as caught
only if a test fails that does not fail unmutated. All ten: **caught: no, 0 new failures** (each run 4 to 5
minutes). The check was also run on one mutant the harness had killed (`engine/data.py#0`, result in the note),
to show that the method sees a kill.

| # | Row | Line | Sev | Caught by the whole suite |
|---|---|---|---|---|
| 1 | `engine/options.py#216` | 161 | 3 | no |
| 2 | `engine/options.py#106` | 211 | 3 | no |
| 3 | `engine/generator.py#41` | 194 | 3 | no |
| 4 | `engine/reconcile.py#12` | 82 | 3 | no |
| 5 | `engine/reconcile.py#47` | 125 | 3 | no |
| 6 | `engine/data.py#47` | 277 | 3 | no |
| 7 | `engine/data.py#72` | 220 | 3 | no |
| 8 | `engine/data.py#24` | 88 | 3 | no |
| 9 | `scripts/loop_generate.py#116` | 217 | 2 | no |
| 10 | `engine/regime.py#34` | 85 | 2 | no |

1. `engine/options.py` L161 arith (sev 3), `var = sum((r - mean) ** 2 ...)` becomes `(r + mean)`: the realised
   volatility that prices every simulated option fill is wrong whenever the returns have a nonzero mean. Test in
   `tests/test_options_price.py`: `realised_vol([100, 102, 101, 104, 103], 4)` equals the hand-computed sample
   standard deviation of the four log returns times the square root of 252 (to 1e-9), with returns that do not
   average zero. Run against the whole suite: caught no.
2. `engine/options.py` L211 arith (sev 3), `total += taf_per_contract_sell * contracts` becomes `-=` (row 160 is
   the same line with `/`): the per-contract regulatory fee on an option sell is taken off instead of added. Test
   in `tests/test_options_fill.py`: a sell of 3 contracts with `taf_per_contract_sell` 0.01 costs exactly 0.03
   more than the same sell with the fee at 0. Run against the whole suite: caught no.
3. `engine/generator.py` L194 arith (sev 3), `m = fsum(rets) / len(rets)` becomes `*` (rows 67, 69, 71, 84, 85, 86,
   88, 99, 105 and 112 change the other terms of `sharpe()`): no test checks `sharpe()` against a figure, and
   `rank()` and `pick()` order the candidates by it. Test in `tests/test_generator.py`: `sharpe([100, 101, 103, 102,
   105])` equals the hand-computed value (mean of the four simple returns over their sample standard deviation
   times sqrt(252)); a flat curve gives None. Run against the whole suite: caught no.
4. `engine/reconcile.py` L82 guard (sev 3), `if broker is not None and p.get("broker") != broker: continue`
   removed: another broker's fills count toward the ledger's cash and positions. Test in
   `tests/test_reconcile.py`: a ledger with a fill tagged `alpaca` and one tagged `sim`; `reconcile(..., broker="alpaca")`
   must give the cash and positions of the first only. Run against the whole suite: caught no.
5. `engine/reconcile.py` L125 const (sev 3), `bp.get(s, 0.0)` becomes `bp.get(s, 1)`: a position of exactly one
   share held in the ledger and missing at the broker gives a difference of 0 and is not reported. Test in
   `tests/test_reconcile.py`: ledger buys 1 share of SPY, broker holds none; the report is not ok and the diff is
   -1. Run against the whole suite: caught no.
6. `engine/data.py` L277 raise (sev 3), `raise DataError(f"no bar for {d}")` removed: asking a series for a date
   with no bar returns None. Test in `tests/test_data.py`: a series without 2024-01-03 and a lookup of that date
   raises DataError. Run against the whole suite: caught no.
7. `engine/data.py` L220 raise (sev 3), `raise DataError(str(e))` removed in `load_rate_csv`: the sealed holdout
   file is no longer refused when read as a rate file (rows are still clamped to the tuning end). Test in
   `tests/test_data.py`: `load_rate_csv` on the sealed file's path raises DataError (a fake path under a temp
   folder named as the sealed file, no data needed). Run against the whole suite: caught no.
8. `engine/data.py` L88 guard (sev 3), the crypto branch of `SessionClock.sessions` removed: crypto symbols would
   expect weekdays only and a weekend bar would look extra. Test in `tests/test_data.py`: for `asset_class="crypto"`,
   `sessions(date(2024,1,5), date(2024,1,8))` returns all four days. Run against the whole suite: caught no.
9. `scripts/loop_generate.py` L217 arith (sev 2), `ROOT / p` becomes `ROOT * p`: every relative `--csv` path (the
   defaults are relative) crashes with a TypeError. Test in `tests/test_loop_generate.py`: `_csv_map([])` and
   `_csv_map(["SPY=data/x.csv"])` give absolute paths under ROOT. Run against the whole suite: caught no.
10. `engine/regime.py` L85 const (sev 2), the `default=0.0` of the deepest drawdown becomes 1: a curve with no
    episode reports a deepest drawdown of 100% and any later post-mortem reads "deeper". Test in
    `tests/test_postmortem.py`: a rising curve gives `since_last["deepest_now"] == 0.0` and, with a previous
    entry, `deeper` is False. Run against the whole suite: caught no.

Not run on their own but of the same weight: `engine/data.py` rows 53, 105, 143 and 153 (crypto `sessions()`
dropped, empty or walked backwards), `engine/options.py#160`, and the nine other `sharpe()` rows of item 3.
