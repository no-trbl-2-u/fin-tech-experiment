# Mutation rerun after spec 28: eight modules (2026-12-09)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, a threshold or a plan file. It is the log CLAUDE.md asks for ("every run is logged: what changed, why, result") for chunk 28.8 of `plan/28-sizing-and-limit-pins.md`, acceptance A14 and A15. The run reads files and runs copies; no file under `engine/`, `scripts/`, `tests/` or `config/` of the checkout was touched, no network was used, and no holdout date or sealed file was read (the copy holds `data/verified` and `data/long`, not `data/sealed`).

## What changed, and why

Spec 28 (chunks 28.1 to 28.7) added tests, and only tests, for rows MU-P to MU-Z of the audit's full mutation run (`docs/experiments/analysis-engine-audit-2026-12-08.md`, section "MU, full run"). This run repeats the audit's harness (`docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/mutator.py`, seed 20261208, same mutation operators) on the eight modules those rows sit in, on `origin/main` 72c03c6 with 28.1 to 28.7 merged, to see which named mutants are now killed and what still survives.

## Method, and where it differs from the audit's

Work folder `/tmp/claude-0/s/565818455028/scratchpad/mu28/` (outside the checkout): a copy of `engine/`, `scripts/`, `tests/`, `config/`, `results/`, `docs/specs`, `docs/adr`, `docs/checkins`, `data/verified`, `data/long`, `CHARTER.md` and one experiment note a test reads. `mutator.py enumerate`, then one module at a time, two workers at most, `TMPDIR` set to a folder of the run's own.

Differences from the audit's run, each forced by something found on the way:

1. **No sample cap.** The audit's `CAP` (60 and 30 points a module) is lifted: every point of each module is run, as the audit's full run did.
2. **The point count is not the audit's.** The source has grown since the audit (specs 22 to 27), so the same modules now have more points (table below). Point indices and line numbers are those of today's files; the spec's `:261`, `:321` and so on are now `:293`, `:353` and so on. Survivor counts "before" are the audit's full run on the old source, so they are not a like-for-like count; the table also gives each module's kill rate.
3. **Baseline repair.** Seven tests failed in the copy only because it lacked files (stored grid rows, a check-in grid, an experiment note); the files were copied in and the tests pass. Two more are deselected: `tests/test_holdout.py::test_sealed_folder_is_ignored_by_git` (the copy is not a git repository) and `tests/test_daily_loop_skill.py::test_a4_the_rules_check_runs_before_paper_rules_is_committed_with_every_flag`, which reads `scripts/loop_decision.py` as text and looks for `"--check-rules"` in double quotes, which `ast.unparse` (the harness writes every mutant through it) turns into single quotes, so it killed every `loop_decision` mutant. A run with all eight modules rewritten by `ast.unparse` and no mutation passes all 3,055 tests of the 61 files, so no other test is sensitive to the rewrite. The 87 `loop_decision` results killed by that test were thrown away and rerun.
4. **Timeout.** The audit's limit (5 times the file times) turned 48 slow-but-passing runs of `alpaca_adapter` into kills on this loaded machine. The limit is now the larger of 10 times the file times and 150 s, and the 50 results that had timed out were rerun. Two mutants still time out (`strategies.py:292` and `:296`, `1` to `0` in the `while` that trims the running week: an endless loop). They count as kills, as the audit counted them.
5. **Which tests run for a mutant.** For `loop_decision.py` and `loop_fence.py` every mutant ran the audit's test set (the direct test files, then the files that import the module indirectly), stopping at the first failure. For the other six modules this was too slow on a machine shared with other runs (a survivor, which must run everything, took 4 to 7 minutes; 12 hours or more in all). Those six were run with a targeted selection: one pass of the same test files under a small `sys.monitoring` plugin recorded which test executes which line of the eight modules (`covmap.json` in the work folder). A mutant then runs the tests that executed a line of the mutated node, plus every test of the module's direct files that executes no line of the module in-process (they may read the source or run it in a subprocess), plus, for a line run at import or in a fixture, the audit's whole test set. A mutant on a line no test executes survives without a run. This is sound for a change in a function body (a test that never executes the line cannot see it) and not for a change a test sees without running it (source text, a subprocess), which the blind-test rule covers only for the direct files. **Check:** on the two modules where both methods were run, `alpaca_adapter.py` (239 points) and `forward_sim.py` (192 points), the two selections gave the same result for all 431 points, after one fix (a source-reading test, `test_envkeys.py::test_adapter_source_never_reads_a_base_url_and_pins_paper`, was missed until blind tests were always run).
6. **Crashes count as kills**, as in the audit: 35 collection errors, three `pytest` exit 3 (all `if __name__ == '__main__'` made `!=`), one process killed for memory (`loop_fence.py:267`, `1 + n` to `1 - n`; rerun alone, same) and the two timeouts above.

## Result: survivors per module

Survivors before are the audit's full run (old source); after are this run (today's source).

| Module | Points before | Survivors before | Kill rate before | Points after | Survivors after | Kill rate after |
|---|---|---|---|---|---|---|
| `engine/strategies.py` | 300 | 58 | 80.7% | 347 | 39 | 88.8% |
| `engine/broker.py` | 274 | 76 | 72.3% | 306 | 74 | 75.8% |
| `engine/alpaca_adapter.py` | 158 | 35 | 77.8% | 239 | 45 | 81.2% |
| `engine/governor.py` | 236 | 33 | 86.0% | 237 | 28 | 88.2% |
| `engine/trials.py` | 185 | 61 | 67.0% | 224 | 65 | 71.0% |
| `scripts/forward_sim.py` | 147 | 49 | 66.7% | 192 | 26 | 86.5% |
| `scripts/loop_decision.py` | 132 | 37 | 72.0% | 177 | 28 | 84.2% |
| `scripts/loop_fence.py` | 147 | 30 | 79.6% | 165 | 31 | 81.2% |
| Total | 1,579 | 379 | 76.0% | 1,887 | 336 | 82.2% |

The kill rate rises in every module. The raw survivor count falls in five (`strategies`, `broker` by two, `governor`, `forward_sim`, `loop_decision`) and rises in three (`alpaca_adapter` +10, `trials` +4, `loop_fence` +1). A14 says the counts "fall"; for those three modules it does not hold as a raw count. The modules gained 1 to 81 points each since the audit, in code written by later specs, and the survivors on the lines spec 28 names are gone (next section). This note did not read the survivors on the new lines, so it does not say whether they are gaps. Spec 32 (32.1 to 32.5) is the plan that reads the severity-3 survivors.

## Result: every mutant the chunks named

Lines are today's. "Killed by" is the first failing test.

| Row | Chunk | Where (today) | Change | Result | Killed by |
|---|---|---|---|---|---|
| MU-P | 28.1 | `strategies.py:293` | `not ctx.is_week_end` to `ctx.is_week_end` | killed | `test_vol_target_weekly_default_is_unchanged` |
| MU-P | 28.1 | `strategies.py:294` | `isocalendar()[:2]` to `[:3]` | killed | `test_vol_target_weekly_default_is_unchanged` |
| MU-P | 28.1 | `strategies.py:295` | `[:2]` to `[:3]` | killed | `test_vol_target_weekly_default_is_unchanged` |
| MU-P | 28.1 | `strategies.py:295` | `==` to `!=` | killed | `test_vol_target_weekly_default_is_unchanged` |
| MU-P | 28.1 | `strategies.py:300` | `range(1, ...)` to `range(0, ...)` | killed | `test_vol_target_periods_per_year_for_...` |
| MU-P | 28.1 | `strategies.py:268` | `periods=252` to `365` | killed | `test_vol_target_periods_per_year_for_...` |
| MU-P | 28.1 | `strategies.py:302` | `len(rets) - 1` to `+ 1`, and to `- 0` | killed (2) | `test_vol_target_periods_per_year_for_...` |
| MU-P | 28.1 | `strategies.py:302` | `r - mean` to `r + mean` | killed | `test_vol_target_periods_per_year_for_...` |
| MU-P | 28.1 | `strategies.py:298` | `lookback + 1` to `- 1` (window one bar short) | killed | `test_mu_p_vol_target_needs_lookback_plus_one_closes_...` |
| MU-P | 28.1 | `strategies.py:297` | window start `end - lookback - 1` to `+ 1`, `- 1` to `- 0` | killed (2) | `test_the_volatility_target_never_holds...`, `test_mu_p_vol_target_scale_on_moving_prices` |
| MU-P | 28.1 | `strategies.py:300` | return `- 1` to `+ 1`; `1` to `0` | **survive** | constant shift (decision 4), see below |
| MU-P | 28.1 | `strategies.py:295` | `end > 0` to `end >= 0`; `0` to `1` | **survive** | not chased by 28.1, see below |
| MU-T | 28.1 | `strategies.py:151` | `ends[:-1]` to `ends[:-2]` | killed | `test_mu_t_weekly_trend_mid_week_uses_the_last_completed_weeks` |
| MU-Q | 28.2 | `strategies.py:353` | `-1` to `-0` (the sell skipped) | killed | `test_mu_q_a_partial_trim_is_one_sell_of_exact_size` |
| MU-Q | 28.2 | `strategies.py:353` | `*` to `/`; `>` to `>=` | **survive** | equivalent (decision 4), see below |
| MU-R | 28.2 | `broker.py:505` | `== 0` to `!= 0` | killed | `test_mu_r_partial_sells_book_on_the_average_cost_and_a_buy_blends_it` |
| MU-R | 28.2 | `broker.py:504` | `round(..., 9)` to `10` (28.2: may take, need not) | **survives** | see below |
| MU-S | 28.3 | `alpaca_adapter.py:327` | `last_equity - eq` to `+ eq` | killed | `test_mu_s_daily_loss_stop_is_a_share_of_equity_and_a_rise_is_no_loss` |
| MU-S | 28.3 | `alpaca_adapter.py:327` | `max(0.0, ...)` to `max(1, ...)` | killed | same |
| MU-Z (age) | 28.3 | `alpaca_adapter.py:445` | `/ 60.0` to `* 60.0` | killed | `test_mu_z_waiting_order_age_is_in_minutes` |
| MU-Z (age) | 28.3 | `alpaca_adapter.py:445` | `60.0` to `61.0` | killed | same |
| MU-V | 28.4 | `governor.py:234` | `/ 100` to `* 100` | killed | `test_mu_v_max_order_pct_refuses_over_5_percent_of_equity` |
| MU-Z (options) | 28.4 | `governor.py:245` | `* mult` to `/ mult` | killed | `test_mu_z_option_position_cap_counts_the_multiplier` |
| MU-Z (options) | 28.4 | `governor.py:245` | `eq <= 0` to `eq <= 1` | killed | `test_mu_z_an_account_of_one_dollar_can_buy_ten_cents` |
| MU-Z (options) | 28.4 | `governor.py:245` | `eq <= 0` to `eq < 0` | **survives** | equivalent (named in 28.4), see below |
| MU-U | 28.5 | `trials.py:142` | `b / a - 1` to `b / a + 1`, to `b * a - 1`, `- 1` to `- 0` | killed (3) | `test_mu_u_returns_from_curve_is_the_return_after_the_first_point` |
| MU-U | 28.5 | `trials.py:319` | `p[0]` to `p[1]` | killed | `test_mu_u_correlation_of_a_rising_and_an_alternating_series_is_the_hand_value` |
| MU-U | 28.5 | `trials.py:343` | length product `*` to `/`; sum `/` to `*` | killed (2) | `test_mu_u_clusters_of_two_near_identical_pairs_are_the_two_pairs` |
| MU-W | 28.6 | `forward_sim.py:81` | `GATE_DD` 0.75 to 1.75 | killed | `test_mu_w_drawdown_ok_is_at_most_075_of_the_benchmarks_and_none_without_one` |
| MU-W | 28.6 | `forward_sim.py:279` | `*` to `/`; `<=` to `<` | killed (2) | same |
| MU-X | 28.6 | `loop_decision.py:222` | `and` to `or` | killed | `test_mu_x_an_ai_trader_result_does_not_change_the_deflated_sharpe_peers` |
| MU-Y | 28.7 | `loop_fence.py:278` | `raise` to `pass` (a failed `git diff` reads as clean) | killed | `test_mu_y_a_failed_git_diff_is_exit_2_not_a_clean_pass` |
| MU-Y | 28.7 | `loop_fence.py:302` | `or` to `and` | killed | `test_mu_y_a_protected_branch_with_a_suffix_is_refused_as_group_4` |
| MU-Y | 28.7 | `loop_fence.py:302` | `maxsplit` 1 to 0 | **survives** | equivalent (decision 4), see below |

Every other mutant on these lines is killed unless it is in the next section.

## Survivors on or beside a named line, and why

| Where (today) | Change | Reason | Kind |
|---|---|---|---|
| `strategies.py:353` | `floor_qty(...) * (1 if diff > 0 else -1)` with `/` for `*` | dividing by -1 equals multiplying by -1, and by 1 equals by 1 | equivalent (decision 4) |
| `strategies.py:353` | `diff > 0` to `diff >= 0` | at a diff of 0 the size is 0 and the order is skipped either way | equivalent (decision 4) |
| `strategies.py:300` | `closes[i] / closes[i - 1] - 1` with `+ 1` | every return moves by 2; the sample standard deviation does not | harmless (decision 4) |
| `strategies.py:300` | the `1` of `- 1` changed to `0` | every return moves by 1; same | harmless (decision 4) |
| `strategies.py:295` | `end > 0` to `end >= 0` | differs only if the whole history lies in one ISO week: the original then has no closes and returns 0.0, and the mutant slices all but the last bar. The constructor needs `lookback >= 5`, so a stock week of at most 5 bars gives fewer than 6 closes and 0.0 either way; only a 7-day-week series (a pair) with `lookback` 5 or 6 differs. 28.1 said not to chase it | unreachable for stocks, not chased |
| `strategies.py:295` | `0` to `1` in `end > 0` | the loop stops at `end` 1 instead of 0; either leaves at most one close, and `lookback >= 5` needs 6, so the weight is 0.0 both ways | equivalent |
| `broker.py:504` | `round(max(held - qty, 0.0), 9)` with 10 digits | no test sells a quantity whose float residue lies between 1e-10 and 1e-9; 28.2 said it need not take it | gap, not required by 28.2 |
| `broker.py:505` | `self._pos[sym] == 0` to `== 1` | **not named by any chunk, and not equivalent.** The average cost is dropped when one share is left instead of none, so a later sell of that last share raises `KeyError`. The MU-R test never leaves a position at exactly 1. Nothing was added here (spec 28's test budget has one left, and this chunk adds no test). It is the MU-R pin at a neighbouring constant | real gap, left open |
| `governor.py:245` | `eq <= 0` to `eq < 0` | an account of 0 is refused by the second clause anyway (`(held+qty)*px*mult > 0`) | equivalent (named in 28.4) |
| `governor.py:248` | `eq <= 0` to `eq < 0` | same, on the de-risk branch | equivalent |
| `governor.py:248` | `eq <= 0` with `0` to `1`; `* mult` to `/ mult` | the de-risk cap (ADR-0038): MU-F of spec 26, not a row of spec 28. Its chunk 26.22 is closed on main (`plan/pending/26.22.md`, commit ff40e91), but its tests (246451a, MU-F pins an option contract as 100 shares) landed after the measured base 72c03c6, so these two survivors were measured before 26.22 and the `* mult` to `/ mult` one may now be killed; unverified, not re-run | out of spec 28, pinned in 26.22 after this run (unverified) |
| `loop_fence.py:302` | `maxsplit=1` to `0` | the first part of the split is the same | equivalent (decision 4) |

No named line survived because it is unreachable: all the survivors above are on lines a test executes. Separately, 52 of the 336 survivors sit on lines no test executes in-process (14 in `trials.py`, 12 in `broker.py`, 11 in `loop_fence.py`, 5 each in `loop_decision.py` and `forward_sim.py`, 3 in `alpaca_adapter.py`, 2 in `strategies.py`; mostly `raise` and refusal lines); none is on a named line.

## A14 and A15

- **A14.** Every mutant named in a chunk of spec 28 is killed, except the equivalent ones of decision 4 (`strategies.py:353` `/` and `>=`, `loop_fence.py:302` `maxsplit`, the constant shift at `strategies.py:300`), the equivalent `governor.py:245` `eq < 0`, the two `strategies.py:295` changes 28.1 said not to chase, and `broker.py:504`, which 28.2 said it need not take. **The second half of A14 is only partly met:** the kill rate rises in all eight modules and the survivor count falls in five of them (58 to 39, 76 to 74, 33 to 28, 49 to 26, 37 to 28), but it rises in `alpaca_adapter.py` (35 to 45), `trials.py` (61 to 65) and `loop_fence.py` (30 to 31), because those modules gained points since the audit (158 to 239, 185 to 224, 147 to 165). The counts before and after and a reason for each named line that survives are above. One survivor beside a named line (`broker.py:505`, `0` to `1`) is neither equivalent nor unreachable; it is a real gap, recorded here and not fixed.
- **A15.** Spec 28 added **23** tests (the cap is 24), each named after its row:

| File | Tests (`def test_mu_*`) |
|---|---|
| `tests/test_strategies.py` | `test_mu_p_vol_target_scale_on_moving_prices`, `test_mu_p_vol_target_needs_lookback_plus_one_closes_and_windows_the_last_lookback_returns`, `test_mu_p_vol_target_365_periods_is_a_different_scale`, `test_mu_p_vol_target_mid_week_uses_the_last_completed_week_and_only_a_running_week_is_cash`, `test_mu_t_weekly_trend_mid_week_uses_the_last_completed_weeks`, `test_mu_q_a_partial_trim_is_one_sell_of_exact_size` (6) |
| `tests/test_broker.py` | `test_mu_r_partial_sells_book_on_the_average_cost_and_a_buy_blends_it` (1) |
| `tests/test_alpaca_adapter.py` | `test_mu_s_daily_loss_stop_is_a_share_of_equity_and_a_rise_is_no_loss`, `test_mu_z_waiting_order_age_is_in_minutes` (2) |
| `tests/test_governor.py` | `test_mu_v_max_order_pct_refuses_over_5_percent_of_equity`, `test_mu_v_a_sell_that_only_reduces_is_not_held_to_the_order_cap`, `test_mu_z_option_position_cap_counts_the_multiplier`, `test_mu_z_option_position_cap_counts_what_is_held`, `test_mu_z_an_account_of_one_dollar_can_buy_ten_cents` (5) |
| `tests/test_trials.py` | `test_mu_u_returns_from_curve_is_the_return_after_the_first_point`, `test_mu_u_correlation_of_a_rising_and_an_alternating_series_is_the_hand_value`, `test_mu_u_correlation_of_the_two_patterns_is_one_half`, `test_mu_u_clusters_of_two_near_identical_pairs_are_the_two_pairs`, `test_mu_u_clusters_of_a_pair_and_a_third_correlated_at_one_half` (5) |
| `tests/test_forward_sim.py` | `test_mu_w_drawdown_ok_is_at_most_075_of_the_benchmarks_and_none_without_one` (1) |
| `tests/test_evidence_bar.py` | `test_mu_x_an_ai_trader_result_does_not_change_the_deflated_sharpe_peers` (1) |
| `tests/test_loop_fence.py` | `test_mu_y_a_failed_git_diff_is_exit_2_not_a_clean_pass`, `test_mu_y_a_protected_branch_with_a_suffix_is_refused_as_group_4` (2) |

The commits of 28.1 to 28.7 that add or change these tests (`fea6c11`, `b7fa5b8`, `930b9de`, `a7490be`, `4c92b54`, `7ecf058`, `42dc21a`, `7aee8fc`) each touch no path under `engine/`, `scripts/` or `config/` (checked with `git show --stat` on each). A15 holds. The spec 26 tests (`test_mu_a_` to `test_mu_o_`) are not counted (D110).

## Limits

- The targeted selection (point 5) stands in for the audit's selection on six modules. It agreed on all 431 points where both ran. It does not run a source-text or subprocess test outside the direct files of a module, so on a mutant only such a test would kill it could report a survivor the audit's method would call killed: it errs toward more survivors, not fewer, so the "after" counts are upper bounds on that account.
- Only the survivors on and beside the named lines were read; the others were not classified (their lines are listed below for the next run). The audit's 28 deselected tests and five excluded files stay out, and the two tests of point 3 are deselected.
- A mutant killed by `pytest` exit 3, a collection error or a memory kill is a kill by a crash, as in the audit.
- Wall time about 9 hours on a shared machine, two workers, one module at a time.

## Survivor lines (for the next run)

Lines of today's files with at least one surviving mutant:

- `strategies.py` (31): 79, 99, 100, 117, 138, 139, 159, 194, 196, 210, 215, 232, 247, 269, 271, 273, 275, 285, 286, 291, 295, 300, 319, 334, 340, 345, 353, 357, 358, 359, 364
- `broker.py` (60): 67, 87, 95, 99, 105, 139, 140, 145, 149, 150, 155, 214, 215, 224, 241, 242, 243, 247, 248, 250, 254, 260, 265, 266, 292, 295, 296, 302, 305, 339, 341, 348, 349, 358, 363, 364, 369, 402, 403, 425, 437, 439, 440, 446, 453, 455, 462, 468, 475, 479, 480, 484, 487, 493, 494, 496, 497, 498, 504, 505
- `alpaca_adapter.py` (40): 87, 161, 168, 186, 188, 202, 218, 247, 251, 265, 270, 273, 299, 302, 312, 324, 333, 338, 340, 341, 358, 359, 362, 366, 390, 391, 401, 406, 407, 419, 424, 432, 434, 455, 457, 465, 472, 513, 514, 525
- `governor.py` (18): 97, 100, 104, 105, 129, 130, 131, 133, 138, 141, 145, 167, 176, 186, 212, 245, 248, 256
- `trials.py` (51): 37, 56, 61, 62, 65, 67, 68, 76, 77, 95, 96, 97, 98, 119, 120, 133, 158, 159, 170, 171, 176, 180, 181, 184, 186, 187, 188, 193, 194, 207, 213, 214, 255, 259, 264, 300, 301, 302, 323, 325, 333, 335, 342, 344, 346, 360, 363, 398, 401, 421, 439
- `forward_sim.py` (22): 64, 101, 122, 185, 186, 193, 241, 252, 293, 298, 300, 361, 390, 391, 393, 402, 403, 407, 417, 421, 457, 531
- `loop_decision.py` (22): 57, 80, 119, 128, 129, 132, 140, 153, 155, 156, 180, 181, 228, 240, 244, 257, 258, 272, 277, 359, 391, 424
- `loop_fence.py` (26): 121, 130, 131, 189, 190, 217, 218, 251, 273, 275, 282, 289, 290, 293, 294, 302, 307, 312, 319, 320, 326, 331, 332, 335, 336, 349
