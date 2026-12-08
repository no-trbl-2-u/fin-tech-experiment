# 22 — A turnover dial in the grid, then one experiment on trading less

> A grid spec can set the vol-target step and how often the
> vol target resizes, with every stored grid unchanged. One
> registered experiment then compares less frequent trading with
> today's rule on before-tax and after-tax return. Nothing is
> adopted.

## Why

The owner chose "Test only, decide later": one experiment
comparing less frequent trading (monthly rebalance, wider
vol-target steps) on after-tax and before-tax return (owner,
question dialog, round 6, 2026-12-08). ADR-0025 ("tax never
affects trades") stays. Adopting any result would need a new
ADR by the owner. Checked on 2026-12-08:

- **Tax is the second-largest leak, costs the smallest.** For
  the rule in force (QQQ hold + 15% vol target), total return
  2.212 falls to 1.732 after a 24% tax on realised gains (a
  line of -0.480), while costs at 1x take 0.015
  (`docs/experiments/analysis-loop-tightening-2026-12-08.md`,
  "Where the return goes"). The stored row is
  `results/grid-0014.json` results[3]: 116 trades, total return
  2.2121, after-tax 1.7318, largest drop 17.9%.
- **The vol target moves in steps of 0.25, and resizes weekly.**
  `VolTarget` (`engine/strategies.py:245`) takes `step=0.25`
  (line 246) and rounds the scale down to a multiple of it
  (`:272`). It uses only the last completed week's closes
  (`:261-264`), so the weight can change only at a week's end.
  (The analysis cites `strategies.py:211`; the class is at 245
  in the code today.)
- **The grid cannot set either.** `engine/grid.py:349` builds
  `VolTarget(strat, combo["vol_target"])` with the target only;
  the spec reads `vol_target` per strategy (`:139-141`) and has
  no key for the step or for a rebalance frequency.
- **The after-tax number rewards deferral.**
  `engine/metrics.py:82-90` taxes realised gains only; open
  positions are untaxed, "the same rule applies to the
  benchmark". A rule that sells less leaves more gain untaxed
  at the end of the window. Part of any after-tax gain from
  trading less is deferral, not saving. The experiment reports a
  second after-tax figure that taxes the whole gain as if sold
  on the last day.
- **Whether the real account is taxable is not known.**
  `docs/ACCOUNT-FACTS.md` (row "Individual live account") says
  Alpaca offers "Individual taxable accounts only, no retirement
  accounts" for individuals (confidence 75). The live venue is
  not decided (ADR-0004: "Whether and when to fund a live Alpaca
  account, and whether the Robinhood agent account is used at
  all, are separate later decisions"). So the tax line matters
  only if the live account is an individual Alpaca one.

Learning metric this improves: the return the rule in force
keeps after tax, shown by a measured number before anyone argues
for a change.

## Design

### Decisions made upfront (do not ask)

1. **Test only.** The experiment's result is a reading, not a
   change. No paper rule, `config/` file or limit changes under
   this spec (owner, question dialog, round 6, 2026-12-08).
2. **The smallest engine change** is two optional keys on a
   grid strategy item, next to `vol_target`:
   - `vol_step`: a number in (0, 1], the step of the vol target's
     rounding. Absent means 0.25.
   - `vol_rebalance`: `weekly` or `monthly`. Absent means
     `weekly`, which is what the class does today.
   Both are refused without `vol_target`. They go on the
   combination only when set, so a spec that does not name them
   expands to exactly the same combinations, in the same order,
   with the same result rows. `VolTarget` gets a `rebalance`
   argument that defaults to `weekly`; its default path is the
   existing code unchanged.
3. **Monthly means the scale changes only on a month's last
   session**, the way the weekly mode uses the last completed
   week: closes of the current, unfinished month are left out of
   the volatility window (`ctx.is_month_end`, `engine/strategies.py:79`).
   It resizes the vol target only. An inner trend rule keeps its
   own cadence; the experiment varies buy-and-hold with the vol
   target, which has no inner trades.
4. **Variants stated before the run**, on QQQ hold with a 15%
   vol target, against its row as stored:

   | Row | Rebalance | Step |
   |---|---|---|
   | reference (stored, rerun on the same code) | weekly | 0.25 |
   | V1 | monthly | 0.25 |
   | V2 | weekly | 0.5 |
   | V3 | monthly | 0.5 |

   Two windows: 2016-01-04 to 2024-12-02 (SPY as benchmark,
   spec shape of `docs/checkins/2026-12-04k-grid.yaml`) and the
   Nasdaq-100 window ending 2015-12-31 (the spec shape of
   `docs/checkins/2026-12-04m-grid.yaml`, `calendar: false`).
   Cash earns nothing in both, as in the stored rows (`cash_rate`
   off; spec 23 is the place cash changes).
5. **Each new row is an attempt.** V1 to V3 on two windows are
   six attempts; the reference rows are reruns of stored rules.
   The registered entry states the attempt count read on the day
   it is written, not a number copied from here.
6. **Reported per row:** trades, before-tax total return,
   after-tax total return at the dial's 24% (`config/costs.yaml`),
   the second after-tax figure (the whole gain taxed, as if sold
   on the last day), largest drop, the drop ratio, the CVaR ratio
   and the gate verdict (`engine/grid.py:230-244`). The gate
   has a third limb since ADR-0035; the kill line below names two.
7. **Kill line**, from the analysis ("Before-tax return falls, or
   the drop limb fails"): a variant is killed if its before-tax
   total return is below its window's reference row, or its
   largest drop is above 0.75 x the benchmark's (the drop limb).
   The prediction, confidence 50 in the analysis: a monthly
   rebalance or a wider step cuts trades by half or more and
   lifts after-tax return with before-tax return and the drop
   inside the gate. The registered file states both before the
   run and does not change them after.
8. **Not adopted by this spec.** A result that survives is a
   reading for the owner. Acting on it needs a new ADR by the
   owner that supersedes the tax line of ADR-0025 ("Tax never
   affects trades"), and the owner's word on whether the live
   account is taxable.

### Engineering notes

- The analysis names the cadence as "daily". The stored rule
  already resizes weekly; the reference row is that. The
  experiment's file says so.
- The `meta` of a result file, `data_sha256` and
  `engine_commit` (`docs/specs/grid.md`, chunk 18.9) already pin
  the run. No new result key is added when the new keys are
  absent.

## Contracts

- A spec without `vol_step` and `vol_rebalance` produces the same
  `expand()` list and the same result rows as before this spec.
  New combination keys exist only when the spec sets them.
- `VolTarget(inner, target, lookback, step, rebalance="weekly")`:
  the first four arguments keep their meaning and defaults.

## Acceptance

- **A1** A grid spec strategy item accepts `vol_step` (a number in
  (0, 1]) and `vol_rebalance` (`weekly` or `monthly`), and refuses
  a bad value, a boolean, or either key without `vol_target`, each
  with a message that names the key. A combination carries the key
  only when set. Unit tests for each refusal and for `expand`.
- **A2** With neither key set, results do not move: a test builds
  the `QQQ` hold + `vol_target: 0.15` combination from a spec
  with no new key over the stored data and finds `combo`,
  `total_return`, `max_drawdown`, `trades` and `after_tax_total_return`
  equal to `results/grid-0014.json` results[3] exactly
  (2.2121466016380404, 0.1788737863145502, 116, 1.7317999537241713),
  and a second test shows `expand()` of the stored spec shape is
  the same list as before.
- **A3** A monthly `VolTarget` changes its scale only on the last
  session of a calendar month, shown by a test on made-up bars:
  the scale is constant across a month and changes at its end; the
  default (`weekly`) returns the same numbers as the class did
  before, on the same made-up bars.
- **A4** `docs/specs/grid.md` documents both keys, their defaults
  and the refusals.
- **A5** An experiment entry in `docs/experiments/` (next free
  number at that time) states, before the run: the four rows, both
  windows, the six attempts, the prediction and the kill line, and
  names the two grid spec files that run it.
- **A6** The run writes a result file for each window and the entry
  gets its numbers filled in: for every row, trades, before-tax
  and after-tax total return, the whole-gain after-tax figure, the
  largest drop, and the verdict against the kill line, with the
  reference rows in the same table.
- **A7** The entry ends by saying nothing is adopted, naming ADR-0025
  as unchanged and the new ADR the owner would need, and at the
  close `config/` and `paper-config`'s rules are unchanged.

## Open questions

Each is the owner's unless marked.

- Is the real account taxable? Nothing in the repo records it
  beyond Alpaca's individual accounts being taxable only
  (`docs/ACCOUNT-FACTS.md`). The experiment runs either way; the
  answer decides whether a result matters.
- Engineering: kill on any fall of before-tax return, however
  small, as the analysis words it. Default: yes, any fall kills,
  and the size of the fall is printed so the owner can see a
  near miss.
- Engineering: V1 to V3 and the reference are the chosen rows (the
  brief's "monthly rebalance, and step 0.5" plus both together).
  Default: as the table. Fewer rows are fewer attempts.
- Engineering: report the CVaR limb but do not kill on it, as the
  analysis's kill line names the drop limb only. Default: report.
- Engineering: should the whole-gain after-tax figure be added to
  the grid's own metrics? Default: no; it is worked out in the
  entry from `start_equity`, `end_equity` and the rate, so no
  stored result changes.

## Chunks
Measure: 7 open · 0 closed · next A8

- [ ] **22.1** `VolTarget` takes a rebalance frequency, default unchanged · S · closes A3 · needs —
  - `engine/strategies.py`: `rebalance` argument; monthly drops
    the unfinished month's closes as weekly drops the unfinished
    week's. Made-up-bars tests for both modes.
- [ ] **22.2** The grid spec sets the step and the rebalance frequency; stored results do not move · M · closes A1, A2, A4 · needs 22.1
  - `engine/grid.py`: the two keys per strategy item, their
    refusals, the combination keys only when set, the call at
    `:349`; `docs/specs/grid.md`; the reproduction test against
    `results/grid-0014.json` results[3].
- [ ] **22.3** Write the experiment entry and the two grid spec files before the run · S · closes A5 · needs 22.2
  - `docs/experiments/NNNN-turnover.md` and two spec files in
    `docs/checkins/`; variants, attempt count, prediction and
    kill line as in Design; status as the owner's rules say.
- [ ] **22.4** Run it, fill in the numbers, and say nothing is adopted · M · closes A6, A7 · needs 22.3
  - `scripts/run_grid.py` for each window; the table with the
    whole-gain after-tax figure; the verdict per variant.
