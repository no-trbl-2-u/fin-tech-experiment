# Tests proposed by the readers of the full run's survivors

Each list is one reader's ten worst real gaps in its share of the 502 survivors, with the test that would catch each. A reading, not a proof.

## List 1

1. alpaca_adapter.py L305 arith (sev 4): age = seconds * 60. Test: tests/test_alpaca_adapter.py, submit an order, ask cancel_stale(max_age_minutes=30, now=ts+2 min) and assert it stays open and is not cancelled and is not in refresh_pending().stale.
2. alpaca_adapter.py L204 boolop (sev 4): orders_today counts any broker record. Test: tests/test_alpaca_adapter.py, with max_orders_per_day=2, ledger holds one order from yesterday plus fills/notes today, assert a second order today is allowed and the third is refused.
3. forward_sim.py L81 GATE_DD (sev 4): Test: tests/test_forward_sim.py, build a rule whose drawdown is 0.8 of the benchmark's and one at 0.7, assert drawdown_ok is False and True.
4. forward_sim.py L243 arith (sev 4): same test as 3; assert drawdown_ok equals max_drawdown <= 0.75 * benchmark_max_drawdown for several ratios.
5. grid.py L135 boolop (sev 3): Test: tests/test_grid.py, load_spec with strategy name "tsmon" and assert GridError.
6. grid.py L91/L92 (sev 3): Test: tests/test_grid.py, load_spec dials with -1, nan, True, and a duplicate list, assert GridError for each.
7. grid.py L377 raise removed (sev 3): Test: tests/test_grid.py, run_grid with a second symbol whose dates the benchmark does not cover, assert GridError and not stale results.
8. grid.py L386/L387 arith (sev 3): Test: tests/test_grid.py, assert result metrics return_diff == total_return - benchmark_total_return and shortfall == max(0, b - s) on a beating and a trailing rule.
9. grid.py L310 raise removed (sev 3): Test: tests/test_grid.py, run_grid with cash_rate pointing to a malformed rf file, assert GridError.
10. forward_sim.py L101 index (sev 3): Test: tests/test_forward_sim.py, a candidates file that repeats the rule in force, assert candidates() returns it once.

Also worth a test: grid.py L187 calendar default (spec without calendar must reject a Saturday bar), L193 default capital 2000.0, alpaca_adapter.py L281 (a sim-broker order record in the same ledger is not followed up or cancelled).

## List 2

1. engine/strategies.py L321 (sev 5): partial sell skipped (`-1` becomes `-0`). Test in tests/test_strategies.py: `weights_to_orders({"SPY": 0.5}, {"SPY": 9}, 1000.0, {"SPY": 100.0}, d)` must give one sell of 4.0 (held 9, target about 4.97 shares); fails when delta is 0.
2. scripts/loop_decision.py L220 (sev 5): challenger return `ratio-1` becomes `ratio+1`. Test in tests/test_evidence_bar.py: a challenger that trails the shadow by 30 points over 80 sessions must give `beats_shadow` not ok and `failing(ev) == ["beats_shadow"]`.
3. scripts/loop_fence.py L257 (sev 4): git failure ignored. Test in tests/test_loop_fence.py: fake `GIT` so `diff` exits 1 with rev-parse and merge-base fine; `main` must return 2, not 0.
4. scripts/loop_decision.py L170 (sev 4): ai_trader results enter the DSR peer set. Test in tests/test_evidence_bar.py: add a `kind: "ai_trader"` result with a curve to `forward()` and assert `limbs["deflated_sharpe"]["value"]` equals the value without it.
5. engine/strategies.py L261/L263 (sev 4): VolTarget uses the running week. Test in tests/test_strategies.py: a series with a big move inside the last (unfinished) week; `scale(bars, Context(NOW, False, False))` must equal `scale(bars_without_that_week, Context(NOW, False, True))` and differ from `scale(bars, Context(NOW, False, True))`.
6. engine/strategies.py L134 (sev 4): TrendSMAWeekly drops two weeks off the running one. Test in tests/test_strategies.py: weeks=3, closes [10, 12, 14, 30] with a running last week: not week-end must use [10, 12, 14] and give weight 1.0 (the mutant gives cash).
7. engine/strategies.py L193 (sev 4): TSMOM looks back one month too few. Test in tests/test_strategies.py: months=3, month-end closes [10, 20, 5, 15]: 15 > closes[-4]=10 gives 1.0, while closes[-3]=20 would give 0.0.
8. engine/strategies.py L268 (sev 4): VolTarget returns start at index 0. Test in tests/test_strategies.py: closes with a hand-computed daily volatility (e.g. alternating +1% and -1%, lookback 21); assert `scale` equals floor(min(1, target/vol)/step)*step with that vol.
9. engine/strategies.py L270 (sev 4): 365 instead of 252. Same test as 8, with a vol that sits near a step edge (target/vol = 0.26 gives 0.25, but 0.21 under 365 gives 0.0).
10. scripts/loop_decision.py L221 (sev 4): shadow end read one date early. Test in tests/test_evidence_bar.py: make the challenger beat the shadow by a small margin only on the last session (shadow last point dipped); `beats_shadow` must be ok, and not ok when the dip is on the challenger.

## List 3

1. governor.py line 231 arith (sev 5): `max_order_pct` cap multiplied by 100 instead of divided. Test in `tests/test_governor.py`: limits with `max_order_pct: 5`, equity 10,000, buy of 600 USD notional; assert refused with "order notional exceeds max_order_pct of equity", and 500 USD allowed.
2. broker.py line 482 cmp (sev 4): average cost deleted after a partial sell. Test in `tests/test_broker.py`: buy 10, sell 4, sell 6; assert no KeyError and realised P&L equals the hand sum; also buy 10, sell 4, buy 2, sell 8 checks the cost basis.
3. trials.py line 203 index (sev 4): xs and ys are the same series. Test in `tests/test_trials.py`: `correlation()` of two known series (one rising, one alternating, 25 dates) equals the hand value, not 1; and `clusters()` of two uncorrelated series gives 2 groups.
4. trials.py line 87 const (sev 4): returns_from_curve gives the equity ratio. Test in `tests/test_trials.py`: `returns_from_curve([["2026-01-02",100],["2026-01-05",110]])` equals `[["2026-01-05", 0.1]]`.
5. daily_paper_run.py line 89 raise (sev 4): a bad rules file does not refuse. Test in `tests/test_daily_paper_run.py`: pass `--rules` to a file with invalid YAML or an unknown strategy; assert exit 2 and no orders in the ledger.
6. daily_paper_run.py line 93 raise (sev 4): live mode not refused. Test in `tests/test_daily_paper_run.py`: limits file with `mode: live`; assert exit 2, stderr names "paper only", no order submitted.
7. broker.py line 465 const (sev 3): clipped buys only when over one share. Test in `tests/test_broker.py`: cash 50 USD, open price 100 above the signal close, buy sized at the close; assert a fill of about 0.49 shares and a "clipped_buy" note, not "insufficient cash".
8. trials.py line 157/158 (sev 3): file with no final newline is read. Test in `tests/test_trials.py`: write a valid line without "\n"; assert `read()` raises TrialsError naming the newline, and `append()` leaves the file unchanged.
9. overfit.py line 96 const (sev 3): flat block gets Sharpe 1.0. Test in `tests/test_overfit.py`: a matrix with one all-zero trial and noise trials; assert `cscv` equals a hand-computed result in which the zero trial never ranks best in sample (best index not that row), by patching or checking the logits.
10. trials.py line 305 boolop (sev 3): forward lines stored with no series. Test in `tests/test_trials.py`: `from_forward` on a doc with a 30-point curve; assert `lines[0]["returns"]` has 29 pairs and `returns_sha256` is not None.

## List 4

1. engine/alpaca_adapter.py 213 (sev 4): tests/test_alpaca_adapter.py. Fake account with last_equity 10000 and equity 9400, limits with daily_loss_stop_pct 5: assert a buy is refused; with last_equity equal to equity assert it is allowed.
2. engine/governor.py 242 (sev 4): tests/test_governor.py. A us_option buy whose qty x px x 100 is over max_position_pct of equity is refused, and one just under is allowed.
3. scripts/loop_fence.py 281 (sev 4): tests/test_loop_fence.py. main~1, origin/main^{commit} and paper-config~2 as base or head are each refused with group 4.
4. engine/trials.py 227 (sev 4): tests/test_trials.py. Three series where two are near-identical and a third correlates with the pair at a known level: assert clusters() gives the hand-worked grouping.
5. engine/trials.py 87 (sev 4): tests/test_trials.py. returns_from_curve([[d1,100],[d2,110]]) equals [[d2,0.1]].
6. engine/strategies.py 262 (sev 4): tests/test_strategies.py. VolTarget.scale on a Wednesday (not week end) equals the scale from bars cut at the previous Friday, and differs from the one using the partial week.
7. engine/grid.py 136 (sev 3): tests/test_grid.py. load_spec with strategies [{name: "trendd", months: [3]}] and with a non-dict entry raises GridError.
8. engine/holdout.py 103 (sev 3): tests/test_holdout.py. seal_file twice into the same sealed file: the file has exactly one header line, and an empty existing file gets one.
9. scripts/forward_sim.py 63 (sev 3): tests/test_forward_sim.py. Call ai_replay with a fake decision folder and read(); assert feeds keys are the benchmark first then the sorted other symbols.
10. engine/trials.py 24 (sev 3): tests/test_trials.py. line(...) with returns=None has returns_sha256 None, and the line round-trips through check().
