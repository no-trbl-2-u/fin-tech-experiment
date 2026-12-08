# Mutation test report: how well the tests protect the engine

## Baseline
- Python 3.13, pytest 9.1. Copy of `engine/ scripts/*.py tests/ config/` plus the fixtures tests read (`results/*.json*`, `docs/specs`, `docs/adr`, `CHARTER.md`, `.claude/`, `.gitignore`, empty `git init`). No price data was copied; none of the target tests need it.
- Full suite in the copy: 2749 passed, 24 skipped, 28 deselected, ~70 s serial. Original, unfiltered: 2769 passed, 82 failed, 42 skipped.
- Excluded at baseline (fail without CI/workflow/plan files, or date-dependent): see `baseline.json` (`deselect`, `excluded_files`) and `baseline_failures.txt`. Whole files: test_ai_replay, test_ai_trader (all skipped), test_build_dashboard, test_cloud_loop_workflows, test_quantconnect_port. Single tests: 7 in test_forward_sim (they assert 10 forward days; today is later), 2 each in grid0011_mark and results_holdout, test_holdout::repo_tuning_files, test_loop_fence::every_fenced_path, test_loss_basket x2, test_alerts x4, test_grid::calendar_false_loads_saturday_bars, others.
- Per-file times: `baseline.json` (`file_times`). Slowest: test_grid 147 s (35 s after the cut below), forward_sim 14 s, trials 10 s, loop_fence 9 s, loop_generate 7 s.
- Because test_grid.py alone costs ~150 s per surviving mutant, six of its slowest tests (>5 s each) were deselected for the mutation runs only (`slow_grid_deselected` in baseline.json). Grid-based end-to-end checks of backtest/broker/strategies/metrics are therefore weaker here than in CI, so survivors in those modules may be over-counted by a few.

## Method
- `mutator.py`: AST walk, one mutation per mutant. Kinds: cmp (< <= > >= == !=), arith (+ - * /), const (n+1, 0<->1, 252->365, True<->False), boolop (and/or), not (removed), return (default in place of value), index (index or slice bound +1), raise (removed), guard (`if c: raise/return/continue` test forced False). Skipped: docstrings, annotations, logging/print/argparse calls, f-strings, message text, `__repr__`.
- Sample: seed 20261208, per module a seeded permutation of the mutation points, first 60 (first eight engine modules) or 30 (others), or all if fewer. Points per module are in the table.
- Tests per mutant: every non-excluded test file that imports or names the module, plus files reaching it through the static import graph; ordered fastest first, `pytest -x`; killed = any failure, error or timeout (5x the summed baseline time, floor 15 s; no mutant timed out). Mutants run in 3 private copies of the repo with bytecode off.
- Classification (a)/(b) was done by hand from the mutated line plus the surrounding function; severity 1-5 is my judgement of the real-run consequence. It is a reading, not a proof. Survivors with no note of equivalence are treated as gaps.


## Per module

| module | points | sampled | killed | survived | kill % | (a) harmless | (b) real gaps |
|---|---|---|---|---|---|---|---|
| engine/backtest.py | 63 | 60 | 36 | 24 | 60 | 8 | 16 |
| engine/broker.py | 274 | 60 | 40 | 20 | 67 | 8 | 12 |
| engine/metrics.py | 245 | 60 | 39 | 21 | 65 | 4 | 17 |
| engine/overfit.py | 172 | 60 | 42 | 18 | 70 | 7 | 11 |
| engine/governor.py | 236 | 60 | 53 | 7 | 88 | 1 | 6 |
| engine/safety.py | 42 | 42 | 32 | 10 | 76 | 2 | 8 |
| engine/strategies.py | 300 | 60 | 47 | 13 | 78 | 3 | 10 |
| engine/grid.py | 294 | 60 | 36 | 24 | 60 | 3 | 21 |
| engine/trials.py | 185 | 30 | 19 | 11 | 63 | 2 | 9 |
| engine/holdout.py | 83 | 30 | 24 | 6 | 80 | 0 | 6 |
| engine/paper_rules.py | 65 | 30 | 24 | 6 | 80 | 0 | 6 |
| engine/alpaca_adapter.py | 158 | 30 | 19 | 11 | 63 | 0 | 11 |
| engine/ledger.py | 93 | 30 | 29 | 1 | 97 | 1 | 0 |
| engine/tax.py | 21 | 21 | 21 | 0 | 100 | 0 | 0 |
| engine/stop.py | 8 | 8 | 8 | 0 | 100 | 0 | 0 |
| scripts/loop_decision.py | 132 | 30 | 21 | 9 | 70 | 3 | 6 |
| scripts/loop_scorecard.py | 471 | 30 | 30 | 0 | 100 | 0 | 0 |
| scripts/forward_sim.py | 147 | 30 | 23 | 7 | 77 | 2 | 5 |
| scripts/daily_paper_run.py | 67 | 30 | 21 | 9 | 70 | 1 | 8 |
| scripts/loop_fence.py | 147 | 30 | 25 | 5 | 83 | 1 | 4 |
| **total** | 3203 | 791 | 589 | 202 | 74 | 46 | 156 |

## Top 5 real gaps per module (severity 1-5 by what goes wrong in a real run)

### engine/backtest.py
- 70 [cmp, sev 4] `n.isocalendar()[:2] != bar.date.isocalendar()[:2]` -> `n.isocalendar()[:2] == bar.date.isocalendar()[:2]`: | run(): week-end flag inverted; no test pins a weekly rule through backtest.run
- 135 [cmp, sev 4] `n.isocalendar()[:2] != d.isocalendar()[:2]` -> `n.isocalendar()[:2] == d.isocalendar()[:2]`: | run_multi week-end flag inverted
- 70 [index, sev 3] `2` -> `3`: | run(): week-end flag compares (year,week,weekday): True every day, weekly rule would trade on partial weeks
- 70 [index, sev 3] `2` -> `3`: | run(): week-end flag compares (year,week,weekday): True every day, weekly rule would trade on partial weeks
- 101 [guard, sev 3] `if not sessions: raise ValueError('no sessions between start and end')` -> `if False: raise ValueError('no sessions between start and end')`: | run_multi with no sessions in the window returns an empty curve instead of raising

### engine/broker.py
- 213 [raise, sev 3] `raise BrokerError('starting_cash must be positive')` -> `pass`: | starting_cash of 0 is accepted (every ratio on it divides by zero later)
- 339 [arith, sev 3] `self._realised + self._interest` -> `self._realised - self._interest`: | after-tax realised P&L subtracts interest instead of adding it (reported number only)
- 349 [arith, sev 3] `c['half_spread_bps'] + c['slippage_bps']` -> `c['half_spread_bps'] - c['slippage_bps']`: | sizing buffer subtracts slippage from spread: all-in buys can exceed cash
- 419 [return, sev 3] `return self._refuse('governor', [f'error before check: {type(e).__name__}: {e}'], order)` -> `return None`: | fail-closed path returns None: no refusal is logged or counted when the governor check raises
- 441 [cmp, sev 3] `contract.expiry < bar.date` -> `contract.expiry <= bar.date`: | an option expiring on the fill date is refused

### engine/metrics.py
- 53 [arith, sev 4] `r - mean` -> `r + mean`: | compute(): volatility uses (r+mean)^2; volatility is never asserted
- 107 [const, sev 4] `False` -> `True`: | calmar marked lower-is-better: every basket comparison involving calmar flips
- 194 [arith, sev 4] `1 - level` -> `1 + level`: | same
- 194 [const, sev 4] `1` -> `0`: | bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically
- 194 [const, sev 4] `2` -> `3`: | bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically

### engine/overfit.py
- 71 [const, sev 5] `2` -> `3`: | dsr_of cubes the trial-Sharpe variance (sd**3) and no test notices: the DSR that loop_decision gates on is never pinned end to end
- 110 [arith, sev 3] `len(ls) // 2 - 1` -> `len(ls) // 2 + 1`: | PBO median_logit wrong for even counts
- 111 [cmp, sev 3] `v < 0` -> `v <= 0`: | pbo counts logit == 0 as overfit (tie boundary)
- 64 [cmp, sev 2] `len(trial_returns) < 2` -> `len(trial_returns) <= 2`: | DSR None boundary at exactly 2 trials / 3 returns
- 64 [cmp, sev 2] `len(returns) < 3` -> `len(returns) <= 3`: | DSR None boundary at exactly 2 trials / 3 returns

### engine/governor.py
- 245 [arith, sev 4] `(held + qty) * px * mult` -> `(held + qty) * px / mult`: | de-risk exposure cap ignores the option multiplier (divides instead): options can exceed the de-risk cap 10000x
- 253 [arith, sev 4] `qty * abs(px - sp)` -> `qty / abs(px - sp)`: | risk_per_trade_pct check computes qty/|px-stop|: the stop-based risk limit is never enforced by any test
- 128 [cmp, sev 3] `dd['derisk_resume_pct'] < dd['derisk_drawdown_pct'] < dd['halt_drawdown_pct'] <= 100` -> `dd['derisk_resume_pct'] <= dd['derisk_drawdown_pct'] < dd['halt_drawdown_pct'] <= 100`: | derisk_resume_pct == derisk_drawdown_pct accepted: de-risk flaps on and off
- 97 [cmp, sev 2] `x >= 0` -> `x > 0`: | a limit of 0 accepted where positive-only is required
- 101 [guard, sev 2] `if not isinstance(d, dict): raise LimitsError('limits must be a mapping')` -> `if False: raise LimitsError('limits must be a mapping')`: | non-mapping limits not rejected cleanly

### engine/safety.py
- 62 [raise, sev 5] `raise` -> `pass`: | a failed latch write is swallowed: ledger says latch set, no latch file exists, the run goes on (fail open)
- 75 [boolop, sev 3] `isinstance(v, (int, float)) and (not isinstance(v, bool)) and (peak is None or v > peak)` -> `isinstance(v, (int, float)) or not isinstance(v, bool) or (peak is None or v > peak)`: | non-numeric or bool peak_equity in a note is accepted
- 37 [boolop, sev 2] `not isinstance(path, str) or not path` -> `not isinstance(path, str) and (not path)`: | empty-string ledger path accepted
- 70 [guard, sev 2] `if r['kind'] != 'note': continue` -> `if False: continue`: | peak/derisk notes are also read from non-note ledger rows
- 89 [cmp, sev 1] `peak > 0` -> `peak >= 0`: | zero peak edge

### engine/strategies.py
- 193 [arith, sev 4] `-1 - self.months` -> `-1 + self.months`: | tsmom compares the last close with closes[-1+months] (a later bar) instead of months back
- 263 [index, sev 3] `2` -> `3`: | vol-target week trimming compares weekday as well: only the last day is trimmed
- 96 [const, sev 2] `10` -> `11`: | TSMOM default months 10 -> 11 (callers pass it)
- 121 [const, sev 2] `40` -> `41`: | weekly trend default weeks 40 -> 41
- 142 [cmp, sev 2] `window[-1] > sum(window) / self.weeks` -> `window[-1] >= sum(window) / self.weeks`: | weekly trend: close equal to its average counts as in

### engine/grid.py
- 380 [index, sev 4] `0` -> `1`: | verdict uses the benchmark's CVaR for the strategy
- 80 [return, sev 3] `return x` -> `return None`: | a validator returns None instead of its value
- 111 [guard, sev 3] `if extra: raise GridError(f'unknown spec keys: {sorted(extra)}')` -> `if False: raise GridError(f'unknown spec keys: {sorted(extra)}')`: | unknown spec keys silently ignored (a typo drops a dial)
- 135 [guard, sev 3] `if not isinstance(s, dict) or s.get('name') not in ('buyhold', 'trend', 'trend_weekly', 'tsmom', 'regime'): raise GridError('strategies: entries are {name: buyhold}, {name: trend, months: [..]}, {name` -> `if False: raise GridError('strategies: entries are {name: buyhold}, {name: trend, months: [..]}, {name: trend_weekly, weeks: [..]}, {name: tsmom, months: [..]} or {name: regime, regimes: [[tag, ..], .`: | unknown strategy names accepted
- 169 [cmp, sev 3] `v <= 0` -> `v < 0`: | cost_multiplier 0 accepted: a zero-cost run goes through

### engine/trials.py
- 87 [arith, sev 3] `b / a - 1` -> `b / a + 1`: | stored return series is r+1 instead of r-1 (registry returns, hashes and DSR inputs wrong)
- 305 [index, sev 3] `-1` -> `-2`: | forward trial end date recorded as the day before
- 52 [const, sev 2] `False` -> `True`: | NaN allowed into canonical JSON
- 104 [raise, sev 2] `raise TrialsError('a registry line must be a JSON object')` -> `pass`: | non-object registry line accepted
- 201 [cmp, sev 2] `len(pairs) < MIN_OVERLAP` -> `len(pairs) <= MIN_OVERLAP`: | correlation at exactly MIN_OVERLAP returns None

### engine/holdout.py
- 125 [index, sev 4] `10` -> `11`: | the touch scan reads 11 chars of a date: ISO datetimes in a file are missed, so a holdout touch can go unseen
- 151 [index, sev 3] `0` -> `1`: | span test takes the second window item as start
- 74 [guard, sev 2] `if not lines: return ([], [])` -> `if False: return ([], [])`: | empty input raises IndexError instead of returning nothing
- 75 [return, sev 2] `return ([], [])` -> `return None`: | same
- 149 [boolop, sev 2] `isinstance(w, list) and w` -> `isinstance(w, list) or w`: | non-list window value crashes the scan

### engine/paper_rules.py
- 37 [const, sev 2] `40` -> `41`: | default weeks 40 -> 41
- 39 [const, sev 2] `12` -> `13`: | default months 12 -> 13
- 57 [guard, sev 2] `if v is None: raise RulesError('regimes: missing; a regime rule names the tags it holds in')` -> `if False: raise RulesError('regimes: missing; a regime rule names the tags it holds in')`: | regime rule without tags accepted
- 66 [guard, sev 2] `if not isinstance(r, dict): raise RulesError('rules must be a mapping')` -> `if False: raise RulesError('rules must be a mapping')`: | non-mapping rules not rejected cleanly
- 67 [raise, sev 2] `raise RulesError('rules must be a mapping')` -> `pass`: | same

### engine/alpaca_adapter.py
- 204 [cmp, sev 4] `r['kind'] == 'order'` -> `r['kind'] != 'order'`: | the orders-today count counts every non-order ledger row (breaks the one-submit-per-day guard)
- 145 [boolop, sev 3] `'crypto' in ac and '/' not in sym` -> `'crypto' in ac or '/' not in sym`: | crypto symbol normalisation applied to the wrong symbols
- 249 [return, sev 3] `return self._refuse('governor', [f'error before check: {type(e).__name__}'], order)` -> `return None`: | fail-closed path returns None: no refusal logged
- 281 [boolop, sev 3] `p.get('broker') != BROKER or not coid` -> `p.get('broker') != BROKER and (not coid)`: | reconcile treats foreign or unlabeled orders as ours
- 154 [const, sev 2] `1` -> `0`: | symbol suffix strip never splits

### engine/ledger.py
- none

### engine/tax.py
- none

### engine/stop.py
- none

### scripts/loop_decision.py
- 220 [const, sev 5] `1` -> `0`: | beats-shadow limb: challenger ratio loses its -1 so it always beats the shadow
- 220 [index, sev 5] `-1` -> `-2`: | beats-shadow limb: challenger return measured from the wrong session
- 220 [index, sev 5] `0` -> `1`: | beats-shadow limb: challenger return measured from the wrong session
- 221 [index, sev 4] `0` -> `1`: | shadow return measured from the wrong session
- 94 [raise, sev 3] `raise DecisionError(f'forward: cannot read {path} ({e})') from None` -> `pass`: | an unreadable forward file no longer stops the decision

### scripts/loop_scorecard.py
- none

### scripts/forward_sim.py
- 257 [index, sev 3] `-1` -> `-2`: | forward end date label wrong
- 302 [return, sev 3] `return (None, None, None, f"{sym}: its forward dates are not the benchmark's")` -> `return None`: | 'no bars' path returns None (only forward_sim tests that fail at baseline reach it)
- 305 [return, sev 3] `return (None, None, None, f"{sym}: its bars' adjustment is {series[sym]['adjustment']!r}, the benchmark's is {series[bench]['adjustment']!r}")` -> `return None`: | same
- 307 [return, sev 3] `return (replay, feeds, series, _left_out(replay, fwd) if replay.unused else None)` -> `return None`: | success path returns None (only reached by baseline-failing tests)
- 325 [return, sev 3] `return {**row, 'status': 'no bars', 'reason': f"{sym}: its forward dates are not the benchmark's"}` -> `return {}`: | 'no bars' row replaced by {}

### scripts/daily_paper_run.py
- 92 [guard, sev 5] `if limits.get('mode') != 'paper': raise Refused("limits mode is not 'paper'; this script is paper only")` -> `if False: raise Refused("limits mode is not 'paper'; this script is paper only")`: | the 'limits mode must be paper' refusal can be removed and no test notices
- 41 [const, sev 3] `5` -> `6`: | stale-bar tolerance 5 -> 6 days
- 100 [index, sev 3] `-1` -> `-2`: | staleness measured on the second-to-last completed bar
- 101 [cmp, sev 3] `(now.date() - last.date).days > MAX_STALE_DAYS` -> `(now.date() - last.date).days >= MAX_STALE_DAYS`: | stale boundary: refuses at exactly 5 days
- 108 [cmp, sev 3] `a.strategy == 'trend_weekly'` -> `a.strategy != 'trend_weekly'`: | --strategy trend_weekly builds the monthly trend, any other value builds weekly

### scripts/loop_fence.py
- 168 [guard, sev 3] `if not isinstance(status, str) or not isinstance(paths, tuple): raise BadInput(f'a row is not (status, paths): {change!r}')` -> `if False: raise BadInput(f'a row is not (status, paths): {change!r}')`: | a malformed change row is accepted without validation
- 269 [raise, sev 3] `raise BadInput(f'{rev!r} is not a commit')` -> `pass`: | option-looking rev not rejected before git (defence in depth; --end-of-options still protects)
- 286 [raise, sev 3] `raise BadInput(message)` -> `pass`: | argparse errors no longer raise BadInput
- 312 [boolop, sev 3] `not rev or rev.startswith('-')` -> `not rev and rev.startswith('-')`: | option-looking rev check weakened

## All survivors

| module:line | kind | original | mutated | class | sev | note |
|---|---|---|---|---|---|---|
| engine/alpaca_adapter.py:145 | boolop | `'crypto' in ac and '/' not in sym` | `'crypto' in ac or '/' not in sym` | b | 3 | \| crypto symbol normalisation applied to the wrong symbols |
| engine/alpaca_adapter.py:154 | const | `1` | `0` | b | 2 | \| symbol suffix strip never splits |
| engine/alpaca_adapter.py:174 | const | `0` | `1` | b | 1 | \| deposited_usd of 0.5 accepted |
| engine/alpaca_adapter.py:204 | cmp | `r['kind'] == 'order'` | `r['kind'] != 'order'` | b | 4 | \| the orders-today count counts every non-order ledger row (breaks the one-submit-per-day guard) |
| engine/alpaca_adapter.py:213 | const | `0.0` | `1` | b | 2 | \| today_loss floored at 1 USD |
| engine/alpaca_adapter.py:242 | cmp | `usd < MIN_FRACTIONAL_USD` | `usd <= MIN_FRACTIONAL_USD` | b | 1 | \| minimum fractional order boundary |
| engine/alpaca_adapter.py:249 | return | `return self._refuse('governor', [f'error before check: {type(e).__name__}'], order)` | `return None` | b | 3 | \| fail-closed path returns None: no refusal logged |
| engine/alpaca_adapter.py:281 | boolop | `p.get('broker') != BROKER or not coid` | `p.get('broker') != BROKER and (not coid)` | b | 3 | \| reconcile treats foreign or unlabeled orders as ours |
| engine/alpaca_adapter.py:317 | cmp | `cum > e['qty'] + _EPS` | `cum >= e['qty'] + _EPS` | b | 2 | \| fill detection boundary |
| engine/alpaca_adapter.py:348 | cmp | `self._age_min(e['ts'], now) > max_age_minutes` | `self._age_min(e['ts'], now) >= max_age_minutes` | b | 2 | \| stale-order age boundary |
| engine/alpaca_adapter.py:361 | boolop | `e['order_id'] or str(self._client.get_order_by_client_id(coid).id)` | `e['order_id'] and str(self._client.get_order_by_client_id(coid).id)` | b | 2 | \| order id lookup always calls the broker |
| engine/backtest.py:43 | const | `True` | `False` | a | 0 | \| frozen dataclass flag; immutability only |
| engine/backtest.py:52 | index | `-1` | `-2` | b | 2 | \| next-session map drops the penultimate date, so the month/week-end flag is False on the second-to-last session |
| engine/backtest.py:53 | const | `0.0` | `1` | b | 2 | \| broker without sizing_buffer would get a 100% sizing buffer (AlpacaPaperBroker has none); no test uses such a broker |
| engine/backtest.py:70 | cmp | `n.isocalendar()[:2] != bar.date.isocalendar()[:2]` | `n.isocalendar()[:2] == bar.date.isocalendar()[:2]` | b | 4 | \| run(): week-end flag inverted; no test pins a weekly rule through backtest.run |
| engine/backtest.py:70 | index | `2` | `3` | b | 3 | \| run(): week-end flag compares (year,week,weekday): True every day, weekly rule would trade on partial weeks |
| engine/backtest.py:70 | index | `2` | `3` | b | 3 | \| run(): week-end flag compares (year,week,weekday): True every day, weekly rule would trade on partial weeks |
| engine/backtest.py:89 | const | `True` | `False` | b | 2 | \| run_multi fractional default flipped to whole shares |
| engine/backtest.py:90 | guard | `if not feeds: raise ValueError('feeds: at least one symbol')` | `if False: raise ValueError('feeds: at least one symbol')` | a | 0 | \| empty feeds: IndexError follows anyway, only the message changes |
| engine/backtest.py:91 | raise | `raise ValueError('feeds: at least one symbol')` | `pass` | a | 0 | \| same as above |
| engine/backtest.py:98 | const | `0.0` | `1` | b | 2 | \| run_multi: same sizing-buffer default as line 53 |
| engine/backtest.py:101 | guard | `if not sessions: raise ValueError('no sessions between start and end')` | `if False: raise ValueError('no sessions between start and end')` | b | 3 | \| run_multi with no sessions in the window returns an empty curve instead of raising |
| engine/backtest.py:102 | raise | `raise ValueError('no sessions between start and end')` | `pass` | b | 3 | \| same |
| engine/backtest.py:111 | const | `False` | `True` | b | 3 | \| run_multi: buys are cut to cash even when no sell came first |
| engine/backtest.py:116 | arith | `1 + 0.005 + extra_buffer` | `1 + 0.005 - extra_buffer` | b | 3 | \| run_multi: cash-cut sizing buffer applied with the wrong sign |
| engine/backtest.py:117 | cmp | `order.qty > room` | `order.qty >= room` | a | 0 | \| equal qty replaced by equal room |
| engine/backtest.py:120 | cmp | `room <= 0` | `room < 0` | a | 0 | \| same |
| engine/backtest.py:120 | const | `0` | `1` | a | 0 | \| same |
| engine/backtest.py:120 | guard | `if room <= 0: continue` | `if False: continue` | a | 0 | \| zero-room order is then refused by the broker anyway |
| engine/backtest.py:129 | index | `0` | `1` | a | 0 | \| all symbols share known_at in the tests; real feeds could differ but the clock is the same session |
| engine/backtest.py:135 | cmp | `n.isocalendar()[:2] != d.isocalendar()[:2]` | `n.isocalendar()[:2] == d.isocalendar()[:2]` | b | 4 | \| run_multi week-end flag inverted |
| engine/backtest.py:135 | index | `2` | `3` | b | 3 | \| run_multi weekday-in-week-key: week-end flag True every day |
| engine/backtest.py:135 | index | `2` | `3` | b | 3 | \| run_multi weekday-in-week-key: week-end flag True every day |
| engine/backtest.py:143 | arith | `0.005 + extra_buffer` | `0.005 - extra_buffer` | b | 3 | \| run_multi order sizing buffer sign (cost margin subtracted instead of added) |
| engine/backtest.py:149 | index | `-1` | `-2` | b | 2 | \| dropped-orders note names the wrong sim_date |
| engine/broker.py:66 | const | `True` | `False` | a | 0 | \| frozen dataclass flag |
| engine/broker.py:98 | const | `True` | `False` | a | 0 | \| frozen dataclass flag |
| engine/broker.py:143 | cmp | `d['short_term_tax_rate'] > 1` | `d['short_term_tax_rate'] >= 1` | b | 1 | \| a 100% short_term_tax_rate is rejected |
| engine/broker.py:213 | raise | `raise BrokerError('starting_cash must be positive')` | `pass` | b | 3 | \| starting_cash of 0 is accepted (every ratio on it divides by zero later) |
| engine/broker.py:246 | const | `0.0` | `1` | b | 2 | \| option model uses a 100% rate before the first known cash rate |
| engine/broker.py:248 | const | `0.0` | `1` | a | 0 | \| premium default only used when no options config, where options are refused anyway |
| engine/broker.py:252 | raise | `raise BrokerError(f'no model price for {contract.root} option: {e}')` | `pass` | b | 2 | \| an option-model error is swallowed and None flows into equity |
| engine/broker.py:258 | const | `0` | `1` | a | 0 | \| held options always have a position entry |
| engine/broker.py:300 | const | `0.0` | `1` | b | 2 | \| cumulative loss floors at 1 USD even when in profit; feeds the permanent-stop test |
| engine/broker.py:339 | arith | `self._realised + self._interest` | `self._realised - self._interest` | b | 3 | \| after-tax realised P&L subtracts interest instead of adding it (reported number only) |
| engine/broker.py:349 | arith | `c['half_spread_bps'] + c['slippage_bps']` | `c['half_spread_bps'] - c['slippage_bps']` | b | 3 | \| sizing buffer subtracts slippage from spread: all-in buys can exceed cash |
| engine/broker.py:360 | cmp | `self._cash > 0` | `self._cash >= 0` | a | 0 | \| zero cash earns zero interest |
| engine/broker.py:360 | const | `0` | `1` | b | 1 | \| interest skipped at cash <= 1 USD |
| engine/broker.py:395 | return | `return (order, 'qty rounds down to zero at 6 decimals')` | `return None` | a | 0 | \| caller's unpack fails, the generic fail-closed path refuses with another reason |
| engine/broker.py:419 | return | `return self._refuse('governor', [f'error before check: {type(e).__name__}: {e}'], order)` | `return None` | b | 3 | \| fail-closed path returns None: no refusal is logged or counted when the governor check raises |
| engine/broker.py:441 | cmp | `contract.expiry < bar.date` | `contract.expiry <= bar.date` | b | 3 | \| an option expiring on the fill date is refused |
| engine/broker.py:464 | arith | `self._cash - fee` | `self._cash + fee` | b | 3 | \| clipped buy is sized from cash + fee instead of cash - fee (only differs when commission > 0, tests use 0) |
| engine/broker.py:474 | const | `9` | `10` | a | 0 | \| rounding digits |
| engine/broker.py:477 | return | `return self._refuse('broker', ['insufficient shares (no shorting)'], order)` | `return None` | b | 3 | \| no-shorting refusal returns None: no refusal logged or counted |
| engine/broker.py:481 | const | `9` | `10` | a | 0 | \| rounding digits |
| engine/governor.py:97 | cmp | `x >= 0` | `x > 0` | b | 2 | \| a limit of 0 accepted where positive-only is required |
| engine/governor.py:101 | guard | `if not isinstance(d, dict): raise LimitsError('limits must be a mapping')` | `if False: raise LimitsError('limits must be a mapping')` | b | 2 | \| non-mapping limits not rejected cleanly |
| engine/governor.py:128 | cmp | `dd['derisk_resume_pct'] < dd['derisk_drawdown_pct'] < dd['halt_drawdown_pct'] <= 100` | `dd['derisk_resume_pct'] <= dd['derisk_drawdown_pct'] < dd['halt_drawdown_pct'] <= 100` | b | 3 | \| derisk_resume_pct == derisk_drawdown_pct accepted: de-risk flaps on and off |
| engine/governor.py:135 | boolop | `isinstance(x, str) and x` | `isinstance(x, str) or x` | b | 2 | \| empty-string symbol accepted in the exempt lists |
| engine/governor.py:245 | arith | `(held + qty) * px * mult` | `(held + qty) * px / mult` | b | 4 | \| de-risk exposure cap ignores the option multiplier (divides instead): options can exceed the de-risk cap 10000x |
| engine/governor.py:245 | cmp | `eq <= 0` | `eq < 0` | a | 0 | \| eq<=0 is already refused by the first test of the same condition |
| engine/governor.py:253 | arith | `qty * abs(px - sp)` | `qty / abs(px - sp)` | b | 4 | \| risk_per_trade_pct check computes qty/\|px-stop\|: the stop-based risk limit is never enforced by any test |
| engine/grid.py:75 | const | `28` | `29` | b | 2 | \| Feb 29 fallback raises again |
| engine/grid.py:80 | return | `return x` | `return None` | b | 3 | \| a validator returns None instead of its value |
| engine/grid.py:88 | boolop | `not isinstance(vals, list) or not vals` | `not isinstance(vals, list) and (not vals)` | b | 1 | \| dial type check |
| engine/grid.py:89 | raise | `raise GridError(f'dial {name}: needs a non-empty list')` | `pass` | b | 2 | \| empty dial list accepted |
| engine/grid.py:111 | guard | `if extra: raise GridError(f'unknown spec keys: {sorted(extra)}')` | `if False: raise GridError(f'unknown spec keys: {sorted(extra)}')` | b | 3 | \| unknown spec keys silently ignored (a typo drops a dial) |
| engine/grid.py:118 | guard | `if len(symbols) != 1: raise GridError('csv as a string needs exactly one symbol; use a mapping symbol -> path')` | `if False: raise GridError('csv as a string needs exactly one symbol; use a mapping symbol -> path')` | b | 2 | \| csv string with several symbols accepted |
| engine/grid.py:122 | raise | `raise GridError('csv: a path, or a mapping with every symbol')` | `pass` | b | 2 | \| bad csv spec accepted |
| engine/grid.py:127 | guard | `if not isinstance(win, dict) or 'start' not in win or 'end' not in win: raise GridError('window: needs start and end')` | `if False: raise GridError('window: needs start and end')` | b | 2 | \| window without start/end accepted |
| engine/grid.py:128 | raise | `raise GridError('window: needs start and end')` | `pass` | b | 2 | \| same |
| engine/grid.py:135 | guard | `if not isinstance(s, dict) or s.get('name') not in ('buyhold', 'trend', 'trend_weekly', 'tsmom', 'regime'): raise GridError('strategies: entries are {name: buyhold}, {name: trend, months: [..]}, {name` | `if False: raise GridError('strategies: entries are {name: buyhold}, {name: trend, months: [..]}, {name: trend_weekly, weeks: [..]}, {name: tsmom, months: [..]} or {name: regime, regimes: [[tag, ..], .` | b | 3 | \| unknown strategy names accepted |
| engine/grid.py:157 | const | `1` | `0` | b | 2 | \| months 0 accepted |
| engine/grid.py:157 | guard | `if not isinstance(ms, list) or not ms or any((isinstance(m, bool) or not isinstance(m, int) or m < 1 for m in ms)): raise GridError(f"{s['name']}: {key} must be a non-empty list of positive integers")` | `if False: raise GridError(f"{s['name']}: {key} must be a non-empty list of positive integers")` | b | 2 | \| bad dial values accepted |
| engine/grid.py:169 | cmp | `v <= 0` | `v < 0` | b | 3 | \| cost_multiplier 0 accepted: a zero-cost run goes through |
| engine/grid.py:169 | guard | `if any((v <= 0 for v in dials.get('cost_multiplier', []))): raise GridError('cost_multiplier must be > 0')` | `if False: raise GridError('cost_multiplier must be > 0')` | b | 3 | \| non-positive cost multiplier accepted |
| engine/grid.py:170 | raise | `raise GridError('cost_multiplier must be > 0')` | `pass` | b | 3 | \| same |
| engine/grid.py:180 | cmp | `lb.get('n', 1) < 1` | `lb.get('n', 1) <= 1` | b | 1 | \| bootstrap n=1 refused |
| engine/grid.py:182 | const | `200` | `201` | a | 0 | \| default n |
| engine/grid.py:239 | cmp | `ratio <= DD_RATIO_MAX` | `ratio < DD_RATIO_MAX` | b | 3 | \| drawdown-ratio verdict boundary (<= vs <) |
| engine/grid.py:278 | cmp | `f['side'] == 'buy'` | `f['side'] != 'buy'` | b | 2 | \| holdings column tracks sells as buys |
| engine/grid.py:286 | const | `2` | `3` | a | 0 | \| rounding of a display column |
| engine/grid.py:292 | const | `False` | `True` | a | 0 | \| keep_curves default only adds output |
| engine/grid.py:380 | index | `0` | `1` | b | 4 | \| verdict uses the benchmark's CVaR for the strategy |
| engine/grid.py:390 | arith | `broker.tax_report()['realised_pnl'] + broker.interest` | `broker.tax_report()['realised_pnl'] - broker.interest` | b | 3 | \| pre-tax P&L subtracts interest |
| engine/grid.py:411 | raise | `raise GridError(f'the doubled-cost run of {combo} does not match the benchmark dates: {e}')` | `pass` | b | 3 | \| a doubled-cost run on mismatched benchmark dates is no longer refused |
| engine/holdout.py:74 | guard | `if not lines: return ([], [])` | `if False: return ([], [])` | b | 2 | \| empty input raises IndexError instead of returning nothing |
| engine/holdout.py:75 | return | `return ([], [])` | `return None` | b | 2 | \| same |
| engine/holdout.py:125 | index | `10` | `11` | b | 4 | \| the touch scan reads 11 chars of a date: ISO datetimes in a file are missed, so a holdout touch can go unseen |
| engine/holdout.py:149 | boolop | `isinstance(w, list) and w` | `isinstance(w, list) or w` | b | 2 | \| non-list window value crashes the scan |
| engine/holdout.py:151 | index | `0` | `1` | b | 3 | \| span test takes the second window item as start |
| engine/holdout.py:158 | cmp | `min(starts) < HOLDOUT_START` | `min(starts) <= HOLDOUT_START` | b | 2 | \| span test boundary |
| engine/ledger.py:86 | cmp | `len(raw) > _HEAD_MAX_BYTES` | `len(raw) >= _HEAD_MAX_BYTES` | a | 0 | \| head-size boundary |
| engine/metrics.py:51 | arith | `vals[i + 1] / vals[i] - 1` | `vals[i + 1] / vals[i] + 1` | a | 0 | \| shifting every return by 2 leaves the variance unchanged |
| engine/metrics.py:53 | arith | `r - mean` | `r + mean` | b | 4 | \| compute(): volatility uses (r+mean)^2; volatility is never asserted |
| engine/metrics.py:53 | const | `0.0` | `1` | b | 1 | \| one-point curve variance |
| engine/metrics.py:107 | const | `False` | `True` | b | 4 | \| calmar marked lower-is-better: every basket comparison involving calmar flips |
| engine/metrics.py:119 | const | `1` | `0` | a | 0 | \| k floor only matters with fewer than 20 returns |
| engine/metrics.py:162 | cmp | `days > 0` | `days >= 0` | b | 2 | \| zero-day curve gives a ZeroDivisionError instead of None cagr |
| engine/metrics.py:166 | const | `0.9` | `1.9` | b | 2 | \| basket_intervals default level 0.9 -> 1.9; no test uses the default |
| engine/metrics.py:176 | boolop | `not isinstance(n, int) or n < 1 or (not isinstance(block, int)) or (block < 1)` | `not isinstance(n, int) and n < 1 and (not isinstance(block, int)) and (block < 1)` | b | 2 | \| n/block validation accepts bad values (and/or) |
| engine/metrics.py:183 | cmp | `len(out) < L` | `len(out) <= L` | a | 0 | \| extra draw is cut by out[:L] |
| engine/metrics.py:184 | const | `1` | `0` | b | 3 | \| bootstrap never starts a block at the last possible start (biased intervals) |
| engine/metrics.py:189 | arith | `L / periods_per_year` | `L * periods_per_year` | b | 3 | \| bootstrap calmar uses years = L * periods |
| engine/metrics.py:190 | cmp | `v[-1] > 0` | `v[-1] >= 0` | b | 1 | \| v[-1]==0 edge |
| engine/metrics.py:190 | const | `1` | `0` | b | 3 | \| bootstrap CAGR exponent 0 |
| engine/metrics.py:190 | index | `-1` | `-2` | b | 3 | \| bootstrap CAGR uses the second-to-last value |
| engine/metrics.py:194 | arith | `1 - level` | `1 + level` | b | 4 | \| same |
| engine/metrics.py:194 | const | `1` | `0` | b | 4 | \| bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically |
| engine/metrics.py:194 | const | `2` | `3` | b | 4 | \| bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically |
| engine/metrics.py:194 | const | `1` | `0` | b | 4 | \| bootstrap interval quantiles wrong (lo/hi); intervals are never pinned numerically |
| engine/metrics.py:197 | arith | `math.ceil(p * len(s)) - 1` | `math.ceil(p * len(s)) + 1` | b | 3 | \| quantile index off by two |
| engine/metrics.py:201 | const | `200` | `201` | a | 0 | \| default n 200 -> 201 (callers pass n) |
| engine/metrics.py:216 | const | `0.9` | `1.9` | b | 2 | \| reported bootstrap level label 0.9 -> 1.9 |
| engine/overfit.py:64 | cmp | `len(trial_returns) < 2` | `len(trial_returns) <= 2` | b | 2 | \| DSR None boundary at exactly 2 trials / 3 returns |
| engine/overfit.py:64 | cmp | `len(returns) < 3` | `len(returns) <= 3` | b | 2 | \| DSR None boundary at exactly 2 trials / 3 returns |
| engine/overfit.py:68 | cmp | `len(r) >= 2` | `len(r) > 2` | b | 1 | \| trial with exactly 2 returns dropped |
| engine/overfit.py:69 | const | `2` | `3` | b | 2 | \| DSR None when exactly 2 trial Sharpes |
| engine/overfit.py:69 | guard | `if len(srs) < 2: return None` | `if False: return None` | b | 2 | \| one trial Sharpe: sd of a single value instead of None |
| engine/overfit.py:71 | const | `2` | `3` | b | 5 | \| dsr_of cubes the trial-Sharpe variance (sd**3) and no test notices: the DSR that loop_decision gates on is never pinned end to end |
| engine/overfit.py:73 | arith | `ku - 1` | `ku + 1` | a | 0 | \| only feeds the den<=0 guard; the DSR itself is computed elsewhere |
| engine/overfit.py:73 | arith | `(ku - 1) / 4 * sharpe(returns) ** 2` | `(ku - 1) / 4 / sharpe(returns) ** 2` | a | 0 | \| only feeds the den<=0 guard; the DSR itself is computed elsewhere |
| engine/overfit.py:73 | arith | `(ku - 1) / 4` | `(ku - 1) * 4` | a | 0 | \| only feeds the den<=0 guard; the DSR itself is computed elsewhere |
| engine/overfit.py:73 | const | `4` | `5` | a | 0 | \| same |
| engine/overfit.py:79 | const | `16` | `17` | a | 0 | \| default S; pbo_of always passes S |
| engine/overfit.py:83 | index | `0` | `1` | a | 0 | \| rows have equal length |
| engine/overfit.py:95 | arith | `(s2 - s1 * s1 / m) / (m - 1)` | `(s2 - s1 * s1 / m) * (m - 1)` | a | 0 | \| scales every trial's variance equally; ranks unchanged |
| engine/overfit.py:96 | cmp | `var > 0` | `var >= 0` | b | 2 | \| zero-variance block: ZeroDivisionError instead of 0.0 |
| engine/overfit.py:110 | arith | `len(ls) // 2 - 1` | `len(ls) // 2 + 1` | b | 3 | \| PBO median_logit wrong for even counts |
| engine/overfit.py:111 | cmp | `v < 0` | `v <= 0` | b | 3 | \| pbo counts logit == 0 as overfit (tie boundary) |
| engine/overfit.py:122 | cmp | `len(matrix) < 2` | `len(matrix) <= 2` | b | 2 | \| same |
| engine/overfit.py:122 | const | `2` | `3` | b | 2 | \| PBO is None for exactly 2 trials |
| engine/paper_rules.py:37 | const | `40` | `41` | b | 2 | \| default weeks 40 -> 41 |
| engine/paper_rules.py:39 | const | `12` | `13` | b | 2 | \| default months 12 -> 13 |
| engine/paper_rules.py:57 | guard | `if v is None: raise RulesError('regimes: missing; a regime rule names the tags it holds in')` | `if False: raise RulesError('regimes: missing; a regime rule names the tags it holds in')` | b | 2 | \| regime rule without tags accepted |
| engine/paper_rules.py:66 | guard | `if not isinstance(r, dict): raise RulesError('rules must be a mapping')` | `if False: raise RulesError('rules must be a mapping')` | b | 2 | \| non-mapping rules not rejected cleanly |
| engine/paper_rules.py:67 | raise | `raise RulesError('rules must be a mapping')` | `pass` | b | 2 | \| same |
| engine/paper_rules.py:78 | const | `24` | `25` | b | 2 | \| months up to 25 accepted |
| engine/safety.py:37 | boolop | `not isinstance(path, str) or not path` | `not isinstance(path, str) and (not path)` | b | 2 | \| empty-string ledger path accepted |
| engine/safety.py:62 | raise | `raise` | `pass` | b | 5 | \| a failed latch write is swallowed: ledger says latch set, no latch file exists, the run goes on (fail open) |
| engine/safety.py:70 | guard | `if r['kind'] != 'note': continue` | `if False: continue` | b | 2 | \| peak/derisk notes are also read from non-note ledger rows |
| engine/safety.py:75 | boolop | `isinstance(v, (int, float)) and (not isinstance(v, bool)) and (peak is None or v > peak)` | `isinstance(v, (int, float)) or not isinstance(v, bool) or (peak is None or v > peak)` | b | 3 | \| non-numeric or bool peak_equity in a note is accepted |
| engine/safety.py:75 | cmp | `v > peak` | `v >= peak` | a | 0 | \| equal peak |
| engine/safety.py:87 | cmp | `equity > peak` | `equity >= peak` | a | 0 | \| rewrites an equal peak note |
| engine/safety.py:89 | cmp | `peak > 0` | `peak >= 0` | b | 1 | \| zero peak edge |
| engine/safety.py:89 | const | `0` | `1` | b | 1 | \| peak between 0 and 1 |
| engine/safety.py:105 | cmp | `peak > 0` | `peak >= 0` | b | 1 | \| zero peak edge |
| engine/safety.py:105 | const | `0` | `1` | b | 1 | \| peak between 0 and 1 |
| engine/strategies.py:76 | const | `True` | `False` | a | 0 | \| frozen dataclass flag |
| engine/strategies.py:96 | const | `10` | `11` | b | 2 | \| TSMOM default months 10 -> 11 (callers pass it) |
| engine/strategies.py:121 | const | `40` | `41` | b | 2 | \| weekly trend default weeks 40 -> 41 |
| engine/strategies.py:142 | cmp | `window[-1] > sum(window) / self.weeks` | `window[-1] >= sum(window) / self.weeks` | b | 2 | \| weekly trend: close equal to its average counts as in |
| engine/strategies.py:193 | arith | `-1 - self.months` | `-1 + self.months` | b | 4 | \| tsmom compares the last close with closes[-1+months] (a later bar) instead of months back |
| engine/strategies.py:193 | cmp | `closes[-1] > closes[-1 - self.months]` | `closes[-1] >= closes[-1 - self.months]` | b | 2 | \| tsmom: equal close counts as in |
| engine/strategies.py:198 | cmp | `months < 1` | `months <= 1` | b | 1 | \| months=1 refused |
| engine/strategies.py:215 | cmp | `b.date > last_of[k].date` | `b.date >= last_of[k].date` | a | 0 | \| duplicate dates do not occur |
| engine/strategies.py:263 | const | `0` | `1` | a | 0 | \| loop bound |
| engine/strategies.py:263 | index | `2` | `3` | b | 3 | \| vol-target week trimming compares weekday as well: only the last day is trimmed |
| engine/strategies.py:308 | cmp | `px > 0` | `px >= 0` | b | 2 | \| zero price not refused (division by zero) |
| engine/strategies.py:313 | cmp | `held > 0` | `held >= 0` | b | 2 | \| liquidate flag with zero held |
| engine/strategies.py:325 | cmp | `qty * px < min_notional` | `qty * px <= min_notional` | b | 1 | \| minimum-notional boundary |
| engine/trials.py:52 | const | `False` | `True` | b | 2 | \| NaN allowed into canonical JSON |
| engine/trials.py:87 | arith | `b / a - 1` | `b / a + 1` | b | 3 | \| stored return series is r+1 instead of r-1 (registry returns, hashes and DSR inputs wrong) |
| engine/trials.py:104 | raise | `raise TrialsError('a registry line must be a JSON object')` | `pass` | b | 2 | \| non-object registry line accepted |
| engine/trials.py:115 | boolop | `not isinstance(d['run'], str) or not d['run']` | `not isinstance(d['run'], str) and (not d['run'])` | b | 1 | \| empty run id accepted |
| engine/trials.py:121 | cmp | `w['end'] < w['start']` | `w['end'] <= w['start']` | b | 1 | \| window end == start accepted |
| engine/trials.py:185 | guard | `if not fresh: return []` | `if False: return []` | a | 0 | \| appending nothing writes nothing |
| engine/trials.py:201 | cmp | `len(pairs) < MIN_OVERLAP` | `len(pairs) <= MIN_OVERLAP` | b | 2 | \| correlation at exactly MIN_OVERLAP returns None |
| engine/trials.py:219 | const | `1` | `0` | a | 0 | \| adds the diagonal, unused |
| engine/trials.py:247 | const | `0` | `1` | b | 2 | \| empty registry counts effective N 1 |
| engine/trials.py:305 | index | `-1` | `-2` | b | 3 | \| forward trial end date recorded as the day before |
| engine/trials.py:323 | boolop | `name[:4].isdigit() and name[4:5] == '-'` | `name[:4].isdigit() or name[4:5] == '-'` | b | 2 | \| result file name test accepts partial matches |
| scripts/daily_paper_run.py:26 | const | `0` | `1` | a | 0 | \| sys.path position |
| scripts/daily_paper_run.py:41 | const | `5` | `6` | b | 3 | \| stale-bar tolerance 5 -> 6 days |
| scripts/daily_paper_run.py:54 | index | `0` | `1` | b | 2 | \| session clock starts on the second row |
| scripts/daily_paper_run.py:92 | guard | `if limits.get('mode') != 'paper': raise Refused("limits mode is not 'paper'; this script is paper only")` | `if False: raise Refused("limits mode is not 'paper'; this script is paper only")` | b | 5 | \| the 'limits mode must be paper' refusal can be removed and no test notices |
| scripts/daily_paper_run.py:100 | index | `-1` | `-2` | b | 3 | \| staleness measured on the second-to-last completed bar |
| scripts/daily_paper_run.py:101 | cmp | `(now.date() - last.date).days > MAX_STALE_DAYS` | `(now.date() - last.date).days >= MAX_STALE_DAYS` | b | 3 | \| stale boundary: refuses at exactly 5 days |
| scripts/daily_paper_run.py:108 | cmp | `a.strategy == 'trend_weekly'` | `a.strategy != 'trend_weekly'` | b | 3 | \| --strategy trend_weekly builds the monthly trend, any other value builds weekly |
| scripts/daily_paper_run.py:161 | const | `0` | `1` | b | 2 | \| fill count starts at 1 |
| scripts/daily_paper_run.py:165 | arith | `n['fill'] += 1` | `n['fill'] -= 1` | b | 2 | \| fill count goes down |
| scripts/forward_sim.py:219 | cmp | `len(feeds) > 1` | `len(feeds) >= 1` | a | 0 | \| one-symbol feed through run_multi gives the same curve |
| scripts/forward_sim.py:219 | const | `1` | `0` | a | 0 | \| same |
| scripts/forward_sim.py:257 | index | `-1` | `-2` | b | 3 | \| forward end date label wrong |
| scripts/forward_sim.py:302 | return | `return (None, None, None, f"{sym}: its forward dates are not the benchmark's")` | `return None` | b | 3 | \| 'no bars' path returns None (only forward_sim tests that fail at baseline reach it) |
| scripts/forward_sim.py:305 | return | `return (None, None, None, f"{sym}: its bars' adjustment is {series[sym]['adjustment']!r}, the benchmark's is {series[bench]['adjustment']!r}")` | `return None` | b | 3 | \| same |
| scripts/forward_sim.py:307 | return | `return (replay, feeds, series, _left_out(replay, fwd) if replay.unused else None)` | `return None` | b | 3 | \| success path returns None (only reached by baseline-failing tests) |
| scripts/forward_sim.py:325 | return | `return {**row, 'status': 'no bars', 'reason': f"{sym}: its forward dates are not the benchmark's"}` | `return {}` | b | 3 | \| 'no bars' row replaced by {} |
| scripts/loop_decision.py:46 | const | `0` | `1` | a | 0 | \| sys.path insert position |
| scripts/loop_decision.py:94 | raise | `raise DecisionError(f'forward: cannot read {path} ({e})') from None` | `pass` | b | 3 | \| an unreadable forward file no longer stops the decision |
| scripts/loop_decision.py:185 | not | `not changes` | `changes` | a | 0 | \| note text only |
| scripts/loop_decision.py:202 | cmp | `v >= DSR_BAR` | `v > DSR_BAR` | b | 3 | \| DSR exactly at the bar fails the limb |
| scripts/loop_decision.py:220 | const | `1` | `0` | b | 5 | \| beats-shadow limb: challenger ratio loses its -1 so it always beats the shadow |
| scripts/loop_decision.py:220 | index | `-1` | `-2` | b | 5 | \| beats-shadow limb: challenger return measured from the wrong session |
| scripts/loop_decision.py:220 | index | `0` | `1` | b | 5 | \| beats-shadow limb: challenger return measured from the wrong session |
| scripts/loop_decision.py:221 | index | `0` | `1` | b | 4 | \| shadow return measured from the wrong session |
| scripts/loop_decision.py:222 | const | `6` | `7` | a | 0 | \| rounding of a displayed value |
| scripts/loop_fence.py:168 | guard | `if not isinstance(status, str) or not isinstance(paths, tuple): raise BadInput(f'a row is not (status, paths): {change!r}')` | `if False: raise BadInput(f'a row is not (status, paths): {change!r}')` | b | 3 | \| a malformed change row is accepted without validation |
| scripts/loop_fence.py:196 | const | `2` | `3` | a | 0 | \| only changes the wording of a rename refusal |
| scripts/loop_fence.py:269 | raise | `raise BadInput(f'{rev!r} is not a commit')` | `pass` | b | 3 | \| option-looking rev not rejected before git (defence in depth; --end-of-options still protects) |
| scripts/loop_fence.py:286 | raise | `raise BadInput(message)` | `pass` | b | 3 | \| argparse errors no longer raise BadInput |
| scripts/loop_fence.py:312 | boolop | `not rev or rev.startswith('-')` | `not rev and rev.startswith('-')` | b | 3 | \| option-looking rev check weakened |

## Limits
- Samples of 8-60 mutants per module, so kill rates carry roughly +-10 points of noise; modules with 8-12 survivors are best read as a list of examples, not a census.
- Some kills are crashes (TypeError, ZeroDivision) rather than assertions; a crash is still a kill but shows the tests do not check the right thing, only that something runs.
- `forward_sim.py` survivors at 302/305/307/325 sit in paths exercised mostly by tests that fail at baseline (date-dependent), so they are partly an artefact of the exclusion.
- The unparse step drops comments and may reformat; the line numbers are those of the original file.
- Equivalent mutants cannot be excluded automatically; class (a) was assigned by reading.

## Effort
Mutation wall time about 57 min (791 mutants, 3 workers) after a stage-1 run of 310 at smaller caps; about 110 min of agent time in total including setup, baseline repair and the survivor review.
