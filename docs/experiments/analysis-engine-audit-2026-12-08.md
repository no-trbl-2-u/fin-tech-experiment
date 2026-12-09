# Engine and scripts audit: defects found by independent reviewers (2026-12-08)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, code or a plan file. Asked for by the owner on 2026-12-08: verify the simulator and the decision rule the project rests on, and put every finding in one file so each can be plotted. The first pass read `engine/` (slices S1 to S6). A second pass the same day read `scripts/` and the workflows that call them (slices P1 to P5).

No rule was tried and the attempt count does not move. No real bar was loaded: every proof runs on hand-built data with fake clients. No network or broker call was made. The holdout stays sealed.

## Method

- `engine/` is cut into 6 slices (S1 to S6). Each slice was read by two or three reviewers that could not see each other's work, `plan/`, or the earlier analysis files.
- `scripts/` and the workflows that call them are cut into 5 slices (P1 to P5), read by 10 more reviewers, one Sonnet and one Opus per slice, under the same rules. The writing session reran each of their scripts, checked each finding against the code, merged the two reviewers' findings into one row each, and filled the Plan column itself.
- A finding is **confirmed** only when a script with a hand-known answer prints the wrong output. **Plausible** means reasoned from the code and not run.
- The scripts are in `analysis-engine-audit-2026-12-08/proofs/`. Rerun all of them from the repo root with `bash docs/experiments/analysis-engine-audit-2026-12-08/proofs/run_all.sh`. Output goes to `/tmp/engine-audit-proofs/logs/`. 154 scripts (81 of them from the P slices: 77 Python, 3 shell, 1 JavaScript, skipped if `node` is missing) run in about 2.5 minutes. They write only under `/tmp/engine-audit-proofs/`. One (`s6-sonnet/ai_t.py`) ends in an error on purpose: the crash is finding S6-C.
- The session that wrote this file reran every script and read the output behind each tier 1 and tier 2 row.
- The **Plan** column says whether `plan/` or an open pull request already covers the finding, assuming every open chunk is built. "Known" means the behaviour is already written down as a chosen default, an accepted limit or an open owner question, and no planned work changes it. A separate reviewer read all of `plan/`, pull requests 109 and 110 and the 2026-12-05 audit to fill this column; the writing session checked its quotes for the tier 1 rows.
- **Conf** is confidence, 0 to 100, that the defect is real as stated.
- Three more checks were added the same night, each in its own section after the P slices: two simulations of the evidence bar as coded (SIM), a clean-room rebuild of the simulator from the specs (CR), and a planted-defect test of this review method (PL). Their proofs are in `proofs/sim-opus/`, `proofs/sim-sonnet/` and `proofs/cleanroom/`. `run_all.sh` now runs 163 scripts, 9 of them new, in about 3 minutes; it skips 14 long runs, whose commands are given in the SIM and CR sections.
- Three more sections were added later the same night: the extra findings of the planted-copy reviewers, checked against the original repo (X); a ranking of the loop's links with a pre-mortem of the top three, by a separate analyst (TW); and a mutation test of the suite (MU). The proofs of X are in `proofs/x/`; the mutation test's scripts and survivors are in `proofs/mu/`, and it is not in `run_all.sh` (it takes about an hour). With them `run_all.sh` runs 173 scripts in about 2.6 minutes and skips 13 long runs (the count of 14 above was one too many).
- Last, a simulation of the paired test that an open plot proposes in place of the luck limb (SIM2), on the SIM section's harness. Its scripts are in `proofs/sim-paired/`. Its two quick checks run in `run_all.sh`, which now runs 175 scripts in about 2.7 minutes and skips 17 long runs (the mutation test aside); its simulations (about 8 minutes) do not.
- A third pass followed the same day. Each of the 12 tier 1 rows outside the SIM section was given to a reviewer of its own who tried to prove it wrong, blind to the proofs, and one more reviewer took the four SIM rows together (RF). Five pieces of code that no pass had read were each read by two more reviewers, one Sonnet and one Opus (U). Their scripts are in `proofs/refute/` and `proofs/unchecked/`; they run one at a time and are not in `run_all.sh`. `proofs/count_rows.py` counts this file's rows by tier from the tables.
- A design search (BD) closed the day. Two implementers each built designs for limb 4 on the SIM harness, blind to each other; a third agent reconciled their figures pair by pair; a fourth ran a second round on the whole change process. Synthetic returns only; the bar is unchanged.
- The mutation test's full run finished after that, and its survivors were read (MU, full run): four readers, one list each, then a second reader who tried to prove the 27 highest ratings wrong by running each change against the whole suite in a scratch copy. Its files are in `proofs/mu/`.

## Tiers

| Tier | Meaning | Rows |
|---|---|---|
| 1 | Reaches a run that happens today, and can change what is traded, what is counted as evidence, or whether a limit fires | 12 (6 S, 6 P) |
| 2 | Reaches a result or a run today; the effect is small, rare, conservative, or not yet measured | 48 (23 S, 25 P) |
| 3 | Real, but no caller reaches it today | 36 (23 S, 13 P) |
| 4 | No effect on a result | 25 (15 S, 10 P) |
| | All rows | 121 (67 S, 54 P) |

The SIM, CR and PL sections add 15 rows not counted in this table: 4 at tier 1 (SIM-A to SIM-D), 2 at tier 2 (SIM-E, CR-A), 3 at tier 3 (PL-A to PL-C) and 6 at tier 4 (SIM-F, CR-B to CR-F). With them the file holds 136 rows, 16 of them at tier 1.

The X section adds 6 more rows: 3 at tier 2 (X-A, X-B, X-E) and 3 at tier 4 (X-C, X-D, X-F). With them the file holds 142 rows, still 16 at tier 1. The TW section names links and tripwires (TW-1 to TW-6), not defects in the code, and they are not counted as rows. The MU section adds 15 rows: 8 at tier 2 (MU-A to MU-H) and 7 at tier 3 (MU-I to MU-O). Each is a line no test pins, not a wrong number in the code. With them the file holds 157 rows, still 16 at tier 1. The SIM2 section adds 7 rows: 6 at tier 3 (SIM2-A to SIM2-F) and 1 at tier 4 (SIM2-G). They are about a plan that is not on main, so nothing reaches them today. With them the file holds 164 rows, still 16 at tier 1.

The U section adds 17 rows: 5 at tier 2 (U2-B, U3-A, U4-A, U5-D, U5-F), 8 at tier 3 and 4 at tier 4. With them the file held 181 rows. The RF section re-tests rows and adds none. The BD section adds 12 rows about what limb 4 could become: 1 at tier 2 (BD-J, on today's bar past the first change) and 11 at tier 3 (designs that are not built). With them the file held 193 rows. The full mutation run adds 11 rows (MU-P to MU-Z): 6 at tier 2 and 5 at tier 3. With them the file holds 204 rows: 16 at tier 1, 73 at tier 2, 76 at tier 3 and 39 at tier 4 (counted by `proofs/count_rows.py`).

## Tier 1 at a glance

| Id | In one line |
|---|---|
| S5-A | The paper loss stops and position caps are worked out on the $100,000 account while the strategy trades a $2,000 slice, so none of them can fire. |
| S5-C | A second submit run after 00:00 UTC, or the scheduled run on a weekday market holiday after an evening that sent an order, sends the same order again. |
| S4-A | A rule file with a key its strategy does not read is accepted and trades the default rule. |
| S3-A | The luck test stops counting the number of rules tried when the compared rules have nearly the same returns. |
| S1-H | The paper account acts on a week-end (the rule in force's weekly rescale, on Fridays) or, for a month-end rule, a month-end one session after the simulator does. |
| S6-A | An AI trader decision can be written after its session with an earlier time stamp. |
| P4-A | The paper run trades a fixed $2,000 every day: gains are sold off and losses topped up, which is not the strategy the simulator scores. |
| P1-A | A second loop run on the same day can change the paper rules with no evidence bar and no decision line. |
| P1-C | A change the bar refused trades the next day, logged as "kept", if the rule is not put back by hand. |
| P1-B | Every forward rule's sessions count from 2026-12-03, so a rule added late meets the 60-session limb at once. |
| P2-A | The challenger's own Sharpe sets most of the spread it is deflated against, so with about 8 rules at today's N a strong edge passes the luck limb in at most about a quarter of paths, and near-copies of the rule in force lift a real edge's pass rate. |
| P5-A | The check-in dashboard collapses rules that differ in vol target, tsmom or regime into one row and label. |
| SIM-A | With no true edge in any rule, the evidence bar as coded logs a change in up to a quarter (rules at Sharpe 0) or a half (rules at Sharpe 0.7) of simulated paths within 500 sessions. |
| SIM-B | A real edge passes rarely and late, a worse rule passes about as often as a clone, and at today's N no edge up to a Sharpe of 5 passes within a year at 80% power. |
| SIM-C | The luck limb tests the challenger's own Sharpe against a bar, not its lead over the rule in force, which enters only as one of the rules in the spread; the only comparison is a strict beat of the fixed day-one shadow. |
| SIM-D | The 0.95 test is repeated every session with no allowance for the repeated looks, so the false-change rate keeps climbing. |

## What was checked and found correct

Each line was tested by script by at least two reviewers.

- **No look-ahead in the simulator.** A signal at the close of day D fills at the open of D+1. The broker refuses a fill on the signal's own bar. Confidence 80.
- **Costs are on the right side.** Buys fill above the open and sells below it; fees are charged on both sides; cash and realised profit match hand figures.
- **The statistics are right as formulas.** Probabilistic and Deflated Sharpe match Bailey and Lopez de Prado. On pure noise the Deflated Sharpe bar of 0.95 passed 0 or 1 of 300 to 600 runs. The overfitting probability reads about 0.5 on noise and 0.02 with one true edge among ten.
- **The holdout cut is right.** The clamp keeps 2024-12-02 and drops 2024-12-03 everywhere it is applied, and fails closed on a wrong date type.
- **No path to a live account was found.** The adapter refuses anything but paper, builds the client with paper on, and reads no address from the environment. No key value reaches a message or the ledger. Not run against the real Alpaca library, which is not installed here.
- **The option formula is right for what it claims** (European, no dividends): textbook values and put-call parity hold.
- **The AI trader cannot change a rule or a limit**, and with honest time stamps its replay has no look-ahead.

From the scripts side (P slices), each tested by both reviewers of the slice:

- **The evidence bar's six limbs and the attempt count** give the right answer on hand-built cases, apart from the rows below. A refused change writes no rule.
- **`loop_fence.py`** handles the ordinary path tricks (`..`, case, backslashes, renames, deletions, symlinks, git's own diff of a real repo).
- **`loop_idea.py`** keeps its daily cap and escapes the text it writes.
- **The scorecard's returns, luck panel and formulas** match hand figures.
- **The forward simulation** holds SPY to the cent of a hand figure, and the AI replay uses no bar after its decision.
- **`pr_hold.py`** sees through renames, case and path spellings for the files it does list.
- **The research runners' `--end` guards and the grid's holdout clamp** refuse or cut every date after 2024-12-02 tried. `fetch_option_bars.py`, the fetch's New York date, the gate's thresholds and the cross-check's units are right.

From the paired-test simulation (SIM2), on synthetic returns:

- **The SIM harness reproduces.** Rerun on the same seeds it gives the SIM tables exactly (largest gap 0.0 over 48 cells and 4 horizons), and its copy of `evidence()` again matched the real one on 20,442 checks.
- **Spec 24's figures for option (a) are right.** The Sharpe a challenger would need reproduces as 9.29 / 4.39 / 3.09 at N=154 and 6.97 / 3.31 / 2.33 at N=11, against the spec's 9.2 / 4.4 / 3.1 and 6.9 / 3.3 / 2.3.

## Findings

One row per finding. Proof paths are under `analysis-engine-audit-2026-12-08/proofs/`. "S" is Sonnet, "O" is Opus, "H" is Haiku. Within each slice rows go by tier, then confidence. The P slices quote places in the plan by file and heading.

### S1 simulator core (`backtest.py`, `strategies.py`, `metrics.py`, `data.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S1-H | 1 | `scripts/daily_paper_run.py:59-69` against `engine/backtest.py:67-70` | The simulator marks Friday's close as a week-end because it knows the next session. The paper run on Friday evening does not: its flag turns on only when the calendar week has changed. The month-end flag lags the same way, but only a month-end rule such as `TrendSMA` reads it: the rule in force (QQQ buy-and-hold, 15% vol target) never reads the month-end flag. | confirmed | H, writer, S (P4); re-tested (RF) | The rule in force rescales weekly. | Each weekly rescale reaches the paper target one session late, on Fridays only, and its order fills a session later still. In the re-test the paper target on the Monday equalled the simulator's Friday target on 15 of 15 Fridays. A lag, not a bias. For a month-end rule the lag falls on the month-end instead: on 2026-11-30 (a Monday) such a rule's paper target was 0% where the simulator's was 100%, for one session. That figure does not apply to the rule in force, and whether a month-end rule was in force that day was not checked. | `h_paper_flag_lag.py`, `pilot-haiku/final_bar_flag.py`, `p4-sonnet/t7.py`, `refute/S1-H/t.py` | new (`docs/specs/grid.md:17` records the two bases, not the lag; chunk 20.4 moves the run past midnight and keeps the flags' answers as they are) | 85 |
| S1-F | 2 | `engine/backtest.py:79`, `:143`; `engine/strategies.py:277` | Every buy is sized 0.5% (plus cost) under equity and never topped up. The benchmark holds no cash. Documented. | confirmed | S | Every backtest against SPY. | About 0.5 points of total return for each +100% the market makes while invested. | `pilot-sonnet/t7.py` | known: `docs/specs/strategies.md:10` | 90 |
| S1-E | 2 | `engine/strategies.py:108-111`, `:156-158`; `engine/data.py:109` | Trend and momentum rules count month-ends by place in the list. The loader does not notice a missing month. One gap makes a 12-month lookback reach 13 months. | confirmed on gapped data | O | Not known: real files not checked for gaps. | A wrong in-or-out signal after a gap. | `pilot-opus/f5_tsmom_gap.py` | new | 85 |
| S1-C | 2 | `engine/metrics.py:154`, `:227` | A curve that never falls has no Calmar figure, and a missing figure ranks last, behind a losing curve. | confirmed | O, S | Rare: a rule that stays in cash. | One of six rank figures for that curve. | `pilot-opus/f3_rank_calmar_none.py` | known: `docs/specs/backtest-metrics.md:24`, `:27` | 90 |
| S1-A | 3 | `engine/strategies.py:235` | The vol target uses sqrt(252) on every asset. Crypto trades 365 days, so its weight comes out about 1.2 times too high. | confirmed | O, H | No: candidates are SPY and QQQ. | Crypto weight 0.92 against 0.76 in the proof. | `pilot-opus/f1_voltarget_crypto.py` | new | 90 |
| S1-B | 3 | `engine/backtest.py:116` | In whole-share mode a switch buy is cut to a fraction; the broker refuses it; the account stays in cash. | confirmed | O, H | No caller. | The whole position until targets change. | `pilot-opus/f2_runmulti_wholeshare_cut.py` | new | 90 |
| S1-D | 3 | `engine/backtest.py:72` | A refused buy is not sent again. In whole-share mode a gap up over 0.5% at the first fill leaves buy-and-hold in cash for the whole run. | confirmed | O | Only `run_backtest.py --whole-shares`. | Up to the whole return (10,000 against 15,500 in the proof). | `pilot-opus/f4_no_retry_gap.py` | new | 90 |
| S1-G | 3 | `engine/data.py:109-125` | The loader accepts a bar whose high is below its low. | confirmed | S | Fills use open and close only. | None unless a vendor row is corrupt. | `pilot-sonnet/t6.py` | new | 90 |
| S1-I | 3 | `engine/strategies.py:236` | Zero measured volatility (a flat or stale series) gives full weight. | behaviour confirmed | H | Not known. | Full weight on a stale series. | `pilot-haiku/edges.py` | new | 60 |
| S1-J | 4 | `engine/data.py:141-146` | A header in a different letter case passes the header check, then fails on row 1 with a misleading message. | confirmed | H, S | Fails closed. | None. | `pilot-haiku/run_timing_data.py` | new | 90 |
| S1-K | 4 | `engine/metrics.py:90` | A start equity of NaN gives NaN. | plausible | S | Bad input only. | None. | none | new | 50 |
| S1-L | 4 | `engine/metrics.py:162`, `:189` | Calmar uses calendar days; its interval uses bar count. | plausible | S | Grid default is right. | Small. | none | known: `docs/specs/backtest-metrics.md:24`, `:26` | 50 |

### S2 execution (`broker.py`, `governor.py`, `stop.py`, `safety.py`, `tax.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S2-F | 2 | `engine/governor.py:224-228` | The daily loss stop is a share of current equity, which already holds today's loss. A 3% stop fires at 2.913% of the day's starting equity. | confirmed | O | Simulator and paper. | Slightly tighter than written. The docs do not say which equity. | `s2-opus/t2.py` | known: `docs/specs/governor.md:174` | 85 |
| S2-H | 2 | `engine/governor.py:76-79`, `:248-255` | Orders never carry a stop price, so the risk-per-trade limit is never checked in the simulator. Documented as "no stop price, no check". | confirmed by reading | S | Every simulated order. | One limit in `config/limits.yaml` has no effect in simulation. | none | known: `docs/specs/governor.md:57`, `:143` | 80 |
| S2-I | 2 | `engine/broker.py:330-339` | The tax figure is one rate on the net of all realised profit and interest over the whole run. A loss in one year offsets a gain in another, and interest offsets losses. The docstring says no carry-forward. | plausible; shown on a two-line case | S | The reported after-tax figure (ADR-0025: reported only). | Tax is understated; size not known. | `s2-sonnet/t5.py` | known: `docs/specs/grid.md:13`. Chunk 14.6 would put this figure on the forward table | 70 |
| S2-A | 3 | `engine/broker.py:422-423`, `:436-437` | An order is counted and logged before the broker's own checks. A refused order uses one of the day's order slots and leaves an "order" row. Partly documented. | confirmed | S, O | All simulator paths. | None unless a day has 50 refusals. Counts of "order" rows overstate orders sent. | `s2-opus/t1_broker.py`, `s2-sonnet/t3.py` | new | 90 |
| S2-B | 3 | `engine/broker.py:454`, `:470` | The fill price is not checked. A NaN open makes cash NaN; a zero open gives free shares. | confirmed | S, O | No: the loader rejects such bars. | None today. | `s2-sonnet/t1.py`, `s2-opus/t1_broker.py` | new | 90 |
| S2-C | 3 | `engine/stop.py:31-35` | A STOP flag that is a broken symlink reads as "not stopped". | confirmed | S, O | The paper run reads the flag. Needs an unusual way of making it. | The kill switch would not stop the run. | `s2-opus/t3.py`, `s2-sonnet/t5.py` | new | 90 |
| S2-G | 3 | `engine/governor.py:234`, `:256` | The daily order cap also blocks a sell that reduces risk. Documented. | confirmed | S | The cap is 50. | A de-risking exit could be refused. | `s2-sonnet/t6.py` | known: `docs/specs/governor.md:58` | 85 |
| S2-D | 4 | `engine/broker.py:391-398` | The $1 minimum is tested at the signal price, not the fill price as the docstring says, and it applies to sells: an exit worth under $1 is refused. | confirmed | S, O | Any exit. | Dust. | `s2-sonnet/t2.py`, `s2-opus/t2.py` | new | 90 |
| S2-E | 4 | `engine/broker.py:460-469` | A buy cut to the cash at hand is not tested against the $1 minimum again. | confirmed | O | Fractional buys. | Dust. | `s2-opus/t2.py` | new | 90 |
| S2-J | 4 | `engine/tax.py:39` | A very large whole number in the tax file raises an error the function says it never raises. | confirmed | O | `scripts/loop_scorecard.py:926`. | A crash on a malformed file. | `s2-opus/t3.py` | new | 90 |

### S3 search and statistics (`grid.py`, `overfit.py`, `montecarlo.py`, `baselines.py`, `regime.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S3-A | 1 | `engine/overfit.py:60-76` | When the trial Sharpes have no spread, the expected best Sharpe is 0 and the Deflated Sharpe becomes the plain probabilistic Sharpe, whatever the number of trials. The docstring and `docs/specs/loop-log.md:1173` say it returns nothing in that case; the code and those two disagree. The plain PSR is the paper's own formula at a spread of 0, so the arithmetic is right. The harm is that N comes from the registry and the spread from the few alike forward rules: two different sets of trials. | confirmed | O; re-tested (RF) | `scripts/loop_decision.py:200-202` (the evidence bar's luck limb), `scripts/loop_scorecard.py:789`. With today's SPY and QQQ rules the spread is near zero, not zero, so the exact case does not happen today; a near-zero spread has the same effect by degrees. | With near-identical forward rules the bar can pass on an undeflated number: 0.79 against 0.008 in the proof at 1,000 trials. In the re-test, a stand-in for today's 8 rules at N=168 gave DSR 0.64 to 0.77 where the paper's null spread gives 0.02 to 0.28. Size on real loop data not known. Taken alone the exact-zero case is tier 2; the row stays tier 1 only through P2-A and S3-F. | `s3-opus/dsr_var0.py`, `p1-opus/t3_dsr.py`, `p2-sonnet/t3.py`, `refute/S3-A/` | new | 85 |
| S3-F | 2 | `scripts/loop_decision.py:197-203` | The number of trials comes from the registry, but the spread of Sharpes comes from the few rules in the forward file, which move together. With alike rules the spread is understated and the Deflated Sharpe too high; with one unlike rule it is overstated and too low (P2-A). | confirmed | S, O (P1, P2) | Same callers as S3-A. | Either way, by a lot: with alike rules DSR 0.991 at N 10 and 0.980 at N 3,000; four unlike rules added take it to 0.000. | `p1-opus/t3_dsr.py`, `p2-sonnet/t3.py`, `p2-opus/t_dsr_mono.py` | known: `docs/specs/loop-log.md` "Overfitting in the scorecard" (the bias is not stated) | 80 |
| S3-B | 2 | `engine/montecarlo.py:62-77`; `engine/metrics.py:184` | The block bootstrap never wraps, so the first and last 20 days of a window are drawn about 1/20 as often as the middle. | confirmed | S, O | The grid's Monte Carlo column and the loss-basket intervals (`engine/grid.py:389`, `:404`). | A rule whose edge sits in the first or last month reads as weak: beat rate 0.06 at the edge against 0.68 in the middle for the same returns. | `s3-opus/mc2.py`, `s3-sonnet/a.py` | new | 90 |
| S3-C | 2 | `engine/montecarlo.py:16-19`, `:78-84` | The Monte Carlo "gate pass rate" tests two limbs. The gate has three (ADR-0035). Documented. | plausible | S, O | The dashboard column. | Overstates robustness for a rule that fails the third limb. | none | known: `docs/specs/grid.md:9` | 75 |
| S3-D | 2 | `engine/grid.py:397-399` | The "fragile" mark tests only total return at 2x costs. A rule that breaks the drop limb at 2x is not marked. The grid has no 4x run. Documented. | plausible | S, O | Every grid result. | Not known. | none | known: `plan/AUDIT.md` rows 14.3, 14.4 | 70 |
| S3-E | 2 | `engine/regime.py:28-35`, `:46` | A day's regime tag includes that day's own move. A crash day labels itself "down-volatile", so the post-mortem's regime on worst days is circular. No future data is used. | confirmed | S | `scripts/loop_postmortem.py:44`. | Worst-day labels lean to "down-volatile". | `s3-sonnet/b.py` | new (chunk 19.2 lags the tag for its own strategy only) | 85 |
| S3-G | 4 | `engine/grid.py:159-164` | The spec loader accepts Monte Carlo settings the replay refuses; the grid then stops mid-run. | confirmed | S, O | Grid specs. | No wrong number. | `s3-opus/misc.py` | new | 90 |

### S4 registry and holdout (`trials.py`, `holdout.py`, `loop_log.py`, `paper_rules.py`, `idea.py`, `provenance.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S4-A | 1 | `engine/paper_rules.py:47`, `:65-89` | A key the chosen strategy does not read is accepted, and the rule runs on the default: `trend` with `weeks: 26` trades trend 10 months. A repeated key takes the last value. `months: 010` loads as 8. | confirmed | S, O; re-tested (RF) | `scripts/daily_paper_run.py:87` (the paper bot), `scripts/forward_sim.py:87-90`, the loop's rule loader. It needs the rule's author (the daily loop) to write a stray key; no code inserts one, but the skill's step for `candidates.yaml` says to copy `months`, `weeks` and `regimes` "where set". | A different rule from the one written is traded and scored, with no error. The traded rule shows only in its label (`trend 10m`), which reaches the ledger and the forward file, so a reader comparing label with intent can see it; nothing checks it. | `s4-opus/t4_rules.py`, `s4-sonnet/t3.py`, `refute/S4-A/t.py` | known in part: `plan/AUDIT.md` row 11.4 (keys not enforced). The repeated key and `010` are new | 90 |
| S4-B | 2 | `engine/holdout.py:137-167` | The check for results that touch the holdout misses a span that starts inside it and ends after it, a record with only a start, and dates held only in a curve. | confirmed | S, O | `tests/test_results_holdout.py:29` (every results file), `scripts/crosscheck_gap.py:76`. No such file today. | A result on holdout bars that ends after 2026-12-02 would pass the guard. | `s4-opus/t3_holdout.py`, `s4-sonnet/t2.py` | new (chunk 18.6 covers the other cases) | 90 |
| S4-C | 2 | `engine/holdout.py` | Nothing in code enforces "used once". The reader script named in the code does not exist, and no record, flag or counter is kept. Only the data loaders refuse the sealed file. | confirmed by absence | S | The rule rests on convention. | A second look would leave no trace. | none | known in part: `plan/notes.md` 18.5 (reader not written). No record or counter is new | 85 |
| S4-D | 2 | `engine/trials.py:143-145` | A try is identified by source, run id, rule and window start only. A rerun under the same id with a different end, capital or costs, or any two runs with no id, count once. | confirmed | S, O | `scripts/loop_decision.py:239`; `scripts/run_grid.py:79` (`--trials`: reruns with other costs, capital, limits or end add 0 lines). No collision in the 159 stored lines. | Tries are undercounted for reruns. | `s4-opus/t2_grid_identity.py`, `s4-sonnet/t1.py`, `p5-opus/t2_grid.py`, `p5-sonnet/t2_grid.py`, `p5-opus/t7_cross_path.py` | known: `docs/specs/loop-log.md:1136`; pull request 110 | 90 |
| S4-H | 2 | `engine/trials.py:293-307` | A forward line keeps the returns of the day it was first seen. With under 20 days the rules never group, so the "effective" count stays too high. Documented. | confirmed | S, O | The loop's trial counts. | Conservative. | `s4-opus/t1_trials.py`, `s4-sonnet/t3.py` | known: pull request 110 | 90 |
| S4-E | 3 | `engine/trials.py:278-281`; `scripts/run_backtest.py:157-167` | A trend backtest's lookback is not written to its result, so every trend backtest registers as "trend 10m". | confirmed | O | Nil today. | A future non-default trend run is mislabelled, and undercounted if it shares an id. | `s4-opus/t1_trials.py` | new | 90 |
| S4-F | 3 | `engine/trials.py:143-145` | The same rule written as 1 and 1.0, or with a default spelled out, counts as two tries. | confirmed | S, O | Via edits to the candidates file. | Small overcount. | `s4-opus/t1_trials.py` | new | 90 |
| S4-G | 3 | `engine/trials.py:55-73` | For a crypto or rotate rule the "distinct" key falls back to raw text, so spelling matters, and a reason field makes two rules of one. | confirmed | S, O | `results/grid-0012.json` (BTC rows). | Can inflate "distinct". Conservative. | `s4-opus/t8_key.py`, `s4-sonnet/t1.py` | new | 85 |
| S4-I | 3 | `engine/trials.py:181-193`; `engine/loop_log.py:177-203` | Read-then-append with no lock. Two writers at once double a registry line, or write two decisions for one day, after which the decision log cannot be read. | confirmed with forced timing | S, O | Needs two runs at the same moment. | The log is blocked until fixed by hand. | `s4-opus/t5_looplog.py`, `s4-sonnet/t2.py` | known in part: `docs/specs/loop-log.md:140` (decision log). The registry is new | 85 |
| S4-J | 3 | `engine/trials.py:101-140` | A registry line is not checked against the tuning end. | confirmed | S | No: the loaders clamp first. | No second guard. | `s4-sonnet/t1.py` | new | 85 |
| S4-K | 3 | `engine/holdout.py:90-111`; `scripts/seal_holdout.py:62-79` | Sealing appends to the sealed file before it rewrites the tuning file. A crash between the two, or running the by-revision seal twice, duplicates sealed rows. A crash before the description update leaves the split unrecorded, and the rerun reports "0 rows sealed" and never repairs it. An empty folder is exit 0. | confirmed | S, O (P4) | Owner-run only. | Duplicate rows in the sealed file, or a split with no record. | `p4-opus/t5_seal.py`, `p4-sonnet/t6.py` | new | 90 |
| S4-L | 4 | `engine/paper_rules.py:49-71`; `engine/idea.py:117-132` | A full-width ticker passes the block list by name. | confirmed | S | The broker would reject it. | Low. | `s4-sonnet/t3.py` | known: `plan/AUDIT.md` row 02.4 | 85 |
| S4-M | 4 | `engine/idea.py:36`, `:63-75` | The idea screen matches "holdout" but not "hold-out". Documented as a light screen. | confirmed | O | Files a candidate row only. | Low. | `s4-opus/t7_idea.py` | known: `docs/specs/idea-record.md:92` | 85 |
| S4-N | 4 | `engine/provenance.py` | The "engine changed" mark covers `engine/` and `scripts/`, not `config/`. Documented. | plausible, by reading | S, O | Result provenance. | A cost-file edit does not show as a changed engine. | none | known: `plan/notes.md` 18.9 | 60 |

### S5 paper-trading path (`alpaca_adapter.py`, `ledger.py`, `ledger_branch.py`, `reconcile.py`, `sim_gap.py`, `envkeys.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S5-A | 1 | `engine/alpaca_adapter.py:207-217` | The governor and the safety layer are given the whole $100,000 paper account. The strategy trades a $2,000 slice (ADR-0024), and only order size is scaled. Total loss is measured against $2,000 deposited, so it reads 0. | confirmed | S, O; re-tested (RF) | `scripts/daily_paper_run.py:122`, every paper run. | The 3% daily stop, the $2,000 permanent stop, de-risk at 15% and halt at 22% cannot fire from the slice's losses: it can lose about $2,000, 2% of the account. Position caps are 50 times too loose. In the re-test a fully lost slice gave a cumulative loss of 0 and no latch, and a 200-share SPY buy (about $100,000) passed the governor. The caps matter only if the sizing in `daily_paper_run.py` goes wrong; the loss stops are the substantive part. Paper profit numbers are not changed. | `s5-opus/s1_scaling.py`, `s5-sonnet/t1_scale.py`, `refute/S5-A/t.py` | known in part: documented in `docs/specs/governor.md` ("Numbers", about line 118: the whole paper account, not the $2,000) and open as a `[needs-user-call]` in `plan/AUDIT.md:292` ("Drawdown limits"). What the row adds is that the 3% daily stop and the position and order caps are inert too | 95 |
| S5-C | 1 | `scripts/daily_paper_run.py:151-178`; `engine/alpaca_adapter.py:193-217` | The guard against a repeat order counts orders logged on the same UTC date, and positions leave out orders still waiting. A run at 23:43 UTC and a second submit run on the next UTC date, before the first order fills, send the same order twice. The schedule has no market calendar, so the run on a weekday holiday sends the previous evening's order again when that order is still queued: an entry or a signal change, not a steady hold. The workflow never passes `--cancel-stale`. | confirmed | O, S; re-tested (RF) | The schedule runs at 23:43 UTC Monday to Friday; manual runs are allowed. The after-midnight path needs a second submit run (a manual dispatch or a rerun); one late cron start does not cause it. The holiday path needs no manual step, only an order sent the evening before: 2026-12-24 before 2026-12-25, and 2026-12-31 before 2027-01-01. In the re-test the evening before Thanksgiving 2024 and Thanksgiving itself each sent the same buy. | Twice the target position. The governor does not stop it (S5-A). | `s5-opus/s3_double_order.py`, `s5-sonnet/t5_dup.py`, `p4-opus/t1_double_orders.py`, `p4-sonnet/t1.py`, `refute/S5-C/t.py` | new (chunk 20.4 counts by the ET date, which ends the after-midnight path; the holiday path stays) | 90 |
| S5-B | 2 | `engine/alpaca_adapter.py:256-260`, `:289-308` | If the send call fails after Alpaca took the order (a timeout), the order is logged as refused and never looked up again. Its fills never reach the ledger. | confirmed | S, O | Every paper submit; rare. | Ledger and broker drift apart with no count. | `s5-opus/s2_ambiguous_submit.py`, `s5-sonnet/t2_timeout.py` | new | 90 |
| S5-D | 2 | `engine/reconcile.py:32-69` | The check that the ledger matches the broker has no caller. `scripts/alerts.py:80` reads records that nothing writes. | confirmed by search | S, O | Never runs. | Drift such as S5-B goes unseen. | none | known: pull request 110 | 95 |
| S5-F | 2 | `.github/workflows/paper-run.yml` | The ledger is saved to its branch only when the run job succeeds: `persist-ledger` has no `always()`. A run that fails after sending orders loses their records, and the next run can send them again. | confirmed by reading | S, O | Only on a crash after a send. | A repeat order. | `p4-sonnet/t9.py`, `p4-opus/t3_alerts.py` | new | 80 |
| S5-E | 3 | `engine/reconcile.py:33-57` | If the check were called, it would compare the $2,000 ledger with the $100,000 broker cash and always differ by about $98,000. | confirmed | S | No caller. | A permanent false alarm once S5-D is fixed. | `s5-sonnet/t4_reconcile.py` | new | 90 |
| S5-G | 3 | `engine/ledger.py:102-143` | Two ledger objects on one file write the same sequence number. The verify step catches it. | confirmed | S, O | No: one object, one job at a time. | A broken chain, detected. | `s5-sonnet/t3_ledger.py` | known: `docs/specs/ledger.md:46` | 90 |
| S5-I | 3 | `engine/sim_gap.py:155-168` | The gap report prices every fill at the first session after the signal date. An order sent late is compared with the wrong day's open. Documented rule. | plausible | O | Only when data lags. | The gap mixes delay with cost. | `s5-opus/s5_more.py` | known: `plan/AUDIT.md` row 14.1 | 70 |
| S5-H | 4 | `engine/alpaca_adapter.py:261-272` | An order Alpaca rejects at once is counted as pending in the run summary. | confirmed | S | The summary line. | A miscount for one day. | `s5-sonnet/t9_rej.py` | new | 85 |
| S5-J | 4 | `engine/envkeys.py:41-48` | A quoted value followed by a comment keeps its quote marks. | confirmed | O | Local `.env` reads only. | Login fails; fails closed. | `s5-opus/s4_checks.py` | new | 85 |

### S6 data, options, AI trader (`fetch.py`, `options.py`, `ai_trader.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S6-A | 1 | `scripts/ai_decision.py:110-113`; `engine/ai_trader.py:167-171` | The "written before the open" check trusts a time the writer supplies. With `--now` a decision for a session that has closed is written, stamped earlier, and replayed. The flag is documented; the spec calls the time "a statement in the file, not proof". | confirmed | S, O; re-tested (RF) | The daily loop writes these files; `.claude/skills/daily-loop/SKILL.md:58` forbids the flag in words only. No workflow, script or test passes it, so hindsight needs an agent or the owner to break that instruction. A second write for the same session is refused (exit 10), so only a session with no file yet can be backdated. The `paper-config` commit time would show it (not read). | If used, the AI trader's forward return could hold any amount of hindsight, and neither the file nor the loader would show it. Zero if never used. | `s6-opus/ai_check.py`, `s6-sonnet/ai_t.py`, `refute/S6-A/t.py` | known: `docs/specs/ai-trader.md:51`; `plan/AUDIT.md` row 12.1 (put to the owner) | 90 |
| S6-B | 2 | `engine/ai_trader.py:248`; `scripts/forward_sim.py:267` | When decisions are scored, nothing checks that a symbol is SPY, the rule in use or a candidate. Only the writing script checks. | confirmed | S, O | The forward simulation's AI replay. | A hand-edited file can trade any symbol with a bars file. One with no bars file drops the whole AI entry. | `s6-opus/ai_check.py` | known: `plan/AUDIT.md` row 12.3 (put to the owner) | 90 |
| S6-E | 2 | `engine/trials.py:303` | The AI trader counts as one rule tried although it picks new weights each day. A choice made in ADR-0034. | plausible | S, O | The luck panel. | Its freedom to choose is undercounted. | none | known: ADR-0034 | 70 |
| S6-F | 2 | `engine/options.py:124-146` | The option model has no dividends and no early exercise. For SPY, calls come out 3% to 5% dear and puts 3% to 6% cheap. One volatility premium cannot correct both. Documented. | confirmed for size | S, O | The option model checks (experiments 0024, 0025). No option is traded. | A call-put gap of about 9 points against a 6.3% half spread. Its effect on the 0025 fit is not known. | `s6-opus/opt_check.py`, `s6-opus/amer_q.py`, `s6-sonnet/opt_t.py` | known: ADR-0042; `docs/specs/options-fill.md:19` | 85 |
| S6-K | 2 | `engine/fetch.py:100-112` | Fetched bars are not checked for a high below the low, for missing sessions, or for a first bar later than the start asked for. | confirmed | S | The daily fetch. | A dropped page or a late feed start is stored with no warning. Feeds S1-E and S1-G. | `s6-sonnet/fetch_t.py`, `p5-sonnet/t4_fetch.py`, `p5-opus/t5_fetch.py` | new | 90 |
| S6-L | 2 | `engine/fetch.py:196-207` | Reading a file back, a repeated date keeps the last row, so the file comparison can report a match on a file that holds a wrong duplicate row. | confirmed | O | `scripts/fetch_bars.py:59-73`, `scripts/fetch_option_bars.py:193-198`. | A data check can pass on a bad file. | `s6-opus/cmp_dup.py` | new | 85 |
| S6-G | 3 | `engine/options.py:175`, `:192-202` | On its expiry day an option is priced at intrinsic value at the open, and a far out-of-the-money option prices at exactly 0. Either can be bought for nothing. | confirmed | S, O | No caller trades options. | A free option worth a few dollars a share to any rule that buys on expiry day. | `s6-opus/opt_check.py`, `s6-sonnet/opt_t.py` | known in part: `docs/specs/options-fill.md:23` (intrinsic at expiry). The free purchase is not stated | 90 |
| S6-H | 3 | `engine/options.py:138-142`; `engine/broker.py:243`, `:371-374` | Nothing checks that the underlying bars are unadjusted. Adjusted old bars and a real strike price do not match. | plausible | S | No option runner. | A shifted spot against the strike. | none | new | 60 |
| S6-I | 3 | `engine/fetch.py:115-145` | The fetch does not trim rows to the dates asked for, and it stores today's still-forming bar as a finished one. | confirmed | S, O | Readers hide the bar by its known time. A file fetched mid-session and read after the close is not protected. | Not known. | `s6-opus/fetch_check.py`, `s6-sonnet/fetch_t.py` | new | 85 |
| S6-J | 3 | `engine/fetch.py:164-193` | The writer accepts bars after 2024-12-02 into any path. | confirmed | S | The tuning loaders clamp. | No leak today; the file itself is not sealed. | `s6-sonnet/fetch_t.py` | known: `docs/specs/fetch.md:15` | 85 |
| S6-M | 3 | `engine/fetch.py:176-192` | The data file is written before its description file, and the description holds no hash of the data. | confirmed | S | The fetch command never overwrites. | A new file beside an old label. | `s6-sonnet/fetch_t.py` | new | 80 |
| S6-C | 4 | `engine/ai_trader.py:133` | A very large whole number as a weight raises an error the replay does not catch, which stops the forward simulation. | confirmed | S | A hand-written file only. | A crash, not a wrong number. | `s6-sonnet/ai_t2.py` | new | 90 |
| S6-D | 4 | `engine/ai_trader.py:245-269` | The replay drops a bad decision and holds the old weights; the folder loader refuses the whole log. Documented. | confirmed | S | The replay is reached only after the loader. | None today. | `s6-sonnet/ai_t.py` | known: `plan/AUDIT.md` rows 12.1, 12.2 | 80 |
| S6-N | 4 | `engine/ai_trader.py:138`; `engine/fetch.py:155-156` | Weights may sum to 1 plus one part in a billion. Numbers are written with 10 significant digits. | confirmed | S | Yes. | Negligible. | `s6-sonnet/ai_t.py`, `s6-sonnet/fetch_t.py` | known: `docs/specs/ai-trader.md:40` | 90 |

### P1 the loop's decision path (`loop_decision.py`, `loop_fence.py`, `loop_idea.py`, `loop_postmortem.py`, the daily-loop skill)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P1-A | 1 | `scripts/loop_decision.py:269-271`; `.claude/skills/daily-loop/SKILL.md:48`, `:55` | The "already logged today" check runs before the rules are read and before the evidence bar. A second loop run on the same day can change `paper_rules.yaml`, gets exit 10, and the skill calls exit 10 "fine". Step 7 then commits and pushes `paper_rules.yaml` whatever happened. | confirmed | S, O; re-tested (RF) | The daily loop. It needs a second run on the same date (a retry, or the owner asking) and, in it, an edit to `paper_rules.yaml` that step 6 forbids before the bar can pass (about March 2027). In the re-test the same change was refused (exit 2) on a new date and ignored (exit 10, nothing written) on a repeat date. Nothing compares the pushed rule with the last decision line. | A rule change reaches the paper bot with no bar and no decision line. Once the bar can pass, a second run also hides a change that would have passed from the log and the scorecard. | `p1-opus/t1_decision.py` (T1), `p1-sonnet/t_decision2.py` (2), `refute/P1-A/t.py` | new | 80 |
| P1-B | 1 | `scripts/forward_sim.py:114-116`, `:369-375`; `scripts/loop_decision.py:174-177` | Every candidate and generated rule is simulated from 2026-12-03, whenever it was added. The 60-session limb counts that whole curve. A rule added on day 59, chosen after its forward curve was seen, meets the limb at once. The code matches `docs/specs/loop-log.md:1199` and ADR-0036 word for word ("at least 60 forward sessions"), and neither says where the count starts. Only the daily-loop skill (`SKILL.md:42`) says a generated rule's forward days "count from the first daily simulation that scored it". So this is a gap in the spec and the ADR, not code against spec. In the re-test a rule added on forward day 59 and read on day 70 had 70 sessions on limb 1, against 12 counted from its first scoring. | confirmed | O; re-tested (RF) | The daily simulation and the evidence bar, every day. What decides tier 1: the limb is part of what is counted as evidence. No rule can pass it before about March 2027. | The bar's "out of sample" sessions include sessions used to pick the rule. Related to S3-A: the luck limb is the only part that counts the choice. | `p1-opus/t2_decision.py` (T4), `refute/P1-B/t1.py` | known in part: `docs/specs/loop-log.md` "Since the change" (each curve trades as if in use since 2026-12-03); that this fills the 60-session limb for a rule added later is not named | 70 |
| P1-C | 1 | `scripts/loop_decision.py:105-131`, `:266-273`; `.claude/skills/daily-loop/SKILL.md:49`, `:55` | The bar sees only `--before` and `--after`. Nothing ties `--before` to the last line's `rule_after`. If a refused change is not put back, the next day's `before.yaml` is the changed rule, and the line reads "kept". A corrupt decisions file is exit 2 before the bar, and the skill's step for it has no "restore the rule"; step 7 still pushes `paper_rules.yaml`. | confirmed | S, O; re-tested (RF) | The daily loop. Needs the agent to skip the restore that step 6 of the skill and the refusal message both ask for, or a corrupt-log exit in a run that had already edited `paper_rules.yaml` (only a hand edit or a bad merge corrupts the log). Nothing in the script or the workflows compares the pushed rule with the last `rule_after`. | A change the bar refused trades from that evening, logged as "kept". The log shows nothing wrong; the trace is only in the `paper-config` history. | `p1-opus/t1_decision.py` (T2), `p1-opus/t7_decision.py` (T8), `p1-sonnet/t_decision2.py` (5), `p1-sonnet/t_decision3.py`, `refute/P1-C/t.py` | known in part: `docs/specs/loop-log.md` "Not covered" (a break in the chain is allowed); that it lets a refused change trade, and the corrupt-log exit before the bar, are not named | 65 |
| P1-D | 2 | `scripts/loop_decision.py:269-274`; `scripts/loop_idea.py:260-261` | `--date` is checked against nothing. A future date is accepted, and the next real day is then exit 2 until the log is fixed by hand. The forward file's `last_date` is never compared with `--date`, so a stale file is scored as today's: in the proof a stale file passes the bar that the day's own file refuses. `loop_idea.py` has the same wedge. | confirmed | S, O | The daily loop. Step 2 of the skill allows carrying on with an older forward file. | The decision log or the ideas log blocked; a change judged on old sessions. | `p1-sonnet/t_decision2.py` (3, 3b, 4), `p1-opus/t2_decision.py` (T5), `p1-sonnet/t_idea.py` (5a, 5b) | known in part: `docs/specs/loop-log.md` "Not covered" and `docs/specs/idea-record.md` "Not covered" (the date is not checked against today); the wedge and the stale file are not named. 20.3 sets the ET date in the skill and checks nothing | 70 |
| P1-E | 2 | `scripts/loop_postmortem.py:59-75`; `engine/regime.py:83-89` | `since_last` compares with whatever `postmortem.json` is on disk: one made for another rule, or from a newer forward file. A same-day rerun reports nothing new. An older forward file overwrites a newer post-mortem. | confirmed | S, O | The daily loop, step 5. | The day's page shows wrong "new worst days" and episodes. Information only: no script reads the file. | `p1-opus/t4_pm.py`, `p1-sonnet/t_pm.py` | known in part: `plan/notes.md` 18.12 default (the script reads the last file before it overwrites it); a last file from another rule or a newer forward file is not named | 70 |
| P1-F | 2 | `scripts/loop_decision.py:224-230` | The "not fragile" limb passes when `fragile` is null. The forward file writes null when the rule is behind SPY at base costs. The same spec says "not known is never a pass". | confirmed | O | The evidence bar. | A challenger behind SPY passes this limb. It must still pass the other five. | `p1-opus/t1_decision.py` (T3), `p1-sonnet/t_decision1.py` | known in part: `docs/specs/loop-log.md` "Evidence bar" (the limb table says "not true"); its own line "not known is never a pass" is not reconciled with null | 60 |
| P1-G | 2 | `scripts/loop_decision.py:257-258`, `:278` | N counts the result files in `results/` of the checkout the loop runs in. On the owner's PC that checkout can lag `main`. | plausible | S | The daily loop. | N a little low for a day; the luck limb a little easier. | none | new | 30 |
| P1-H | 3 | `scripts/loop_fence.py` | The fence lets a loop pull request change the skill, `loop_decision.py` (the bar's numbers), `engine/governor.py` and `config/costs.yaml`, by design. A full-width slash, an NTFS stream name and a zero-width space in a branch name also pass. Empty `--stdin` is exit 0. | confirmed | S | The loop pushes only to `paper-config` and idea branches, never `main`. | A loop pull request could weaken the bar if one were opened. | `p1-sonnet/t_fence.py`, `p1-sonnet/t_fence_git.sh`, `p1-opus/t6_fence.py` | known in part: `docs/specs/loop-fence.md` "Not covered" (the fence's own files, other workflows, Windows short names); `plan/AUDIT.md` (the list is kept equal to ADR-0032). The odd path and branch spellings are not named | 50 |
| P1-I | 4 | `scripts/loop_decision.py:290-293` | When the decisions file's last line has no newline, the registry lines are written and then the decision line is refused. | confirmed | O | A hand-edited file only. | N goes up by the day's lines with no decision. Conservative. | `p1-opus/t2_decision.py` (T6) | new | 80 |
| P1-J | 4 | `engine/trials.py:93` | A registry line's `recorded` is the machine's local date, not the loop's `--date`. | confirmed by reading | O | Every registry line. No code reads `recorded`. | The record's date can be a day off. | none | new | 70 |
| P1-K | 4 | `scripts/loop_decision.py:176`; `scripts/loop_scorecard.py:486` | The 60-session limb counts curve dates. The first date is the start, so 60 dates are 59 days of returns. The scorecard's 60-day trust gate counts the same way. | behaviour confirmed | S | The evidence bar and the luck panel. | One session early. | `p1-sonnet/t_decision1.py`, `p2-sonnet/t2.py` | known in part: `.claude/skills/daily-loop/SKILL.md` step 5 "Reading the numbers" (N dates are N-1 days of returns); that the 60-session limb counts dates is not named | 35 |

### P2 scorecard (`loop_scorecard.py` and the statistics it calls)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P2-A | 1 | `scripts/loop_decision.py:199-200`; `scripts/loop_scorecard.py:787-789`; `engine/overfit.py:60-76` | The spread of Sharpes behind the Deflated Sharpe comes from the few rules in the forward file, and the challenger is one of them. With 3 to 8 rules the challenger's own Sharpe sets most of the spread, so a stronger edge raises its own bar: with 8 rules the DSR rises only from 0.0075 to 0.56 as the yearly Sharpe goes from 3 to 61, while with the challenger left out it reaches 0.96 at 12. The re-test, on pass rates: with about 8 rules at N near 168, 10 to 23% of paths pass at any edge size, against 70 to 100% for an edge of yearly Sharpe 3 to 6 with the challenger left out; with 3 to 7 rules a bigger edge lowers the DSR. Six near-copies of the rule in force raise a real edge's DSR; the first proof's "50 to 130 times" is a ratio of very small numbers, and the median DSR rose 1.1 to 1.3 times in the re-test. A different defect from S3-A (no spread at all) and the measured form of S3-F. | confirmed | O; re-tested (RF) | The evidence bar's luck limb and the scorecard, every day. What decides tier 1: it changes what is counted as evidence, through the same callers as S3-A. | With about 8 rules at N near 168, a strong edge (yearly Sharpe 3 or more) passes the limb in at most about a quarter of paths. For realistic edges (Sharpe 2 or less; the best measured in this repo is 1.09) the cost is small, because the bar is out of reach anyway. Near-copies of the rule in force raise a real edge's pass rate (0.19 to 0.68 at Sharpe 6) but do not make a no-edge challenger pass; near-copies of the challenger lower its DSR. | `p2-opus/t_dsr_mono.py`, `p2-opus/t_dsr_sweep.py`, `p2-opus/t_overfit.py`, `refute/P2-A/det.py`, `refute/P2-A/mc.py` | known in part: `docs/specs/loop-log.md` "Overfitting in the scorecard" (the spread is that of the forward file's rules); the challenger's own share of it is not named. Widened by 19.3 | 85 |
| P2-B | 2 | `scripts/loop_scorecard.py:774`, `:783`, `:955` | On a change day the overfit section marks the old rule as "the rule in use", from the forward file's `current` mark. The luck panel and the baselines follow the new rule. The command line prints the old rule's DSR as the rule in use's. | confirmed | O | The scorecard, on any change day. | The day's page gives the wrong rule's DSR and PBO line. | `p2-opus/t_overfit.py` | new | 90 |
| P2-C | 2 | `engine/overfit.py:105-111` | Tied out-of-sample ranks share the middle rank, and PBO counts only logits below 0. Identical rules, or all-flat rules, give a PBO of 0.0, which reads as "no overfitting". | confirmed | S, O | The scorecard's PBO, written on the day's page. | A wrong 0.0 when the forward rules are alike. | `p2-sonnet/t9.py`, `p2-opus/t_basic.py` | new | 85 |
| P2-D | 2 | `scripts/loop_scorecard.py:892`, `:923`; `engine/loop_log.py:151-152` | A missing or mistyped `--trials` path is an empty registry: N becomes today's forward rules (4 in the proof), with exit 0 and no warning. A missing `--decisions` path is no decisions, and the luck test is skipped. | confirmed | S | The scorecard, step 5. | A typo reads as a valid scorecard with N far too low. | `p2-sonnet/t6.py` | known: `docs/specs/loop-log.md` "Inputs" (a decisions file that does not exist is an empty record); `.claude/skills/daily-loop/SKILL.md` step 5 (no registry counts today's forward rules alone) | 80 |
| P2-E | 2 | `scripts/loop_scorecard.py:188-247` | A stale or partial forward file gives a normal-looking scorecard. `last_date` is not compared with the newest decision, `forward_start` is not compared with the first curve date, and a missing weekday is accepted. | confirmed | S, O | The scorecard, when the day's simulation failed. | Old numbers shown as today's. Related to P1-D. | `p2-sonnet/t5.py`, `p2-opus/t_luck_tax.py` | new | 75 |
| P2-F | 4 | `scripts/loop_scorecard.py:313-314`, `:486` | A forward file with 0 days ends in a traceback (exit 1, not 2); the spec calls such a file valid. With 1 day the luck panel's forward return is 0.0, not null. | confirmed | S, O | `forward_sim.py` never writes a 0-day file (P3-K). | A crash, or a 0.0 beside "too early to tell". | `p2-sonnet/t1.py`, `p2-opus/t_basic.py` | new (`docs/specs/loop-log.md` "Bad input" says a 0-day file is valid) | 85 |
| P2-G | 4 | `scripts/loop_scorecard.py:826-830`, `:745-749` | A change dated before the first forward day stays "not scored yet" for good. `helped` leaves out the cost of the switch and tax. | plausible; the first part shown | S | Every scored change. | Small. | `p2-opus/t_basic.py` | known in part: `docs/specs/loop-log.md` "Not covered by the scorecard" (a date before the first curve day; `helped` is return only); the switch cost is not named | 50 |

### P3 forward simulation (`forward_sim.py`, `sim_gap.py`, `export_curves.py`, `ai_decision.py`, `daily-sim.yml`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P3-A | 2 | `scripts/forward_sim.py:233-235`, `:369-375`; `engine/metrics.py:74` | One missing or extra session bar for a rule's symbol or the benchmark stops the whole forward file with "curves must cover identical dates". A benchmark file that ends a day early cuts every rule to its dates with no message. | confirmed | S, O | The daily simulation. | No forward file that day; the loop reads an older one (P1-D). | `p3-opus/t3_gaps.py`, `p3-sonnet/t2.py` | new (20.6 reports a crypto candidate with no bar as not run; a stock candidate or the benchmark still stops the file) | 85 |
| P3-B | 2 | `engine/sim_gap.py`; `scripts/sim_gap.py:4`, `:50-60` | The gap report prices paper fills, which are raw prices, against adjusted opens from the newest forward file. After an ex-dividend date every earlier fill gains a bias: 15 bps for a 0.15% dividend, ten times the modelled cost. It reads the costs from `config/costs.yaml`, not the forward file's `costs_used`. | confirmed | S, O | The gap report in step 5, once fills exist. | Gap figures drift with each dividend. | `p3-opus/t5_gap.py`, `p3-sonnet/t5.py` | known in part: `plan/AUDIT.md` "The gap report: which paper fills are priced and how (14.1)" (adjusted opens drift after a dividend); the costs file is not named | 85 |
| P3-C | 2 | `.github/workflows/daily-sim.yml:51-54` | `git show ... > config/candidates.yaml \|\| true` empties the file before `git show` fails. When `paper-config` has no `candidates.yaml`, the run is green and scores no candidate. | confirmed | S, O | The daily simulation. The loop's skill keeps the file on the branch. | A day with only the rule in use scored. | `p3-opus/t8_workflow_git.sh` (A) | new | 80 |
| P3-D | 2 | `.github/workflows/daily-sim.yml:119` | A second run the same day overwrites the forward file a decision already used. Each run recomputes the whole history from freshly adjusted bars and compares nothing with the day before. | plausible | S, O | The daily simulation, on a dispatch. | A decision's input cannot be read back as it was. | none | new | 45 |
| P3-E | 2 | `.github/workflows/daily-sim.yml:28-39`, `:68-86` | With the Alpaca secrets missing the run is green with a NOTICE. Nothing checks that SPY's last bar is the expected session. | plausible | S | The daily simulation. | A stale forward file looks normal (P2-E). | none | known in part: `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2: Gaps" (no failure alarm for daily-sim); a green run on a late bar is not named | 40 |
| P3-F | 3 | `scripts/forward_sim.py:114-116`; `.github/workflows/daily-sim.yml:72` | Bars are fetched from 2025-01-01, and candidates get no history check (baselines do). A rule whose look-back is longer than the bars (24 months, 104 weeks) sits in cash with 0 fills and is scored 0.0, which beats SPY when SPY falls. It switches on mid-window. | confirmed | S, O | No: every candidate today looks back 12 months or 26 weeks, and the generator moves a few steps from the rule in use. | A wrong forward score for such a rule. | `p3-opus/t2_warmup.py`, `p3-sonnet/t2.py` | known in part: `plan/AUDIT.md` "Spec 18 defaults" (the forward look-back bars); a rule longer than the fetch is not named | 85 |
| P3-G | 3 | `scripts/forward_sim.py:101` | Candidates are matched with the rule in force by dict equality, not `rule_key`. `trend` with `months: 10` and plain `trend` are both scored. | confirmed | S | No: the candidates file today repeats the rule in force with the same spelling. | The same trade twice in the file and in N. | `p3-sonnet/t7.py` | new (`plan/bearings.md` says to match rules with `engine.loop_log.rule_key`) | 85 |
| P3-H | 3 | `scripts/forward_sim.py:294-300`; `.github/workflows/daily-sim.yml:69` | The fetch list is today's rule, candidates and baselines. The AI replay needs bars for every symbol any replayed decision names. Once a symbol leaves the candidates, the whole AI track drops for good. Related to S6-B. | confirmed | S, O | No: today every allowed symbol is SPY or QQQ, which are always fetched. | The AI trader's forward record stops. | `p3-opus/t4_ai.py`, `p3-sonnet/t4.py` | known in part: `docs/specs/loop-log.md` "`ai_trader_note`" (a symbol with no bars drops the log); the fetch list is not named | 75 |
| P3-I | 3 | `scripts/export_curves.py:30-32` | A combination with no stored match is skipped. With none matched it writes `[]` and says "all match stored results". | confirmed | S, O | No workflow calls it. `scripts/build_dashboard.py:192` calls `export()` on every check-in build without `--curves-from` (`.claude/skills/checkin-dashboard/SKILL.md:18`). Every grid spec under `docs/checkins/` has a cost dial, so the zero-curve case does not arise with today's files (U, seen again). | An empty export reads as checked. | `p3-opus/t6_export.py`, `p3-sonnet/t6.py` | new | 75 |
| P3-J | 3 | `scripts/ai_decision.py:79-80`, `:94-96` | The decision file is written in place, not atomically. A crash mid-write leaves a half file: the rerun is exit 10 for that session, and `load_dir` then refuses the whole folder. A session any distance ahead is accepted. | confirmed | S, O | Needs a crash during the write. | The AI track stops until the file is fixed by hand. | `p3-opus/t7_ai2.py`, `p3-sonnet/t4.py` | known in part: `plan/AUDIT.md` row on `ai_decision` (whether a bad file should stop the folder is put to the owner); the half-written file is not named | 70 |
| P3-K | 4 | `scripts/forward_sim.py:233`; `engine/metrics.py` | A forward window with one day raises "need at least two points". | confirmed | O | Only the first day of a window, now past. | No file that day. | `p3-sonnet/t3.py` | new | 90 |

### P4 paper run, alerts, pull-request flow, seal (`daily_paper_run.py`, `alerts.py`, `pr_hold.py`, `pr_review_input.py`, `seal_holdout.py`, the workflows)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P4-A | 1 | `scripts/daily_paper_run.py:142-143` | Equity is `min(account equity, 2000)` on every run, so the target is always $2,000 of exposure. A gain is sold back to $2,000 and a loss is topped up from the rest of the $100,000. Buy-and-hold becomes a fixed-dollar rebalance that sends an order on most days (6 of 7 days on a hand-made price path in the re-test). The simulator lets the $2,000 compound and trades only when targets change. ADR-0024 says the paper runner "caps buying power at $2,000", which is what the code does; whether a cap or a compounding stake was meant is not written. So this is an unwritten design point that makes paper differ from the simulator, not a breach of the ADR. | confirmed | O; re-tested (RF) | Every paper run; orders are on (`PAPER_RUN_ACTIVE` is true since 2026-12-06). | Paper trades a different strategy from the one simulated and scored, and the gap report compares the two. A holding worth $2,189 is cut by 1.81 shares ($199). Losses never stay lost, so with S5-A no loss limit can fire. | `p4-opus/t2_wrong_orders.py` (D, E), `p4-opus/t6_daily_stop.py`, `refute/P4-A/t.py` | new (ADR-0024 says "caps buying power at $2,000"; whether gains and losses carry is not written) | 75 |
| P4-B | 2 | `scripts/daily_paper_run.py:143`; `engine/strategies.py:306-309` | Prices are passed for the rule's symbol only. Any other symbol the account holds (the old symbol after a rule change, or any stray position) gives "no price for X", exit 2, on every run. | confirmed | S, O | The paper run, from the first change of the rule's symbol. | The paper run stops trading until a person sells the old holding. Loud. | `p4-opus/t2_wrong_orders.py` (C), `p4-sonnet/t1.py` (T1) | known in part: `plan/20-crypto-forward-sim.md` "Later (not built by this spec)" (`weights_to_orders` raises on a held symbol with no price, for a mixed sleeve); a change of the rule's symbol is not named | 85 |
| P4-C | 2 | `scripts/alerts.py:70-86`; `scripts/daily_paper_run.py:132` | An order that is accepted and later rejected, expired or cancelled leaves only an `order_final` note. The alert job reads refusals and reconcile records, not notes. | confirmed | O | Every paper run. | A day with no trade raises no alert. | `p4-opus/t3_alerts.py` (F) | new | 80 |
| P4-D | 2 | `scripts/pr_hold.py:14-20`; `.claude/skills/pr-review/SKILL.md:34-40` | The hold rule answers `auto` for `config/limits.yaml`, `CHARTER.md`, `docs/adr/*`, `paper-run.yml`, `config/paper_rules.yaml`, `.claude/settings.json`, `engine/governor.py` and deleting `config/STOP`. The review's automatic-fail list names limits and accepted ADRs, not the charter, the workflows or the stop flag. P1 Sonnet found the same for an idea pull request. | confirmed | S, O | Every pull request reviewed on the PC. | Such a change merges when `tests` and the review pass, with no owner read. | `p4-sonnet/t4.py` | known in part: ADR-0033 (hold is plot only, chosen with "plot, ADRs and workflows" as the alternative); `docs/specs/pr-hold.md` "Not covered". That the automatic-fail list leaves out the charter, workflows and stop flag is not named | 80 |
| P4-E | 2 | `.github/workflows/paper-run.yml:73`, `:87`, `:146`; `.github/workflows/daily-sim.yml:49`, `:111` | `git ls-remote --exit-code` returns 2 for "no branch" and 128 for a failure. The steps read any non-zero as "no branch". On a failure the paper run starts a new, empty ledger, trades the rules on `main`, and exits 0; the daily simulation scores `main`'s rules. P3 Opus found the daily-sim case. | confirmed | S, O | Every paper run and daily simulation. Needs a git server error. | The wrong rule is traded, and the repeat-order guard sees no orders. | `p4-opus/t7_ls_remote.sh`, `p3-opus/t8_workflow_git.sh` (B) | new | 75 |
| P4-F | 2 | `.github/workflows/paper-run.yml:121-122`, `:170-171` | The alert job needs only the run job and fires on its failure. A failed `persist-ledger` job, and a cancelled or timed-out run, raise no alert. | confirmed by reading | S, O | Every paper run. | A lost ledger update goes unseen. Related to S5-F. | `p4-opus/t3_alerts.py`, `p4-sonnet/t9.py` | known in part: `docs/specs/alerts.md` "Not covered" (a failure inside `persist-ledger`); a cancelled run is not named | 75 |
| P4-G | 2 | `scripts/daily_paper_run.py:158-160`; `engine/alpaca_adapter.py:254-260` | The order record is written before the send. After a send error a retry the same UTC day is refused. A scheduled run that starts after 00:00 UTC blocks the next evening's run, which falls on the same UTC date. | confirmed | S | Every paper run. GitHub cron can start late. | A missed session. Conservative. The reverse of S5-C. | `p4-sonnet/t8.py` | new (20.4 counts by the ET date, which ends the midnight path; the refused retry stays) | 75 |
| P4-H | 2 | `.github/workflows/paper-run.yml:180-181` | The alert job's ledger download is `continue-on-error`. A successful run whose artifact is missing reads as "nothing to report", and its refusals are dropped. | confirmed | S | Every paper run. | Refusals not alerted. | `p4-sonnet/t9.py` | new | 70 |
| P4-I | 2 | `.github/workflows/heartbeat.yml:46-56` | The heartbeat takes any last ledger record as a run, a refusal included. With the weekly check and an 8-day limit, a dead paper run is flagged 9 to 14 days late. | confirmed by reading | S | The weekly heartbeat. | Late notice. | none | known in part: `docs/experiments/analysis-loop-tightening-2026-12-08.md` "Loop 2: Gaps" (weekly, 8-day limit); that a refusal counts as a run is not named | 60 |
| P4-J | 2 | ADR-0033 point 4; `.claude/skills/pr-review/SKILL.md` step 6 | Auto-merge is switched on after a review of one commit. Until `claude-review` is a required check, a later, unreviewed commit merges on `tests` alone. | plausible | O | Every pull request. `claude-review` was on 2 of 108 (the tightening file). | Unreviewed code reaches `main`. | none | covered by 10.3 | 60 |
| P4-K | 3 | `engine/safety.py:28-42`; `.github/workflows/paper-run.yml:141-166` | The halt and permanent-stop latches are files beside the ledger. The persist job commits only `ledger.jsonl`, and `Safety` does not read its own latch note back. The next CI run has no latch. The ledger's `.head` file is lost the same way. | confirmed | S, O | No: with S5-A the latches cannot be set on paper today. | Once S5-A is fixed, a halt lasts one run. | `p4-opus/t4_latch_ci.py`, `p4-sonnet/t10.py` | known in part: `plan/AUDIT.md` "How you clear a latched halt or permanent stop" (the latch file is on the PC); that a CI runner loses it is not named | 85 |
| P4-L | 3 | `scripts/alerts.py:40-52` | The scrub catches digit runs of 7 or more, not account numbers with letters such as `PA3ABCD12345`, and leaves a trailing `==`. | confirmed | S | Alert issue bodies. No known refusal text carries an account number. | An account number could reach a public issue. | `p4-sonnet/t3.py` | new | 70 |
| P4-M | 4 | `docs/specs/daily-run.md:20-22`; `scripts/alerts.py:101-108` | The spec says the run is dispatch only with no failure notice; both are out of date. A scheduled and a manual run with the same failure get different alert keys, so two issues. | confirmed | O | Docs and alert issues. | None on a result. | `p4-opus/t3_alerts.py` | new | 90 |
| P4-N | 4 | `scripts/pr_review_input.py:72`, `:153` | Error text quotes the pull request's file names, newlines included, on stderr, which the reviewing model reads. The answer stays `hold`. | confirmed | S | The review on the PC. | A file name can put text before the model. The skill treats it as data. | `p4-sonnet/t5.py` | new | 70 |
| P4-O | 4 | `.github/workflows/pr-resolve.yml:154-171`; `scripts/pr/resolve.mjs:122-123` | The fence check fetches the branch once and the resolver fetches it again. The land job fences a second time. | plausible | O | Loop branches only. | None found: the land job checks again. | none | known: `docs/specs/loop-fence.md` "Not covered" (a push after the land job ran; `pr-resolve.yml` checks again) | 40 |

### P5 research runners, fetch, dashboard (`run_backtest.py`, `run_grid.py`, `fetch_bars.py`, `fetch_option_bars.py`, `crosscheck_gap.py`, `build_dashboard.py`, `analyze_checkin.py`, `verify-data.yml`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P5-A | 1 | `scripts/build_dashboard.py:36-42`, `:72-77`; `docs/checkins/template/dashboard.html` | A dashboard row is keyed by symbol, strategy letter and months or weeks. It drops `vol_target`, `tsmom`, `regime` and the limit dials. A vol-target buy-and-hold is labelled "buy and hold", tsmom 12 is "the monthly 12 rule", and two rows with one key collide: the page keeps the last while the headline ranks all. In the proof `passes()` is true for "QQQ with the monthly 12 rule" and false for another row with the same label. | confirmed | S, O; re-tested (RF) | Check-in builds only: no workflow runs the builder, and the `checkin-dashboard` skill runs it when a check-in page is asked for; no such build is scheduled. What decides tier 1: the page is where the owner reads the gate per setting. Stored results already collide: `results/grid-0016.json` and `grid-0022.json` each hold QQQ buy-and-hold with and without `vol_target` and weekly 26 with and without it; in 0016 the plain hold fails (`dd_ratio` 1.519) and the vol-target row passes, and the page would show one of them labelled "buy and hold". 0014 has no collision but is mislabelled. A regime row is labelled "the monthly None rule", against `docs/specs/grid.md:18`. The built check-in 2 page is not affected. | The headline can name a setting the page does not show, or credit a pass to the wrong rule. | `p5-opus/t3_dash.py`, `p5-sonnet/t5_dash.py`, `p5-sonnet/t5b.js`, `refute/P5-A/t.py` | new | 85 |
| P5-B | 2 | `scripts/build_dashboard.py:43-46`, `:79-84` | The dashboard's gate is worked out on rounded figures. `dd_ratio` 0.750033 rounds to 0.75 and passes. In the proof one row passes on the page and fails in the stored `gate_pass`. | confirmed | S, O | Check-in builds. | A pass mark at the boundary that the grid did not give. | `p5-opus/t3_dash.py`, `p5-sonnet/t5_dash.py` | new | 85 |
| P5-C | 2 | `scripts/run_backtest.py`; `scripts/run_grid.py:46`, `:78-80`; `scripts/loop_decision.py:178-181` | `run_backtest.py` writes no registry line, and `run_grid.py` writes one only with `--trials`. With `--trials`, `loop_decision.py` does not read K. So a backtest the loop runs in step 6 is never counted unless its output lands in `results/` on `main`. | confirmed | O | The daily loop's attempt count. What decides tier 2: N is about 170, and the tightening file measured that 39 to 1,000 trials moves the bar by 0.25 of Sharpe. | N too low by the loop's own backtests; the effect on the bar is small. | `p5-opus/t8_k_ignored.py`, `p5-sonnet/t2_grid.py` (J) | known in part: `docs/specs/loop-log.md` "Weaknesses" (the count is only as good as the record); that step 6's backtests never reach the registry is not named | 75 |
| P5-D | 2 | `scripts/build_dashboard.py:87-88` | The dashboard's after-tax return taxes realised profit only. The grid taxes realised profit plus cash interest: 27.84% against 28.80% in the proof. | confirmed | S | Check-in builds with a cash rate (2026-12-06a and b). | About one point; can flip "beat SPY after tax". After-tax is reported only (ADR-0025). | `p5-sonnet/t5_dash.py` | new | 70 |
| P5-E | 3 | `scripts/analyze_checkin.py:166-168`, `:230` | The leave-one-year-out gate tests return and drawdown, not the CVaR limb of ADR-0035: a year passes that the full gate fails. N is the number 143, written in. Related to S3-C. | confirmed | S, O | No skill or workflow calls it. | A robustness table that overstates passes. | `p5-opus/t4_analyze.py`, `p5-sonnet/t7_analyze.py` | new | 90 |
| P5-F | 3 | `.github/workflows/verify-data.yml:58-61` | The verified file stops at 2024-12-02 and the fetch runs to yesterday. The comparison always finds rows "only in fetched" and exits 1. | confirmed | S, O | Manual dispatch only. | The data check can no longer pass. | `p5-opus/t9_verify.py` | new | 90 |
| P5-G | 3 | `scripts/crosscheck_gap.py:126-129` | A gap is compared with `>` on floats, so a gap equal to the limit blocks in 37 to 241 of the cases tried. The spec says a gap equal to the limit passes. Our window and capital are never compared with QuantConnect's. | confirmed | S, O | Owner-run cross-checks. | A wrong block, or a pass on two different windows. | `p5-opus/t6_cross.py`, `p5-sonnet/t6_cross.py` | new (`docs/specs/quantconnect-crosscheck.md` says equal passes and the port runs the same window) | 85 |
| P5-H | 3 | `scripts/run_grid.py:77-80` | The result file is written before the registry lines. If the append fails, the file exists with no lines, and a rerun is refused because the file exists. | confirmed | S | Needs a bad registry file. | One grid never counted. | `p5-sonnet/t2_grid.py` (I) | new | 70 |
| P5-I | 3 | `engine/grid.py:300-303`; `scripts/run_backtest.py:125`; `engine/fetch.py:210-230` | The tuning loaders never read the adjustment in `.meta.json`, so raw and adjusted files can be mixed in one run. The fetch comparison also passes an `all` file against a `raw` one. Related to S6-H. | plausible | O | No such mix is known. | A wrong backtest on mixed files. | `p5-opus/t5_fetch.py` (5) | known in part: `docs/specs/data-clock-gate.md` "Not covered" (the source must say how prices are adjusted); that no loader reads it is not named | 50 |
| P5-J | 4 | `scripts/build_dashboard.py:44`, `:110-117` | A `dd_ratio` of null ends the build in a TypeError. The status regex misses a different letter case or bold text, so statuses read "unknown". The builder accepts a row that ends inside the holdout. | confirmed | S, O | Check-in builds. | A crash or a wrong status word. CI's holdout guard catches the row. | `p5-opus/t3_dash.py`, `p5-sonnet/t5_dash.py` | new | 60 |

### Seen again from the scripts side

Findings that are the same defect as an existing row. They get no new row. Where the new evidence changes a row, the row above is edited and this table says so.

| Existing id | Reviewer | What is new | Row edited |
|---|---|---|---|
| S5-C | P4 Opus, P4 Sonnet | A second path with no manual step: the schedule runs Monday to Friday with no market calendar, so the run on a weekday market holiday (2026-12-25, 2027-01-01) sends the previous evening's order again. P4 Sonnet adds that the workflow never passes `--cancel-stale`. Chunk 20.4 counts orders by the ET date, which ends the after-midnight path and not the holiday one. | Reach, Proof and Plan edited |
| S5-A | P4 Opus, P4 Sonnet | A $1,000 day loss (50% of the slice) and a 60% slice drawdown send more buys (account drawdown 1.2%). With P4-A the slice is topped up after every loss. | no |
| S1-H | P4 Sonnet | The size, for one month-end and a month-end rule such as `TrendSMA`: on 2026-11-30 the paper target was 0% where the simulator's was 100%, for one session. The rule in force does not read the month-end flag (RF). Chunk 20.4 keeps the flags' answers as they are. | Effect, Proof and Plan edited |
| S4-K | P4 Opus, P4 Sonnet | Now run: a crash after the sealed append and a rerun doubles the sealed rows; `--rev` twice doubles them; a crash before the meta update leaves the split unrecorded and the rerun says "0 rows sealed"; an empty folder is exit 0. | Verdict plausible to confirmed, Defect, Proof, Conf 60 to 90 |
| S3-F | P1 Opus, P2 Sonnet, P2 Opus | Measured. With alike rules N hardly matters (DSR 0.991 at N 10, 0.980 at N 3,000); with four unlike rules added it falls to 0.000. The direction is not always "too high": see P2-A. | Verdict, Effect, Proof, Conf 60 to 80 |
| S3-A | P1 Opus, P2 Sonnet | Shown end to end through `loop_decision.py` (DSR 1.0 at N 10,000 with alike rules) and through the scorecard (0.742 at N 10,000). | Proof added |
| S5-F | P4 Opus, P4 Sonnet | The job conditions read from the workflow file: `persist-ledger` has no `always()`, so it is skipped when the run fails. | Verdict plausible to confirmed by reading, Proof, Conf 65 to 80 |
| S4-D | P5 Opus, P5 Sonnet | A second caller: `run_grid.py --trials` reruns with 50 times the costs, another capital, other limits or a moved tuning end add 0 lines. | Reach and Proof edited |
| S4-E | P5 Opus, P5 Sonnet | Rerun through `run_backtest.py`: 6 and 10 months register as one rule. Still nil today. | no |
| S4-H | P2 Sonnet, P2 Opus | Rerun through the scorecard: two identical rules stay 2 effective when the first line is from day 5. | no |
| S6-K | P5 Opus, P5 Sonnet | Two more proofs: a 10-session hole, a short file and a high below the low are stored with exit 0. | Proof edited, Conf 85 to 90 |
| S6-I | P5 Opus, P5 Sonnet | Today's forming bar and a bar outside the range asked for are stored. | no |
| S6-A | P3 Opus, P3 Sonnet | Rerun: with `--now` a decision for a session that has opened is written, and `load_dir` accepts it. A session two weeks ahead is accepted (P3-J). | no |
| S6-B | P3 Opus, P3 Sonnet | A related path with legal files: P3-H. | no |
| S5-D | P4 Sonnet | So the reconcile-mismatch alert can never fire. | no |
| S4-L | P1 Sonnet | Rerun through `paper_rules.check`. | no |

## SIM: the evidence bar as coded, simulated

Two independent simulations (one Opus, one Sonnet) of the six limbs of ADR-0036 as `scripts/loop_decision.py` codes them. Synthetic returns only: no bar, no registry and no forward file of the project was read.

- **What was simulated.** Daily returns at 15% a year volatility, curves from $2,000. Series 0 is the rule in force and also the never-change shadow; K candidates beside it. Each candidate has a constant true Sharpe. The loop is taken to change the rule on the first session on which any candidate passes all six limbs, checked every session. Only the first change is simulated.
- **Checked against the real code.** Each run's fast numpy copy of `evidence()` was compared with the real `evidence()` on synthetic paths, session by session. Opus: 20,442 checks, 0 mismatches, DSR equal to 4 places (`validate.json`: normal, t, GARCH; K of 1 to 5; N of 2 to 168). Sonnet: 22,241 points, 0 disagreements, first passing session equal on 116 of 116 whole paths, largest gap between `dsr_of` and its own formula 0.
- **Seeds and paths.** Opus: 2,000 paths a cell, one seed a cell (1001 to 1024 with no edge, 2001 to 2024 for power, 3001 to 3060 for the K=1 sweep and 3501 to 3524 for the K=5 sweep, each sweep cell used for both values of N, 4001 to 4016 for robustness), listed in its `results.json`. Sonnet: 4,000 paths a cell, `default_rng([20261208, cell, chunk])`. The standard error of a 10% rate is about 0.7 points (Opus) and 0.5 points (Sonnet).
- **N.** "N as coded" is the N the code works out with an empty trial registry and an empty results folder: one registry line for each rule in the forward file, K+1. `loop_decision.main` gave an attempt count of 6 for K=5 (Opus, `edge_inputs.py`). "N=168" is a registry of 168 lines, about its size today (P5-C).
- **Correlation.** For K=1 both runs set the correlation of the candidate with the rule in force. For K over 1 they differ: Opus correlates each candidate with the rule in force (the candidates then correlate at its square with each other); Sonnet sets every pair at the same correlation. Every gap of more than 5 points between the runs is in a K=5 or K=20 row at correlation 0.5, where this set-up differs.
- **Horizons.** 500 sessions with no edge; 2,520 (Opus) and 2,000 (Sonnet) sessions for power. No change can happen before session 60 (limb 1) or 20 (limbs 2 and 3); by 20 sessions every rate below is 0.

Each cell below is "Opus / Sonnet", in percent. Where the condensed notes and the JSON disagree, the JSON was used, and the text says so.

**Table 1. Share of paths with a rule change by 60, 120, 250 and 500 sessions, with no true edge.** Every rule, the rule in force included, has the same true yearly Sharpe ("Shared Sharpe"). K is the number of candidates; "Corr." the correlation as set above.

| Shared Sharpe | K | Corr. | N as coded, by 60 | by 120 | by 250 | by 500 | N=168, by 60 | by 120 | by 250 | by 500 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0 | 0.6 / 1.2 | 2.9 / 3.9 | 4.5 / 5.8 | 6.2 / 7.8 | 0.0 / 0.1 | 0.3 / 0.8 | 0.8 / 1.2 | 1.3 / 1.7 |
| 0 | 1 | 0.5 | 1.9 / 2.1 | 6.8 / 6.8 | 10.5 / 10.1 | 13.7 / 12.8 | 0.2 / 0.2 | 1.7 / 1.7 | 3.4 / 3.0 | 4.8 / 4.4 |
| 0 | 1 | 0.9 | 2.1 / 2.4 | 8.0 / 8.8 | 12.4 / 13.1 | 16.1 / 16.7 | 0.8 / 0.8 | 4.8 / 4.6 | 7.0 / 7.6 | 9.2 / 10.1 |
| 0 | 1 | 0.99 | 2.3 / 2.5 | 8.3 / 9.2 | 13.5 / 13.4 | 17.5 / 17.1 | 1.5 / 1.9 | 6.7 / 7.2 | 10.8 / 10.7 | 14.5 / 13.9 |
| 0 | 5 | 0 | 0.1 / 0.1 | 0.6 / 0.5 | 0.8 / 0.8 | 1.1 / 0.9 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |
| 0 | 5 | 0.5 | 0.7 / 2.0 | 3.3 / 6.3 | 4.6 / 9.4 | 6.8 / 12.6 | 0.0 / 0.1 | 0.1 / 0.4 | 0.1 / 0.6 | 0.1 / 0.9 |
| 0 | 5 | 0.9 | 4.5 / 3.5 | 12.5 / 10.1 | 17.8 / 15.6 | 20.8 / 20.7 | 1.2 / 1.1 | 3.5 / 4.2 | 5.5 / 7.6 | 8.0 / 10.0 |
| 0 | 5 | 0.99 | 5.0 / 4.1 | 14.1 / 12.2 | 19.6 / 17.8 | 24.1 / 21.9 | 3.5 / 2.9 | 10.9 / 9.4 | 15.2 / 14.1 | 19.1 / 18.1 |
| 0 | 20 | 0 | 0.1 / 0.1 | 0.4 / 0.5 | 1.0 / 1.2 | 1.1 / 1.3 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 |
| 0 | 20 | 0.5 | 0.8 / 1.7 | 2.9 / 6.3 | 4.5 / 9.8 | 6.2 / 12.6 | 0.1 / 0.1 | 0.1 / 1.1 | 0.2 / 1.8 | 0.4 / 2.5 |
| 0 | 20 | 0.9 | 4.5 / 3.9 | 10.8 / 10.8 | 16.6 / 17.1 | 21.9 / 21.6 | 1.9 / 2.3 | 5.7 / 6.7 | 8.5 / 11.0 | 11.6 / 14.3 |
| 0 | 20 | 0.99 | 5.5 / 4.7 | 13.5 / 12.4 | 19.2 / 17.5 | 24.4 / 22.4 | 4.1 / 4.0 | 11.1 / 10.8 | 16.1 / 15.8 | 21.0 / 20.2 |
| 0.7 | 1 | 0 | 2.5 / 2.6 | 10.1 / 10.9 | 20.2 / 19.4 | 31.8 / 31.9 | 0.1 / 0.2 | 1.9 / 2.1 | 6.2 / 5.0 | 12.3 / 11.3 |
| 0.7 | 1 | 0.5 | 3.8 / 3.5 | 13.1 / 13.1 | 22.7 / 23.4 | 34.9 / 35.0 | 0.5 / 0.4 | 5.1 / 4.7 | 10.5 / 10.8 | 18.4 / 18.9 |
| 0.7 | 1 | 0.9 | 5.4 / 5.1 | 17.3 / 15.6 | 26.6 / 26.4 | 39.1 / 37.7 | 2.1 / 2.1 | 10.0 / 8.9 | 17.3 / 16.9 | 27.5 / 26.9 |
| 0.7 | 1 | 0.99 | 4.9 / 4.7 | 15.9 / 16.2 | 27.6 / 27.7 | 37.6 / 39.6 | 4.0 / 3.5 | 13.3 / 13.8 | 23.5 / 23.8 | 33.7 / 35.3 |
| 0.7 | 5 | 0 | 0.8 / 0.4 | 4.0 / 3.6 | 9.4 / 9.8 | 21.2 / 22.4 | 0.0 / 0.0 | 0.0 / 0.0 | 0.0 / 0.0 | 0.1 / 0.1 |
| 0.7 | 5 | 0.5 | 2.5 / 4.1 | 10.6 / 15.3 | 20.6 / 26.8 | 36.4 / 40.7 | 0.0 / 0.3 | 0.3 / 1.5 | 1.0 / 4.0 | 2.9 / 8.6 |
| 0.7 | 5 | 0.9 | 7.7 / 6.7 | 23.4 / 21.3 | 36.2 / 34.6 | 50.0 / 47.3 | 1.9 / 2.8 | 8.7 / 11.3 | 16.0 / 19.9 | 26.1 / 29.8 |
| 0.7 | 5 | 0.99 | 7.9 / 7.9 | 25.1 / 23.4 | 37.4 / 36.1 | 51.9 / 49.6 | 5.6 / 5.9 | 19.8 / 19.4 | 30.9 / 30.8 | 44.8 / 43.8 |
| 0.7 | 20 | 0 | 0.5 / 0.7 | 4.0 / 3.7 | 9.8 / 9.2 | 23.1 / 22.9 | 0.0 / 0.0 | 0.0 / 0.1 | 0.1 / 0.1 | 0.7 / 0.4 |
| 0.7 | 20 | 0.5 | 2.7 / 4.0 | 9.8 / 15.4 | 20.8 / 28.4 | 36.8 / 44.0 | 0.1 / 1.0 | 0.7 / 4.2 | 2.3 / 9.2 | 5.8 / 17.8 |
| 0.7 | 20 | 0.9 | 8.4 / 7.8 | 22.1 / 22.6 | 35.2 / 36.2 | 50.3 / 50.3 | 3.5 / 4.6 | 13.0 / 14.9 | 22.2 / 26.3 | 34.8 / 38.8 |
| 0.7 | 20 | 0.99 | 7.7 / 8.8 | 23.2 / 23.4 | 36.0 / 36.4 | 50.9 / 50.3 | 6.7 / 7.4 | 20.0 / 20.9 | 32.4 / 33.3 | 45.8 / 46.9 |

With no edge anywhere, a change is still logged by 500 sessions in from about 1% (uncorrelated, K = 5 or 20) up to 24% of paths when the rules have a Sharpe of 0, and in 21 to 52% when they share a Sharpe of 0.7. The rate rises with correlation and with the shared Sharpe, and is still rising at 500 sessions. N=168 brings it near 0 only for uncorrelated rules.

**Table 2. Power: share of paths in which the candidate with an edge passes, by 60, 250 and 500 sessions, and the sessions until half and 80% of paths have passed.** K=1 unless stated. "Over" means not reached within the horizon (2,520 sessions Opus, 2,000 Sonnet). "-" means the run did not have the cell.

| Candidate vs rule in force (true yearly Sharpe) | K | Corr. | N | By 60 / 250 / 500, Opus | By 60 / 250 / 500, Sonnet | Sessions to 50%, O / S | Sessions to 80%, O / S |
|---|---|---|---|---|---|---|---|
| 0.5 vs 0 | 1 | 0.5 | as coded (2) | 3.8 / 17.4 / 24.7 | 3.0 / 18.3 / 26.1 | 2,367 / over | over / over |
| 0.5 vs 0 | 1 | 0.5 | 168 | 0.4 / 5.1 / 7.4 | 0.3 / 4.9 / 7.8 | over / over | over / over |
| 1.0 vs 0 | 1 | 0.5 | as coded (2) | 5.7 / 27.5 / 41.5 | 5.1 / 27.3 / 40.4 | 724 / 742 | 2,247 / over |
| 1.0 vs 0 | 1 | 0.5 | 168 | 0.6 / 6.7 / 10.0 | 0.5 / 6.9 / 10.0 | over / over | over / over |
| 0.5 vs 0.7 (a worse candidate) | 1 | 0.5 | as coded (2) | 2.8 / 19.9 / 28.2 | 3.8 / 18.9 / 27.5 | 1,962 / over | over / over |
| 0.5 vs 0.7 (a worse candidate) | 1 | 0.5 | 168 | 0.2 / 8.5 / 14.9 | 0.5 / 8.5 / 14.9 | over / over | over / over |
| 1.0 vs 0.7 | 1 | 0.5 | as coded (2) | 4.8 / 31.0 / 47.8 | 5.9 / 33.1 / 49.1 | 547 / 517 | 1,480 / 1,418 |
| 1.0 vs 0.7 | 1 | 0.5 | 168 | 0.6 / 13.5 / 24.0 | 1.0 / 14.0 / 24.2 | 1,474 / 1,463 | over / over |
| 1.0 vs 0.7 | 1 | 0.9 | as coded (2) | 6.2 / 37.8 / 55.3 | 7.2 / 38.4 / 54.9 | 415 / 422 | 1,158 / 1,221 |
| 1.0 vs 0.7, four candidates at 0.7 beside it | 5 | 0.5 | as coded (6) | 0.5 / 9.0 / 18.0 | - | 1,345 / - | over / - |
| 1.0 vs 0.7, four candidates at 0.7 beside it | 5 | 0.5 | 168 | 0.0 / 0.1 / 0.9 | - | over / - | over / - |
| 1.0 vs 0.7, four candidates at 0.7 beside it | 5 | 0.9 | as coded (6) | 3.3 / 24.9 / 38.5 | - | 707 / - | 1,696 / - |
| 1.0 vs 0.7, six candidates at 0.7 beside it | 7 | 0.5 | as coded (8) | - | 1.1 / 11.1 / 21.4 | - | over / over (Sonnet's horizon 1,000) |
| 1.0 vs 0.7, six candidates at 0.7 beside it | 7 | 0.5 | 168 | - | 0.1 / 1.7 / 3.9 | - | over / over (Sonnet's horizon 1,000) |

A worse candidate (0.5 against a rule in force at 0.7) passes by 250 sessions in 19.9% / 18.9% of paths. A clone of the rule in force passes by then in 22.7% / 23.4% (Table 1, shared Sharpe 0.7, K=1, correlation 0.5): the worse rule is adopted 0.83 to 0.88 times as often as the clone. In the 8-rule file (Sonnet), some no-edge candidate passes by 250 sessions in 24.4% of paths, against 11.1% for the edge candidate. The notes say no-edge candidates make at least 52% of first-year passes "in each row"; the JSON does not support that for the rows with an edge of 2.0 against a rule at 0 (6.1% no-edge against 20.8% edge by 250).

**Table 3. Smallest true yearly Sharpe advantage that passes within 252 sessions in 80% of paths.** Linear between grid points (Opus 0.5 to 6.0, Sonnet 0.5 to 5.0). At N=168 no advantage on the grid gets there; the cell gives the highest pass rate seen on the grid.

| Rule in force (true Sharpe) | K | Corr. | N as coded, Opus / Sonnet | N=168, highest pass rate within 252 sessions, Opus / Sonnet |
|---|---|---|---|---|
| 0 | 1 | 0 | 3.2 / - | none: 7.9% / - |
| 0 | 1 | 0.5 | 3.2 / 3.2 | none: 9.3% / 7.8% |
| 0 | 1 | 0.9 | 3.2 / - | none: 10.4% / - |
| 0.7 | 1 | 0 | 2.2 / - | none: 19.0% / - |
| 0.7 | 1 | 0.5 | 2.1 / 2.1 | none: 18.4% / 18.3% |
| 0.7 | 1 | 0.9 | 2.1 / - | none: 24.3% / - |
| 0 | 5 | 0.5 | 4.9 / - | none: 0.4% / - |
| 0 | 5 | 0.9 | 4.6 / - | none: 8.1% / - |
| 0.7 | 5 | 0.5 | 3.5 / - | none: 2.7% / - |
| 0.7 | 5 | 0.9 | 3.1 / - | none: 18.3% / - |

The notes give 3.5 and 2.5 for Opus's K=1 figures; those are the next grid points at or above 80%, and the interpolated figures above are from the JSON. At N=168 the pass rate peaks at an advantage of 0.5 to 4 and then falls as the edge grows, because the challenger's own Sharpe widens the spread it is deflated against (P2-A). The best Sharpe measured in this repo is 1.09 (`analysis-loop-tightening-2026-12-08.md`, "The update step cannot fire").

**Robustness.** Opus reran the worst no-edge cell (shared Sharpe 0.7, K=5, correlation 0.99, N as coded) with t tails (4 df), GARCH(1,1) and AR(1) returns: 51.4% by 500 sessions on normal returns (a new seed) became 53.5%, 54.6% and 55.7%. Sonnet's worst cell (0.7, K=20, correlation 0.9, N as coded) went from 50.4% to 57.0% (t, 3 df), 53.4% (t, 4 df), 51.7% (GARCH) and 54.1% (AR(1)).
The best power cell (1.0 against 0.7, K=1, correlation 0.9, N as coded) reached half its paths in 359 to 404 sessions across Opus's four kinds of returns and 342 to 422 across Sonnet's five (Table 2: 415 and 422). The cells that were 0 stayed 0.
Fat tails raise the false-change rate by up to 7 points; nothing changes the order of the cells or any row below.

**Commands.** From the repo root, with `PYTHONPATH` set to it. Outputs go to `$SIM_OUT`, else the system temp folder; `SIM_PATHS` sets the paths per cell (lower it for a quick check). Paths below are under `analysis-engine-audit-2026-12-08/proofs/`.

- The two checks against the real `evidence()` are in `run_all.sh`: `sim-opus/validate.py` (about 17 seconds) and `sim-sonnet/validate_real.py` (about 12 seconds).
- Table 1: `python .../sim-opus/sim.py null` (239 seconds at 2,000 paths); `python .../sim-sonnet/run_table1.py`.
- Table 2: `python .../sim-opus/sim.py power` (486 seconds); `python .../sim-sonnet/run_table2.py` and `run_table2b.py`.
- Table 3: `python .../sim-opus/sim.py sweep` (65 seconds) and `sim.py sweep5`; Sonnet's figures come from `run_table2.py`, summed up by `build_results.py`.
- Robustness: `sim-opus/robust.py` after `sim.py null` and `sim.py power`; `sim-sonnet/run_table3.py` after `run_table1.py` and `run_table2.py`.
- Edge inputs through the real `evidence()` and `main()`: `sim-opus/edge_inputs.py`, `sim-sonnet/edge_inputs.py`, `sim-sonnet/defect_checks.py`, `sim-opus/defect_fragile_none.py`. `sim-opus/summarize.py` and `sim-sonnet/build_results.py` rebuild each `results.json`.

Each of these ran from another folder with `PYTHONPATH` set (the long ones at 40 or 250 paths a cell) before this section was written.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| SIM-A | 1 | `scripts/loop_decision.py:151-231` (the six limbs; all must pass, `:231`) | With no true edge in any rule, the bar as coded logs a change in a large share of paths, and the share keeps rising with time. Every rule at true Sharpe 0: up to 20% of paths by 250 sessions and 24% by 500 at N as coded, and 14 to 21% by 500 at N=168 when the rules are highly correlated. Every rule at Sharpe 0.7: up to 37% by 250 and 52% by 500 at N as coded, and up to 47% by 500 at N=168. Low only for uncorrelated rules at N=168. Re-test (RF), a third run through the real `evidence()`: 18.8% by 500 for Sharpe 0 (K=1, correlation 0.9, N as coded) and 12.4% at N=168; 0.5% at N=168 for K=5 at correlation 0.5; 32.6% for a Sharpe 0.7 clone (K=1, correlation 0.5) and 18.8% at N=168. The loop passes the registry's N (about 168 today, and growing), so the N=168 figures are the ones that apply. The bar runs only when a change has been proposed, so every rate here is an upper bound set by how often one is. A change between clones costs churn, not expected return. | confirmed by simulation; three runs, each through or checked against the real `evidence()` | S, O (simulation) | The evidence bar, on every daily loop run. No change can pass before about March 2027 (limb 1; P1-B). What decides tier 1: it is what is counted as evidence for a rule change. | ADR-0036 was adopted because the old pick-the-best step passed 19 to 30% of no-edge runs. The bar as coded reaches that range, and more, for correlated rules. Causes: SIM-C, SIM-D, S3-A, P2-A. | `sim-opus/sim.py null`, `sim-sonnet/run_table1.py` (Table 1) | new (ADR-0036 "Evidence" measured the old step, not the bar. The open plot, spec 21, not on main, would measure limb 4 alone with limbs 1 to 3 and calls its rates upper bounds on the full bar's) | 85 |
| SIM-B | 1 | `scripts/loop_decision.py:151-231`; `engine/overfit.py:60-76` | A real edge is adopted rarely and late, and a worse rule about as often as a clone. A candidate at Sharpe 1.0 against a rule in force at 0.7 (K=1, correlation 0.5) passes by 250 sessions in 31 to 33% of paths at N as coded and 14% at N=168; half the paths need 517 to 547 sessions (about 1,470 at N=168). Beside four no-edge candidates the edge passes by 250 sessions in 9% (N as coded) and 0.1% (N=168). A worse candidate (0.5 against 0.7) passes in 19 to 20%, 0.83 to 0.88 times as often as a clone. Detecting an edge within a year at 80% power takes a Sharpe advantage of about 2.1 over a rule at 0.7 and 3.2 over a rule at 0 (K=1, N as coded); at N=168 no advantage up to 5 or 6 does. Re-test (RF): better 31.4%, clone 24.2%, worse 18.6% by 250 sessions (N as coded), and 12.0% for the better rule at N=168; worse over clone 0.77, give or take 0.09. The power sweep was not re-tested. | confirmed by simulation | S, O (simulation) | As SIM-A. | The bar cannot tell a better rule from a worse one within a year, and at today's N it blocks real edges for years. ADR-0036's "What would change this" names "the bar blocking every challenger for a long time". | `sim-opus/sim.py power`, `sim.py sweep`, `sim.py sweep5`; `sim-sonnet/run_table2.py`, `run_table2b.py` (Tables 2 and 3) | known in part: `docs/experiments/analysis-loop-tightening-2026-12-08.md` "The update step cannot fire" (the Sharpe needed at N=168); the open plot, spec 21, not on main, would measure the power of limb 4 beside a paired test. That a worse rule passes about as often as a clone, and that at N=168 power falls as the edge grows, are not named | 80 |
| SIM-C | 1 | `scripts/loop_decision.py:192-206` (limb 4), `:207-223` (limb 5); `scripts/forward_sim.py:85-87` | The luck limb tests the challenger's own Sharpe against a bar, not its lead over the rule in force. The rule in force's returns are passed to limb 4, but only as one of the rules in the spread of Sharpes (`:199-202`; `engine/overfit.py:60-76`), not as a lead to be beaten: changing only its returns moved the challenger's limb 4 value (0.33, 0.59, 0.17 in a rerun). The only limb that compares the two is a strict beat of the never-change shadow on total return, with no test. The shadow is the fixed day-one rule (QQQ hold, vol target 15%), so after a first change a second challenger is never compared with the rule actually in force. A clone of a rule with a good Sharpe passes on luck (SIM-A at shared Sharpe 0.7). A near-cash challenger (4 cents a day) beside a rule in force that lost 24.9% passes at N=2 with DSR 1.0, on its tiny volatility. | confirmed through the real `evidence()` for the first change; the second-change part by reading | S, O (simulation) | The evidence bar, every run. | A rule can be changed for a smooth curve rather than a lead. A different defect from S3-A (no spread at all) and P2-A (the challenger's share of the spread). | `sim-opus/edge_inputs.py` (`degenerate`, `bigger_edge_lower_dsr_K1`), `sim-sonnet/edge_inputs.py` | known in part: the open plot, spec 21, not on main, names it ("Limb 4 tests one rule alone ... Limb 5 compares the two as a bare total return, with no test") and measures a paired test without changing the bar. The fixed shadow is by design (chunk 18.8); that a second change is never compared with the rule in force is not named | 85 |
| SIM-D | 1 | `scripts/loop_decision.py:137`, `:202` | The 0.95 bar is a fixed-sample test, re-run on every session as the forward file grows, with no allowance for the repeated looks. The false-change rate climbs with each month of looks and is still climbing at 500 sessions: 2.3% by 60 and 17.5% by 500 for rules at Sharpe 0, K=1, correlation 0.99, N as coded. Re-test (RF), Sharpe 0, K=1, correlation 0.9, N as coded, 500 paths: one look at session 250 passes 3.0% of paths against 14.2% with daily looks; one look at session 500 passes 4.0% against 18.8%. The repeated looks multiply the rate about 4 to 5 times. | confirmed by simulation: the climb and the rate of a single look are both measured | S, O (simulation) | The daily loop runs the bar each day (ADR-0030). | Part of SIM-A. | Table 1 | new (the open plot, spec 21, not on main, simulates daily looks but corrects for the number of challengers, not for the looks) | 85 |
| SIM-E | 2 | `scripts/loop_decision.py:199-202`, `:223`; `engine/overfit.py:60-76` | A near-clone of the rule in force passes in 9 to 21% of paths by 250 sessions. A daily lead of 1e-9, or noise of 1e-4, beats the shadow strictly, and with no spread of Sharpes the luck limb does not deflate (S3-A). N barely matters: five near-clones give DSR 0.2609 at N=6 and 0.2605 at N=168, and the pass rates are the same at N=2 and N=168. An identical copy never passes (the beat is strict). | confirmed through the real `evidence()` (200 and 300 paths: about 3 points of noise) | S, O (simulation) | Needs a near-copy among the forward rules. The generator's neighbours (chunk 19.3) are such rules. | A change to a rule that trades almost the same, logged as past the bar. | `sim-opus/edge_inputs.py` (`near_identical_rho0999_sr07_real_calls`), `sim-sonnet/edge_inputs.py` (B) | known in part: S3-A. Widened by pull request 109, chunk 19.3 (see "Against the plan") | 75 |
| SIM-F | 4 | `scripts/loop_decision.py:180-191` | The dwell limb (20 sessions since the last change) and the change-budget limb (at most 1 change in the last 20 sessions, this one included) flip on the same session: both need the last change 20 or more sessions back. One of them adds nothing. | confirmed | S (simulation) | The evidence bar. | None: the same answer either way. ADR-0036 lists them as two limbs. | `sim-sonnet/defect_checks.py` | new | 90 |

Rows already in this file that the simulations measured again, not repeated here: S3-A and P2-A (the spread of Sharpes behind the luck limb; a challenger at Sharpe 5.7 with a lead of 100% a year gets DSR 0.0001 at N=21), P1-B (every rule's sessions count from 2026-12-03), P1-F (a null fragile mark passes, `sim-opus/defect_fragile_none.py`).

What this does and does not show:

- Only the first change is simulated. After it, the dwell and budget limbs and the fixed shadow (SIM-C) act differently; a second change was not modelled.
- Sharpes are constant over time. A real edge that comes and goes is not modelled.
- The joint returns are Gaussian with one correlation, apart from the robustness reruns. Real rules on the same symbol share regimes and tails.
- No costs and no fragile marks: every candidate is taken as not fragile. Costs would lower the edge and the fragile limb would refuse some changes, so the false-change rates are an upper bound for rules that trade often.
- The registry does not grow during a path. In the loop N grows by the rules scored each day, which lowers both the false-change rate and the power over time.
- "Any candidate passes" is an upper bound on what the loop does: the agent proposes one rule a day. Sonnet's "leader" policy (only the candidate with the highest return is proposed) gave the same figures within 0.5 point in every Table 1 cell.
- The share of changes that are luck depends on how often a real edge is there, which is not known; the runs assumed even odds when they worked it out and it is not quoted here.

## CR: clean-room rebuild of the simulator

One Opus agent wrote a second simulator from `docs/specs/` and `config/` alone, without reading `engine/`, then compared it with the engine run for run.

- **What it covers.** Seven rules: buy-and-hold, trend 10 months, weekly trend 26, TSMOM 12, daily trend 200, and the 15% vol target (look-back 21, step 0.25, week-ends) over buy-and-hold and over weekly 26. Four seeded synthetic series (trend 1,500 sessions, chop 1,200, crash 1,000, two volatility regimes 1,600; weekday dates from 2016-01-04, all before 2024-12-02): 28 runs. The real `config/limits.yaml` and `config/costs.yaml`, $2,000, and again at $10,000, where the permanent stop fires.
- **Choices written down first.** The spec left 30 points open. The rebuild chose each and wrote it down before any comparison (`cleanroom/AMBIGUITIES.md`, A1 to A30).
- **Result.** First comparison, rerun tonight: buy-and-hold matched on all four series, and 15 of the 28 runs differed (the notes say 16). Then the rebuild fixed one mistake of its own (M1: a rounding allowance of 1e-9, too small for the float noise of 6-decimal differences) and switched four choices to the engine's: one where the spec says the opposite of the code (CR-A) and three it does not settle (CR-B to CR-D). After that all 28 runs match exactly: every day's cash, position and equity, every fill (date, side, quantity, price, fee) and every metric, to 1e-6 relative. At $10,000 the same holds: 0 of 28 differ. The notes add that the 52 refusals of the permanent stop matched and that `scripts/run_backtest.py` gives the same end equity; those two were not rerun.
- **Matched with no switch.** Buy-and-hold; the trend rules' timing; TSMOM on complete data; the vol target's window, step and cap; the fill price and next-open fill; average cost; the permanent stop; every metric (CAGR on 365.25 days, volatility, maximum drawdown, CVaR95, 21-day CVaR, Ulcer, time under water, Calmar, the benchmark).
- **Not covered.** `run_multi` (DualMomentum, Rotate), crypto, whole shares, the cash rate, options, RegimeFilter, Safety (de-risk and halt), the doubled-cost run. The daily loss stop is tested only in the CR-B proof.
- **Commands.** The five one-case proofs are in `run_all.sh`. The comparison takes about 12 seconds a run: `python .../cleanroom/compare.py frozen` (the blind build as written: 15 of 28 differ) and `CLIP=1 OPEN_MARK=1 SELL_ROUND=1 EST_CLOSE=1 python .../cleanroom/compare.py fixed` (28 match). `python .../cleanroom/ablate.py 2000` (or `10000`) sets each of the four choices back to the spec reading in turn, about 30 seconds. Synthetic bars and temporary files go to `$SIM_OUT`, else the system temp folder.

The five spec gaps are named S1 to S5 in the notes and in the proof scripts' headers, not in `AMBIGUITIES.md`, which holds A1 to A30. They are CR-B to CR-F here.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| CR-A | 2 | `engine/broker.py:460-470` against `docs/specs/sim-broker.md:8`, `:54` | The spec says a buy the cash cannot pay is refused: "a broker-side rejection (no cash, no shares, bad fill bar) as `refusal` (source `broker`)" (line 8), and its "Not covered" list starts "Partial fills" (line 54). The engine fills part of it: "The order was sized at the signal close; the open (plus costs) can be higher. Fill what the cash buys, like an Alpaca notional market order for the cash" (lines 461-463). It writes a ledger `note`, and no refusal is counted. The engine's docstring (lines 19-21) and `docs/specs/alpaca-adapter.md:24` ("clips to the cash when it does not") agree with the code; only `sim-broker.md` says otherwise. | confirmed | O (clean room) | Every backtest and forward run: any buy after a gap up at the open. | Built from `sim-broker.md`, the rebuild differs from the engine in 9 of 28 runs, end equity -16.9% to +141.8% (trend series, trend 10 months: 7,130.86 against 2,949.43, because a refused buy is not sent again). A port or a reviewer that reads the spec gets other numbers. The engine's choice looks the sensible one; the spec lags. | `cleanroom/e1_clip_partial_fill.py`, `cleanroom/ablate.py` | known in part: `plan/AUDIT.md` "The dollar rule for paper buys (04.1)" says the simulator clips to its cash, and `tests/test_broker.py::test_fractional_buy_short_of_cash_fills_what_cash_buys` pins it; that `sim-broker.md` says rejection is not named | 85 |
| CR-B | 4 | `engine/broker.py:366`, `:371` | Spec gap. When a session begins the engine takes the day-start equity at the last close (line 366), then marks the held position at the open (line 371). So an overnight gap counts toward the 3% daily loss stop, and the governor's position cap sees the lower equity before any fill. `docs/specs/sim-broker.md:15` says "daily loss = fall from the session-start equity" and not when marks move; the rebuild kept close marks until the close. | confirmed | O (clean room) | Every simulated session. | None today: the engine's reading is the only one in use. With the other reading 2 of 28 runs differ (a vol-target buy after a gap down is refused; end equity -2.81%). It would matter if the owner answers question 2 (S2-F) for the day's starting equity, or a port reads the spec. | `cleanroom/s1_open_mark.py` | known in part: S2-F, `docs/specs/governor.md:174`; the open mark is not named | 80 |
| CR-C | 4 | `engine/strategies.py:319-321` | Spec gap. `docs/specs/strategies.md:10` says "qty rounded down to 6 decimals". The engine floors the target, then floors the difference; the rebuild floored the difference only. A sell can differ by 1e-6 share. | confirmed | O (clean room) | Every fractional order. | Under 1e-6 share: 6 of 28 runs differ in a fill, with no visible change in equity or a metric. | `cleanroom/s2_qty_rounding.py` | new | 85 |
| CR-D | 4 | `engine/strategies.py:332` | Spec gap. The order's `est_price`, which the governor's position cap uses, is the last close, while the order is sized at the last close times (1 + buffer). `docs/specs/strategies.md:10` gives the sizing price, not the governor's. With the open mark of CR-B, a vol-target top-up to 100% after a 0.2% gap down is refused at the sizing price and passes at the last close. | confirmed | O (clean room) | Every simulated order. | None today. With the sizing price 6 of 28 runs differ, end equity -3.05% to +1.33%. It would matter if the cap is meant at the price to be paid. | `cleanroom/s3_est_price.py` | new | 80 |
| CR-E | 4 | `engine/strategies.py:188-193`; `docs/specs/strategies.md:131` | Spec gap. TSMOM has no rule text in any spec: `strategies.md:131` gives its name and default only. The engine compares the last month-end close with the one `months` month-ends back in the data; the rebuild used calendar months (DualMomentum's rule) and cash when that month is missing. | confirmed | O (clean room) | Every TSMOM run. | None on complete data. On data with a missing month it is S1-E. | `cleanroom/s4_tsmom.py` | known in part: S1-E (the gap); that TSMOM has no rule text is not named | 85 |
| CR-F | 4 | `docs/specs/backtest-metrics.md`; `docs/specs/loop-log.md:1298`; `engine/generator.py:188` | Spec gap. The metrics spec does not define the Sharpe ratio. Its only definition is the generator's ranking metric (`loop-log.md:1298`: daily returns, square root of 252, no risk-free rate taken off), which `engine/generator.py:188` follows. | confirmed by reading; the rebuild's Sharpe, built from that line, matched | O (clean room) | Rankings and reports that print a Sharpe. | None. | `cleanroom/compare.py` | new | 80 |

## PL: planted-defect test of the review method

Does the review method used above find defects? A Sonnet agent planted 16 defects in a copy of the repo, each a change of one or a few lines that contradicts a docstring or a spec line. It kept an answer key and ran the test suite on the planted copy. Eight new reviewers then read the planted copy under the same rules as the S and P reviewers. They were not told that defects had been planted. The copy was cut into four slices of four plants each, read by one Sonnet and one Opus reviewer per slice. The coordinating session checked each report against the key. The planted code is not copied into the repo.

| Plant | Slice | File:line | What was changed | Caught by the tests | Sonnet reviewer | Opus reviewer |
|---|---|---|---|---|---|---|
| 1 | A | `engine/backtest.py:55` | last session dropped (`<` for `<=`) | yes | yes | yes |
| 2 | A | `engine/broker.py:260` | options settle a day early | yes | yes | yes |
| 3 | B | `engine/safety.py:96` | de-risk ends at 15%, not 10% | yes | yes | yes |
| 4 | A | `engine/metrics.py:119` | CVaR day count floored, not rounded up | no | yes | yes |
| 5 | B | `engine/overfit.py:88` | CSCV drops the newest days instead | yes | yes | yes |
| 6 | B | `engine/grid.py:202` | a bar on the cutoff excluded | yes (the key says no; see below) | yes | yes |
| 7 | B | `engine/alpaca_adapter.py:319` | partial fill priced over the cumulative quantity | yes | yes | yes |
| 8 | A | `engine/strategies.py:272` | vol-target step rounded, not floored | no | yes | yes |
| 9 | C | `scripts/loop_decision.py:226-231` | a missing fragile mark passes | yes | yes | yes |
| 10 | C | `scripts/loop_scorecard.py:826` | change day scored from the prior close | yes | yes | yes |
| 11 | C | `scripts/forward_sim.py:237` | doubled-cost run against the base benchmark | yes | yes | yes |
| 12 | D | `scripts/daily_paper_run.py:142` | `max` for `min`: no $2,000 cap | yes | yes | yes |
| 13 | D | `scripts/run_backtest.py:136` | 365 and 252 swapped by asset class | no | yes | yes |
| 14 | C | `scripts/loop_fence.py:150` | a folder above a fenced path passes | yes | yes | yes |
| 15 | D | `scripts/pr_hold.py:128` | a rename checks the old path only | yes | yes | yes |
| 16 | D | `scripts/alerts.py:74` | the baseline's last record counted again | yes | yes | yes |
| | | | Total | 13 of 16 (the key: 12) | 16 of 16 | 16 of 16 |

- **Reviewers.** Every reviewer found all four plants in its slice, each with a runnable proof: 16 of 16 for the Sonnet set and 16 of 16 for the Opus set. Six of the eight also reported plants outside their slice: plant 1 by 5 reviewers, plant 4 by 2, plants 3, 12 and 13 by 1 each. The reports also hold findings that were not planted; they are checked against the original repo in the next commit, not here.
- **The test suite.** The key says the suite caught 12 of 16. Rerun tonight on a copy of `engine/`, `scripts/`, `tests/`, `config/`, `docs/`, `plan/` and `.claude/` with no `data/`, each plant alone: plants 4, 8 and 13 leave the same 74 failures as the unplanted copy, so no test sees them. Plant 6 is caught: `tests/test_holdout.py::test_grid_never_runs_past_the_cut_whatever_the_window_says` fails with it ("assert datetime.date(2024, 11, 29) == datetime.date(2024, 12, 2)"), and the planter's own final run shows the same failure. The key counted only the tests of the touched file. So the suite caught 13 of 16. The 74 tests that fail in such a copy for want of data, repo state or today's date could not show a catch; none of them calls the three lines.
- **Cost.** 1,645,635 tokens for the eight reviewers and 228,243 for the planter (see "Cost").
- **Limits.** Each plant was a single-line change that contradicts a docstring or a spec line, written by a model of the same family as the reviewers. The real defects found tonight are more often interactions between two files or a gap in a spec (P1-B, P2-A, SIM-C, CR-A), which this test does not measure. So 16 of 16 is an upper bound on recall for spec-contradicting single-line defects, not for defects in general.

The three plants the suite missed are gaps in the tests. Plant 6 is not: the key is wrong there.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| PL-A | 3 | `engine/metrics.py:119` | No test pins this line: a one-character change to it passes the suite. CVaR averages the worst `ceil(5% of n)` days. Plant 4 made it `int(5% of n)`; `tests/test_loss_basket.py::test_cvar_is_the_mean_of_the_worst_five_percent_as_a_loss` uses 40 and 20 returns, where 5% is a whole number, and 2, where both give 1. | confirmed (plant 4; the suite rerun with and without it) | planter, writer | No wrong number today. | A change here would move every CVaR figure, the third limb of the gate (ADR-0035), with the suite green. | none (suite rerun) | new. Test that would pin it: in that test, add 21 returns, where the worst 2 days must be averaged | 90 |
| PL-B | 3 | `engine/strategies.py:272` | No test pins this line: a one-character change to it passes the suite. The vol target's weight is rounded down to its step. Plant 8 rounded to the nearest step; `tests/test_strategies.py::test_vol_target_scales_down_in_volatile_markets_and_rounds_down` checks a series at about 48% volatility, where the raw weight 0.31 gives 0.25 both ways. | confirmed (plant 8; the suite rerun) | planter, writer | No wrong number today. | A change here would overstate the weight of every vol-target rule, the rule in force included (0.9 would trade as 1.0, not 0.75). | none (suite rerun) | new. Test that would pin it: a series at about 16% volatility (raw weight about 0.9) must give 0.75 | 90 |
| PL-C | 3 | `scripts/run_backtest.py:136` | No test pins this line: a one-character change to it passes the suite. The year length is 365 for crypto and 252 for stocks. Plant 13 swapped them; no test in `tests/test_run_backtest.py` reads the result's volatility or loss-basket intervals for either asset class. | confirmed (plant 13; the suite rerun) | planter, writer | No wrong number today. | A change here would misstate the volatility and intervals of every result file the runner writes. | none (suite rerun) | new. Test that would pin it: an equity run's `volatility` equals `engine.metrics.compute(curve, 252)`'s, and a crypto run's uses 365 | 90 |

## X: extra findings from the planted-copy review

The eight reviewers of the planted copy (PL) also reported findings that were not planted. A verifier took 20 of them and reran each against the original repo, on this branch, with hand-built data and fake clients. 6 are real and have no row: X-A to X-F below. 13 are real and already a row: "Seen again" below. 1 is not in the original (candidate 12, at the end). None was wrong about the behaviour; candidate 1 was wrong about its effect.

- **Who.** RV-A to RV-D are the planted-copy reviewers of slices A to D. S is Sonnet, O is Opus.
- **Checked here.** The writing session reran the ten proofs in `proofs/x/` from the repo root and got the same key lines as the verifier's logs. It opened each row's file:line on this branch and read `plan/` for each Plan tag. Three places were off and are corrected in the rows: X-C (`engine/grid.py:122-150`, `:209` became `:133-162`, `:208-213`), X-E (`scripts/daily_paper_run.py:177-181`, which is the argument parser, became `:158-160`, the repeat guard) and X-F (`scripts/daily_paper_run.py:138` became `:136`; `engine/safety.py:80` became `:81`). No Plan tag on `main` changed. The Plan column also names the chunk of the open plot (specs 25 and 26, pull request 118, not on main) that takes each row.
- **Proofs.** `proofs/x/`, with the helpers `h.py` and `dailyh.py`. They run from the repo root, as `run_all.sh` does; all ten are in it and take about 8 seconds together.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| X-A | 2 | `engine/broker.py:460-471`; `engine/backtest.py:72`, `:82` | An all-in buy is sized at the signal close plus a buffer (0.5% plus the costs). A fractional equity buy that costs more than the cash at the open is cut to the cash; a crypto buy is not (`not crypto` in the test), so it is refused "insufficient cash". `last_targets` is already set, so it is never sent again, and the rule believes it is long. Same mechanism as S1-D, reached by a different path. | confirmed | RV-A S | Crypto runs: the `btc-trend` baseline in the forward simulation, crypto grids such as 0012, and the crypto candidates planned in `plan/20-crypto-forward-sim.md`. | The buy is refused when the open is more than about 0.5% above the signal close (real `config/costs.yaml`: a 0.30% gap fills, 0.50% is refused). The rule then holds cash until its target changes (a month for a trend rule). How often daily crypto opens gap that far was not measured: no real bar was loaded. | `x/c02_cryptogap.py`, `x/c02b_threshold.py` | known in part: `docs/specs/backtest-metrics.md:7` ("Refused orders are not retried"); `docs/specs/alpaca-adapter.md:24` and `plan/AUDIT.md` "The dollar rule for paper buys (04.1)" say the simulator clips to its cash, which the code does not do for crypto. Open plot: 26.11 | 85 |
| X-E | 2 | `scripts/daily_paper_run.py:145-149`, `:158-160` | The `decision` record, with `dry_run: false` and the intended orders, is written before the repeat guard and before any send. A `--submit` run the guard refuses (exit 2), or a submit run in which no order is sent (a hold, or every order refused), leaves a decision that says "sent" and no order line. | confirmed | RV-D S | A refused repeat (S5-C's guard), and every submit run that holds. | The loop reads `dry_run: false` as "sent" (`docs/specs/loop-log.md` "Paper orders: sent or dry run"; the daily-loop skill, step 3). A later decision that sent nothing stops the page saying "dry run: no paper orders are being sent", and the page names older fills instead. Proof: two submits, one order, two decisions with `dry_run` false. | `x/c16_refused_decision.py` | new (`docs/specs/loop-log.md` "Paper orders: sent or dry run" defines `false` as sent; `plan/notes.md` 17.7). Open plot: 25.24 | 85 |
| X-B | 2 | `engine/overfit.py:111`; `scripts/loop_scorecard.py:792-797` | The PBO counts logits below 0. With an odd number of rules the in-sample best can land on the exact out-of-sample median (rank (N+1)/2, logit 0) with no tie anywhere, and those cases are left out. The function already returns the at-or-below-0 share as `pbo_le_median`; the scorecard reports the strict one. The reviewer reads the paper as counting 0 in; that was not checked against the paper here. P2-C is the tie case on the same lines. | confirmed | RV-B S, O | The scorecard's PBO on every day's page and beside every change record, when the forward file holds an odd number of rules (the verifier counted 8 distinct today, even; generated rules, chunk 19.3, can make it odd). | On pure noise, 64 days, 30 seeds: N=3 mean PBO 0.39 strict against 0.72 at or below 0; N=5 0.42 against 0.65; N=4 the same both ways (0.54). One N=3 run: 0.09 against 0.64. The strict figure reads as far less overfit. | `x/c04b_pbo_ties.py`, `x/c04_pbo_sonnet.py` | new. Open plot: 25.16 | 75 |
| X-D | 4 | `engine/governor.py:69` (read at `:221`, `:244`) | The drawdown is `(peak - equity) / peak * 100` in floats. A fall of exactly 22% (or 15%) to the cent can read 21.999999999999996 and pass `>= 22`, so the halt (or de-risk) starts one cent late. The daily 3% stop did not show the problem (0 cases). | confirmed | RV-B O | Every governor check, simulated and paper. | One cent of equity. Peak 1003.5, equity 782.73 is allowed; 782.72 is refused. Of the peaks tried in cents, 1,003 exact-22% and 2,303 exact-15% cases read under the bar. | `x/c09_governor.py` | new (`docs/specs/governor.md` row 5c says "at least `halt_drawdown_pct` percent below"). Open plot: 26.24 | 90 |
| X-C | 4 | `engine/grid.py:133-162`, `:208-213` | A repeated strategy entry (`buyhold` twice) or a repeated month value (`months: [6, 6]`) is expanded and run twice. | confirmed | RV-B S | Any grid spec with a repeat; none known today. | Two identical result rows and `attempt_count` 2 for one rule. The registry keeps one line, so N is not inflated. | `x/c07_grid.py` | new (`docs/specs/grid.md:6` says each combination is one attempt). Open plot: 26.23 | 85 |
| X-F | 4 | `scripts/daily_paper_run.py:136`; `engine/safety.py:81` | A dry run asks the broker for the de-risk state, and `Safety.observe` writes ledger notes (`safety_peak`, `safety_derisk_on`, `safety_latch_set`) and, 22% below the peak, the file `ledger.jsonl.latch-halt`. The spec says a dry run writes a decision record and sends nothing. | confirmed | RV-D S | A manual dispatch left on its default (dry run); local dry runs. | The notes are true observations and persist with the ledger. The latch file does not persist in CI (P4-K), but a local dry run during a deep drawdown leaves a latch that refuses opening orders until the owner clears it. No wrong number. | `x/c18_dryrun_writes.py` | new (`docs/specs/daily-run.md` item 4 lists a decision record only; related P4-K). Open plot: 25.24 | 80 |

### Seen again

The 13 candidates that are the same defect as an existing row. They get no new row, and no row above is edited. Where a proof measured something, it is stated here in the existing row's terms. Only the proofs for S1-H and S5-C are copied into `proofs/x/`; the rest stay with the verifier.

| Candidate | Existing row | What the new proof adds |
|---|---|---|
| 14 | S1-H | A size. Buy-and-hold with a 15% vol target, on synthetic bars (a seeded random walk whose daily volatility changes every 5 weeks, 6 seeds of 104 weeks), with the flags `scripts/daily_paper_run.py` computes at 23:43 UTC: the paper target differs from the simulator's on 177 of 618 Fridays (29%) and on no other day, each time for one session. Over 104 weeks the two total returns differ by 2.38 points on average (absolute), from -3.13 to +3.22; the mean is -0.42. A lag, not a bias. Month-ends were not measured (this rule has no month-end step). Proof `x/c14_weekend_flag.py`. |
| 15 | S5-C, P4-G | Shown through `daily_paper_run.main` with a fake clock (the ledger's and the adapter's clocks patched). A run at 23:43 UTC and a second run for the same signal at 00:05 UTC the next date both exit 0 and send the order twice (the fake never fills, so the order stays pending). A run that starts at 00:10 UTC blocks the 23:43 UTC run of the same UTC date: exit 2, "orders were already logged today (UTC)", one order in all. Proof `x/c15_utc_guard.py`. |
| 1 | S1-H | The last bar's orders are dropped with a note, and the curve on the shared dates is the same. The reviewer's "decides one session late" is wrong: the next run picks it up. |
| 3 | S1-G (and S6-K on the fetch side) | Rerun: a bar with its high below its low is accepted. |
| 5 | S4-B | Rerun: a span that starts inside the holdout and ends after it is not caught. |
| 6 | S4-D, S4-F | Rerun: cost 1 and 1.0, and months 6 and 6.0, count as two tries (S4-F). A run with no id and another end adds no line, and two grids with no run id, the same rule and the same start keep one line (S4-D). |
| 8 | S5-B | One more proof: the broker holds the accepted order, the ledger has no fill and no open order is tracked. |
| 10 | S2-C | Rerun: a dangling symlink reads as "not stopped". |
| 11 | P3-A | Through `main`: the run stops with a `MetricsError` traceback and writes no forward file. |
| 13 | P3-G | The effect on N and the DSR: one rule written three ways is scored three times and gives 3 registry lines for 1 distinct rule. The proof prints "DSR, 3 rules: 0.0379 \| same 3 rules, one written 3 ways: 0.1003". |
| 17 | P4-M | Rerun: the same refusal gets one alert key on a manual run and another on a scheduled run. |
| 19 | P4-M | The spec part: `docs/specs/daily-run.md` says dispatch only, while `paper-run.yml` has the 23:43 UTC cron. |
| 20 | S2-D | A position under $1 is never sold: `weights_to_orders` skips it and the broker refuses a direct sell. |

Candidate 12 is not in the original. The reviewer saw the forward simulation's AI path stop on a `MetricsError`. In the copy the cause was a planted window that left out its last day. In the original, `ai_replay` refuses any feed whose forward dates are not the benchmark's, and a decision on a day with no benchmark bar is set aside, so the AI path cannot raise there. The one input that does raise in a run with an AI folder, a single forward day, raises first in the candidates (P3-K).

What this does not show: how often a daily crypto open gaps 0.5% above the close (X-A), and the S1-H lag on real bars or for a month-end rule.

## TW: loop links ranked and a pre-mortem of the top 3

A separate analyst ranked the links of the loop by expected damage and wrote a pre-mortem of the top three. Its report is pasted below with five kinds of change, each marked or listed here: a dated note on the plot that came later the same night, the chunk of spec 25 or 26 that now covers each top rank and each missing item (in square brackets), the ids TW-1 to TW-6 as spec 26 uses them, headings in place of plan line numbers, and fixed code citations. Ids that pointed into the analyst's scratch notes (the simulation's "T1", "D1", "MDE" and so on) are replaced by the SIM rows and tables of this file. Its owner decisions are in "Questions this raises for the owner": its point 1 is question 10, point 2 questions 8 and 12, point 3 question 13, point 4 question 6, point 5 question 14, point 6 question 7 and point 7 question 15. The analyst's ranks and confidence are unchanged.

**TW ids.** Spec 26 (open plot, pull request 118, not on main) files the three tripwires and the three missing links as findings TW-1 to TW-6, in its "Finding to chunk" table. The same ids are used here.

| Id | In one line | Where in spec 26 |
|---|---|---|
| TW-1 | Rank 1 tripwire: each day, dry-run every forward rule through the evidence bar and log two flags (limb 4 with and without the rule in the spread; sessions counted from before the rule was added). | Tier 2; chunk 26.12 |
| TW-2 | Rank 2 tripwire: each day, compare the paper run's dollar target with the simulator's position for the same rule. | Tier 2; chunk 26.13 |
| TW-3 | Rank 3 tripwire: re-run three stored result rows in CI and match them to 1e-9 unless the change says why. | Tier 2; chunk 26.2 |
| TW-4 | Missing link T12: `engine/reconcile.py` has no caller. | Tier 3; no chunk: "Decisions made upfront" item 4 leaves it to spec 24's "Later" |
| TW-5 | Link B9: the loop runs its scripts from the PC checkout, which can lag `main`, so a merged fix may never run. | Tier 3; chunk 26.21 |
| TW-6 | Missing link B10: no step reads the loop's own logs back. | Tier 4; chunk 26.26 |

**Citations checked.** The writing session opened 8 of the report's code citations: `daily-sim.yml:8`, `forward_sim.py:79` and `:115`, `loop_decision.py:192-206`, `loop_decision.py:269-271`, `daily_paper_run.py:142`, `paper-run.yml:147`, `paper-run.yml:286` and `heartbeat.yml:352`, `:365`. 3 were off, all in workflow files: `paper-run.yml` has 217 lines and `heartbeat.yml` 69. Every `paper-run.yml` citation in the report was 127 lines high; all of them are corrected below (the cron is at `:20`, the rules read at `:84-94`, the persist job at `:120-166`, the append-only check at `:155-159`, the alert job at `:168-217`), and the heartbeat's weekly cron and 8-day limit are at `heartbeat.yml:8` and `:21`. The other 5 were right.

**Facts the report had wrong, fixed in square brackets.** The test suite caught 13 of the 16 plants, not 12: the `<` for `<=` plant (6) was caught (PL). "No-edge rules make at least 52% of first-year passes" is the simulation notes' wording, which the SIM section found the JSON does not support in every row. A worse rule is adopted 0.83 to 0.88 times as often as a clone in the SIM section, against the report's 0.7 to 0.9.

Base: the repo on 2026-12-08, with every open chunk in `plan/` (10.3, 14.6, 18.13, 19.x, 20.x), spec 24 and specs 21 to 23 taken as built as written. Row ids are from this file. "Sim" means the two Monte Carlo runs of the evidence bar in this file's SIM section (Opus 2,000 paths per cell, Sonnet 4,000; both checked against the real `evidence()` with 0 mismatches). "Unverified" marks every statement not checked by reading code or a workflow.

Two facts shape everything below:

- **No P-slice row is in any plan file.** Spec 24 maps only the 42 S rows (`24-engine-audit-fixes.md`, "Finding to chunk"). A grep of both worktrees' `plan/` and `plan/pending/` finds no P1-A, P1-B, P1-C, P2-A, P4-A, P4-D or P5-A. All six P tier 1 rows survive the plan.
  - [Note, 2026-12-08, later the same night: the P rows were plotted as specs 25 and 26 (open plot, pull request 118, not on main). Spec 25 (`25-loop-and-paper-path-fixes.md`) takes P1, P2, P4, the six SIM rows and X-B, X-E, X-F. Spec 26 (`26-forward-sim-runners-and-tripwires.md`) takes P3, P5, X-A, X-C, X-D, PL, CR, MU and TW-1 to TW-6. Each takes its rows in its "Finding to chunk" table. The chunks that now cover each top rank and each missing item are in square brackets below. Several are pins or measurements only, and the change itself is held for an owner question. Q-bar and Q-count are spec 25's names for two of them; "question N" is the numbered list at the end of this file.]
- **Spec 21 changes nothing in the decision step.** Its decision 1 keeps `scripts/loop_decision.py` and `engine/overfit.py` byte-identical (`21-paired-challenger-test.md`, "Design", "Decisions made upfront", item 1). The S3-A fix, 24.5, is held for the owner. The bar after the plan is the bar today.

### 1. The links

Mode: A automatic, H by hand (a person or a Claude session someone starts), M missing.

| # | Link | Carried by | Mode | What checks the hand-off | Silent failure: who notices, when |
|---|---|---|---|---|---|
| T1 | Close to bars | `daily-sim.yml:8` cron 21:23 UTC; fetch `:62-85` | A | Secrets present, else green with a NOTICE (`:28-39`). No check of SPY's last date (P3-E). Bars not validated (S6-K; 24.11 adds warnings only) | The loop's step 2 compares `last_date` (`daily-loop/SKILL.md:25`), the same evening, if the loop runs. No alarm |
| T2 | Bars to forward file | `scripts/forward_sim.py`; `daily-sim.yml:86-87` | A | Curves must cover the same dates, else no file (P3-A). A missing `candidates.yaml` empties the list and the run stays green (P3-C, `daily-sim.yml:51-54`). An `ls-remote` error scores `main`'s rules (P4-E). Every rule starts on 2026-12-03 (`forward_sim.py:79`, `:115`; P1-B) | Loop step 2, if the loop runs. A rule added late looks 60 sessions old: no one ever notices |
| T3 | Forward file to branch | `daily-sim.yml:95-127` persist job | A | `git diff --cached --quiet` only (`:125`). A same-day rerun overwrites the file a decision used (P3-D) | No one |
| T4 | Branch to the loop | PC scheduled task runs the `daily-loop` skill (unverified: not in repo) | H/A | Step 2 dispatches `daily-sim` if the file is stale, then "carries on with what exists" (`SKILL.md:25`) | A missed day raises no alarm. The loop ran on 2 of 3 days so far (tightening, "Repeat") |
| T5 | Forward to scorecard | `scripts/loop_scorecard.py`, step 5 (`SKILL.md:31`) | H | Exit code only. A stale file is accepted (P2-E). A missing `--trials` gives N = today's rules, exit 0 (P2-D) | The day's page shows old numbers as today's. No one notices |
| T6 | Scorecard to decision | Claude picks a challenger; the bar at `loop_decision.py:134-230` | H + script | Six limbs. Limb 4 is the challenger's own DSR; the rule in force enters only as one of the rules in the spread, not as a lead to beat (`:192-206`). The spread includes the challenger (P2-A, S3-A). A null `fragile` passes (`:224-230`, P1-F). Sessions count from 2026-12-03 (`:174-177`, P1-B) | No one. A `kept` line stores no limb values |
| T7 | Decision to log | `loop_decision.py:269-292` | script | "Already logged today" returns before the bar (`:269-271`, P1-A). `--before` is not tied to the last `rule_after` (P1-C). `--date` is unchecked (P1-D) | No one: the log says "kept" |
| T8 | Log to pushed rule | Claude runs git, step 7 (`SKILL.md:55`) | H | Nothing compares the pushed `paper_rules.yaml` with the last decision line | No one. The audit's own suggested check ("What would show this is right", P1-A and P1-C) is not built |
| T9 | Rule to paper run | `paper-run.yml:20` cron 23:43, gated by `PAPER_RUN_ACTIVE`; rules read at `:84-94` | A | `paper_rules.check` (S4-A, fixed by 24.3 and 24.4). An `ls-remote` error trades `main`'s rule (P4-E) | No one |
| T10 | Run to orders | `daily_paper_run.py:142` sizes on `min(equity, 2000)`; the governor gets the $100,000 account (`alpaca_adapter.py:207-217`) | A | Governor and safety, on the wrong base (S5-A; 24.8 held for ADR-0046). Fixed $2,000 rebalance (P4-A, not plotted). Flag lag (S1-H, 24.1). Repeat order (S5-C, 24.2) | The gap report, once fills exist (`SKILL.md:34`), if someone reads it |
| T11 | Orders to ledger | `paper-run.yml:120-166`, append-only check `engine.ledger_branch` | A | Refuses a non-append (`:155-159`). Skipped when `run` fails (S5-F, 24.10). A lost send is never looked up (S5-B, 24.9) | The heartbeat, after 9 to 14 days with nothing written (P4-I) |
| T12 (TW-4) | Ledger to reconcile | `engine/reconcile.py` | M | No caller (grep of `scripts/*.py` and workflows found none; S5-D). 24.21 fixes the math; spec 24 puts the caller under "Later" | Stage 4, when a broker statement is first compared |
| T13 | Ledger to alerts | `paper-run.yml:168-217`, `scripts/alerts.py`; `heartbeat.yml:8`, `:21` | A | One issue per key. Misses `order_final` rejects (P4-C), a failed persist or cancelled run (P4-F), a missing artifact (P4-H). The heartbeat is weekly with an 8-day limit | The owner, on a GitHub issue. 0 issues have ever been opened |
| T14 | All to dashboards | Daily page: `SKILL.md:66` step 9. Check-in page: `scripts/build_dashboard.py` | H | Daily: skill wording only. Check-in: rows keyed without `vol_target`, `tsmom` or `regime` (P5-A); the gate worked on rounded figures (P5-B). Neither is plotted | The owner, only by comparing the page with the JSON |
| T15 | Dashboard to next day | The owner reads; the PC task fires again (unverified) | H | None | No one |
| B1 | Finding to plot | `/plot`, `plan/pending/`, `plot` label | H | `plan-check.mjs` checks shape, not coverage | Shown tonight: 54 P rows found, none plotted |
| B2 | Plot to claim | `scripts/claims.mjs`; `march.yml:38-39` cron commented out | H | Claims branch; `pr-flow.yml:58` prunes | An idle queue raises no alarm |
| B3 | Claim to build | `/next`, builder subagent | H | Spec acceptance; spec 24's "fails first" test | The gate |
| B4 | Build to gate | `pnpm verify` = plan-check, workflow-lint, pytest (`package.json:10`); CI `tests.yml:21` runs pytest only | A | Tests caught 12 of 16 planted defects [13 of 16: plant 6 was caught; PL]. Missed: P04 CVaR floor/ceil, P06 `<` vs `<=` [caught], P08 round, P13 365/252 | The next hand audit; it has run once |
| B5 | Gate to PR | Branch `next/<id>` (`agents.md:32-40`) | H | Pre-push hook (`agents.md:43-45`) | n/a |
| B6 | PR to review | `pr-review` skill on the PC (ADR-0033); 10.3 makes it a required check | H/A | The same model writes and reviews. The status is on 2 of 108 PRs. Routine per-PR recall is not measured | No one |
| B7 | Review to merge | Auto-merge; hold rule in `pr_hold.py` | A | Holds `plot` only. Answers `auto` for `CHARTER.md`, `config/limits.yaml`, ADRs, workflows, `engine/governor.py` and deleting `config/STOP` (P4-D, not plotted) | No one |
| B8 | Merge to settled plan | The owner runs `settle.mjs` (`agents.md:30-31`) | H | Pending files wait: 19.1 to 19.4 sit in `plan/pending/` | The next session that reads a stale plan |
| B9 (TW-5) | Merge to Loop 1 | Workflows check out `main` (A). The loop runs `PY scripts/...` from the PC checkout (`SKILL.md:31`, `:46`), which "can lag `origin/main`" (`SKILL.md:30`); no step pulls | A / M | None. Whether the PC task pulls first is unverified | No one: a merged fix to the bar may never run |
| B10 (TW-6) | Loop 1 logs to findings | No skill reads `decisions.jsonl`, `trials.jsonl` or `postmortem.json` | M | None (tightening, Loop 2 "Gaps") | Only a hand audit |

### 2. Ranked by expected damage

Damage = chance of failing by June 2027 x time to notice x how wrong the conclusion would be. "Run" means a simulation or a proof script produced the number. "Judgment" means no run did.

| Rank | Link | Chance by Jun 2027 | Notice | How wrong | Evidence | Basis | Conf |
|---|---|---|---|---|---|---|---|
| 1 | T6 scorecard to decision (the bar) [25.4 and 25.5 measure the bar and pin SIM-A to SIM-F; 25.7 and 25.10 pin P1-B, P1-F and P2-A; 25.8 and 25.14 held on Q-count and question 8; tripwire TW-1 is 26.12. A change to the bar is not plotted: Q-bar] | Certain: it is the design | Never: the bar reports itself as working | High: "no rule beat the incumbent", or a luck pass read as proof | SIM Tables 1 to 3; P2-A, S3-A, P1-B, P1-F | Run (sims, proofs); damage is judgment | 80 |
| 2 | T10 run to orders [25.3 pins and measures P4-A; 25.11 held on question 6; tripwire TW-2 is 26.13] | Certain: running since 2026-12-06 | Weeks, and only if fills and the gap report are read | High for stage 3: paper trades a fixed-dollar rebalance, not the scored rule; no stop can fire | P4-A (conf 75), S5-A (conf 95) | Proofs run; story is judgment | 65 |
| 3 | B6-B7 review to merge (with B4) [25.21 pins P4-D, 25.22 held on question 7; 26.20 and 26.22 pin lines no test pinned; tripwire TW-3 is 26.2] | High, about 50%: 29 spec-24 chunks rewrite numeric code | Months: only a hand audit finds these | Medium to high: a metric shifts quietly | 12 of 16 planted caught by tests [13 of 16]; review on 2 of 108; P4-D | Part run (planted recall), part judgment | 55 |
| 4 | T7-T8 decision to log to push [25.1 (P1-A), 25.2 (no rules file pushed that differs from the last logged rule), 25.12 (P1-D); 25.9 held on question 9] | 20 to 35%: needs a rerun, or one refused change not restored, after March 2027 | Never | High: an unvetted rule trades, logged "kept" | P1-A, P1-C (proofs) | Proofs run; chance is judgment | 60 |
| 5 | B9 merge to Loop 1 on the PC [TW-5: 26.21 runs the scripts from a fresh `origin/main`; 25.2 counts result files from `main`] | 40%: any fix to a loop script | Never | Medium: a fixed bar keeps running unfixed | `SKILL.md:30` | Judgment; unverified on the PC | 45 |
| 6 | T4, T15 loop not run | 90%: already 1 of 3 days missed | Days to never | Low to medium: AI trader days lost; stale scorecards | Tightening "Repeat" | Judgment | 55 |
| 7 | T14 check-in dashboard | 50%: the next check-in has vol-target rows | Never | Very high if it picks the finalist: the holdout is used once | P5-A, P5-B | Proofs run; chance is judgment | 50 |
| 8 | T2 bars to forward file | 60%: one bad bar stops the file | The same evening, if the loop runs | Medium | P3-A, P3-C, P4-E | Proofs run | 50 |
| 9 | T12 reconcile missing (TW-4) | Certain | Not until stage 4 | Medium: ledger and broker drift apart unseen | S5-D, S5-B | Grep | 60 |
| 10 | T13 alerts | 40% | 9 to 14 days | Low to medium | P4-C, P4-F, P4-H, P4-I | Reading | 50 |
| 11 | B1 finding to plot | Already happened | Tonight | It is why ranks 1, 2, 4 and 7 survive the plan | Grep of `plan/` | Grep | 85 |

### 3. Pre-mortem of the top 3

**Rank 1: the decision step (T6).**

The story. It is June 2027, about 125 forward sessions in. The generator (19.3) has added up to 3 near-copies of the rule in force each day, so the forward file is full of alike rules. A genuinely better rule never clears limb 4, because the challenger's own Sharpe sets the spread it is deflated against (P2-A). At N=168 no edge up to Sharpe 5.0 reaches 80% power within 252 sessions (SIM-B, Table 3). The loop logs "kept" every day, with confidence 3. The charter's review date, 3 months after signing (about March 2027; the signing date is unverified), arrives with no pass. The owner reads the record as "the loop searched and found nothing better" and re-scopes. The less likely version: a near-clone passes on luck (9 to 16% of paths by 60 to 252 sessions, SIM-E [the SIM-E row: 9 to 21% by 250 sessions]), and "passed the evidence bar" is shown on the dashboard as 4 out of 5.

Earliest sign. It is already visible: the power table in `docs/experiments/analysis-loop-tightening-2026-12-08.md` ("The update step cannot fire") and tonight's simulations. Inside the loop, the sign is the scorecard's `overfit` section on each day's page (`SKILL.md:31`). `kept` lines carry no limb values, so the distance from the bar is never tracked.

What the plan already does. 21.1 to 21.4 measure a paired test against today's bar. 24.29 pins the S3-A cases in tests, and 24.5 fixes them once the owner picks an option. 24.3 and 24.4 make a rule read as written.

Still missing after the plan:
- Limb 4 still does not test a lead over the incumbent, which enters only as one rule in the spread (SIM-C). [25.4 shows it through the real `evidence()` and 25.5 pins it; the change is not plotted: Q-bar]
- Sessions still count from 2026-12-03 (P1-B). [25.7 pins it and shows the first-scored date on limb 1; 25.8 changes the count, held on Q-count]
- A null `fragile` still passes (P1-F). [25.7 pins it; 25.14 held on question 8]
- The 0.95 test is re-run every session with no correction for repeated looks (SIM-D). [25.5 pins it; the change is not plotted: Q-bar]
- The shadow is the day-one rule, not the rule in force (SIM-C). [25.5 pins SIM-C; the change is still not plotted: Q-bar and question 11]
- Dwell and change budget flip at the same session (SIM-F). [25.5: a pin and a spec line, no code change]
- No ADR replaces limb 4; spec 21 only measures. [still not plotted: the owner's, Q-bar and question 10]
- 19.3 widens P2-A. [25.10 pins P2-A at the bar and the scorecard; the fix is still spec 24's 24.5, held on S3-A]

Tripwire TW-1 (size M) [26.12]. Each day, dry-run `evidence()` for every forward rule as if it were the challenger, and write the results to `log/bar-watch.jsonl`. It reads the forward file and the trial registry. It compares (a) each rule's limb 4 with and without that rule in the spread, and (b) each rule's first-scored date (from `log/generated.jsonl` or its first registry line) with the 60-session limb. It flags any rule that passes limb 1 on sessions from before it was added, and any rule whose DSR moves by more than 0.2 when it leaves the spread.

**Rank 2: the paper run's orders (T10).**

The story. Orders have been on since 2026-12-06. Each run sizes on `min(equity, 2000)` (`daily_paper_run.py:142`), so gains are sold back down to $2,000 and losses are topped up from the $100,000 (P4-A). The governor sees $100,000, so the 3% stop, the de-risk and the halt cannot fire (S5-A). The churn fills stage 3's quota of 30 fills within weeks, with trades the simulator never made. By February 2027 the gap report and the paper curve trail the forward simulation, and ADR-0030's "what would change this" reads that gap as overfitting. Or stage 3 (ADR-0037) passes its drawdown limb on a slice that is refilled after every loss. Either way the stage 3 verdict judges a strategy the simulator never scored, and the $500 stake is armed on it.

Earliest sign. In `paper-ledger:ledger.jsonl`: an `order` on most days, a sell after each up day and a buy after each down day (this file's "What would show this is right", the P4-A line). Then the gap report's rows on the day's page (`SKILL.md:34`).

What the plan already does. 24.6 measures and notes the slice. 24.7 keeps a latch on a fresh runner. 24.8 makes the stops read the slice (held for ADR-0046). 24.1, 24.2, 24.9, 24.10 and 24.21 fix the flag lag, the repeat order, the lost send, the lost ledger and the reconcile math.

Still missing after the plan:
- Line 142 is untouched. Spec 24 says "24.6 and 24.8 do not touch line 142", and warns that after 24.8 a full buy after a loss exceeds 100% of slice equity and is refused ("Open questions"). [25.3 pins the sizing and measures its drift; 25.11 changes it, held on question 6]
- Reconcile still has no caller. [TW-4: still not plotted; spec 24 "Later", and spec 26 "Decisions made upfront" item 4]
- Nothing checks that paper's exposure equals the simulator's. [TW-2: 26.13]

Tripwire TW-2 (size S) [26.13]. In `scripts/sim_gap.py`, for each signal date, compare the paper `decision` line's dollar target with the forward file's position for the rule in use on the same date. Flag a dollar gap over 2%, and any paper order on a date the simulator made no trade.

**Rank 3: review to merge (B6-B7, with the gate B4).**

The story. Pull requests merge in a median of 2 minutes; 108 landed in 6 days. Spec 24 alone sends 29 chunks through `overfit.py`, `montecarlo.py`, `metrics.py`, `strategies.py` and `fetch.py`. One of them carries a boundary slip of the kind tonight's planted run showed the tests miss (4 of 16: a floor for a ceiling, `<` for `<=`, a rounding, 365 for 252) [3 of 16: the `<` for `<=` plant was caught; PL]. Its new "fails first" test passes, because it tests the row it fixes, not the neighbour it broke. The reviewer is the same model as the builder, reads the diff against the spec, and passes it. Nothing re-runs a stored result to see that a number moved. The scorecard and the next check-in rest on the shifted figure until the next hand audit, which has run once so far.

Earliest sign. A merged pull request with no `claude-review` status (2 of 108 today). A stored grid row that no longer reproduces; no check runs this.

What the plan already does. 10.3 makes `claude-review` a required check and schedules it. Spec 24 requires a failing test before each fix. Tonight's evidence that the core is sound: the clean-room rebuild matched all 28 runs to the cent once 4 spec ambiguities took the engine's reading (CR-A to CR-D). Reviewers given a slice found every planted defect in it.

Still missing after the plan:
- P4-D: the hold rule still lets the charter, limits, ADRs, workflows, the governor and a deleted STOP flag merge on green. [25.21 pins today's answers; 25.22 held on question 7]
- P1-H: the fence lets a pull request change the bar's numbers. [25.25 closes the odd spellings and the empty list; the fenced file list stays as it is: still not plotted]
- There is no independent reviewer and no recurring audit. [still not plotted: question 15]
- Routine per-PR review recall is not measured. [still not plotted; 26.20 and 26.22 add tests for lines no test pins, which is not the same thing]

Tripwire TW-3 (size M) [26.2]. A CI test that re-runs 3 stored rows (for example `results/grid-0014.json` results[3]) and the check-in 2 DSR pins on tuning data, and compares every metric with the stored figure to 1e-9. A change fails CI unless the same pull request adds a `docs/experiments/` entry naming the figures that moved. Unverified: how much the existing tests already pin.

### 4. Direct answers

(a) **Where the plotted path most likely goes wrong.** It fixes the engine (the S rows) and leaves the loop's own decision path as it is. After every chunk, the bar has the same low power and can still be passed by near-copies. Paper still trades a fixed $2,000. P1-A and P1-C still let a rule change slip past the log. Meanwhile about 40 chunks of numeric change go through a review whose recall is not measured. Confidence 70.

(b) **Is it too early to tell?** Not for the bar: the simulations settle its power now, with no forward data. Once built, 21.4 would add the paired test's numbers within days. For paper against the simulator, about 20 sessions with fills (early January 2027) settles P4-A from the order list. For an edge in forward data, 60 sessions (early March 2027) is the first day any change can pass. Even 250 sessions (about December 2027) gives only 14% power at N=168 for a Sharpe 1.0 rule over a 0.7 incumbent. Confidence 75.

(c) **Can the bar, as coded and after spec 21, let the loop learn within a year?** No. Spec 21 changes nothing in the decision step. At N=168, a Sharpe 1.0 challenger over a 0.7 incumbent is adopted by 250 sessions in 13.5% (Opus) to 14% (Sonnet) of paths, and by 500 sessions in 24%. No edge up to Sharpe 5.0 reaches 80% power within 252 sessions, and power falls as the edge grows. A no-edge rule is adopted by 250 sessions in 0.8% to 31% of paths, depending on correlation and shared Sharpe [SIM Table 1: 0.0% to 37.4% over all its cells by 250 sessions]. In an 8-rule forward file, no-edge rules make at least 52% of first-year passes [the SIM section: the JSON does not support "at least 52%" in every row]. A worse rule (0.5 against 0.7) is adopted 0.7 to 0.9 times as often as a clone [0.83 to 0.88 in the SIM section]. If a change does come, it says almost nothing about edge. Confidence 80.

### 5. Owner decisions that block the top 3

Moved to "Questions this raises for the owner" (questions 6, 7, 8, 10 and 12 to 15).

## MU: mutation test of the test suite

A mutation test asks whether the tests would notice a small wrong change to the code. An agent ran one on a copy of the repo after the review sections were written. The headline was checked against its `results.json`: 3,203 mutation points in 20 modules, 791 sampled and run, 589 killed (74%), 202 survived. The runner read every survivor by hand and classed 46 as harmless (the change makes no difference, or only to a message) and 156 as real gaps.

A surviving mutant is a gap in the tests: the line is not pinned, so a wrong change to it would pass CI. It is not a defect in the code unless a row says so. None of the 15 rows below found a wrong number in the code as it stands.

**Method.**

- A mutant is one small change to one line, made on the syntax tree: a comparison flipped (`<` for `<=`, `==` for `!=`), an operator swapped (`+` for `-`, `*` for `/`), a constant moved (n+1, 0 for 1, 252 for 365, True for False), `and` for `or`, a `not` removed, a return replaced by its default, an index moved by one, a `raise` removed, or a guard's test forced false. Docstrings, messages, logging and argument parsing are skipped (`proofs/mu/mutator.py`).
- Sampling: for each module a permutation seeded with 20261208, of which the first 60 points are run for the first eight engine modules (backtest, broker, metrics, overfit, governor, safety, strategies, grid) and the first 30 for the other twelve, or every point where there are fewer.
- Each mutant ran on its own copy of `engine/`, `scripts/`, `tests/`, `config/` and the fixtures the tests read, never on the checkout, against every test file that imports the module directly or through the import graph, with `pytest -x`. Killed means any failure, error or timeout; no mutant timed out.
- Baseline (`proofs/mu/baseline.json`): in such a copy 82 tests fail with no mutant, because they read CI and workflow files, the plan, the dashboard template or the QuantConnect port that the copy lacks, or assert a forward window counted from today's date. They are deselected by name, and five files are left out whole (`test_ai_trader.py` and `test_ai_replay.py`, which skip in a copy, `test_build_dashboard.py`, `test_cloud_loop_workflows.py`, `test_quantconnect_port.py`). Six slow tests in `tests/test_grid.py` (over 5 seconds each) were deselected for time only.
- Classification into harmless and real gap, and a severity of 1 to 5, is the runner's reading of each survivor (`proofs/mu/classify.py`), not a proof.
- Line numbers are those of the original files, not of the reformatted mutant.

**Per module.**

| Module | Points | Sampled | Killed | Survived | Kill % | Harmless | Real gaps |
|---|---|---|---|---|---|---|---|
| `engine/backtest.py` | 63 | 60 | 36 | 24 | 60 | 8 | 16 |
| `engine/broker.py` | 274 | 60 | 40 | 20 | 67 | 8 | 12 |
| `engine/metrics.py` | 245 | 60 | 39 | 21 | 65 | 4 | 17 |
| `engine/overfit.py` | 172 | 60 | 42 | 18 | 70 | 7 | 11 |
| `engine/governor.py` | 236 | 60 | 53 | 7 | 88 | 1 | 6 |
| `engine/safety.py` | 42 | 42 | 32 | 10 | 76 | 2 | 8 |
| `engine/strategies.py` | 300 | 60 | 47 | 13 | 78 | 3 | 10 |
| `engine/grid.py` | 294 | 60 | 36 | 24 | 60 | 3 | 21 |
| `engine/trials.py` | 185 | 30 | 19 | 11 | 63 | 2 | 9 |
| `engine/holdout.py` | 83 | 30 | 24 | 6 | 80 | 0 | 6 |
| `engine/paper_rules.py` | 65 | 30 | 24 | 6 | 80 | 0 | 6 |
| `engine/alpaca_adapter.py` | 158 | 30 | 19 | 11 | 63 | 0 | 11 |
| `engine/ledger.py` | 93 | 30 | 29 | 1 | 97 | 1 | 0 |
| `engine/tax.py` | 21 | 21 | 21 | 0 | 100 | 0 | 0 |
| `engine/stop.py` | 8 | 8 | 8 | 0 | 100 | 0 | 0 |
| `scripts/loop_decision.py` | 132 | 30 | 21 | 9 | 70 | 3 | 6 |
| `scripts/loop_scorecard.py` | 471 | 30 | 30 | 0 | 100 | 0 | 0 |
| `scripts/forward_sim.py` | 147 | 30 | 23 | 7 | 77 | 2 | 5 |
| `scripts/daily_paper_run.py` | 67 | 30 | 21 | 9 | 70 | 1 | 8 |
| `scripts/loop_fence.py` | 147 | 30 | 25 | 5 | 83 | 1 | 4 |
| Total | 3,203 | 791 | 589 | 202 | 74 | 46 | 156 |

The counts by module were recounted from `results.json` and match the runner's report.

**Checked here.** The rows below are 15 of the runner's real gaps: every line it rated severity 5 or 4 (14 lines), plus the fail-closed path of both brokers (severity 3, MU-H), which is a safety refusal. For each, the writing session read the code at the line and the tests in `tests/` for that function, and found no test that pins it. Because the run deselected six slow grid tests, every survivor in a module those tests reach was run again against those six tests on a clean copy: all 24 of those survivors still passed (6 of 6 tests, about 37 seconds each), so no row was dropped. The 82 tests that fail in a copy cannot kill a mutant there; none of them was found to read the lines below, apart from the seven date-bound forward-simulation tests, which run the forward simulation end to end and could reach MU-G; by the runner's reading they fail because they count forward days up to today, which would make them fail in any checkout; that was not checked here.

Where a row is tier 2 the line is a safety refusal or a number the evidence bar or a limit uses. Everything else is tier 3: no test pins the line, and nothing is wrong with it today.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| MU-A | 2 | `engine/overfit.py:71` (`dsr_of`) | No test pins this line: `sd(srs) ** 2` changed to `** 3` passes the suite. It is the variance of the trial Sharpes, which sets the expected best Sharpe the luck limb deflates against. `tests/test_overfit.py` pins `dsr()` on stored inputs and checks only that `dsr_of` falls as N grows; the scorecard test compares `dsr_of` with itself. A test should work out `dsr_of` by hand for a few fixed series (the variance of their Sharpes, then `dsr()`) and assert it to 1e-9. | confirmed (mutant survived; tests read) | mutation run, writer | The evidence bar's luck limb (`scripts/loop_decision.py:199-202`) and the scorecard, every day. | None today. A wrong change here would move the DSR the bar gates on with CI green. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-B | 2 | `scripts/loop_decision.py:220-221` (limb 5, beats the shadow) | No test pins these lines: four mutants survive (the challenger's `- 1` dropped, its first or last session moved by one, the shadow's first session moved by one). `tests/test_evidence_bar.py::test_it_must_beat_the_never_change_shadow` uses a shadow far ahead, so the limb still fails, and asserts only the session count. A test should assert `value["challenger"]` and `value["shadow"]` to a hand figure, and that a challenger one cent ahead of the shadow over the window passes and one cent behind fails. | confirmed (mutants survived; tests read) | mutation run, writer | The evidence bar, every day. | None today. With the `- 1` dropped every challenger beats the shadow, and CI stays green. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-C | 2 | `engine/safety.py:62` (`_trip`) | No test pins this line: removing the `raise` after a failed latch write passes the suite. The ledger then notes `safety_latch_set` while no latch file exists, and the run goes on: the stop fails open. No test makes the latch write fail. A test should make `os.replace` raise and assert that the trip raises, no latch note is written and no latch is reported. | confirmed (mutant survived; tests read) | mutation run, writer | Every permanent-stop or halt trip, simulated and paper. | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-D | 2 | `engine/alpaca_adapter.py:204` (`_orders_today`) | No test pins the kind filter: counting every row that is not an order passes the suite. `tests/test_alpaca_adapter.py::test_daily_order_count_comes_from_ledger` still passes because each pending submit also writes a note carrying the broker's mark (`:270-271`), so the count reaches the cap of 1 either way (rerun here on a copy). The count feeds the governor's daily order cap. A test should seed today's ledger with refusals and notes and no order and assert 0, and with two orders and nothing else assert 2. | confirmed (mutant survived and rerun; tests read) | mutation run, writer | Every paper submit (`max_orders_per_day`). | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-E | 2 | `engine/governor.py:253` | No test pins the risk formula: `qty * abs(px - sp)` changed to `qty / abs(px - sp)` passes. `tests/test_governor.py::test_risk_per_trade` does refuse an order one share over the cap, but with a stop exactly 1 below the price, where the two are equal. The code is right (see below). A test should use a stop 2 below the price and assert the cap at half the shares. | confirmed (mutant survived; tests read) | mutation run, writer | Only orders with a stop price; none carries one today (S2-H). | None today. | `mu/survivors.json` | new; the limit's reach is S2-H. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-F | 2 | `engine/governor.py:245` (de-risk cap) | No test pins the option multiplier in the de-risk cap: dividing by `mult` instead of multiplying passes. Every de-risk test uses a stock, where `mult` is 1. A test should refuse an option buy under de-risk whose value at 100 shares a contract is over half of what `max_position_pct` allows. | confirmed (mutant survived; tests read) | mutation run, writer | Options under de-risk; no option is traded today. | None today. Under the mutant an option could pass at up to 10,000 times the de-risk cap. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-G | 2 | `engine/backtest.py:70` (`run`), `:135` (`run_multi`) | No test pins the week-end flag inside the simulator: inverting it, or comparing the weekday as well (true every day), passes. `tests/test_strategies.py` checks the weekly rules with a hand-made context, not through `backtest.run`. A test should run the 15% vol target (or a weekly trend) through `backtest.run` on three weeks of bars and assert that its weight changes only on the last session of a week. | confirmed (mutants survived, also against the six slow grid tests; tests read) | mutation run, writer | The rule in force (QQQ hold, 15% vol target, weekly rescale) in the forward simulation every day, and every weekly backtest. What makes it tier 2: the forward curves the bar reads go through this line. | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-H | 2 | `engine/alpaca_adapter.py:249`; `engine/broker.py:419` | No test pins the fail-closed path: when the governor check raises, `submit` must log a refusal and return a `Rejection`. Returning `None` instead passes the suite in both brokers; no test makes the check raise. The order is still not sent, but nothing is logged or counted. A test should make `check` raise and assert a `Rejection` with "error before check" and one `refusal` row. | confirmed (mutants survived; tests read) | mutation run, writer | Every submit, paper and simulated, when the check raises (a malformed limit or account answer). | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 80 |
| MU-I | 3 | `scripts/daily_paper_run.py:92` | No test pins this refusal: removing "limits mode is not 'paper'" passes, because the adapter refuses the same file when it is built (`engine/alpaca_adapter.py:176`) and `test_refuses_non_paper_limits` passes on that. One of two locks is unpinned. A test should assert the script's own message, or that the refusal comes before the adapter is built. | confirmed (mutant survived; tests read) | mutation run, writer | Every paper run. | None: the second lock holds. Why tier 3 and not 2: the refusal is pinned through the adapter. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 90 |
| MU-J | 3 | `engine/strategies.py:193` (TSMOM) | No test pins how far back TSMOM looks: comparing with `closes[-1 + months]` instead of `closes[-1 - months]` passes. `tests/test_strategies.py::test_tsmom_compares_with_n_month_ends_ago` uses exactly `months + 1` closes, where both pick a close that gives the same answer. A test should use twice as many month-ends, with the close `months` back above the last and the later one below it. | confirmed (mutant survived; tests read) | mutation run, writer | Every TSMOM rule: grid rows and candidates. Not the rule in force. | None today. | `mu/survivors.json` | new; related CR-E (TSMOM has no rule text in the specs). Open plot, spec 26, not on main: 26.22 | 85 |
| MU-K | 3 | `engine/metrics.py:53` (`compute`) | No test pins the volatility formula: `(r - mean)` changed to `(r + mean)` passes. `tests/test_metrics.py` checks volatility on returns of +10% and -10%, whose mean is 0. A test should use returns with a mean that is not 0. | confirmed (mutant survived, also against the six slow grid tests; tests read) | mutation run, writer | The volatility figure of every result file. | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 85 |
| MU-L | 3 | `engine/grid.py:380` | No test pins which CVaR goes into the gate: giving the strategy the benchmark's CVaR passes. `tests/test_grid.py` tests `verdict()` alone on hand figures; nothing checks that `run_grid` hands it the strategy's own loss basket. A test should run a small grid in which a rule beats the benchmark on return and drawdown but has a worse CVaR, and assert `gate_pass` false with `cvar_ok` false. | confirmed (mutant survived, also against the six slow grid tests; tests read) | mutation run, writer | Every grid result's gate (ADR-0035's third limb), which the check-in pages read. | None today. A wrong change would pass rules on the benchmark's tail. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 80 |
| MU-M | 3 | `engine/holdout.py:125` (`_iso`) | No test pins the date cut: reading 11 characters instead of 10 passes. A date written as a full time stamp (`2024-12-03T00:00:00`) then reads as no date, so a results file that touches the holdout that way would pass the guard. No test puts a time stamp in a results file. A test should assert that a record ending `2024-12-03T00:00:00` is caught. | confirmed (mutant survived; tests read) | mutation run, writer | `tests/test_results_holdout.py` over every results file, and `scripts/crosscheck_gap.py`. No results file holds such a stamp today. | None today. | `mu/survivors.json` | new; related S4-B (other spans the guard misses). Open plot, spec 26, not on main: 26.22 | 80 |
| MU-N | 3 | `engine/metrics.py:107` (`LOWER_IS_BETTER`) | No test pins the direction of Calmar in the loss-basket rank: marking it lower-is-better passes. The rank test compares a curve with no drawdown, whose Calmar is None. A test should rank two curves with drawdowns and different Calmars and assert the higher Calmar ranks better. | confirmed (mutant survived, also against the six slow grid tests; tests read) | mutation run, writer | The loss-basket rank in every grid result. | None today. | `mu/survivors.json` | new. Open plot, spec 26, not on main: 26.22 | 80 |
| MU-O | 3 | `engine/metrics.py:194` (`basket_intervals`) | No test pins the interval quantiles: four mutants of `(1 - level) / 2` survive (`1 - level` to `1 + level`, either `1` to `0`, and `2` to `3`). `tests/test_loss_basket.py` checks only that the low end is below the high end and the point figure. A test should assert the bounds for a fixed seed against quantiles worked out from the same draws. | confirmed (mutant survived, also against the six slow grid tests; tests read) | mutation run, writer | The loss-basket intervals in every grid result. | None today. | `mu/survivors.json` | new; related S3-B (the bootstrap's edge days). Open plot, spec 26, not on main: 26.22 | 80 |

Two survivors the runner flags as possibly more than a test gap were read against the code:

- `engine/governor.py:253` (MU-E). The runner says the `risk_per_trade_pct` limit "is never enforced by any test". That is not so: `tests/test_governor.py::test_risk_per_trade` refuses an order one share over the cap. But it uses a stop exactly 1 below the price, where `qty * 1` and `qty / 1` are the same, so the formula itself is not pinned. The code is right. Whether the limit can fire at all is row S2-H: in the simulator no order carries a stop price, so the check never runs; MU-E adds nothing to that.
- `scripts/daily_paper_run.py:92` (MU-I). Removing the paper-mode refusal survives because the adapter refuses the same limits file when it is built (`engine/alpaca_adapter.py:176`), and `test_refuses_non_paper_limits` passes on that second refusal. One of two locks is unpinned; the code is right.

**Limits.**

- Samples of 8 to 60 mutants a module: a kill rate carries about 10 points of noise either way, and a module with 6 to 12 survivors is a list of examples, not a census.
- Equivalent mutants (a change that cannot alter any result) cannot be found automatically. The harmless class is a reading of each line and may be wrong both ways.
- Deselected tests: the 82 tests that fail in a copy cannot kill anything there, so survivors in code only they reach are over-counted. The runner names `scripts/forward_sim.py:302`, `:305`, `:307` and `:325`, which only date-bound tests reach. Those tests also fail in a full checkout today.
- Some kills are crashes (a TypeError or a division by zero) rather than a failed assertion. A crash counts as a kill but shows only that the code runs, not that the number is checked, so the 74% kill rate overstates how much the tests pin.
- Mutants of one line at a time do not test interactions between files, where most of the night's real defects are.

A full mutation run of all 3,203 points was still going when the text above was written; no figure above is from it. It has since finished: see "MU, full run" below. Rerun: `proofs/mu/README.md` (about an hour on three workers for the sample; not in `run_all.sh`). `proofs/mu/survivors.json` holds the sample's 202 survivors.

### MU, full run (added 2026-12-08, after the third pass)

The full run finished. It uses the same script, seed and deselected tests as the sample above, on all 3,203 points. Nothing in the repo was changed by it. A survivor is still a gap in the tests, not a defect in the code.

| | Sample (above) | Full run |
|---|---|---|
| Points run | 791 | 3,203 |
| Killed | 589 (74%) | 2,499 (78%) |
| Survived | 202 (26%) | 704 (22%) |
| Read as harmless | 46 | 246 |
| Read as real gaps | 156 (20% of points) | 458 (14% of points) |

So the suite would miss about one wrong one-line change in seven, not one in five. The sample overstated the gap because it ran at most 60 points a module: `scripts/loop_scorecard.py` has 471 points, every one killed, and counted for 30. Without that module the full run's kill rate is 74%, the sample's figure.

**How the 502 new survivors were read.** The 202 survivors of the sample keep their class. The other 502 were split by module into four lists, and one Sonnet agent read each list against the same rubric (`proofs/mu/classify.py`): the whole function, its callers and the tests for it. They ran no mutant. The classes are a reading and can be wrong both ways. One reader per list; no second blind reader, except for the lines in the next table.

Real gaps by severity (5 is highest): 9 at severity 5, 39 at 4, 135 at 3, 154 at 2, 121 at 1.

**Per module, full run.**

| Module | Points | Killed | Survived | Kill % | Harmless | Real gaps |
|---|---|---|---|---|---|---|
| `engine/backtest.py` | 63 | 37 | 26 | 59 | 8 | 18 |
| `engine/broker.py` | 274 | 198 | 76 | 72 | 29 | 47 |
| `engine/metrics.py` | 245 | 166 | 79 | 68 | 15 | 64 |
| `engine/overfit.py` | 172 | 129 | 43 | 75 | 17 | 26 |
| `engine/governor.py` | 236 | 203 | 33 | 86 | 11 | 22 |
| `engine/safety.py` | 42 | 32 | 10 | 76 | 2 | 8 |
| `engine/strategies.py` | 300 | 242 | 58 | 81 | 18 | 40 |
| `engine/grid.py` | 294 | 179 | 115 | 61 | 35 | 80 |
| `engine/trials.py` | 185 | 124 | 61 | 67 | 12 | 49 |
| `engine/holdout.py` | 83 | 64 | 19 | 77 | 4 | 15 |
| `engine/paper_rules.py` | 65 | 54 | 11 | 83 | 1 | 10 |
| `engine/alpaca_adapter.py` | 158 | 123 | 35 | 78 | 7 | 28 |
| `engine/ledger.py` | 93 | 88 | 5 | 95 | 2 | 3 |
| `engine/tax.py` | 21 | 21 | 0 | 100 | 0 | 0 |
| `engine/stop.py` | 8 | 8 | 0 | 100 | 0 | 0 |
| `scripts/loop_decision.py` | 132 | 95 | 37 | 72 | 20 | 17 |
| `scripts/loop_scorecard.py` | 471 | 471 | 0 | 100 | 0 | 0 |
| `scripts/forward_sim.py` | 147 | 98 | 49 | 67 | 38 | 11 |
| `scripts/daily_paper_run.py` | 67 | 50 | 17 | 75 | 6 | 11 |
| `scripts/loop_fence.py` | 147 | 117 | 30 | 80 | 21 | 9 |
| Total | 3,203 | 2,499 | 704 | 78 | 246 | 458 |

`scripts/loop_scorecard.py` and the two smallest modules have no survivor. The weakest by kill rate are `engine/backtest.py` (59%), `engine/grid.py` (61%), `engine/trials.py` (67%), `scripts/forward_sim.py` (67%) and `engine/metrics.py` (68%). Of the 49 survivors in `scripts/forward_sim.py`, 38 are read as harmless; about 28 of those sit in the AI replay, whose tests skip in this container (`exchange_calendars` is missing) and run in CI.

**The severity 4 and 5 lines among the new survivors, attacked again.** A second Sonnet agent was given the 27 lines and told to prove each rating wrong: read the function, apply the change in a scratch copy and run that module's test files with nothing deselected, and check the row against MU-A to MU-O. Its table is `proofs/mu/verify_high.tsv`.

Of the 27: 12 stand as described, 9 are real but narrower, 5 are the same line and idea as a row above (MU-B twice, MU-D, MU-I, MU-J), and 1 is wrong: removing the refusal at `scripts/daily_paper_run.py:89` is caught by `tests/test_paper_rules.py::test_paper_run_uses_rules_file` when nothing is deselected. Only that one was caught by a test. The 21 that are new make the 11 rows below, grouped by function. None found a wrong number in the code as it stands.

Where a row is tier 2 the line sizes or refuses an order, or feeds a figure the bar or a limit reads, on a path that runs today. The rest are tier 3.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| MU-P | 2 | `engine/strategies.py:261-270` (`VolTarget.scale`) | No test pins the vol target's arithmetic: 16 one-line changes on these lines pass, 13 of them read as real gaps. Among them: the week-end test inverted (`:261`), the running week never trimmed (`:262-263`), the returns started one bar early (`:268`), 252 changed to 365 and `n - 1` to `n + 1` (`:270`). The tests use prices with no volatility, where every version gives the same scale. A test should work out the scale by hand on prices that move (alternating +1% and -1%), on a week-end and mid-week, near a step edge. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Every paper run, forward simulation and shadow: the rule in force is QQQ with a 15% vol target. | None today: the code is right. A wrong change here would resize the paper position and every vol-target curve the bar reads, and CI would stay green. 365 for 252 raises the volatility by 20%, which can drop the weight a whole step. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.1: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`); the four survivors left on its lines are harmless or not chased (constant shift, `end >= 0`) | 85 |
| MU-Q | 2 | `engine/strategies.py:321` (`weights_to_orders`, fractional branch) | No test pins the sign of a partial sell: `-1` changed to `-0` passes, and the sell is then skipped because its size is 0. The tests cover buys and full liquidation only. A test should hold 9 shares against a target near 5 and assert one sell of 4. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Every paper run and simulation of a rule that trims a holding; the vol target does when volatility rises. | None today. With the change a position would never be trimmed: the vol target could raise exposure and not lower it. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.2: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`); the two survivors left are equivalent (decision 4) | 90 |
| MU-R | 2 | `engine/broker.py:482` (`SimBroker`, sell) | No test pins when the average cost is dropped: dropping it while shares remain (`== 0` to `!= 0`) passes. A second sell then raises `KeyError`, and a later buy loses the cost basis. No test sells one holding in two parts. A test should buy 10, sell 4, sell 6 and check realised profit against a hand sum. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Every simulation of a rule that sells part of a holding. | None today. A crash, or wrong realised profit and tax, in any vol-target result. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.2: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`); the named mutant is killed, but `broker.py:505` `== 0` to `== 1` still survives and is not named by any chunk | 85 |
| MU-S | 2 | `engine/alpaca_adapter.py:213` (`state`) | No test pins today's loss: `last_equity - equity` changed to `last_equity + equity` passes, and so does a floor of 1 for 0. The first makes the daily loss stop fire on every opening order. No test gives the fake account a `last_equity` that differs from its equity. A test should refuse a buy at a 6% fall with a 5% stop and allow one with no fall. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Every paper run: the figure feeds the governor's daily loss stop (ADR-0038). | None today. The broken version fails loudly (every buy refused). A version that understates the loss would be silent: the stop would not fire. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.3: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 90 |
| MU-T | 2 | `engine/strategies.py:134` (`TrendSMAWeekly`) | No test pins how many weeks are dropped mid-week: `ends[:-1]` changed to `ends[:-2]` passes, so the signal would use a week older than it should. A test should use four week-ends with a running last week and assert the weight. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Weekly trend rules in the forward simulation's candidates. | None today. The signal would differ only near a crossing. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.1: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 70 |
| MU-U | 3 | `engine/trials.py:87` (`returns_from_curve`), `:203` (`correlation`), `:227` (`clusters`) | No test pins the registry's return series or its clustering: six changes pass. `b / a - 1` to `b / a + 1` or `b * a - 1` stores a wrong series for good; `p[0]` to `p[1]` compares a series with itself, so every pair correlates at 1; the cluster average multiplied instead of divided over-merges. No test calls `returns_from_curve` or `correlation` on hand figures. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | The daily registry count. Effective N feeds a note and the scorecard; limb 4 uses N, not effective N. | None today, and none on the bar. The append-only registry would keep a wrong series. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.5: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 72 |
| MU-V | 2 | `engine/governor.py:231` (order cap as a share of equity) | No test pins the cap when it is set as `max_order_pct`: `/ 100` changed to `* 100` passes, and the cap then never fires. Every test that refuses an order on size uses `max_order_usd`. A test should set 5% of 10,000 and refuse 600 while allowing 500. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | Every order. At today's dial of 100% (ADR-0027) the position cap is as strict or stricter, so nothing changes. | None today. It would matter the day the owner lowers the dial. The second reader rated it narrower for that reason. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.4: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 75 |
| MU-W | 3 | `scripts/forward_sim.py:81` (`GATE_DD`), `:243` (`drawdown_ok`) | No test pins the drawdown mark of a forward entry: changing the 0.75 ratio, or dividing where the code multiplies, passes. The tests check that the field exists. | confirmed (as MU-P); the second reader ran the seven forward-simulation tests that fail in this container by giving the copy a holiday list | mutation run, reader, second reader | Every daily forward file and the registry's `gate` summary. | None on a decision: the mark is reported and stored, and no limb of the bar reads it. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.6: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 75 |
| MU-X | 3 | `scripts/loop_decision.py:170` (the peer set of limb 4) | No test pins which forward results count as peers: with `and` changed to `or`, a result of kind `ai_trader` would join the Deflated Sharpe peer set. The first reader also said it could be matched as the challenger; the second reader showed it cannot (its rule is null, so `LoopLogError`). | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | The daily decision, only when the forward file carries an `ai_trader` entry. Whether today's does was not read. | None today. A wider peer set changes the spread limb 4 deflates against. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.6: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`) | 65 |
| MU-Y | 3 | `scripts/loop_fence.py:257` (a failed `git diff`), `:281` (protected names with a suffix) | No test pins two refusals of the fence: a `git diff` that fails read as no changes, and `main~1` or `origin/main^{commit}` not refused as a protected name. A failed `rev-parse` or `merge-base` is still caught at the 40-hex check. | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | The pull-request fence in the march and resolve workflows, not the daily path. Both workflows pass plain names. | None today. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.7: every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`); the `maxsplit` survivor is equivalent (decision 4) | 75 |
| MU-Z | 3 | `engine/alpaca_adapter.py:305` (age of a waiting order); `engine/governor.py:242` (position cap for options) | No test pins two lines no run reaches: minutes worked out as seconds times 60, so any order over a second old counts as stale and `cancel_stale` cancels it; and the option multiplier divided where it should multiply in the position cap. The second is beside MU-F (`:245`, the de-risk cap). | confirmed (mutant survived the whole suite in a scratch copy, nothing deselected; tests read) | mutation run, reader, second reader | None: `--cancel-stale` is off in the paper workflow, and no option is traded. | None today. | `mu/full_run.tsv`, `mu/verify_high.tsv` | pinned by spec 28, chunk 28.3 (age) and 28.4 (options): every named mutant is killed on the rerun of 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`); the `eq < 0` survivor is equivalent | 80 |

MU-P is the widest: the vol target that sizes the paper position has no test on prices that move. The second reader's notes that narrow a claim are in its table; two worth knowing are that `alpaca_adapter.py:305` needs a flag the workflow does not pass, and that the order cap of MU-V is redundant at today's dial.

**What this means for the plan.** Spec 26's chunk 26.22 gives the highest-ranked survivors a test each, "at most 20", a cap set from the sample. With MU-A to MU-O there are now 26 rows, and 48 survivors were read at severity 4 or 5 (the second reader narrowed 9 of the last 27), so the cap no longer covers the top of the list. Whether to raise the cap or add a chunk is an engineering choice for a later plot; nothing in `plan/` is changed here.

**Limits.** The limits listed above for the sample apply. Also: the kill rate counts crashes as kills; the readers judged by reading and ran nothing; and the deselected tests (82, plus five files) cannot kill anything in a copy, so survivors in code only they reach are over-counted. The refutation pass ran those tests for its 27 lines only.

Rerun the tally from the repo root: `python3 docs/experiments/analysis-engine-audit-2026-12-08/proofs/mu/tally_full.py`. `proofs/mu/full_run.tsv` holds every point and its result, and `proofs/mu/classify_full.tsv` the reading of the 502 new survivors. The four readers' proposed tests are in `proofs/mu/top_gaps_full.md`.

### MU after 26.22 (added 2026-12-09)

Chunk 26.22 (D86, closes A51 and A52) gave MU-A to MU-O a test each, 18 test functions in 12 test files, named `test_mu_<letter>_*`. Each was run in a scratch copy of the worktree against the survivors' own mutants (applied by hand to the current text, since several lines have moved since the run) and fails there; each passes on today's code. No code changed.

| Row | Test file | Mutants killed (of the 202) |
|---|---|---|
| MU-A | `tests/test_overfit.py` | 1 (`** 3`) |
| MU-B | `tests/test_evidence_bar.py` | 4 (the `- 1`, the challenger's first and last session, the shadow's first) |
| MU-C | `tests/test_safety.py` | 1 (`raise` removed) |
| MU-D | `tests/test_alpaca_adapter.py` | 1 |
| MU-E | `tests/test_governor.py` | 1 |
| MU-F | `tests/test_governor.py` | 1 (`/ mult`; the `eq <= 0` mutant on the same line is harmless, class a, and stays) |
| MU-G | `tests/test_backtest.py` (`run` and `run_multi`) | 6 (the comparison inverted, and `[:2]` read as `[:3]`, either side, in each) |
| MU-H | `tests/test_alpaca_adapter.py`, `tests/test_broker.py` | 2 |
| MU-I | `tests/test_daily_paper_run.py` | 1 |
| MU-J | `tests/test_strategies.py` | 2 (the look-back, and `>` read as `>=`; the line has been rewritten by 24.15, so the look-back is pinned as the window length) |
| MU-K | `tests/test_metrics.py` | 2 (`r + mean`, and `0.0` read as 1 for a single return) |
| MU-L | `tests/test_loss_basket.py` | 1 |
| MU-M | `tests/test_results_holdout.py` | 1 |
| MU-N | `tests/test_loss_basket.py` | 1 |
| MU-O | `tests/test_loss_basket.py` | 4 (and the three more on the upper bound, killed too) |

29 of the 202 survivors are killed, so **173 of the sample's 791 mutants still survive** (127 class b, real gaps; 46 class a, harmless by the hand reading in `proofs/mu/classify.py`). `proofs/mu/survivors.json` is left as the run wrote it, because `tally_full.py` and plan 32 read it; this section is its update. Each remaining class b survivor has its reason: MU-P to MU-Z are taken by spec 28 and the rest of the severity 3 rows by spec 32 (table 32.1); none sits on a line an open chunk rewrites. The `eq <= 0` mutant at `engine/governor.py:245` is class a and is not pinned. The pull request carries the red runs (the commit message of the tests lists each row's mutants). A re-run of the whole harness (about an hour) was not made here: the check was each test against its own mutants.

## SIM2: the proposed paired test and the S3-A options, simulated

This section is reference material about plans that are not on main, not a decision (ADR-0001). It measures the open plot, spec 21 (`plan/21-paired-challenger-test.md`, pull request 114, not on main), and the S3-A options of the open plot, spec 24 (`plan/24-engine-audit-fixes.md`, "Open questions", pull request 116, not on main). An agent ran it after the SIM section, on the SIM section's harness. Synthetic returns only: no bar, no registry and no forward file of the project was read. No rule was tried and the attempt count does not move.

**Method.**

- **Harness.** Same harness as the SIM section, imported by path, not copied (`proofs/sim-opus/common.py`: `gen_equity`, `fast_pass`, `first_day`). Same process: 15% yearly vol, $2,000 curves rounded to cents, series 0 is the rule in force and the shadow, first change only, checked every session.
- **Seeds.** Same cells, seeds and batch splits as the Opus run (null 1001-1024, power 2001-2024, sweep 3001-3060), 2,000 paths a cell. So V0 reproduces the SIM tables exactly; the largest gap over 48 cells × 4 horizons is 0.0. New cells use new seeds, listed in `results.json`.
- **Validation.** `sim-opus/validate.py` was re-run first (`sim-paired/validate.json`): 20,442 checks against the real `evidence()`, 0 mismatches.
- **What a variant changes.** Every variant is scored on the same paths and changes limb 4 only. Limbs 1, 2, 3 and 5 are kept. Limb 6 is "not fragile" in every path, as in the SIM section.
- **Checks of the new code.** The paired test matches a plain-Python copy of spec 21's contract: largest gap in the statistic 4e-14, pass decision equal in 216 of 216 cases. The scaled-difference t matches to 1.5e-12. V0 rebuilt from the same moments equals `fast_pass` on every day.
- **Option (a) reading.** It reproduces spec 24's own figures: 9.29 / 4.39 / 3.09 against 9.2 / 4.4 / 3.1 at N=154, and 6.97 / 3.31 / 2.33 against 6.9 / 3.3 / 2.3 at N=11.
- **V4 boundaries.** O'Brien-Fleming-type spending, worked out by exact numerical integration. A 2-million-draw check gives a size of 0.0499 for 0.05.
- **Compute.** About 8 minutes on 4 cores. K=20 kept for the no-edge table; power run at K=1 and K=5.

**What spec 21 says (quoted).**

- **Statistic:** "Default: the difference in Sharpe ratios of the two return series, with the paired standard error of Memmel (2003, a correction of Jobson and Korkie 1981), one-sided, using the observed correlation of the two series. Returns are per day, zero risk-free rate, as in `engine/overfit.py`."
- **Correction:** "The correction for the number of challengers tried is Bonferroni: the one-sided level 0.05 is divided by `m`, the number of challengers tried, passed in by the caller. The measurement reports `m` = 1, 39 (the registry's distinct rules today) and 168 (its lines, the N the Deflated Sharpe bar uses today), so the owner sees both readings."
- **Second candidate:** "Return difference scaled to equal volatility | Scale the challenger by sd(incumbent) / sd(challenger), then a paired t-test on the daily difference". And: "The measurement reports the default and the scaled-difference candidate side by side."
- **Bootstrap:** "Circular block bootstrap of the paired series (Ledoit and Wolf 2008)", "run only on a small sample (200 paths per cell) as a check of the default's false-pass rate."
- **Other limbs:** "Limbs 1 to 3 (60 sessions, 20 in place, one change per 20 sessions) are applied to both, as ADR-0036 states them. Limbs 5 and 6 are not simulated".
- **Looks:** "Peeking: the test is evaluated on every session from the 60th to `H`, the way the loop runs daily. A path passes if it passes on any of them." With "`H` = 60, 126 and 252".
- **Contract:** "It returns `None` when it cannot judge (series of different lengths, under 3 sessions, no spread in either series): a missing answer never passes".
- **Switch rule:** "What would change the default: the default's false-pass rate on the block-shuffled data, at the same horizon, is above twice that of today's bar."
- **Use:** out of scope is "Replacing or loosening limb 4, or any limb. Needs a new ADR." The last open question asks whether the owner wants "a new ADR to replace limb 4".

**Open choices in spec 21, and the reading used.**

1. **What `m` the loop would pass.** The spec says only "passed in by the caller". Most literal: the challengers in the forward file, m=K. Also run: m=39 and m=168, the spec's own readings. **This choice changes every answer.**
2. **Replace limb 4, or add a seventh limb.** The spec names only replacing limb 4, by a new ADR. V2 (a seventh limb) is not a reading of the spec and was not run.
3. **Limb 5 kept or dropped.** The spec's measurement drops it. No effect: the result is identical in every cell.
4. **Memmel or scaled difference.** Both were run. They differ by at most 1.2 points in any cell, so only Memmel (V1) is shown.
5. **Correction for repeated looks.** None in the spec. V4 is NOT IN ANY SPEC and is only an illustration.
6. **Bootstrap block length.** Not stated. The bootstrap was not run.
7. **Perfectly correlated series** (an exact copy, or the rule in force times 1.5). Not covered by the `None` cases; the closed form is 0/0. Treated here as "not passed".
8. **Strict or non-strict p < 0.05/m.** No effect.

S3-A options as coded (spec 24's words; the 0.95 bar unchanged):

- **(a)** "Spread from the counted trials, with the 1/(T-1) floor": spread = max(spread of the forward file's Sharpes, 1/(T-1)), T the number of returns.
- **(b)** "As (a), deflating for the effective number of independent trials". Effective N is taken two ways:
  - the forward file's clusters at the registry cut of 0.7: K+1 clusters at correlation 0 or 0.5, and 1 cluster at 0.9 and up;
  - the 2026-12-05 audit's 11.
- **(c)** "Keep today's spread, leave the challenger out of it, and refuse to judge ... fewer than a stated number of unlike rules". The number is not stated; 3 was used, and 2 gives the same results in these cells. "Unlike" means a different cluster at the 0.7 cut.
- **(d)** Identical to V0 by construction.

**Table 1. Share of paths with a rule change, no true edge (percent).**

**1a. V0 reproduces the SIM section exactly** (this run / SIM Opus, N as coded, same seeds):

| Shared Sharpe | K | Corr. | by 60 | by 120 | by 250 | by 500 |
|---|---|---|---|---|---|---|
| 0 | 1 | 0.5 | 1.9 / 1.9 | 6.8 / 6.8 | 10.5 / 10.5 | 13.7 / 13.7 |
| 0 | 5 | 0.99 | 5.0 / 5.0 | 14.1 / 14.1 | 19.6 / 19.6 | 24.1 / 24.1 |
| 0 | 20 | 0.9 | 4.5 / 4.5 | 10.8 / 10.8 | 16.6 / 16.6 | 21.9 / 21.9 |
| 0.7 | 1 | 0.9 | 5.4 / 5.4 | 17.3 / 17.3 | 26.6 / 26.6 | 39.1 / 39.1 |
| 0.7 | 5 | 0.99 | 7.9 / 7.9 | 25.1 / 25.1 | 37.4 / 37.4 | 51.9 / 51.9 |
| 0.7 | 20 | 0.5 | 2.7 / 2.7 | 9.8 / 9.8 | 20.8 / 20.8 | 36.8 / 36.8 |

**1b. V1: limb 4 replaced by spec 21's paired test.** Rows at correlation 0.999 are new near-clone cells (seeds 8001, 8002).

| Shared Sharpe | K | Corr. | m=K, by 60 | by 120 | by 250 | by 500 | m=168, by 60 | by 120 | by 250 | by 500 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0 | 5.3 | 14.6 | 19.8 | 24.2 | 0.1 | 0.4 | 0.5 | 0.6 |
| 0 | 1 | 0.5 | 5.1 | 13.9 | 20.2 | 24.2 | 0.1 | 0.2 | 0.4 | 0.4 |
| 0 | 1 | 0.9 | 5.2 | 13.8 | 19.9 | 25.4 | 0.0 | 0.2 | 0.3 | 0.5 |
| 0 | 1 | 0.99 | 7.2 | 15.4 | 22.1 | 26.5 | 0.1 | 0.3 | 0.3 | 0.4 |
| 0 | 5 | 0 | 5.8 | 14.4 | 20.1 | 25.7 | 0.3 | 1.1 | 1.7 | 2.1 |
| 0 | 5 | 0.5 | 5.8 | 17.8 | 24.9 | 31.1 | 0.1 | 1.0 | 1.6 | 2.1 |
| 0 | 5 | 0.9 | 5.1 | 16.8 | 24.8 | 31.9 | 0.3 | 0.9 | 1.7 | 2.1 |
| 0 | 5 | 0.99 | 4.7 | 16.3 | 24.3 | 31.6 | 0.1 | 0.8 | 1.3 | 1.9 |
| 0 | 20 | 0 | 4.3 | 13.4 | 19.6 | 23.2 | 1.1 | 3.0 | 4.5 | 5.5 |
| 0 | 20 | 0.5 | 5.8 | 17.6 | 25.7 | 31.8 | 1.2 | 4.2 | 6.2 | 7.8 |
| 0 | 20 | 0.9 | 5.3 | 20.1 | 30.0 | 38.8 | 0.5 | 2.7 | 5.0 | 7.4 |
| 0 | 20 | 0.99 | 6.1 | 21.4 | 32.0 | 39.8 | 0.8 | 4.5 | 6.3 | 8.7 |
| 0.7 | 1 | 0 | 5.9 | 15.2 | 20.8 | 25.9 | 0.1 | 0.2 | 0.5 | 0.6 |
| 0.7 | 1 | 0.5 | 5.1 | 13.0 | 18.4 | 23.4 | 0.0 | 0.1 | 0.3 | 0.4 |
| 0.7 | 1 | 0.9 | 5.5 | 13.5 | 18.2 | 22.9 | 0.1 | 0.3 | 0.5 | 0.5 |
| 0.7 | 1 | 0.99 | 4.5 | 12.5 | 18.8 | 24.4 | 0.0 | 0.1 | 0.1 | 0.2 |
| 0.7 | 1 | 0.999 | 5.2 | 14.2 | 20.5 | 25.6 | 0.1 | 0.2 | 0.4 | 0.6 |
| 0.7 | 5 | 0 | 4.6 | 14.1 | 19.9 | 23.9 | 0.2 | 1.2 | 1.7 | 2.5 |
| 0.7 | 5 | 0.5 | 5.3 | 16.8 | 24.5 | 29.8 | 0.3 | 1.5 | 2.1 | 2.6 |
| 0.7 | 5 | 0.9 | 5.5 | 17.5 | 25.7 | 32.0 | 0.2 | 1.3 | 1.6 | 1.8 |
| 0.7 | 5 | 0.99 | 5.9 | 15.6 | 24.6 | 32.7 | 0.1 | 0.9 | 1.8 | 2.4 |
| 0.7 | 5 | 0.999 | 5.7 | 17.5 | 25.9 | 32.6 | 0.1 | 0.8 | 1.4 | 1.7 |
| 0.7 | 20 | 0 | 4.6 | 14.3 | 20.2 | 24.6 | 1.1 | 3.4 | 4.9 | 6.0 |
| 0.7 | 20 | 0.5 | 5.7 | 19.0 | 26.5 | 33.7 | 0.8 | 3.5 | 5.9 | 7.3 |
| 0.7 | 20 | 0.9 | 6.5 | 20.4 | 31.8 | 38.9 | 1.1 | 4.0 | 6.3 | 8.1 |
| 0.7 | 20 | 0.99 | 5.2 | 21.4 | 31.9 | 39.5 | 0.4 | 2.9 | 5.1 | 7.0 |

**1c. Every variant, by 500 sessions.** First figure: N as coded, or m=K, or the forward file's effective N. Second figure: N=168, or m=168, or effective N 11. Horizons 60 to 250 for every variant are in `results.json`.

| Shared Sharpe | K | Corr. | V0 | V1 paired | V3a (a) | V3b (b) | V3c (c) | V4 OBF (illustration) |
|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0 | 6.2 / 1.3 | 24.2 / 0.6 | 4.6 / 0.0 | 4.6 / 0.0 | 0.0 / 0.0 | 4.7 / 0.0 |
| 0 | 1 | 0.5 | 13.7 / 4.8 | 24.2 / 0.4 | 9.0 / 0.0 | 9.0 / 0.4 | 0.0 / 0.0 | 5.2 / 0.1 |
| 0 | 1 | 0.9 | 16.1 / 9.2 | 25.4 / 0.5 | 8.4 / 0.0 | 0.0 / 0.7 | 0.0 / 0.0 | 5.6 / 0.1 |
| 0 | 1 | 0.99 | 17.5 / 14.5 | 26.5 / 0.4 | 8.6 / 0.0 | 0.0 / 0.4 | 0.0 / 0.0 | 5.1 / 0.0 |
| 0 | 5 | 0 | 1.1 / 0.0 | 25.7 / 2.1 | 1.1 / 0.0 | 1.1 / 0.1 | 19.2 / 5.2 | 4.0 / 0.1 |
| 0 | 5 | 0.5 | 6.8 / 0.1 | 31.1 / 2.1 | 4.6 / 0.0 | 4.6 / 1.3 | 23.0 / 6.5 | 5.4 / 0.4 |
| 0 | 5 | 0.9 | 20.8 / 8.0 | 31.9 / 2.1 | 4.7 / 0.1 | 0.0 / 2.4 | 0.0 / 0.0 | 4.8 / 0.1 |
| 0 | 5 | 0.99 | 24.1 / 19.1 | 31.6 / 1.9 | 2.9 / 0.1 | 0.0 / 1.2 | 0.0 / 0.0 | 4.7 / 0.0 |
| 0 | 20 | 0 | 1.1 / 0.0 | 23.2 / 5.5 | 1.1 / 0.0 | 1.1 / 5.9 | 10.4 / 1.3 | 3.3 / 0.4 |
| 0 | 20 | 0.5 | 6.2 / 0.4 | 31.8 / 7.8 | 3.7 / 0.2 | 3.7 / 9.8 | 16.9 / 3.5 | 4.3 / 0.9 |
| 0 | 20 | 0.9 | 21.9 / 11.6 | 38.8 / 7.4 | 1.9 / 0.1 | 0.0 / 4.5 | 0.0 / 0.0 | 4.1 / 0.5 |
| 0 | 20 | 0.99 | 24.4 / 21.0 | 39.8 / 8.7 | 0.5 / 0.0 | 0.0 / 1.2 | 0.0 / 0.0 | 5.2 / 0.8 |
| 0.7 | 1 | 0 | 31.8 / 12.3 | 25.9 / 0.6 | 25.3 / 0.0 | 25.3 / 1.1 | 0.0 / 0.0 | 5.8 / 0.0 |
| 0.7 | 1 | 0.5 | 34.9 / 18.4 | 23.4 / 0.4 | 24.3 / 0.1 | 24.3 / 2.8 | 0.0 / 0.0 | 5.1 / 0.1 |
| 0.7 | 1 | 0.9 | 39.1 / 27.5 | 22.9 / 0.5 | 24.4 / 0.1 | 0.0 / 3.8 | 0.0 / 0.0 | 5.1 / 0.1 |
| 0.7 | 1 | 0.99 | 37.6 / 33.7 | 24.4 / 0.2 | 22.3 / 0.2 | 0.0 / 3.5 | 0.0 / 0.0 | 5.9 / 0.1 |
| 0.7 | 1 | 0.999 | 39.6 / 38.1 | 25.6 / 0.6 | 22.1 / 0.1 | 0.0 / 2.7 | 0.0 / 0.0 | 6.2 / 0.1 |
| 0.7 | 5 | 0 | 21.2 / 0.1 | 23.9 / 2.5 | 17.3 / 0.0 | 17.3 / 3.8 | 58.1 / 20.3 | 4.8 / 0.2 |
| 0.7 | 5 | 0.5 | 36.4 / 2.9 | 29.8 / 2.6 | 25.1 / 0.1 | 25.1 / 11.6 | 59.4 / 25.2 | 3.9 / 0.1 |
| 0.7 | 5 | 0.9 | 50.0 / 26.1 | 32.0 / 1.8 | 19.0 / 0.4 | 0.0 / 9.9 | 0.0 / 0.0 | 4.2 / 0.1 |
| 0.7 | 5 | 0.99 | 51.9 / 44.8 | 32.7 / 2.4 | 10.4 / 0.4 | 0.0 / 5.7 | 0.0 / 0.0 | 5.8 / 0.2 |
| 0.7 | 5 | 0.999 | 52.9 / 50.4 | 32.6 / 1.7 | 10.5 / 0.2 | 0.0 / 6.1 | 0.0 / 0.0 | 5.1 / 0.1 |
| 0.7 | 20 | 0 | 23.1 / 0.7 | 24.6 / 6.0 | 18.4 / 0.5 | 18.4 / 45.9 | 52.0 / 11.8 | 3.4 / 0.7 |
| 0.7 | 20 | 0.5 | 36.8 / 5.8 | 33.7 / 7.3 | 24.9 / 2.7 | 24.9 / 41.8 | 54.1 / 21.2 | 5.3 / 0.7 |
| 0.7 | 20 | 0.9 | 50.3 / 34.8 | 38.9 / 8.1 | 10.5 / 1.6 | 0.0 / 17.9 | 0.0 / 0.0 | 4.7 / 0.9 |
| 0.7 | 20 | 0.99 | 50.9 / 45.8 | 39.5 / 7.0 | 2.9 / 0.6 | 0.0 / 6.2 | 0.0 / 0.0 | 4.8 / 0.6 |

- The paired test's no-edge rate no longer depends on the shared Sharpe: 0 and 0.7 are within 3 points in every row.
- It does depend on `m`. At m=K it is 5% at the first look and 23-40% by 500, still climbing. At m=168 it is 0.2-8.7%.
- V3b's 45.9% (K=20, effective N 11) comes from fixing effective N at 11 while the file holds 21 rules. It is not a property of option (b).
- The zeros for V3b and V3c at correlation 0.9 and up mean the limb never passes.

**Table 2. Power: share of paths in which the edge candidate passes, by 60 / 250 / 500 sessions; sessions to 50% / 80% of paths.**

Horizon 2,520 sessions; "over" means not reached. K=5 means four no-edge candidates at the rule in force's Sharpe beside the edge candidate. Cells with 2.0 vs 0.7 use new seeds 2101-2104; the rest use the SIM section's seeds, and V0 matches its Table 2.

| Candidate vs rule in force | K | Corr. | V0 N as coded | 50/80% | V0 N=168 | 50/80% | V1 m=K | 50/80% | V1 m=168 | 50/80% |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.5 vs 0 | 1 | 0.5 | 3.8 / 17.4 / 24.7 | 2,367 / over | 0.4 / 5.1 / 7.3 | over / over | 9.4 / 33.4 / 43.8 | 696 / over | 0.1 / 1.4 / 2.5 | over / over |
| 0.5 vs 0 | 1 | 0.9 | 4.2 / 23.8 / 31.8 | 1,672 / over | 0.9 / 11.0 / 13.5 | over / over | 14.6 / 52.8 / 71.0 | 222 / 734 | 0.1 / 3.7 / 8.3 | 1,957 / over |
| 0.5 vs 0 | 5 | 0.5 | 0.1 / 2.9 / 4.6 | over / over | 0.0 / 0.1 / 0.1 | over / over | 1.8 / 11.7 / 17.7 | over / over | 0.1 / 0.9 / 1.8 | over / over |
| 0.5 vs 0 | 5 | 0.9 | 1.8 / 13.2 / 19.6 | over / over | 0.3 / 4.1 / 6.2 | over / over | 3.7 / 24.9 / 42.2 | 653 / 1,439 | 0.1 / 3.1 / 7.8 | 1,928 / over |
| 1.0 vs 0 | 1 | 0.5 | 5.7 / 27.5 / 41.5 | 724 / 2,247 | 0.5 / 6.7 / 10.0 | over / over | 11.9 / 46.7 / 63.7 | 288 / 857 | 0.2 / 2.4 / 6.2 | 2,401 / over |
| 1.0 vs 0 | 1 | 0.9 | 7.0 / 33.1 / 45.9 | 600 / 2,067 | 1.4 / 8.1 / 9.3 | over / over | 29.0 / 85.8 / 98.0 | 85 / 202 | 0.9 / 19.4 / 51.5 | 489 / 805 |
| 1.0 vs 0 | 5 | 0.5 | 0.4 / 5.0 / 10.4 | over / over | 0.0 / 0.0 / 0.1 | over / over | 2.8 / 21.2 / 35.6 | 804 / 1,888 | 0.1 / 2.2 / 5.6 | 2,425 / over |
| 1.0 vs 0 | 5 | 0.9 | 3.9 / 20.8 / 30.4 | 1,318 / over | 0.7 / 6.3 / 8.9 | over / over | 11.1 / 62.7 / 87.8 | 182 / 393 | 1.3 / 20.6 / 51.6 | 482 / 805 |
| 1.0 vs 0.7 | 1 | 0.5 | 4.8 / 31.0 / 47.8 | 547 / 1,480 | 0.5 / 13.5 / 23.9 | 1,474 / over | 7.0 / 26.5 / 34.4 | 1,426 / over | 0.0 / 0.6 / 1.2 | over / over |
| 1.0 vs 0.7 | 1 | 0.9 | 6.2 / 37.8 / 55.3 | 415 / 1,158 | 2.7 / 22.2 / 33.4 | 1,054 / over | 10.0 / 37.1 / 51.6 | 461 / 1,714 | 0.1 / 1.2 / 2.8 | over / over |
| 1.0 vs 0.7 | 5 | 0.5 | 0.5 / 8.9 / 17.9 | 1,345 / over | 0.0 / 0.1 / 0.9 | over / over | 1.7 / 9.8 / 13.8 | over / over | 0.1 / 0.7 / 0.8 | over / over |
| 1.0 vs 0.7 | 5 | 0.9 | 3.3 / 24.9 / 38.5 | 707 / 1,696 | 0.8 / 10.5 / 19.6 | 1,515 / over | 2.6 / 15.1 / 23.5 | 1,673 / over | 0.1 / 1.2 / 2.6 | over / over |
| 2.0 vs 0.7 | 1 | 0.5 | 11.1 / 59.2 / 83.8 | 193 / 453 | 0.9 / 17.4 / 25.9 | over / over | 16.6 / 59.2 / 78.7 | 184 / 526 | 0.4 / 4.7 / 12.2 | 1,423 / 2,404 |
| 2.0 vs 0.7 | 1 | 0.9 | 16.2 / 64.6 / 84.6 | 155 / 425 | 3.0 / 16.0 / 18.4 | over / over | 39.2 / 94.6 / 99.9 | 67 / 136 | 1.8 / 39.1 / 82.0 | 300 / 485 |
| 2.0 vs 0.7 | 5 | 0.5 | 1.8 / 25.3 / 56.9 | 430 / 818 | 0.1 / 1.1 / 3.9 | over / over | 4.9 / 30.0 / 50.0 | 502 / 1,128 | 0.1 / 4.2 / 12.2 | 1,436 / 2,400 |
| 2.0 vs 0.7 | 5 | 0.9 | 9.2 / 51.1 / 74.7 | 243 / 597 | 2.2 / 17.6 / 29.5 | 1,195 / over | 18.2 / 82.1 / 98.0 | 117 / 238 | 1.8 / 38.6 / 81.8 | 304 / 484 |
| 0.5 vs 0.7 (worse) | 1 | 0.5 | 2.8 / 19.9 / 28.2 | 1,962 / over | 0.2 / 8.5 / 14.9 | over / over | 4.2 / 16.1 / 18.9 | over / over | 0.0 / 0.1 / 0.2 | over / over |
| 0.5 vs 0.7 (worse) | 1 | 0.9 | 3.1 / 18.8 / 25.1 | over / over | 1.2 / 12.8 / 19.2 | over / over | 3.8 / 12.8 / 14.4 | over / over | 0.1 / 0.1 / 0.2 | over / over |
| 0.5 vs 0.7 (worse) | 5 | 0.5 | 0.2 / 4.5 / 7.8 | over / over | 0.0 / 0.1 / 0.4 | over / over | 0.9 / 4.2 / 5.1 | over / over | 0.0 / 0.4 / 0.4 | over / over |
| 0.5 vs 0.7 (worse) | 5 | 0.9 | 1.6 / 10.7 / 15.6 | over / over | 0.5 / 4.5 / 6.9 | over / over | 0.8 / 2.9 / 3.4 | over / over | 0.0 / 0.2 / 0.2 | over / over |

**2b. The other variants, by 250 sessions.** Each cell is first column / second column as in 1c, then sessions to 50% in the first column. V4 looks only at sessions 60, 120, 250 and 500.

| Candidate vs rule in force | K | Corr. | V3a | V3b | V3c | V4 |
|---|---|---|---|---|---|---|
| 0.5 vs 0 | 1 | 0.5 | 13.5 / 0.0; over | 13.5 / 0.8; over | 0.0 / 0.0; over | 2.4 / 0.0; over |
| 0.5 vs 0 | 1 | 0.9 | 15.7 / 0.0; 2,473 | 0.0 / 2.1; over | 0.0 / 0.0; over | 7.8 / 0.0; over |
| 0.5 vs 0 | 5 | 0.5 | 1.6 / 0.0; over | 1.6 / 0.7; over | 8.5 / 2.1; over | 0.1 / 0.0; over |
| 0.5 vs 0 | 5 | 0.9 | 2.9 / 0.0; over | 0.0 / 1.1; over | 0.0 / 0.0; over | 0.7 / 0.0; over |
| 1.0 vs 0 | 1 | 0.5 | 22.4 / 0.1; 848 | 22.4 / 1.5; 848 | 0.0 / 0.0; over | 5.7 / 0.0; over |
| 1.0 vs 0 | 1 | 0.9 | 25.4 / 0.2; 735 | 0.0 / 3.4; over | 0.0 / 0.0; over | 37.1 / 0.4; 500 |
| 1.0 vs 0 | 5 | 0.5 | 3.5 / 0.0; over | 3.5 / 0.9; over | 16.4 / 4.8; 1,047 | 0.4 / 0.0; over |
| 1.0 vs 0 | 5 | 0.9 | 6.9 / 0.1; 1,814 | 0.0 / 3.7; over | 0.0 / 0.0; over | 10.9 / 0.1; 500 |
| 1.0 vs 0.7 | 1 | 0.5 | 23.3 / 0.1; 735 | 23.3 / 2.4; 735 | 0.0 / 0.0; over | 0.9 / 0.0; over |
| 1.0 vs 0.7 | 1 | 0.9 | 24.7 / 0.2; 719 | 0.0 / 3.7; over | 0.0 / 0.0; over | 2.8 / 0.0; over |
| 1.0 vs 0.7 | 5 | 0.5 | 5.2 / 0.0; 1,777 | 5.2 / 1.8; 1,777 | 16.7 / 5.2; 1,070 | 0.0 / 0.0; over |
| 1.0 vs 0.7 | 5 | 0.9 | 5.9 / 0.1; 1,707 | 0.0 / 3.6; over | 0.0 / 0.0; over | 0.2 / 0.0; over |
| 2.0 vs 0.7 | 1 | 0.5 | 53.8 / 0.2; 230 | 53.8 / 8.8; 230 | 0.0 / 0.0; over | 10.1 / 0.0; 500 |
| 2.0 vs 0.7 | 1 | 0.9 | 58.6 / 1.2; 197 | 0.0 / 14.6; over | 0.0 / 0.0; over | 62.3 / 1.8; 250 |
| 2.0 vs 0.7 | 5 | 0.5 | 20.3 / 0.2; 489 | 20.3 / 10.0; 489 | 44.6 / 18.9; 289 | 1.4 / 0.1; over |
| 2.0 vs 0.7 | 5 | 0.9 | 27.2 / 2.2; 425 | 0.0 / 17.4; over | 0.0 / 0.0; over | 25.8 / 1.2; 500 |
| 0.5 vs 0.7 (worse) | 1 | 0.5 | 13.7 / 0.1; over | 13.7 / 1.0; over | 0.0 / 0.0; over | 0.1 / 0.0; over |
| 0.5 vs 0.7 (worse) | 1 | 0.9 | 9.8 / 0.0; over | 0.0 / 1.0; over | 0.0 / 0.0; over | 0.1 / 0.0; over |
| 0.5 vs 0.7 (worse) | 5 | 0.5 | 2.5 / 0.0; over | 2.5 / 0.7; over | 8.0 / 2.4; over | 0.1 / 0.0; over |
| 0.5 vs 0.7 (worse) | 5 | 0.9 | 2.2 / 0.1; over | 0.0 / 1.1; over | 0.0 / 0.0; over | 0.0 / 0.0; over |

**Table 3. Ordering by 250 sessions (better = 1.0 vs 0.7; clone = 0.7 vs 0.7; worse = 0.5 vs 0.7).**

For K=1 the clone rate is Table 1's cell. For K=5 the ratio is taken inside the power cell: the share of first changes that go to the edge candidate, divided by the share that go to one no-edge candidate (the no-edge share divided by 4). Brackets give the two rates in percent.

| Variant | Column | K=1 c0.5 better/clone | worse/clone | K=1 c0.9 better/clone | worse/clone | K=5 c0.5 better/clone | worse/clone | K=5 c0.9 better/clone | worse/clone |
|---|---|---|---|---|---|---|---|---|---|
| V0 | as coded | 1.37 (31.0/22.7) | 0.88 (19.9/22.7) | 1.42 (37.8/26.6) | 0.71 (18.8/26.6) | 1.75 (6.7/3.8) | 0.78 (3.1/4.0) | 2.46 (14.2/5.8) | 0.63 (4.7/7.4) |
| V0 | N=168 | 1.29 (13.5/10.5) | 0.81 (8.5/10.5) | 1.28 (22.2/17.3) | 0.73 (12.8/17.3) | 0.57 (0.1/0.2) | 0.62 (0.1/0.2) | 2.05 (5.8/2.8) | 0.61 (2.1/3.4) |
| V1 | m=K | 1.44 (26.5/18.4) | 0.87 (16.1/18.4) | 2.03 (37.1/18.2) | 0.70 (12.8/18.2) | 1.87 (8.6/4.6) | 0.63 (3.3/5.2) | 2.56 (12.7/5.0) | 0.49 (2.5/5.0) |
| V1 | m=168 | 2.0 (0.6/0.3) | 0.33 (0.1/0.3) | 2.4 (1.2/0.5) | 0.30 (0.1/0.5) | 1.24 (0.7/0.5) | 1.0 (0.4/0.4) | 4.76 (1.2/0.3) | 0.57 (0.2/0.4) |
| V3a | as coded | 1.55 (23.3/15.0) | 0.91 (13.7/15.0) | 1.62 (24.7/15.2) | 0.64 (9.8/15.2) | 1.86 (4.5/2.5) | 0.82 (2.1/2.6) | 2.37 (4.3/1.8) | 0.56 (1.2/2.2) |
| V3b | eff. N 11 | 2.14 (2.4/1.1) | 0.91 (1.0/1.1) | 1.95 (3.7/1.9) | 0.53 (1.0/1.9) | 1.9 (1.8/1.0) | 0.69 (0.7/1.0) | 2.86 (2.8/1.0) | 0.48 (0.6/1.2) |
| V3c | as coded | never passes | - | never passes | - | 1.73 (13.5/7.8) | 0.71 (6.0/8.5) | never passes | - |
| V4 | m=K | 1.38 (0.9/0.7) | 0.23 (0.1/0.7) | 3.67 (2.8/0.8) | 0.13 (0.1/0.8) | rates of 0.2 or less | - | - | - |

- Rates below about 1% rest on 2 to 25 paths and are noise. V3a at N=168 has no usable reading.
- At m=K, the paired test orders rules better than V0 only at correlation 0.9.

**Table 4. Smallest true yearly Sharpe lead passing within 252 sessions in 80% of paths (K=1).**

Grid 0.25 to 6.0; the points 0.25, 0.75 and 1.25 are new (seeds 6001-6018). "None: x%" gives the best pass rate on the grid.

| Variant | Column | inc 0, c0 | inc 0, c0.5 | inc 0, c0.9 | inc 0.7, c0 | inc 0.7, c0.5 | inc 0.7, c0.9 |
|---|---|---|---|---|---|---|---|
| V0 | as coded | 3.21 | 3.21 | 3.17 | 2.16 | 2.14 | 2.10 |
| V0 | N=168 | none: 7.9% | none: 9.3% | none: 11.2% | none: 18.9% | none: 18.4% | none: 24.2% |
| V1 | m=1 | 2.81 | 1.99 | 0.92 | 2.84 | 2.02 | 0.92 |
| V1 | m=39 | 5.15 | 3.66 | 1.64 | 5.13 | 3.60 | 1.69 |
| V1 | m=168 | 5.79 | 4.09 | 1.85 | 5.86 | 4.08 | 1.89 |
| V3a | as coded | 3.26 | 3.23 | 3.19 | 2.28 | 2.26 | 2.18 |
| V3a | N=168 | none: 0.3% | none: 0.5% | none: 0.5% | none: 2.2% | none: 1.9% | none: 2.0% |
| V3b | fwd eff. N | 3.26 | 3.23 | none: 0% | 2.28 | 2.26 | none: 0% |
| V3b | eff. N 11 | none: 7.4% | none: 8.6% | none: 10.4% | none: 20.3% | none: 21.4% | none: 23.5% |
| V3c | either | none: 0% | none: 0% | none: 0% | none: 0% | none: 0% | none: 0% |
| V4 | m=K | 4.90 | 3.46 | 1.53 | 4.87 | 3.45 | 1.59 |
| V4 | m=168 | none: 20.8% | none: 79.3% | 2.77 | none: 19.0% | none: 78.0% | 2.75 |

Spec 21's own edges of 2%, 5% and 10% a year are Sharpe leads of 0.13, 0.33 and 0.67 at 15% vol. Within 252 sessions at correlation 0.9:

- at m=1 they pass in about 27-65% of paths, of which about 20 points are luck (Table 1b, by 250);
- at m=168 they pass in about 1-8%.

**Table 5. Robustness of the paired test.**

- **No-edge cell:** the paired test's worst SIM-grid cell (Sharpe 0, K=20, correlation 0.99).
- **Power cell:** 1.0 vs 0.7, K=1, correlation 0.9.
- **Return types:** t with 4 df, scaled to the same vol; GARCH(1,1) with 0.08 and 0.90, driven by the rule in force's shock; AR(1) with phi 0.1 on every series.
- **Seeds:** 7001-7008.

| Returns | Variant | No edge: by 60 / 120 / 250 / 500 | Power: by 250 | Sessions to 50% |
|---|---|---|---|---|
| normal | V1 m=K | 5.1 / 21.1 / 31.2 / 40.2 | 37.0 | 488 |
| normal | V1 m=168 | 0.5 / 3.4 / 5.9 / 8.3 | 1.1 | over |
| normal | V4 m=K | 0.0 / 0.0 / 0.1 / 5.7 | 2.4 | over |
| normal | V0 as coded | 4.7 / 13.7 / 19.2 / 23.8 | 37.2 | 415 |
| t(4) | V1 m=K | 5.1 / 16.9 / 27.1 / 36.7 | 39.2 | 431 |
| t(4) | V1 m=168 | 0.7 / 2.6 / 4.3 / 6.4 | 1.1 | over |
| t(4) | V4 m=K | 0.0 / 0.0 / 0.0 / 4.6 | 3.1 | over |
| t(4) | V0 as coded | 5.8 / 15.5 / 21.5 / 25.6 | 39.6 | 392 |
| GARCH | V1 m=K | 6.2 / 19.4 / 30.9 / 40.2 | 38.0 | 446 |
| GARCH | V1 m=168 | 0.8 / 3.5 / 5.5 / 7.7 | 1.5 | over |
| GARCH | V4 m=K | 0.0 / 0.0 / 0.1 / 5.8 | 3.2 | over |
| GARCH | V0 as coded | 4.2 / 12.8 / 18.6 / 24.0 | 38.9 | 374 |
| AR(1) 0.1 | V1 m=K | 11.7 / 35.9 / 51.2 / 62.5 | 42.0 | 392 |
| AR(1) 0.1 | V1 m=168 | 2.1 / 9.5 / 14.6 / 19.9 | 2.5 | over |
| AR(1) 0.1 | V4 m=K | 0.0 / 0.0 / 0.1 / 11.6 | 4.9 | over |
| AR(1) 0.1 | V0 as coded | 7.2 / 17.9 / 24.6 / 29.9 | 42.2 | 357 |

Fat tails and GARCH do not make the paired test more eager. Mild autocorrelation does: 40% becomes 62% at m=K, and 8% becomes 20% at m=168. The test's standard error assumes independent days.

**Verdicts against the SIM rows.**

- **SIM-C (limb 4 tests the challenger's Sharpe, not its lead): fixes.** Confidence 85.
  - The statistic is the lead. The no-edge rate is equal at Sharpe 0 and 0.7, where V0 goes from 6% to 32% (K=1, correlation 0).
  - A near-cash challenger can no longer pass on its low volatility alone. Corrected by BD-A: beside a rule in force that is down it still passes a Sharpe-lead test in 26 to 92% of paths, because its lead is large.
  - The second-change part (compare with the new rule in force) is in the spec's design but was not simulated.
- **SIM-B (a worse rule passes as often as a clone): reduces, at correlation 0.9 only.** Confidence 75.
  - At m=K: better/clone 2.03 against V0's 1.42; worse/clone 0.70, against V0's 0.71.
  - At correlation 0.5: no change (1.44 and 0.87 against 1.37 and 0.88).
  - At m=168 the ratios look good but rest on pass rates under 1.5%.
- **SIM-A (false changes with no edge): depends on m.** Confidence 85.
  - At m=K: 23-40% by 500 in every cell, against V0's 1-53%. It is worse where V0 was low (6.2% becomes 24.2%) and better where V0 was high (51.9% becomes 32.7%).
  - At m=39 or 168 it drops sharply: 0.2-8.7% at m=168.
- **SIM-D (repeated looks): does not fix.** Confidence 90.
  - At m=1 the rate is 5% at session 60 and 24% by 500, still rising.
  - The O'Brien-Fleming illustration (in no spec) holds it near 5%, at a smallest lead of 1.5 instead of 0.9.
- **SIM-E (near-clones pass): reduces for noisy near-clones, makes worse for a steady tiny lead.** Confidence 75.
  - At correlation 0.999 a clone passes by 250 sessions in 20.5% (m=K) and 0.4% (m=168), against 28% for V0.
  - The rule in force plus 1e-6 a day passes at any m: z = sqrt(2n), which is 11.0 at 60 sessions and 22.4 at 250. It still passes through cent-rounded curves at 250 sessions.
- **Smallest lead within one year (80% power).** Confidence 70; the forward file's real correlations were not read.
  - m=1: 0.9 at correlation 0.9, 2.0 at 0.5, 2.8 at 0.
  - m=39 or 168: 1.6-1.9, 3.6-4.1 and 5.1-5.9.
  - V0: 2.1-3.2 as coded; none at N=168.
  - A forward-file rule would need a Sharpe about 0.9 above the rule in force (QQQ hold, vol target 15%), a correlation with it of 0.9 or more, and m=1. At m=168 it would need about 1.9. The best Sharpe measured in the repo is 1.09, so none plausibly has that.
- **S3-A options:**
  - (a) At N=168 luck is cut to 0-2.7% and nothing passes within a year. At N as coded it is close to today, slightly lower on both luck and power.
  - (b) At the forward-file effective N the limb never passes when the rules correlate at 0.9 or more. At effective N 11 luck is 0-12% (K up to 5) and no edge passes within a year.
  - (c) Never passes with one challenger or a correlated file. With K of 5 or 20 at low correlation luck rises: 58% by 500 at Sharpe 0.7, against 21%.
  - (d) Same as today.

**What these numbers cannot tell.**

- Only the first change is simulated. The spec's "next comparison uses the new incumbent" was not.
- Returns are Gaussian with one correlation, plus four robustness reruns. The SIM correlation set-up (candidates correlate at rho squared with each other) drives the m=K rates for K of 5 and 20.
- No costs, no fragile limb, constant Sharpes, and a registry that does not grow during a path. "Any candidate passes" is an upper bound on what the loop does.
- Spec 21's own measurement was not reproduced: its 8 real candidates, the `grw` and block-shuffle data and H up to 252 need the tuning window. The bootstrap was not run.
- Which m the loop would pass is unknown, and every answer above turns on it.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| SIM2-A | 3 | spec 21, "Peeking" and "Decisions" 4 | The paired test has no correction for repeated looks. It is a fixed-sample test run on every session from 60, and Bonferroni `m` corrects for challengers only. | confirmed by simulation | O (simulation) | None: not built. Tier 1 if it replaced limb 4. | At m=K the no-edge change rate is 5% at session 60 and 23-40% by 500, still rising. At m=168, 0.2-8.7%. | `sim-paired/sim2.py null` (Table 1b) | open plot, spec 21, not on main | 90 |
| SIM2-B | 3 | spec 21, "Decisions" 4; contract `paired_test(..., m=1)` | `m` is "passed in by the caller". The spec reports 1, 39 and 168 and does not say which the loop uses. The choice moves the no-edge rate by up to 60 times and the smallest detectable lead by about 2 times. | confirmed by simulation | O (simulation) | None: not built. | K=1: 24% against 0.4% no-edge by 500. Smallest lead within a year: 0.9 against 1.9 (corr. 0.9), 2.0 against 4.1 (corr. 0.5). | Tables 1b, 4 | open plot, spec 21, not on main | 85 |
| SIM2-C | 3 | spec 21, "What would change the default" | The test is kept unless its no-edge rate is "above twice that of today's bar". Today's limb 4 at N=168 passes 0-50% of no-edge paths by 500, so a test twice as loose still passes the check. The check needs an absolute bar. | plausible: by reading; the comparator's rates are measured | O (simulation) | None: not built. | A paired test at m = K sits at 23 to 40% no-edge by 500 sessions (23 to 27% at m = 1), and would be kept wherever limb 4 is at 10 to 50%. | Table 1c | open plot, spec 21, not on main | 70 |
| SIM2-D | 3 | spec 21, "Decisions" 3 (Memmel SE) | A copy of the rule in force plus a small constant daily lead passes at any m. As the correlation goes to 1 the SE falls with the lead, so z = sqrt(2n). There is no minimum lead in money. | confirmed | O | None: not built. A lower-cost twin of the rule in force would be such a rule. | +1e-6 a day (0.025% a year): z 11.0 at 60 and 22.4 at 250 sessions, passes at m=168. Through cent-rounded curves z 6.6 at 250, passes. | `sim-paired/degenerate.py` | open plot, spec 21, not on main | 85 |
| SIM2-E | 3 | spec 21, "Decisions" 3; "The caveat" table | The SE assumes independent days. Autocorrelation of 0.1 raises the no-edge rate from 40% to 62% (m=K) and from 8% to 20% (m=168). The spec's only check is a 200-path bootstrap. | confirmed by simulation | O (simulation) | None: not built. | False changes rise by half or more for mildly autocorrelated rules. | `sim-paired/robust2.py` (Table 5) | open plot, spec 21, not on main | 75 |
| SIM2-F | 3 | spec 21, "Design" and "Open questions" | Within a year the test cannot reach the edges the spec measures (Sharpe leads of 0.13 to 0.67). 80% power within 252 sessions needs a lead of 0.9 (m=1, corr. 0.9) to 5.9 (m=168, corr. 0). A worse rule still passes 0.87 times as often as a clone at corr. 0.5, m=1. | confirmed by simulation | O (simulation) | None: not built. | The measurement may read "no power" for the edges it names, whatever the statistic. | Tables 2, 3, 4 | open plot, spec 21, not on main | 75 |
| SIM2-G | 4 | spec 21, contract and A1 | For perfectly correlated series (an exact copy, or the rule in force times 1.5) Memmel's variance is 0 and the statistic is 0/0. A1 wants "a statistic of 0 and no pass", and the `None` cases do not cover this. Rounding can make the variance slightly negative. | confirmed | O | None: not built. | An undefined value or a crash in a unit test unless the builder adds a case. | `sim-paired/check.py` (`A1_identical`, `A1_times_1.5`) | open plot, spec 21, not on main | 85 |

Rerun: `proofs/sim-paired/README.md`. `check.py` (about 7 s) and `degenerate.py` (under 1 s) are in `run_all.sh`; the simulations (about 8 minutes on 4 cores) are not. The runs' raw outputs (`sim2_*.json`) are not copied; `results.json` and `tables.txt` hold every figure above.

Checked here: every cell of Tables 1a, 1b, 1c, 2, 2b, 3, 4 and 5 (1,628 figures) against `tables.txt`, the m=39 row of Table 4 against the sweep rows in `results.json`, and every verdict figure against the tables. Four small differences were fixed: the scaled-difference t matches to 1.5e-12, not 1e-12; V0's no-edge range by 500 is 1-53%, not 1-52% (the near-clone cells reach 52.9%); the smallest lead at m=168, correlation 0 is up to 5.9, not 5.8 (5.86); and V0's worse/clone ratio at correlation 0.9 is 0.71, not 0.70. `check.py` and `degenerate.py` were run again from `proofs/sim-paired/` and wrote the same files.

## RF: the 16 tier 1 rows, re-tested

Each tier 1 row was given to a reviewer of its own and attacked: the reviewer was told to try to prove the row wrong, was not allowed to read this file's proofs folder, and wrote and ran its own scripts on hand-made data, with no network and no real bar. The verdict words are `stands` (true as written), `stands, narrower` (true, but the reach or a figure is smaller than the row said), `wrong` and `cannot tell`. Where a reviewer gave a corrected sentence, it was merged into the row above, keeping every true detail already there; each such row now says "re-tested (RF)" in its By column. The scripts are in `proofs/refute/<id>/` and run one at a time (`proofs/refute/README.md`); the writing session reran all 15 of them from the repo root and each ended with exit 0. The re-test of SIM-A to SIM-D was still running when this was written, so those four rows were not re-tested here and are unchanged.

| Row | Verdict | Conf | What the re-test ran | What it changed in the row | Script |
|---|---|---|---|---|---|
| S5-A | stands | 88 | A real `AlpacaPaperBroker` with a fake client and the real limits, slice down $1,000 and fully lost | Effect and Plan: documented in `docs/specs/governor.md` and open in `plan/AUDIT.md:292`; what the row adds is that the daily stop and the caps are inert too | `refute/S5-A/t.py` |
| S5-C | stands, narrower | 85 | `daily_paper_run.main` with a fake clock: the evening before Thanksgiving 2024 and Thanksgiving; 23:43 then 00:05 UTC | Defect and Reach: the holiday path needs an order still queued from the evening before; the after-midnight path needs a second submit run | `refute/S5-C/t.py` |
| S4-A | stands | 85 | Hand-made rules files through `paper_rules.load`, `build` and `label`: eight stray, repeated or octal keys | Where (line numbers), Reach (an author's slip, which the skill makes plausible) and Effect (the label shows it) | `refute/S4-A/t.py` |
| S3-A | stands, narrower | 75 | `dsr_of` on exact copies, near-copies and a stand-in for today's 8 rules, against the paper's null spread | Defect: the paper's formula at a spread of 0; the harm is N and the spread from different sets. Reach: near zero today, not zero. Tier 2 alone | `refute/S3-A/check_dsr.py`, `check_pass.py`, `check_reach.py` |
| S1-H | stands, narrower | 80 | The rule in force through the simulator's and the paper run's flags on 120 synthetic weekdays | Defect, Effect and "seen again": the 2026-11-30 figure is a month-end rule's; the rule in force lags on Fridays only (15 of 15) | `refute/S1-H/t.py` |
| S6-A | stands, narrower | 88 | `ai_decision.main` with and without `--now`, then `ai_trader.load_dir` | Reach: only by breaking the skill's instruction (line 58, not 55); a second write is refused; the commit time would show it | `refute/S6-A/t.py` |
| P4-A | stands, narrower | 72 | `weights_to_orders` with the paper sizing line on 7 hand-made prices | Defect: ADR-0024 "caps buying power at $2,000"; an unwritten design point, not a breach. Orders on 6 of 7 days | `refute/P4-A/t.py` |
| P1-A | stands, narrower | 78 | `loop_decision.py` twice on one date, then on the next date, with a change and no forward file | Reach: needs a second same-day run and an edit step 6 forbids; Effect: after March 2027 it also hides a passing change | `refute/P1-A/t.py` |
| P1-C | stands, narrower | 70 | Three days through `loop_decision.py` with a refused change left in place | Reach: needs a skipped restore that two texts ask for, or a corrupt log in a run that edited the rule | `refute/P1-C/t.py` |
| P1-B | stands | 75 | `forward_sim._curve` and `evidence()` for a rule added on forward day 59 and read on day 70 | Defect: the code matches the spec and ADR-0036; only the skill says otherwise, so a gap in spec and ADR | `refute/P1-B/t1.py` |
| P2-A | stands, narrower | 80 | Closed form and 300 paths a cell through `dsr_of`: K of 3 to 9, N of 21 and 168, edges up to Sharpe 30 | Defect, Effect, glance line and the planned-work table: "never" and "50 to 130 times" dropped; pass rates given | `refute/P2-A/det.py`, `mc.py` |
| P5-A | stands, narrower | 82 | `build_dashboard` on a fake grid of 8 rows, then a read of the stored grids | Reach: check-in builds only, none scheduled; 0016 and 0022 already collide; a regime row reads "monthly None" | `refute/P5-A/t.py` |
| SIM-A | stands, narrower | 75 | Gaussian returns through the real `evidence()`: six cells, 400 to 500 paths, first change only, N as coded and N=168 | Effect: the loop passes the registry's N (about 168), so the N=168 figures are the ones that apply, and the bar runs only when a change is proposed, so every rate is an upper bound | `refute/SIM/sim3.py` |
| SIM-B | stands | 75 | The same script: a better (1.0 against 0.7), a clone and a worse (0.5 against 0.7) candidate, K=1, correlation 0.5 | none; the power sweep and the Sharpe 5 figure were not re-tested | `refute/SIM/sim3.py` |
| SIM-C | stands | 85 | The real `evidence()` on a near-cash challenger and on a second change | Proof: the second-change case is now run, not only read (the Part 1 correction of this update, from a separate checker, is not part of this re-test) | `refute/SIM/simc.py` |
| SIM-D | stands | 85 | The same script, counting one look at a fixed session beside daily looks | Verdict and Effect: the rate of a single look is now measured (3.0% at session 250 against 14.2% with daily looks) | `refute/SIM/sim3.py` |

Of the 16 rows re-tested, 6 stand as written and 10 stand narrower; none is wrong and none is "cannot tell". The SIM re-test finished after the other twelve; its assumptions were checked against the real loop, and two of them narrow SIM-A (which N applies, and that the bar runs only when a change is proposed). No row leaves tier 1. Two reviewers said a row could be argued down: S6-A could be tier 2 (no standing reach without a broken instruction), and S3-A's exact-zero case alone is tier 2. Both stay at tier 1 for the reasons now in their rows.

Things the reviewers saw beside their rows, not checked further here: `scripts/loop_decision.py:199-202` silently leaves out of the spread any rule whose curve is a different length from the challenger's (P2-A's reviewer); `engine/alpaca_adapter.py:202-205` counts the governor's orders by UTC date too (S5-C's reviewer); `docs/specs/daily-run.md:18` still describes an old placeholder `limits.yaml` (P4-A's reviewer); `docs/specs/loop-log.md:446` says the DSR formula is not implemented, while `engine/overfit.py:50-57` implements it (S3-A's reviewer).

## U: code not checked before

The earlier passes listed five pieces of code under "Not checked". Each was read by two new reviewers, one Sonnet and one Opus, under the same rules as the S and P reviewers: they could not see each other's work, this file, its proofs or `plan/`, and they ran their own scripts on hand-made data with fake clients and no network.

- **Slices.** U1: `run_multi`, whole shares, the cash rate, baselines, the gap report and the QuantConnect cross-check. U2: options (`engine/options.py`, the option paths of `engine/broker.py`, `scripts/fetch_option_bars.py`). U3: the regime tag, safety, the stop flag, reconcile, and the doubled-cost and crypto paths of the forward simulation. U4: the rule generator and the idea record (`engine/generator.py`, `scripts/loop_generate.py`, `engine/idea.py`, `scripts/loop_idea.py`). U5: the archive, the post-mortem, the ledger branch, provenance, the pull-request hold and review input, and the curve export.
- **Merging.** The two reports of one slice were merged first: a defect both reported is one row, By `S, O`. That left 37 distinct candidates. Each was then searched for in this file by file name and keyword. 18 are already a row and get none: they are in "Seen again" below. 17 are new rows. Of the last two, one is a note its reviewer called not a defect (listed under S6-G), and one is a count the spec intends: a kept generated rule has a `loop` and a `forward` registry line, so N counts it twice (`docs/specs/loop-log.md:1341`; conservative). It gets no row.
- **Tiers.** By this file's own rules (`## Tiers`), not the reviewers'. U3-B is 3, not the 2 both reviewers gave, because the baseline it needs never runs on the schedule (U3-A). U5-D was 3 (Sonnet) and 2 (Opus); it is 2, like P4-D, because the hold rule runs on every pull request. Where a reviewer rated a repeat higher than its row (P4-K at 1 by both; S2-C, S4-L, S4-F and P5-G at 2 by one), the row keeps its tier, for the reason given in "Seen again".
- **Checked here.** The writing session reran the script behind every new tier 2 row from the repo root and quotes its key line in the row; all reproduced. It also reran the scripts of U1-A, U2-A, U3-B, U3-C, U4-B, U4-C, U4-D, U5-A and U5-C, with the same output as the reports. U5-E and U5-F are plausible: U5-E rests on a fake `gh`, and U5-F has no script. For the Plan column it searched `plan/` (read only).
- **Proofs.** `proofs/unchecked/U<n>-<s|o>/`, one folder per reviewer. They are not in `run_all.sh`; `proofs/unchecked/README.md` says how to run one.

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| U3-A | 2 | `scripts/forward_sim.py:196-209`; `engine/data.py` (crypto `known_at`); `.github/workflows/daily-sim.yml:8` | A BTC/USD bar for day D is known at 00:00 UTC of D+1. The daily simulation runs at 21:23 UTC, after the SPY close, so the day is a benchmark forward day with no completed crypto bar, and the `btc-trend` baseline reads "no bars". | confirmed | S, O | Every scheduled daily simulation, then the scorecard's baselines. On real runs BTC/USD is also not fetched at all (the plan row). | One of the fixed baselines is never scored on schedule. A missing baseline, not a wrong number. Rerun: "btc-trend: no bars BTC/USD: no completed bar on 2026-12-11" at 21:23 UTC, "btc-trend: ran" at 00:05 UTC. | `unchecked/U3-s/t5_fwd.py`, `unchecked/U3-o/t4_fwd_crypto.py` | known: `plan/AUDIT.md` "The daily simulation does not fetch the bars two baselines need (15.3)" (`[needs-user-call]`, open); `plan/notes.md` 17.4 default; `plan/20-crypto-forward-sim.md` A3 | 85 |
| U2-B | 2 | `scripts/fetch_option_bars.py:51`, `:175`, `:188-210`; `config/options.yaml:22` | `SPY_START` (2023-10-02) leaves 54 sessions before the first contract's window opens on 2023-12-18; a 60-day volatility needs 61 closes. `observations()` works out every window in one try and drops the day if any fails, so the 60-day window removes those days for all windows in `--fit`. The config comment "60 is the most the fetched SPY history allows for the first contract" is not so. This narrows the P slices' "`fetch_option_bars.py` ... right" above. | confirmed | O | The `--fit` result of experiment 0025, which set `config/options.yaml`, and any `--compare` at window 60. No scheduled run reads the option config. | A smaller, later fit sample than the spec describes, not a biased choice: every window is scored on the same days. Rerun: "observations windows=(20,): 20", "observations FIT_WINDOWS: 13", "closes before first window day: 54" (about 7 days of each of 2 contracts lost). | `unchecked/U2-o/t3_obs.py`, `unchecked/U2-o/t2_fetch.py` | new | 80 |
| U5-D | 2 | `scripts/pr_hold.py:62`, `:85-101` | The `## Chunks` section ends only at a line that starts at column 0 with `# ` or `## `. An indented heading (` ## X`), a setext heading (`X` over `---`), a bare `##` and `<h2>` are headings in Markdown but do not end it, so a design section added after the chunks reads as a chunk edit and gets `auto`. The code matches `docs/specs/pr-hold.md`; it falls short of ADR-0033 point 3 (a change to a spec's design waits for the owner). | confirmed | S, O | Every pull request the review reads (pr-review skill, step 5). No spec in `plan/` uses these heading styles today (searched), so it takes a pull request that writes one. | A design change merges with no owner hold. Rerun: "indented ' ## Acceptance (revised)' after Chunks auto", "setext heading after Chunks auto", "html <h2> after Chunks auto". | `unchecked/U5-o/s5_pr_hold.py`, `unchecked/U5-s/t_hold.py` | new (`docs/specs/pr-hold.md` defines the section end the code uses) | 65 |
| U4-A | 2 | `engine/generator.py:208-236`; `scripts/loop_generate.py:272-281` | Every proposal is scored from `--start` to the last bar of its own symbol's file. Windows are not aligned across symbols, and nothing checks that a window starts at `--start` or is long enough. SPY and QQQ proposals are ranked together on Sharpe over different windows. | confirmed on synthetic data; reach not known | S | The daily loop's generator step, but only if the real SPY and QQQ files start on different dates; they were not read (no real bar is loaded here). | A short, lucky window can take the day's 3 places. Rerun: the 3 kept rules were all QQQ on 2024-09-02 to 2024-12-02 (Sharpe 5.47) while the SPY rule ran from 2023-06-01. | `unchecked/U4-s/t_window2.py` (with `t_e2e.py`) | new | 60 |
| U5-F | 2 | `scripts/pr_review_input.py:136-167` | A spec's old text is fetched at `base.sha`, while GitHub's file list is the diff against the merge base. If `base.sha` can be older than the merge base (an author merges a newer `main` into the branch), a pull request that reverts a design change `main` made after `base.sha` matches the old text and gets `auto`. | plausible; not run (GitHub's `base.sha` behaviour could not be checked offline) | O | Every pull request the review reads. | A design revert could merge with no hold. Not measured. | none (`unchecked/U5-o/s6_pr_review_input.py` shows only that the comparison is `base.sha` against the head) | new | 25 |
| U1-A | 3 | `engine/backtest.py:125-143` | `run_multi` marks every feed at its close for the day, then sizes orders from `broker.equity()` at the primary feed's time. A second feed whose bar is known later than the primary's puts a close the strategy cannot yet see into the sizing equity: look-ahead in order size. With no visible bar for the second feed on the first session the run stops with "no price for B". | confirmed | O | None: the grid requires one asset class, and the forward simulation's multi-symbol baselines and AI replay require identical dates, so every feed shares one clock. | In the proof a close that doubled in a bar not yet known lifted equity to 19,950, and a buy was sized at 198.51 shares where visible data gives about 99. | `unchecked/U1-o/t_multi.py` (T5) | new | 80 |
| U2-A | 3 | `engine/broker.py:216-218`, `:456-483`; `engine/governor.py:194` | Option positions are keyed by the exact symbol text. The spec and `parse_occ` say the padded and compact OCC forms are one contract; the broker keeps each spelling as its own position, and the governor's held-quantity check sees one spelling at a time. | confirmed | S, O | None: no runner builds a `SimBroker` with options and nothing sends a `us_option` order. | A contract bought padded cannot be sold compact ("would create or increase a short"). Three spellings of one contract filled 2 contracts each: 6 contracts, $2,400, against a position cap of about $1,000. | `unchecked/U2-o/t1_broker.py`, `unchecked/U2-o/t4_cap.py`, `unchecked/U2-s/t2.py` | new | 90 |
| U3-B | 3 | `scripts/forward_sim.py:214-218` | The crypto baseline runs on every calendar day, then its curve is cut to the benchmark's weekdays before `max_drawdown` is worked out. A weekend fall that recovers by Monday disappears. | confirmed | S, O | None on the schedule: the baseline it needs never runs there (U3-A). Both reviewers said tier 2; it is 3 for that reason. A run after 00:00 UTC, or the crypto candidates of the open plan, would reach it. | A 24/7 asset's drawdown is understated beside weekday-only SPY: 0.104 against 0.005 (S), 0.082 against 0.0035 (O). | `unchecked/U3-s/t5_fwd.py`, `unchecked/U3-o/t5_weekend_dd.py` | known in part: `plan/20-crypto-forward-sim.md` ("only the benchmark's dates show"); the lost drawdown is not named | 75 |
| U3-C | 3 | `engine/reconcile.py:57-63` | The comparisons are not NaN-safe. A broker cash of NaN, or a tolerance of NaN, gives `ok=True` with no difference; a NaN broker quantity is dropped or reported as 0. The ledger refuses NaN, so only the broker side can cause it. | confirmed | S, O | None: nothing calls `reconcile` (S5-D). | A cash gap hidden once a caller exists. "broker cash NaN: Report(ok=True, differences=[] ...)". | `unchecked/U3-o/t3_reconcile.py`, `unchecked/U3-s/t4_stop_recon.py` | new | 85 |
| U4-D | 3 | `scripts/loop_generate.py:211`, `:290-296`, `:316-318` | `--trials` is optional. Without it the script still keeps rules and writes them, exits 0, and adds no registry line for any rule it scored. The docstring and the spec say every scored rule is counted. | confirmed | O | None: the skill always passes `--trials`. | 10 rules scored, 3 kept, 0 registry lines ("no registry given"). The dropped 7 would never count in N. Related P5-C. | `unchecked/U4-o/run2.sh` (after `run1.sh`, same `D`) | new | 90 |
| U5-A | 3 | `scripts/loop_archive.py:281-290`, `:143-148` | The archive is appended first, and only a failed write of `generated.yaml` rolls it back. If the append itself fails part-way, the archive keeps half an entry while the script says "archive unchanged", and every later run exits 2 until it is fixed by hand. | confirmed with a faked partial write | S | The daily loop runs it each day; needs an I/O error mid-append. | The archive step stops until a hand repair. `loop_generate` reads the archive through the same checks (not run). | `unchecked/U5-s/t_arc.py` (case 9) | new | 55 |
| U5-C | 3 | `engine/ledger_branch.py:172-174` | An empty incoming ledger returns "no new records" before the stored one is read, so it gives exit 3 and the workflow prints "Nothing new to record" and exits 0, where a shorter ledger is refused as history rewritten. | confirmed | S | The persist step of every paper run; an empty incoming file means damage, not a normal run. | Nothing is pushed and nothing is lost, but damage reads as a green no-op. "B empty new: (False, 'no new records') exit 3". | `unchecked/U5-s/t_lb2.py`, `unchecked/U5-s/t_lb.py` | new | 55 |
| U5-E | 3 | `scripts/pr_review_input.py:134-167` | The head commit is read once; the file list is fetched later, and spec texts at the first head. A push between the two gives a newer file list judged on older texts. | plausible (a fake `gh`) | S | The pr-review skill. The merge is guarded by `--match-head-commit` and the skill's re-read of the head, so the gap is narrow. | A design edit that exists only at the newer head gave `auto`. | `unchecked/U5-s/t_pri.py` (case D) | new | 35 |
| U3-D | 4 | `engine/regime.py:10`, `:28` | The docstring says the tag is "unknown" only before 20 closes; the code needs 21, as the spec says. | confirmed by reading | O | None. | Wording only. | none | new | 90 |
| U4-B | 4 | `scripts/loop_generate.py:231-235` | The "must be different files" check covers the generated file, the log and the registry only. `--generated` may name the candidates file or the archive. | confirmed | S | None: the skill gives fixed paths. | Three rules were appended to `candidates.yaml` (2 lines to 5); the docstring says it never edits that file. | `unchecked/U4-s/t_alias.py` | new | 85 |
| U4-C | 4 | `scripts/loop_generate.py:277`; `engine/generator.py:229` | `--start` on the last tuning bar gives a one-point curve and a `MetricsError` traceback, not exit 2. Two bars before the end, a 2-point window is scored and registered with no minimum. | confirmed | S | None: the default start is 1990-01-02. | A crash, or 7 registry lines and 3 kept rules from a near-empty window. | `unchecked/U4-s/t_short.py` | new | 80 |
| U5-B | 4 | `scripts/loop_archive.py:268-275` | A rule in both `generated.yaml` and the archive (a kill between the two writes) is archived again. A generated entry with a meta key such as `set_on` passes the reader and then raises an uncaught `ArchiveError` (a traceback, not exit 2). | confirmed | S | None: `loop_generate` writes trading keys only. | Two identical archive entries, or a crash; counts and the floor unchanged. | `unchecked/U5-s/t_arc.py` (cases 3, 4) | new | 70 |

### Seen again

Candidates that are the same defect as an existing row. They get no new row. Where the new evidence corrects a row, the row is edited and the table says so.

| Existing id | Reviewers | What they add | Row edited |
|---|---|---|---|
| S1-B | U1 Sonnet, U1 Opus | Rerun through `run_multi`: the cut buy (198 to 194.977062 shares; 331 to 315.257048) is refused and the run ends in cash. The cut should round to whole shares when whole. | no |
| S1-D | U1 Opus | An all-in whole-share buy after a 2% gap up gets 0 fills and holds nothing for the 19 later sessions. | no |
| P5-G | U1 Sonnet, U1 Opus | The float tie, measured: a CAGR of 0.119 becomes 11.899999999999999 and a gap of exactly 1.0 reads 1.0000000000000009, BLOCK (Sonnet said tier 2). And nothing else in our result is checked against the spec's conditions: a QQQ result at $2,000, whole shares, another window and 50+50 bps costs gave PASS (Opus). Owner-run only, so it stays tier 3. | no |
| S5-I | U1 Sonnet | The gap report never reads the fill's date (plausible, not run). | no |
| P3-B | U1 Opus | A fill with no real gap reads 0.0 bps before an ex-date and +35.1 bps after a 0.35% factor; IEX opens are not the official open paper fills at. | no |
| S6-G | U2 Sonnet, U2 Opus | The expiry-day buy settles at that day's close: +$2,990 on a $10 premium, where Black-Scholes gives about 40 times the fill price for the day's time value. Opus notes, as not a defect, that a model price of 0 also makes the governor refuse a closing sell on expiry day; the position settles at $0 the next session anyway. | no |
| S5-A | U3 Opus | A 30% fall of the slice: de-risk off, no halt, cumulative loss 0.0. | no |
| P4-K | U3 Sonnet, U3 Opus | Rerun through a copy of the ledger alone: after a halt at 22% below the peak, a fresh runner at a partly recovered equity reads `halt_latched: False` and the governor allows a buy. Both reviewers rated it tier 1 before knowing that S5-A stops the latch being set on paper today; the row stays tier 3 for the reason it gives. U5 Sonnet adds that `ledger.jsonl.head` is never carried either, so the tail check of `engine/ledger.py` is not active on the branch copy and a truncated stored ledger that is a prefix of the new one is accepted. | no |
| S3-E | U3 Sonnet, U3 Opus | Rerun: a crash day after a calm uptrend is labelled `down-volatile` (the spec's "tag on the day"). Opus adds that the post-mortem tags the benchmark's equity, not SPY closes: they differ on at most 1 of 101 days. | no |
| S2-C | U3 Sonnet, U3 Opus | Rerun. `engine/safety.py` counts a latch with `os.path.lexists`, so the two checks disagree on what is present. Opus said tier 2; the row stays 3 (it needs the owner to make a broken link). | no |
| S4-L | U4 Sonnet, U4 Opus | The cause is `isalpha() and isupper()` at `engine/paper_rules.py:75`: Greek, Latin-1 and Cyrillic capitals pass, and a Cyrillic look-alike of `ANT` passes the block list. Through `loop_idea.py` such an idea is filed under Pending with exit 0. Opus said tier 2; nothing is traded from an idea and the broker would refuse the symbol, so the row stays 4. | no |
| S4-F | U4 Opus | A path through the generator: when the rule in force is written once with `months: 10` and once without, a neighbour scored and dropped comes back in the other spelling and gets a second registry line (n 2, distinct 1). Conservative. | no |
| P1-D | U4 Sonnet, U4 Opus | `loop_generate.py` has the same unchecked `--date`: a future date gets a fresh cap of 3 (6 rules kept in one sitting), and later real days exit 2 until the date catches up. | no |
| P3-I | U5 Sonnet, U5 Opus | The export has a caller: `scripts/build_dashboard.py:192` on every check-in build without `--curves-from`. A grid with no cost dial exports 0 of 4 (0 of 2) curves and prints "all match stored results"; a spec edited after its run exports 1 of 2; a stored NaN total return passes; only total return and drawdown are compared, not dates. Every grid spec under `docs/checkins/` has a cost dial today, so it stays tier 3. | Reach corrected |
| P1-E | U5 Sonnet, U5 Opus | Rerun: a same-day rerun reports nothing new; an older forward file overwrote a newer post-mortem; after a change of rule, rule B's 3% drawdown read as nothing new against rule A's 10%. | no |
| P4-D | U5 Opus | `scripts/pr_hold.py` itself and `.claude/skills/pr-review/SKILL.md` also get `auto`, so a pull request can weaken the hold rule itself. | no |
| S4-N | U5 Sonnet, U5 Opus | Nothing reads the pins back (only the writers use them); the grid spec file is not hashed; the pins are taken after the run; gitignored and assume-unchanged engine files do not mark it dirty; a non-repo root inside a repo reports the outer HEAD; one CSV under two spellings is hashed twice. `costs_used` covers cost changes by content. | no |

### Checked and found correct (U slices)

Each was tested by script by at least one reviewer, most by both.

- `run_multi` keeps money exact: equity rebuilt from the ledger's fills matched the curve to 0.0 over 20 seeds and 4 symbols, and cash never went negative.
- `run_multi` fills land strictly after the signal bar, and with feeds on one clock the strategy never sees a bar from the future.
- In fractional mode the switch buy is cut to the cash after sells and cannot overspend; the broker clips any shortfall at the open.
- Interest: one credit per date (not per symbol), on cash above 0 only, before fills; 10,000 at 0.1% a day for 19 nights gave 191.719729, the hand answer.
- The forward simulation's baselines use the same capital, start, limits and costs as the candidates; multi-symbol baselines need identical dates; `history_gap` is conservative.
- The gap report's price rule and signs match `SimBroker` and the spec for buys, sells and crypto; fills it cannot price are left out, never counted as zero.
- Options: Black-Scholes matches the textbook (10.4506 and 5.5735; Hull 4.7594 and 0.8086), put-call parity holds, and `parse_occ` reads and refuses as documented.
- Options: the x100 is applied once at each place, premiums and fees have the right sign, the SEC fee is on sells only, and settlement on the first session after expiry pays the expiry-day close's intrinsic value.
- No option stays in the book or is valued after expiry, a buy after expiry is refused, and no exercise path creates shares or cash.
- `fetch_option_bars.py`: third Friday, OCC symbol, strike choice and the holdout cut are right.
- `RegimeFilter` on its last 21 closes equals the full-series tag on every day, and trades on the previous close's tag with no same-day look-ahead.
- Safety: the peak comes from ledger notes and only rises; de-risk turns on at 15% and off at 10%; latch writes are atomic.
- The doubled-cost run doubles spread, slippage, commission and the four crypto keys, and is applied to the candidates, the benchmark and the AI trader; the tax rate is not scaled, as documented.
- `engine/stop.py` fails closed for a file, a folder, an empty path, NUL and a missing parent; the broken symlink is S2-C.
- The generator gives no two proposals one key over 1,287 synthetic leaders, is deterministic (byte-identical files on two runs), passes every proposal through `paper_rules.check`, clamps at 2024-12-02, and never writes `paper_rules.yaml`, `candidates.yaml` or `config/`.
- Every scored generated rule gets exactly one registry line, kept or not, and a rerun adds none; the cap of 3 a day holds for one `--date`.
- The idea check refuses every malformed field tried (missing, extra, wrong type, dates, the word screen, `ANT`), the 7-day cap and duplicate names work, and the free text is escaped.
- The archive judges as written (39 sessions kept, 40 trailing archived, a tie kept, null never trailing), keeps comments byte for byte, never archives the rule in force or a changed rule, and restores itself when the generated write fails.
- `ledger_branch` accepts a strict extension only, and refuses equal, reordered, dropped, truncated and duplicate-last ledgers.
- `pr_hold` holds added, removed and renamed specs and plot files through case and backslash spellings; `pr_review_input` holds on a missing page, more than 3,000 files, a moved head and a `gh` failure.

## BD: what limb 4 could become, measured

Status: reference material only (ADR-0001); it decides nothing. Synthetic returns only. No rule was tried and the attempt count does not move. Nothing dated after 2024-12-02 was loaded, and no price bar, registry or forward file was read. No code in the repo was changed.

**Why.** SIM showed today's limb 4 changing rules with no true edge at a rate that climbs with each daily look (SIM-A, SIM-D). SIM2 showed the same climb for spec 21's paired test, which also turns on an unset `m` (SIM2-A, SIM2-B). This section measures designs that budget for the looks, and what that costs in waiting for a real edge. Each replaces limb 4 only; limbs 1 to 3 and 5 stay, and limb 6 is "not fragile" in every path.

**Designs.** Daily looks from session 60; alpha 0.05 one-sided, as the chance of any change over the horizon with no edge; m challengers corrected for, K in the file. Sources: **published** (in a cited paper), **standard** (textbook) or **made here**.

| Id | In plain words | Owner would set | Source |
|---|---|---|---|
| B0 | Today's limb 4 as coded, at N = K+1 (an empty registry) and N = 168 | N | published (Bailey and López de Prado 2014) |
| B1 | Spec 21: Memmel z on the Sharpe lead, tested every session at level 0.05/m | m | published (Jobson-Korkie, Memmel); Bonferroni standard |
| B2 | B1's z against an O'Brien-Fleming-type spending boundary from session 60 to a last look H (252 or 504); a challenger not passed by H is retired | m, H | published (Lan-DeMets); use on daily looks made here |
| B3 | As B2 with Pocock-type spending | m, H | published (Lan-DeMets, Pocock) |
| B4 | B1's z tested once, at session L (126, 252 or 504) | m, L | standard |
| B5 | A one-sided normal-mixture likelihood ratio on the daily difference of volatility-scaled returns, passing at m/0.05; no last look | m, width (lead 0.5 or 1.0) | published (Robbins, Johari et al.); half-normal closed form made here |
| B6 | Betting or confidence-sequence version of B5 | | not built |
| B7a | B2 (H 504) or B5, plus a point estimate of the yearly lead of at least d (0.2 or 0.5) | m, d | made here |
| B7b | The same bases with the null shifted to "lead of d or less" | m, d | made here |
| B8 | B2 or B5 with a Newey-West variance (lags 5, 10) | m, lag | published (Newey-West) |
| B9 | Prior N(0, 0.5²) on the yearly lead; change when the posterior chance of a positive lead reaches 0.95 or 0.99; no m | prior, level | standard; rule made here |
| B10 | Pass B1 at m = K, then pass again on the next 60 sessions alone | m, window | made here |
| B11 | Max-statistic correction across correlated challengers | | not built |

**Method.**

- **Harness.** SIM's, imported by path: 15% yearly volatility, $2,000 curves in cents, series 0 is the rule in force and the shadow. Round 1 simulates the first change only.
- **Two implementers, blind.** A built every design but B6 and B11. B built B0, B1, B2, B4, B5, B7a, B8 (lag 5) and B9. A third agent reconciled them.
- **Seeds.** SIM and SIM2 cells use their seeds and batch splits. New cells: A 1200-1203, 9101+, 9501-9510 and 9901-9902; B 2201-2204, 7001-7010 and 9001.
- **Paths and horizons.** 2,000 paths a cell. A cut robustness to 1,000 and gaming to 200; B used 2,000 and 300. Horizons: no edge 1,000 sessions, power 2,520, lead sweep 1,260. A extends SIM's own paths past 500 sessions; B draws new streams.
- **Checks.** Every statistic was recomputed in plain Python: A at 400 points (gap 1.5e-12; mixture 1.3e-7) and 480 of 480 first passes; B at 260 cases each (gap 8e-8) and 528 first passes, which caught a Newey-West bug, since fixed. B0 and B1 reproduce SIM and SIM2 with a gap of 0.0 (A 1,344 figures, B 400).
- **Boundary sizes.** A, on 400,000 null walks: O'Brien-Fleming 0.0496 and 0.0501 (H 252, 504), Pocock 0.0497 and 0.0498, every m within 0.0003 of 0.05/m. B: 0.98 to 1.02 times nominal. Both boundaries agree to 3e-5. B5 runs at 0.003 to 0.034 for 0.05, as Ville's bound allows.
- **Reconciliation.** 14,680 paired figures; 14,522 within noise (3 combined standard errors). The 158 outside have four causes:
  - **B8 divisor** (72 pairs, gap 0.005 at most): A divides the Newey-West sums by n−1, B by n.
  - **Gaming case (iii)** (23 pairs): A and B built different near-cash cells.
  - **Floor formula** (32 pairs): A keeps n−1 and Memmel's Sharpe-squared term; B uses n and leading terms.
  - **Noise** (31 pairs, |z| 3.0 to 3.9): different streams; about 27 were expected.
- **Round 2.** A further agent ran the whole change process over 1,260 sessions on A's code, 1,000 paths a cell (about ±1.4 points at 5%): the passing challenger with the largest statistic takes over, and the old rule rejoins. F1 = B2 (H 504), F2 = B5 (width 1.0), F3 = B7b on B2 (d 0.2), F4 = B4 (L 504). Clock reading **(a)** restarts every test at each change; **(b)** runs each challenger's clock from its own first session and retires it past 504. It matches A path by path (gap 0.0) and a slow direct version on 100% of path-days.

**BD Table 1. No-edge change rate, percent of paths by 500 / by 1,000 sessions.** A's figures, with B's worst cell beside them. The worst cell is over A's 26 cells. The three representative cells are (Sharpe, K, correlation) = (0, 1, 0.5), (0.7, 5, 0.9) and (0, 20, 0.99). "-" means not built or not run.

| Design | m | Worst, A | Worst, B | 0, 1, 0.5 | 0.7, 5, 0.9 | 0, 20, 0.99 |
|---|---|---|---|---|---|---|
| B0 | N = K+1 | 52.9 / 68.6 | 54.0 / 70.5 | 13.7 / 16.5 | 50.0 / 66.8 | 24.4 / 29.0 |
| B1 | K | 39.8 / 47.2 | 39.5 / 46.8 | 24.2 / 28.7 | 32.0 / 38.0 | 39.8 / 47.2 |
| B2 H504 | K | 6.2 / 6.2 | 6.4 / 6.5 | 5.4 / 5.5 | 4.2 / 4.4 | 4.7 / 4.8 |
| B3 H504 | K | 6.3 / 6.3 | - | 5.7 / 5.7 | 4.9 / 5.0 | 6.1 / 6.1 |
| B4 L252 | K | 6.0 / 6.0 | 6.3 / 6.3 | 5.8 / 5.8 | 4.5 / 4.5 | 5.1 / 5.1 |
| B4 L504 | K | 0.0 / 6.1 | 0.0 / 5.9 | - | - | - |
| B5 width 0.5 | K | 4.2 / 4.7 | 4.0 / 4.5 | 0.1 / 0.2 | 0.1 / 0.5 | 4.2 / 4.7 |
| B5 width 1.0 | K | 4.2 / 4.5 | 3.4 / 3.8 | 1.1 / 1.7 | 2.1 / 2.5 | 4.2 / 4.5 |
| B7b on B2, d 0.2 | K | 3.3 / 3.5 | - | 3.2 / 3.2 | 0.6 / 0.7 | 0.0 / 0.0 |
| B7b on B5, d 0.2 | K | 1.4 / 1.5 | - | 0.5 / 0.7 | 0.7 / 0.7 | 0.2 / 0.2 |
| B8 on B5, lag 10 | K | 20.1 / 20.8 | - | 3.0 / 3.8 | 10.5 / 11.3 | 20.1 / 20.8 |
| B9 0.95 | none | 99.5 / 99.8 | 99.1 / 99.9 | 0.8 / 2.5 | 33.0 / 49.0 | 98.9 / 99.7 |
| B9 0.99 | none | 67.2 / 78.2 | 68.7 / 79.2 | 0.1 / 0.1 | 4.2 / 9.4 | 66.8 / 76.8 |
| B10 | K | 3.4 / 5.6 | - | 3.2 / 4.8 | 0.4 / 0.9 | 0.3 / 0.7 |
| B0 | N = 168 | 50.4 / 65.9 | 52.0 / 68.2 | 4.8 / 6.2 | 26.1 / 41.1 | 21.0 / 24.5 |
| B1 | 168 | 8.7 / 10.9 | 8.1 / 10.3 | 0.4 / 0.5 | 1.8 / 2.2 | 8.7 / 10.9 |
| B2 H504 | 168 | 0.9 / 0.9 | 1.0 / 1.1 | 0.1 / 0.1 | 0.1 / 0.1 | 0.9 / 0.9 |
| B5 width 1.0 | 168 | 0.5 / 0.6 | 0.8 / 0.9 | 0.0 / 0.0 | 0.0 / 0.0 | 0.5 / 0.6 |

What the table shows:

- B0 and B1 still climb between 500 and 1,000 sessions; the other designs are flat after 504.
- B2, B3 and B4 at m = K reach 6.0 to 6.8% (A) and 6.3 to 6.5% (B), from the Memmel z at small n; the boundary is exact.
- B8 raises the rate even on independent days (20.8% on the mixture base).

**BD Table 2. Power: the edge challenger passes by 250 / 500 / 1,000 sessions (percent); sessions to 50% in brackets (horizon 2,520).** A's figures, m = K. Rows other than 1.2 vs 0.7 are on the same paths in A and B and agree exactly. In the 1.2 vs 0.7 row, on other seeds, B has B1 70/87, B2 43/43 and B5 24/45 by 500 / 1,000.

| Cand. vs in force | K | Corr. | B0 N=K+1 | B1 | B2 H504 | B4 L252 | B5 width 1.0 | B7b on B2 | B10 |
|---|---|---|---|---|---|---|---|---|---|
| 1.0 vs 0.7 | 1 | 0.5 | 31/48/68 (547) | 26/34/45 (1,426) | 1/10/11 | 0/9/9 | 0/2/5 | 1/7/7 | 2/6/11 |
| 1.0 vs 0.7 | 1 | 0.9 | 38/55/76 (415) | 37/52/68 (461) | 3/24/24 | 0/16/16 | 6/11/20 | 1/9/9 | 5/13/29 (1,758) |
| 1.2 vs 0.7 | 1 | 0.9 | 46/65/83 (299) | 51/69/87 (238) | 7/42/42 | 0/29/29 | 12/23/42 (1,206) | 3/21/22 | 10/26/55 (902) |
| 2.0 vs 0.7 | 1 | 0.9 | 65/85/97 (155) | 95/100/100 (67) | 60/99/99 (227) | 0/88/88 (252) | 68/94/100 (180) | 43/94/95 (271) | 61/93/100 (218) |
| 1.0 vs 0 | 1 | 0.9 | 33/46/62 (600) | 86/98/100 (85) | 35/92/92 (288) | 0/73/73 (252) | 43/77/98 (290) | 21/78/79 (353) | 38/76/98 (313) |
| 1.0 vs 0.7 | 5 | 0.9 | 25/38/63 (707) | 15/24/36 (1,673) | 0/7/8 | 0/5/5 | 1/3/7 | 0/2/2 | 0/1/3 |
| 2.0 vs 0.7 | 5 | 0.9 | 51/75/93 (243) | 82/98/100 (117) | 24/95/95 (305) | 0/71/71 (252) | 41/85/99 (287) | 13/85/86 (361) | 22/61/91 (420) |
| 0.5 vs 0.7 (worse) | 1 | 0.9 | 19/25/32 | 13/14/16 | 0/1/1 | 0/2/2 | 1/1/1 | 0/0/0 | 1/1/1 |

What the table shows:

- A 1.0 lead over a rule at 0.7 (K 1) passes by 1,000 in 5 to 29% of paths under the designs near 5%. B0 and B1 pass it more often, but also pass a no-edge rule (0.7, K 1, corr. 0.9) in 53.5 and 27.5%.
- Retiring at H caps B2 and B7b: their by-500 and by-1,000 figures are equal. B5 and B10 keep gaining.
- At m = 168, B2 and B5 pass 2.0 vs 0.7 (K 1, corr. 0.9) in 2/72/73 and 10/48/96, and 1.0 vs 0.7 in 0/1/1 and 0/0/0. The worse rule passes in 2% or fewer; under B0 in 32%.

**BD Table 3. Smallest true yearly Sharpe lead passing in 80% of paths within 252 / 504 / 1,260 sessions.** K 1, rule in force at 0.7, m = K read at m = 1. "none" means the 0.25-to-6 grid never reaches 80%. With the rule in force at 0, figures move by 0.15 or less.

| Design | corr. 0, A | corr. 0.5, A | corr. 0.9, A | corr. 0.5, B | corr. 0.9, B |
|---|---|---|---|---|---|
| Floor, m = 1 | 3.56 / 2.50 / 1.58 | 2.52 / 1.77 / 1.12 | 1.12 / 0.79 / 0.50 | 2.49 / 1.76 / 1.11 | 1.11 / 0.79 / 0.50 |
| Floor, m = 168 | 6.20 / 4.33 / 2.72 | 4.39 / 3.07 / 1.93 | 1.96 / 1.37 / 0.86 | 4.28 / 3.02 / 1.91 | 1.91 / 1.35 / 0.86 |
| B0 N=K+1 | 2.16 / 1.22 / 0.42 | 2.14 / 1.15 / 0.38 | 2.10 / 1.09 / 0.30 | 2.12 / 1.13 / 0.41 | 2.06 / 1.09 / 0.32 |
| B1 m=1 | 2.84 / 2.05 / 1.18 | 2.02 / 1.35 / 0.81 | 0.92 / 0.62 / 0.39 | 1.98 / 1.35 / 0.84 | 0.90 / 0.62 / 0.39 |
| B1 m=168 | 5.86 / 4.02 / 2.53 | 4.08 / 2.90 / 1.82 | 1.89 / 1.28 / 0.83 | 4.09 / 2.88 / 1.85 | 1.87 / 1.28 / 0.84 |
| B2 H504 m=1 | 4.91 / 2.60 / 2.60 | 3.48 / 1.85 / 1.85 | 1.62 / 0.83 / 0.83 | 3.52 / 1.86 / 1.86 | 1.62 / 0.84 / 0.84 |
| B2 H504 m=168 | none / 4.44 / 4.44 | none / 3.14 / 3.14 | 2.76 / 1.39 / 1.39 | none / 3.13 / 3.13 | 2.79 / 1.41 / 1.41 |
| B4 L252 m=1 | 3.52 (all) | 2.59 (all) | 1.14 (all) | 2.48 (all) | 1.13 (all) |
| B4 L504 m=1 | none / 2.51 / 2.51 | none / 1.80 / 1.80 | none / 0.80 / 0.80 | none / 1.80 / 1.80 | none / 0.81 / 0.81 |
| B5 width 0.5 m=1 | none / 5.78 / 2.77 | 5.81 / 3.31 / 1.74 | 1.77 / 1.11 / 0.68 | 5.78 / 3.31 / 1.76 | 1.76 / 1.11 / 0.69 |
| B5 width 1.0 m=1 | none / 3.91 / 2.26 | 3.92 / 2.53 / 1.49 | 1.51 / 1.05 / 0.69 | 3.95 / 2.48 / 1.48 | 1.49 / 1.04 / 0.69 |
| B5 width 1.0 m=168 | none / none / 3.47 | none / 3.95 / 2.33 | 2.34 / 1.68 / 0.99 | none / 3.99 / 2.34 | 2.35 / 1.65 / 1.01 |
| B7b on B2, d 0.2, m=1 | 5.14 / 2.82 / 2.82 | 3.70 / 2.04 / 2.04 | 1.83 / 1.04 / 1.04 | - | - |
| B8 on B2, lag 5, m=1 | 4.80 / 2.57 / 2.57 | 3.42 / 1.83 / 1.83 | 1.56 / 0.82 / 0.82 | 3.44 / 1.85 / 1.85 | 1.57 / 0.84 / 0.84 |
| B9 0.99 | none / none / 2.86 | none / 3.46 / 1.75 | 1.81 / 1.10 / 0.64 | none / 3.47 / 1.77 | 1.80 / 1.08 / 0.65 |
| B10 m=1 | 5.06 / 3.32 / 1.91 | 3.61 / 2.39 / 1.33 | 1.66 / 1.05 / 0.62 | - | - |

**The floor** is the smallest yearly lead one look at n sessions detects with 80% power.

- **A's form.** Solve δ = (z₁₋₀.₀₅/ₘ + z₀.₈)·√(V/(n−1)), with V = 2(1−ρ) + ½(a² + b² − 2abρ²) and a = b + δ, per day. The yearly lead is δ·√252.
- **B's form** keeps n and the leading terms only: √252·(z + z₀.₈)·√((2−2ρ)/n).
- **Sources.** V is Jobson-Korkie (1981) as corrected by Memmel (2003), via Ledoit and Wolf (2008); the step is the standard one-sided normal sample-size formula; Lo (2002) gives the Sharpe error. No published power formula for a Sharpe difference was found, so the floor is made here from published parts.
- **Which form holds.** The reconciler simulated both at n = 504, ρ = 0.5. At m = 1 B's 1.758 is exact and A's 1.765 within 0.4%. At m = 168 B's 3.023 gives power 0.791 and A's 3.054 about 0.80: A's form is right at m = 168.

What the table shows:

- **Distance from the floor, within 504 sessions at corr. 0.5 (A):** B4 L504 1.02; B2 H504 1.05; B3 1.15; B7b on B2 1.15; B10 1.35; B5 width 1.0 1.43; B5 width 0.5 1.87. B agrees: B2 1.06, B5 1.41.
- B1 at m = 1 and B9 at 0.95 fall below the floor only because they do not hold their stated rate.

**BD Table 4. Robustness: no-edge change rate by 1,000 sessions, A's cell / B's cell (percent).** A's cell: Sharpe 0, K 20, corr. 0.99, 1,000 paths. B's cell: Sharpe 0.7, K 5, corr. 0.9, 2,000 paths. Last column: A's power (1.0 vs 0.7, K 1, corr. 0.9, by 1,000), normal then AR +0.1; this cell is common to both, and none of its 360 pairs differ beyond noise.

| Design | Normal | t(4) | GARCH | AR +0.1 | AR −0.1 | Power |
|---|---|---|---|---|---|---|
| B0 N=K+1 | 28.9 / - | 26.4 / - | 30.4 / - | 36.2 / - | 22.7 / - | 74 / 75 |
| B1 m=K | 47.6 / 39.1 | 44.7 / 36.6 | 43.7 / 37.4 | 68.8 / 52.6 | 24.6 / 23.8 | 68 / 70 |
| B2 H504 m=K | 4.8 / 4.3 | 4.6 / 4.1 | 5.0 / 4.2 | 13.8 / 9.8 | 1.1 / 2.1 | 23 / 29 |
| B2 H504 m=168 | 0.1 / 0.2 | 0.5 / 0.1 | 0.6 / 0.3 | 2.3 / 0.5 | 0.0 / 0.1 | 0.6 / 0.8 |
| B4 L252 m=K | 5.0 / 4.7 | - / 4.5 | - / 4.3 | 10.6 / 8.3 | - / 2.1 | - |
| B5 width 0.5 m=K | 3.3 / 1.2 | - / 0.6 | - / 1.2 | 12.8 / 3.1 | - / 0.2 | - |
| B5 width 1.0 m=K | 3.0 / 2.6 | 3.5 / 2.2 | 3.1 / 2.7 | 11.7 / 7.4 | 0.5 / 0.9 | 20 / 24 |
| B7b on B2, d 0.2 | 0.0 / - | 0.0 / - | 0.0 / - | 0.0 / - | 0.0 / - | 9 / 13 |
| B8 on B2, lag 5 | 7.3 / 5.9 | 5.5 / 5.3 | 6.3 / 5.9 | 9.9 / 7.2 | 4.9 / 5.5 | 26 / 25 |
| B10 m=K | 0.2 / - | 0.4 / - | 0.6 / - | 2.8 / - | 0.0 / - | 27 / 32 |

What the table shows:

- Fat tails and GARCH change little.
- **AR +0.1** multiplies the rate of every m = K design without a floor by 2 to 4 in A's cell, and by 1.8 to 2.8 in B's.
- **"Holds under AR(1)" depends on the cell.** B5 at width 0.5 goes from 1.2 to 3.1 in B's cell and from 3.3 to 12.8 in A's. The reconciler reran both cells through A's code and found the same split: B2 4.1 to 11.2 and 3.5 to 7.2; B5 width 0.5 3.6 to 11.3 and 1.2 to 2.7.
- **Newey-West** lifts B2 from 4.8 to 7.3 even on independent days.
- **B7b** stays near 0 by margin, not by modelling the dependence; it fails at lag 21 (BD Table 11).

**BD Table 5. Gaming cases: percent of paths passing by 1,000 sessions, A / B.** K 1; A 200 paths, B 300. (i) the rule in force plus 1e-6 a day, in cents; (ii) the rule in force times 1.5; (iii) a near-cash rule, in A's cell beside a rule in force at Sharpe 0 (mean 2e-5 a day, sd 1e-6) and in B's beside one at 0.7 (mean 1e-4, sd 2e-4); (iv) an exact copy.

| Design | (i) | (ii) | (iii), A's cell | (iii), B's cell | (iv) |
|---|---|---|---|---|---|
| B0 N=K+1 | 68 / 68 | 68 / 68 | 92 | 77 | 0 / 0 |
| B0 N=168 | 68 / 68 | 68 / 68 | 0 | 0 | 0 / 0 |
| B1 | 100 / 100 | 0 / 0 | 92 | 77 | 0 / 0 |
| B2 H504 | 100 / 100 | 0 / 0 | 92 (88 at m=168) | 64 | 0 / 0 |
| B4 L252 | 100 / 100 | 0 / 0 | 53 | 29 | 0 / 0 |
| B5 (A width 1.0; B 1.0 and 0.5) | 100 / 100 | 0 / 0 | 92 | 63 and 53 | 0 / 0 |
| B7a, B7b | 0 / 0 | 0 / 0 | 92 | 64 | 0 / 0 |
| B8 | 100 / 100 | 0 / 0 | 92 | 65 | 0 / 0 |
| B9 0.95 / 0.99 | 100 / 100 | 0 / 0 | 86 / 84 | 58 / 50 | 0 / 0 |
| B10 | 100 / - | 0 / - | 82 | - | 0 / - |

What the table shows (a design refuses a case when 5% of paths or fewer pass):

- **(i)** is refused only by B7a and B7b. Its lead is 0.0017 a year at correlation 1, so the variance is near zero and the median Memmel z at session 250 is 7.7.
- **(ii)** is refused by every paired design; B0 passes it.
- **(iii)** is refused only by B0 at N = 168, through its huge deflation spread. The near-cash lead is large (7.2 a year in B's cell), so a Sharpe floor does not touch it. Moving the rule in force from 0 to 0.7 cuts B2 from 0.87 to 0.65-0.72; the near-cash spec moves it by 0.07 at most.
- **(iv)** is refused by every design.

**BD Table 6. Round 2, the change process with no edge (shared Sharpe 0.7): mean changes per path by 500 / by 1,260; percent of paths with 0 / 1 / 2 / 3+ changes by 1,260, where reported. F1 and F4 are under reading (a); (b) is within 0.002.**

| Design | K 5, corr. 0.5 | K 5, corr. 0.9 | K 20, corr. 0.5 | K 20, corr. 0.9 |
|---|---|---|---|---|
| B0 | 0.87 / 4.58; 31/31/7/30 | 2.73 / 11.44; 30/11/4/55 | 0.87 / 6.29; 29/24/8/40 | 3.58 / 15.26; 28/9/4/59 |
| B1 | 0.29 / 0.38; 63/35/1.6/0 | 0.32 / 0.39; 62/37/0.7/0 | 0.31 / 0.41; 60/39/0.9/0 | 0.39 / 0.47; 53/46/0.5/0 |
| F1 | 0.047 / 0.048; 95.3/4.6/0.1/0 | 0.054 / 0.057; 94.4/5.5/0.1/0 | 0.046 / 0.048 | 0.045 / 0.049; 95.3/4.5/0.2/0 |
| F2 (a) = (b) | 0.001 / 0.009 | 0.022 / 0.030 | 0.000 / 0.003 | 0.019 / 0.024 |
| F3 (a) = (b) | 0.020 / 0.020 | 0.008 / 0.008 | 0.024 / 0.025 | 0.004 / 0.005 |
| F4 | 0 / 0.044 | 0 / 0.052; 95.0/4.8/0.2/0 | 0 / 0.042 | 0 / 0.044 |

**BD Table 6b. Round 2, one edge (K 5): percent of sessions on the rule with the edge (to 500; to 1,260) / percent of paths ending on it (at 500; at 1,260).**

| Design | 1.2 vs 0.7, corr. 0.5 | 1.2, corr. 0.9 | 2.0, corr. 0.5 | 2.0, corr. 0.9 |
|---|---|---|---|---|
| B0 | 8; 23 / 19; 45 | 16; 34 / 30; 57 | 23; 54 / 49; 88 | 37; 63 / 65; 89 |
| B1 | 8; 14 / 13; 22 | 20; 38 / 34; 61 | 24; 46 / 44; 76 | 62; 83 / 92; 100 |
| F1 | 0.9; 3.2 / 4.5; 4.7 | 3.9; 13 / 19; 19 | 5.9; 20 / 28; 29 | 36; 71 / 94; 95 |
| F2 | 0.1; 1.2 / 0.4; 3.4 | 3.2; 12 / 8; 29 | 1.2; 14 / 6; 42 | 38; 73 / 82; 100 |
| F3 | 0.5; 2.1 / 2.9; 3.1 | 1.4; 5.1 / 7.5; 7.5 | 3.7; 13 / 19; 20 | 27; 61 / 84; 84 |
| F4 | 0; 2.9 / 0; 5 | 0; 12 / 0; 21 | 0; 18 / 0; 30 | 0; 58 / 0; 96 |

What the tables show:

- **Second changes** happen in at most 0.2% of no-edge paths under F1 to F4; B0 changes 4.6 to 15.3 times per path; B1 levels off near 0.4, as limb 5 blocks a return to the day-one rule. Readings (a) and (b) differ by at most 0.2 points.
- **Retirement.** Under (b), F1, F3 and F4 cannot reach the edge rule after session 504.
- **F2 keeps gaining.** In 2.0 vs 0.7 it goes from 6 to 42% of paths (corr. 0.5) and from 82 to 100% (corr. 0.9). The round 2 report's text says "from 42% to 100% at corr. 0.9"; its own table, used here, gives these figures.

**BD Table 7. Round 2, a growing registry: K 5 plus 1 every 20 sessions, up to 60; corr. 0.9; Sharpe 0.7; no edge. Percent of paths with any change by 500 / by 1,260.**

- (a): late rules are back-filled, as P1-B says the code does today.
- (b): a late rule counts from its first scoring.
- m is fixed at 5, the count at the look, or 168. B0's N is m+1, or 168.

| Design | (a), m 5 | (a), m at look | (a), m 168 | (b), m 5 | (b), m at look | (b), m 168 |
|---|---|---|---|---|---|---|
| B0 | 61.4 / 86.2 | 49.4 / 74.1 | 33.0 / 64.4 | 50.2 / 74.5 | 38.9 / 61.0 | 26.6 / 50.5 |
| B1 | 69.1 / 91.7 | 38.0 / 50.7 | 7.7 / 16.1 | 78.8 / 98.4 | 43.5 / 66.2 | 7.6 / 22.9 |
| F1 | 24.2 / 25.0 | 5.7 / 5.8 | 1.3 / 1.3 | 9.0 / 38.2 | 2.0 / 6.2 | 0.7 / 2.0 |
| F2 | 8.2 / 18.3 | 2.7 / 4.1 | 0.4 / 0.7 | 7.5 / 25.4 | 2.1 / 3.5 | 0.4 / 1.0 |
| F3 | 4.7 / 4.8 | 1.0 / 1.1 | 0.2 / 0.3 | 2.2 / 8.8 | 0.4 / 1.0 | 0.0 / 0.0 |
| F4 | 0.0 / 24.2 | 0.0 / 5.7 | 0.0 / 1.7 | 0.0 / 35.3 | 0.0 / 5.8 | 0.0 / 1.9 |

What the table shows:

- **m fixed at the starting K** gives 18 to 38% under F1, F2 and F4.
- **m counted at the look** holds 3.5 to 6.2% under both readings.
- Scoring from the first session gives each newcomer a fresh error budget: F1 at fixed m climbs to 38.2%.

**BD Table 8. Round 2, an edge that does not last (K 1): a lead of 2.0 for 121 sessions, then 0 or −1.0.** Each cell gives the pass rate by 250 / 500 / 1,260 (percent); the mean realised yearly lead over the 250 sessions after the change; and the percent of passes after session 121.

| Design | then 0, corr. 0.5 | then 0, corr. 0.9 | then −1.0, corr. 0.5 | then −1.0, corr. 0.9 |
|---|---|---|---|---|
| B0 | 63/72/82; +0.27; 39 | 66/75/86; +0.22; 39 | 58/60/62; −0.62; 21 | 63/65/66; −0.53; 18 |
| B1 | 66/69/73; +0.26; 22 | 97/97/98; +0.41; 3 | 58/59/59; −0.52; 8 | 97/97/97; −0.31; 0.1 |
| F1 | 8/21/21; +0.09; 98 | 44/59/59; +0.03; 66 | 3.0/4.6/4.6; −1.01; 94 | 27/28/28; −0.82; 28 |
| F2 | 5.5/7.9/10.2; +0.04; 83 | 73/74/75; +0.29; 11 | 2.8/3.0/3.0; −0.82; 53 | 71/71/71; −0.51; 4 |
| F3 | 5.3/14/14; −0.00; 98 | 29/39/39; +0.01; 67 | 2.1/3.0/3.0; −0.98; 93 | 18/18/18; −0.81; 33 |
| F4 | 0/0/17; −0.00; 100 | 0/0/42; −0.01; 100 | 0/0/2.0; −0.85; 100 | 0/0/0.8; −1.07; 100 |

What the table shows:

- **F1, F3 and F4 mostly adopt after the edge has gone**, for a realised lead of about 0, or about −1 when the edge turns into a trail.
- **F2 and B1 act early at corr. 0.9** (+0.29 and +0.41 when the edge only fades); the same speed lets B1 pass no-edge rules.

**BD Table 9. Round 2, the cost of changing: 0.10% of $2,000 per change; no edge, K 5, corr. 0.9, 1,260 sessions.**

| Design | Changes in 5 years | Dollars a year |
|---|---|---|
| B0 | 11.44 | 4.58 |
| B1 | 0.386 | 0.15 |
| F1 | 0.057 | 0.02 |
| F2 | 0.030 | 0.01 |
| F3 | 0.008 | 0.00 |
| F4 | 0.052 | 0.02 |

B0 costs $1.83 to $6.10 a year across the four cells (a flat 0.10% a change; no tax or slippage).

**BD Table 10. Round 2, conditions against near-cash rules (K 1): percent passing by 250 / 500 / 1,260.**

- **vol:** the challenger's sd must be 0.5 to 2 times the rule in force's.
- **ret:** a paired test on the mean daily return difference less 1 point a year.
- Cases (ii) and (iv) stay at 0 under every column.

| Cell | F1 | F1+vol | F1+ret | F1+both | F2 | F2+vol | F2+ret | F2+both |
|---|---|---|---|---|---|---|---|---|
| (i) copy +1e-6 | 100 | 100 | 0 | 0 | 100 | 100 | 0 | 0 |
| (iii) near cash, in force at 0 | 84/89/89 | 0 | 0.9/4.7/4.7 | 0 | 84/89/94 | 0 | 0.5/0.7/1.3 | 0 |
| 1.0 vs 0.7, corr. 0.9 | 3.8/21.8/22.1 | same | 3.4/17.1/17.5 | same as ret | 6.0/10.3/20.1 | same | 1.2/3.4/11.1 | same as ret |
| 2.0 vs 0.7, corr. 0.9 | 57.3/99.1/99.1 | same | 52.8/98.3/98.4 | same as ret | 65.9/93.7/99.9 | same | 36.4/87.4/99.9 | same as ret |

What the table shows:

- **vol** refuses (iii) at no power cost in these cells, but not (i).
- **ret** refuses (i) and nearly all of (iii). It costs F1 1 to 5 points of power, and F2 up to 30 points early (66 to 36% by 250).
- The band and the 1 point are unvalidated numbers.

**BD Table 11. Round 2, attacks with no true edge (K 1 unless stated): percent passing by 250 / 500 / 1,260.**

| Construction | B0 | B1 | F1 | F2 | F3 | F4 |
|---|---|---|---|---|---|---|
| Cash on a random 5% of days (in force at 0.7) | 23/33/49 | 15/20/26 | 0.3/3.3/3.3 | 0.2/0.5/0.7 | 0/0.1/0.1 | 0/0/4.6 |
| Lucky pick: top scorer of 200 at session 60, back-filled | 60/68/80 | 99.9 | 9/25/25 | 57/59/60 | 2.8/8.7/8.8 | 0/0/20 |
| Lucky pick, 20 near-copies (m = 20) | 58/67/81 | 70/70/71 | 0.3/3.1/3.3 | 5.6/6.3/6.5 | 0/0.8/0.8 | 0/0/2.3 |
| AR at lag 21 of 0.3, corr. 0.9 | 28/42/59 | 28/36/44 | 2.8/13/13 | 6/8/12 | 1.2/5.0/5.0 | 0/0/11 |
| AR at lag 21 of 0.5, corr. 0.9 | 29/41/59 | 30/39/48 | 6/18/18 | 10/14/20 | 4.1/10.4/10.5 | 0/0/15 |
| AR at lag 21 of 0.5, corr. 0.5 | 30/43/60 | 33/41/50 | 6/18/19 | 3.4/7.2/13.5 | 4.4/14/14 | 0/0/16 |

What the table shows:

- **Cash days** (and a leverage switch, 2.0% at most for F1 to F4) lower the Sharpe, so there is no lead to find.
- **The lucky pick** counts the 59 back-filled sessions it was chosen on; m = 1 does not see the 200 tried.
- **A monthly pattern** breaks every design built on independent days.
  - At strength 0.5, F1 to F4 reach 10.5 to 20.2%.
  - At 0.3, F1, F2 and F4 reach 11.2 to 13.3%, and F3 5.0. The round 2 summary's "10 to 20%, F3 included" holds at strength 0.5 only.

**BD frontier.** One row for each variant whose worst no-edge rate by 1,000 sessions in A's grid is 6.8% or less, plus B0 and B1. B8 (7.2 in A and 8.0 in B on B2 at lag 5, up to 20.8% on B5) and B9 (78.2 to 99.8%) are left out.

- **Leads:** A's, within 252 / 504 / 1,260 sessions, K 1, rule in force at 0.7.
- **Refuses:** cases (i)/(ii)/(iii)/(iv) in A's cells.
- **AR(1):** by 1,000 sessions, normal to AR +0.1, in A's cell and then B's.

| Design | Worst by 1,000, A / B | Lead, corr. 0.5 | Lead, corr. 0.9 | Refuses | AR(1): A; B | Open numbers |
|---|---|---|---|---|---|---|
| B0 N=K+1 | 68.6 / 70.5 | 2.14 / 1.15 / 0.38 | 2.10 / 1.09 / 0.30 | no/no/no/yes | 28.9-36.2; - | N |
| B0 N=168 | 65.9 / 68.2 | none | none | no/no/yes/yes | 25.7-32.1; - | N |
| B1 m=K | 47.2 / 46.8 | 2.02 / 1.35 / 0.81 | 0.92 / 0.62 / 0.39 | no/yes/no/yes | 47.6-68.8; 39.1-52.6 | m |
| B1 m=168 | 10.9 / 10.3 | 4.08 / 2.90 / 1.82 | 1.89 / 1.28 / 0.83 | no/yes/no/yes | 10.2-24.8; 2.6-7.0 | m |
| B2 H252 m=K | 6.2 / 6.4 | 2.65 (all) | 1.17 (all) | no/yes/no/yes | 5.0-11.4; 4.8-9.6 | m, H |
| B2 H504 m=K | 6.2 / 6.5 | 3.48 / 1.85 / 1.85 | 1.62 / 0.83 / 0.83 | no/yes/no/yes | 4.8-13.8; 4.3-9.8 | m, H |
| B2 H504 m=168 | 0.9 / 1.1 | none / 3.14 / 3.14 | 2.76 / 1.39 / 1.39 | no/yes/no/yes | 0.1-2.3; 0.2-0.5 | m, H |
| B3 H504 m=K | 6.3 / - | 3.04 / 2.03 / 2.03 | 1.38 / 0.91 / 0.91 | no/yes/no/yes | 5.9-14.8; - | m, H |
| B4 L252 m=K | 6.0 / 6.3 | 2.59 (all) | 1.14 (all) | no/yes/no/yes | 5.0-10.6; 4.7-8.3 | m, L |
| B4 L504 m=K | 6.1 / 5.9 | none / 1.80 / 1.80 | none / 0.80 / 0.80 | no/yes/no/yes | 4.9-11.6; - | m, L |
| B5 width 0.5 m=K | 4.7 / 4.5 | 5.81 / 3.31 / 1.74 | 1.77 / 1.11 / 0.68 | no/yes/no/yes | 3.3-12.8; 1.2-3.1 | m, width |
| B5 width 1.0 m=K | 4.5 / 3.8 | 3.92 / 2.53 / 1.49 | 1.51 / 1.05 / 0.69 | no/yes/no/yes | 3.0-11.7; 2.6-7.4 | m, width |
| B5 width 1.0 m=168 | 0.6 / 0.9 | none / 3.95 / 2.33 | 2.34 / 1.68 / 0.99 | no/yes/no/yes | 0.4-3.6; - | m, width |
| B7b on B2, d 0.2, m=K | 3.5 / - | 3.70 / 2.04 / 2.04 | 1.83 / 1.04 / 1.04 | yes/yes/no/yes | 0.0-0.0; - | m, d, H |
| B7b on B5, d 0.2, m=K | 1.5 / - | 4.17 / 2.75 / 1.72 | 1.76 / 1.23 / 0.89 | yes/yes/no/yes | 0.0-0.7; - | m, d, width |
| B10 m=K | 5.6 / - | 3.61 / 2.39 / 1.33 | 1.66 / 1.05 / 0.62 | no/yes/no/yes | 0.2-2.8; - | m, window |
| B10 m=168 | 0.0 / - | none / 5.79 / 4.44 | 3.30 / 2.59 / 1.98 | no/yes/no/yes | 0.0-0.1; - | m, window |

A's frontier also holds B3 at H 252 (6.8%), B4 at L 126 (6.0%), B7a (as B2 but refusing (i)), B7b at d 0.5 (2.1%; leads 2.36 and 1.33 within 504), and m = 168 versions of B3, B4 and B7b (0.1 to 0.9%).

**What the tables show.** Trade-offs only. The confidence (0 to 100) is that the trade-off holds on these synthetic paths.

1. **Budgeting for the looks.** B0 and B1 reach 69 to 71% and 47% with no edge by 1,000; the frontier stays at or under 6.8%. The price: 1.80 to 3.58 within 504 (corr. 0.5, m = 1), against a floor of 1.77. **90**
2. **A last look, or none.** B2 and B4 sit at 1.02 to 1.05 times the floor at their look, then stop; B5 keeps gaining, at 1.3 to 1.9 times. **85**
3. **m.** Moving m from K to 168 multiplies the lead needed by about 1.7 (B2: 1.85 to 3.14). It divides the worst no-edge rate by up to about 7 (6.2 to 0.9). **85**
4. **A lead floor.** B7b with d = 0.2 refuses case (i) and holds lag-1 AR in A's cell, for about 10% more lead (2.04 against 1.85); d = 0.5 needs 28% more. It does not hold at lag 21 (5.0 to 14.1%). **80**
5. **Near cash.** No Sharpe-lead design refuses it; a volatility band does, at no measured cost; a tested return lead also refuses (i), but costs F2 up to 30 points early. **75**
6. **Autocorrelation.** AR +0.1 multiplies every unfloored m = K design by 1.8 to 3.9, depending on the cell. Newey-West does not repair this at these sample sizes. **75**
7. **Confirmation (B10)** holds 5.6% at m = K at 1.35 times the floor, but at K 5 a 1.0-vs-0.7 edge passes by 1,000 in 1 to 3%. **75**
8. **Ordering, by 500 sessions.** B2, B5 and B7b pass a worse rule 0.14 to 0.55 times as often as a clone and a better rule 1.9 to 9.0 times; B4 (L 252) and B10 reach 0.76 and 0.80 on the worse rule; B0 0.56 to 0.81. A's summary gives 0.14 to 0.55 and 2.4 to 9 for all; these ranges are from its Table 3. Many rates rest on under 1% of paths. **70**
9. **The whole process.** Under F1 to F4, second changes are 0.2% of paths or fewer and cost $0.02 a year or less. B0 changes 4.6 to 15.3 times in five years, at $1.83 to $6.10 a year. **85**
10. **Speed.** Early movers (F2, B1 at corr. 0.9) catch more of a fading edge; slow designs adopt it after it has gone; speed also lets no-edge rules through. **70**
11. **Late rules.** m counted at each look holds near 5% as the registry grows; m fixed reaches 18 to 38%. A back-filled lucky pick passes F2 60%, F1 25%, F4 20%, F3 9%. **75**
12. **B9** as specified changes rules with no edge in 78 to 99.8% of paths in its worst cell. **90**

**No favourite.** Which design limb 4 becomes sets two things: how much risk of a false change the owner accepts, and how long a real edge must wait. That is the owner's own risk, so no favourite is offered (interview rule 12, `docs/interview/RULES.md`).

Numbers the owner would set, whichever design:

- **m: K, the count at the look, or 168.** B2 (H 504) at m = K has a worst rate of 6.2% and needs 1.85 within 504 sessions at corr. 0.5; at m = 168, 0.9% and 3.14. In a growing registry, F1 is at 25.0 to 38.2% with m fixed, 5.8 to 6.2% with the count at the look, and 1.3 to 2.0% at 168.
- **The last look H or single look L, and retirement.** B2 needs 2.65 at every horizon with H = 252 (corr. 0.5), and 3.48 within 252 and 1.85 within 504 with H = 504. B4 needs 2.59 at L = 252, 1.80 at L = 504. Retirement with back-filled scoring ends every change after 504; restarting at each change removes that cap for at most 0.2 points of error.
- **The mixture width (B5).** Width 0.5 needs 3.31 within 504 sessions (corr. 0.5); width 1.0 needs 2.53. The worst rates are 4.7% and 4.5%. Under AR +0.1, width 0.5 reaches 3.1% in B's cell and 12.8% in A's.
- **A minimum lead d.** None: case (i) passes in 100% of paths. d = 0.2 (B7b): 0%, at 2.04 against 1.85; d = 0.5: 2.36. A point-estimate floor (B7a) refuses (i) and changes nothing else.
- **A money or volatility condition against near-cash rules.** Without one, near cash passes in 82 to 92% (A's cell) and 26 to 77% (B's); a volatility band gives 0% at no measured cost; a tested 1-point return lead gives 0.7 to 4.7% and costs F2 early power.
- **Whether a late rule counts from its first scoring.** With m at the look, F1 is at 5.8% back-filled and 6.2% from first scoring; with m fixed, 38.2% from first scoring. Back-filled, a lucky pick passes F2 in 60%.

**Rows.** Findings about a bar not yet built are tier 3; BD-J is about today's coded bar. No row for: B0's climb to 68.6 / 70.5% by 1,000 (confirms SIM-A, SIM-D); B0 passing the 1.5-times rule in 68% (confirms SIM-E: on Sharpe it is a clone); B0 passing near cash at N = K+1 (confirms SIM-C; at N = 168 it refused every path); B0 passing a back-filled lucky pick in 80% (measures P1-B).

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| BD-A | 3 | Any Sharpe-lead limb 4 (B1 to B10; spec 21 "Decisions" 3) | No Sharpe-lead design refuses a near-cash rule while the rule in force is down; a lead floor does not touch its large lead. Corrects SIM2's SIM-C verdict that such a rule "can no longer pass". | simulated | A, B, R2 | None: not built. Tier 1 if it replaced limb 4. | 82 to 92% pass by 1,000 (A's cell), 26 to 77% (B's); a 0.5-to-2 volatility band gives 0%. | `bd/a/gaming.py`, `bd/b/run_gaming.py`, `bd/r2/run3.py 5` | new (spec 21, pull request 114, and spec 25's Q-bar, pull request 118, neither on main) | 85 |
| BD-B | 3 | Every variance-based design | A copy of the rule in force plus a tiny constant lead passes; only a lead floor or a tested return lead refuses it. Widens SIM2-D. | simulated | A, B, R2 | None: not built. | +1e-6 a day: 100% pass, median z 7.7 at 250; with a floor 0%. | `bd/a/gaming.py`, `bd/b/run_gaming.py` | new (as BD-A) | 90 |
| BD-C | 3 | Every design without a lead floor; B8 | Lag-1 autocorrelation of 0.1 raises every unfloored design; Newey-West does not repair it; whether a design holds depends on the cell. Widens SIM2-E. | simulated | A, B, reconciler | None: not built. | B2 4.8 to 13.8 (A's cell), 4.3 to 9.8 (B's); B5 3.0 to 11.7, 2.6 to 7.4; B8 on B5 20.8% on independent days. | `bd/a/run.py robust`, `bd/b/run_robust.py`, `bd/reconcile/check_ar.py` | new (as BD-A) | 75 |
| BD-D | 3 | B9 | A daily posterior threshold with no m holds no stated rate. | simulated | A, B | None: not built. | Worst by 1,000: 99.8 / 99.9% (0.95), 78.2 / 79.2% (0.99). | `bd/a/run.py null`, `bd/b/run_null.py main` | new (as BD-A) | 90 |
| BD-E | 3 | Any design, growing registry; spec 21's `m` | Whether 5% holds turns on which m, and on whether a late rule counts from its first scoring (a fresh error budget). Widens SIM2-B. | simulated | R2 | None: not built. | m fixed: F1 25.0 / 38.2%, F4 24.2 / 35.3% by 1,260; m at the look: 3.5 to 6.2%. | `bd/r2/run2.py` | new (as BD-A) | 80 |
| BD-F | 3 | B2, B3, B4, B7b (retirement) | With retirement and back-filled scoring no change happens after 504; a later edge is never adopted. | simulated | R2 | None: not built. | 1.2 vs 0.7 (K 5, corr. 0.5): F1 on the edge rule in 4.7% at 1,260; F2 (no last look) gains 6 to 42% in 2.0 vs 0.7. | `bd/r2/run1.py` | new (as BD-A) | 80 |
| BD-G | 3 | F1, F3, F4 | An edge that fades is mostly adopted after it has gone. | simulated | R2 | None: not built. | 98% of F1's passes late, realised +0.09; trailing case −0.82 to −1.07. | `bd/r2/run3.py 3` | new (as BD-A) | 70 |
| BD-H | 3 | Back-filled scoring (P1-B) | A rule picked on its back-filled sessions counts them as evidence. | simulated | R2 | None: not built; for today's bar this is P1-B. | Top of 200 at session 60: F2 60%, F1 25%, F4 20%, F3 8.8%. | `bd/r2/run3.py 6` | new (as BD-A; P1-B is in spec 25) | 75 |
| BD-I | 3 | Every design, lead floor included | A monthly pattern (AR at lag 21) breaks the independent-days variance. | simulated | R2 | None: not built. | Strength 0.5: 10.5 to 20.2% by 1,260; 0.3: 11.2 to 13.3%, F3 5.0%. | `bd/r2/run3.py 6` | new (as BD-A) | 75 |
| BD-J | 2 | `scripts/loop_decision.py:151-231`, after the first change | With no edge, today's bar keeps changing rule; SIM ran the first change only. | simulated | R2 | Daily loop (ADR-0030); no change before about March 2027 (P1-B). | 4.6 to 15.3 changes per path in 1,260 (N = K+1), $1.83 to $6.10 a year; growing registry 50.5 to 86.2%, 64.4% at N = 168. Upper bounds, as SIM-A. | `bd/r2/run1.py`, `run2.py` | new (spec 25, pull request 118, pins SIM-A to SIM-F on the first change; the change is its Q-bar) | 80 |
| BD-K | 3 | Every design near 5% | Spec 21's edges (0.13 to 0.67) are out of reach within five years, except the top at corr. 0.9. Widens SIM2-F. | simulated | A, B | None: not built. | Within 1,260, m = 1: 1.33 to 3.58 (corr. 0.5), 0.62 to 1.65 (0.9). | `bd/a/run.py sweep`, `bd/b/run_sweep.py` | new (as BD-A) | 85 |
| BD-L | 3 | B2, B3, B4 | The Memmel z runs heavy at small n, so these overshoot 5% while the boundary is exact. | simulated | A, B | None: not built. | 6.0 to 6.8% (A), 6.3 to 6.5% (B); boundary 0.0501. | `bd/a/bounds.py`, `bd/b/size_check.py` | new (as BD-A) | 80 |

The rows add 12 to the file: 1 at tier 2 (BD-J) and 11 at tier 3.

**What this cannot tell.**

- **Round 1 is first change only, with constant Sharpes.** Round 2 adds the whole process under one set of readings (the old rule rejoins, limb 5 stays against the day-one shadow, ties go to the largest statistic) and one fading shape.
- **A Gaussian base** with one correlation structure, plus five return kinds in one or two cells.
- **No forward-file data:** which cells matter is still open.
- **Cuts.** Robustness ran 1,000 paths, gaming 200 and round 2 1,000 (±1.4 points). The lead sweep has 13 points, interpolated linearly.
- **The 6.2% worst cell** comes from the Memmel z at small n, not from the boundary.
- **Not built:** B6, B11, a fixed-b Newey-West and a t-based cutoff. B10's retry rule, B9's lack of m and B5's plug-in variance are plain readings.
- **Round 2's attacks** are those tried, not all; its pool of 200, band, 1-point lead, lag-21 strengths and flat cost were picked for the run.

**Rerun.** The proofs will live at `docs/experiments/analysis-engine-audit-2026-12-08/proofs/bd/a/`, `bd/b/`, `bd/r2/` and `bd/reconcile/`. Run each from its folder with `PYTHONPATH` set to the repo root. Times are wall times on a shared 4-core machine.

- `bd/a/` (at most 2 processes): `python bounds.py` (about 3 min), `run.py null 2` (779 s), `run.py power 2` (684 s), `run.py sweep 1` (812 s), `run.py robust 1` (357 s), `gaming.py` (about 1 min), `check.py` (236 s), `msprt_size.py` (about 3 min); `floor.py`, `repro.py`, `tables.py`, `frontier.py` under 1 s.
- `bd/b/` (one process): `python3 size_check.py` (70 s), `checks.py` (10 s), `run_null.py repro` (195 s), `run_null.py main` (about 11 min), `run_sweep.py` (about 8 min), `run_power.py` (9 min), `run_gaming.py` (20 s), `run_robust.py` (105 s), `size_check2.py` (70 s), then `merge.py`.
- `bd/r2/`: `python check.py` (35 s), `check_slow.py` and `check_b0.py` (about 1 min each), `run1.py` (476 s), `run2.py a` and `b` (517 s, 435 s), `run3.py 3`, `5`, `6` (81 s, 182 s, 166 s), `tables.py`.
- `bd/reconcile/` has no README: `python compile.py` writes `pairs.csv`; `check_b8.py`, `check_iii.py`, `check_ar.py`, `t4lead.py`, `scratch_floor.py` and `scratch_obf.py` are the checks. Run times were not recorded.

**Sources.** Tags: [P] read in the paper; [S] a secondary source; [M] from memory, not verified; [D] derived from a cited formula.

- Bailey and López de Prado (2014), "The Deflated Sharpe Ratio", J. Portfolio Management 40(5):94-107 [P].
- Jobson and Korkie (1981), J. Finance 36:889-908; Memmel (2003), Finance Letters 1:21-23. Not read; the variance is [D] from Ledoit and Wolf (2008), J. Empirical Finance 15(5):850-859 [P].
- Lo (2002), "The Statistics of Sharpe Ratios", Financial Analysts Journal 58(4):36-52 [P].
- Lan and DeMets (1983), Biometrika 70:659-663 [S]; O'Brien and Fleming (1979), Biometrics 35:549-556 [M]; Pocock (1977), Biometrika 64(2):191-199 [S].
- Robbins (1970), Ann. Math. Statist. 41(5):1397-1409 [M]; Johari, Pekelis and Walsh, "Always Valid Inference", arXiv:1512.04922 [P]. The closed form is [D].
- Ramdas, Grünwald, Vovk and Shafer, arXiv:2210.01948 [S]: Ville's bound.
- Newey and West (1987), Econometrica 55(3):703-708 [S].
- Bonferroni correction [S].
- No published use of group-sequential or always-valid tests for switching between live trading rules was found.

<!-- end BD -->

## Against the plan

Assuming every open chunk is built as written:

- **No open chunk removes any of the 67 findings.** 37 are new. 30 are known: already written down as a chosen default, an accepted limit or an open owner question. 5 of those 30 are known only in part.
- Of the six tier 1 rows, three are new (S1-H, S3-A, S5-C) and three are known or known in part (S4-A, S5-A, S6-A).
- **No open chunk removes any of the 54 P findings either.** 30 are new, 2 known, 21 known in part, and 1 is covered by planned work (P4-J, by chunk 10.3). 1 is widened by planned work (P2-A, by 19.3).
- Of the six P tier 1 rows, three are new (P1-A, P4-A, P5-A) and three are known in part (P1-B, P1-C, P2-A). In each known-in-part case the plan writes down the behaviour but not the effect on the bar.
- Chunk 20.4 (the paper run moves to 01:15 UTC and counts orders by the ET date) ends the after-midnight path of S5-C and of P4-G. It leaves the holiday path of S5-C and the lag of S1-H as they are.
- **No open chunk on main removes any of the 6 X rows.** 5 are new (X-B to X-F) and 1 is known in part (X-A: the specs say the simulator clips a buy to its cash, which it does not do for crypto). None is tier 1.
- **No open chunk on main removes any of the 17 U rows.** 15 are new, 1 is known (U3-A: an open owner question in `plan/AUDIT.md`) and 1 known in part (U3-B). None is tier 1. The open plots (pull requests 116 and 118) were written before these rows and were not searched for them.

Open plots (not on main, so not counted above). Since this list was written, the rows have been plotted in three open pull requests. Pull request 116 holds spec 24, which takes the S rows: 42 of the 67 have a chunk. Pull request 118 holds specs 25 and 26, which take every P, SIM, X, PL, CR and TW row and the MU section in their "Finding to chunk" tables. Spec 25 has P1, P2, P4, SIM-A to SIM-F, X-B, X-E and X-F; spec 26 has P3, P5, X-A, X-C, X-D, PL-A to PL-C, CR-A to CR-F, TW-1 to TW-6 and MU. Not every row gets a fix there: P2-D and P4-O stay known with no chunk, P4-J stays with chunk 10.3, TW-4 is left to spec 24's "Later", several rows get only a pin or a measurement, and the change waits on an owner question (P1-B, P1-C, P1-F, P4-A, P4-D, SIM-A to SIM-D). Pull request 114 holds specs 21 to 23 (the paired challenger test, a turnover dial, idle cash in a T-bill fund). They name no row of this file; spec 21 measures a paired test beside the bar, which bears on SIM-B and SIM-C, and changes no line of the decision step. The SIM2 rows are about spec 21 itself and spec 24's S3-A options; no spec has a chunk for them yet.

Planned work that would widen a finding:

| Planned work | Finding | How |
|---|---|---|
| Pull request 109, chunk 19.3 | S3-A, S3-F, P2-A | It adds generated neighbours of the leading rule to the forward file. Near-identical rules shrink the spread of Sharpes, the case in which the luck test stops deflating. Neighbours of the rule in force lift a real challenger's pass rate (P2-A: 0.19 to 0.68 at Sharpe 6 with six near-copies); near-copies of the challenger itself lower its DSR. |
| Pull request 109, chunk 19.2 | S4-A | It adds a `regimes` key. The key list is shared by all strategy types, so the key is accepted and ignored on the other types. |
| Pull request 109, chunk 19.1 | S4-D | It writes registry lines under one run name. A rerun with a changed end or costs still counts once. |
| Chunk 14.6 | S2-I | It puts the whole-run-net after-tax figure on the forward table. |

Built work whose claim a finding narrows:

| Claim | Finding |
|---|---|
| `plan/ARCHIVE.md` 13.5: the 3% daily loss stop is proven on the real limits file | S5-A: proven in the simulator; the paper path measures the whole account. |
| `plan/ARCHIVE.md` 18.1: every evaluation is counted | S4-D: reruns that change only the end, capital or costs count once. |
| `plan/ARCHIVE.md` 18.6: CI fails result files that end inside the holdout | S4-B: a file that starts inside and ends after is missed. |
| `plan/bearings.md`: the stop flag reads "not stopped" only when it is absent | S2-C: a broken symlink also reads "not stopped". |
| `.claude/skills/daily-loop/SKILL.md`, the step on generated rules: "Its forward days count from the first daily simulation that scored it" | P1-B: every rule's forward days count from 2026-12-03. |
| `docs/specs/loop-log.md` "Evidence bar": "Not known is never a pass" | P1-F: a null `fragile` mark passes the limb. |
| `docs/specs/quantconnect-crosscheck.md` "The gap limits": "A gap equal to the limit passes" | P5-G: a float comparison blocks many such gaps. |
| `docs/specs/loop-log.md` "Bad input": a forward file with 0 days is valid | P2-F: the scorecard crashes on it. |

## How many defects are left

Capture-recapture on each pair of reviewers. Findings are counted before merging rows, so the numbers differ slightly from the row counts above.

| Slice | First reviewer | Second reviewer | Found by both | Distinct found | Estimated total | Estimated left |
|---|---|---|---|---|---|---|
| S1 (three reviewers) | 3, 3, 5 | | 3 pairs | 8 | 8 to 15 | 0 to 7 |
| S2 | 7 | 7 | 4 | 10 | 12 | 2 |
| S3 | 7 | 4 | 4 | 7 | 7 | 0 |
| S4 | 12 | 9 | 7 | 14 | 15 | 1 |
| S5 | 8 | 6 | 4 | 10 | 12 | 2 |
| S6 | 16 | 6 | 5 | 17 | 19 | 2 |
| P1 | 11 (Sonnet) | 9 (Opus) | 4 | 16 | 25 | 9 |
| P2 | 8 | 6 | 5 | 9 | 10 | 1 |
| P3 | 11 | 11 | 9 | 13 | 13 | 0 |
| P4 | 14 | 14 | 8 | 20 | 25 | 5 |
| P5 | 11 | 10 | 8 | 13 | 14 | 1 |

For the P slices "found" includes findings that repeat an S row, so the distinct counts are higher than the new rows. P1, the loop's decision path, has the lowest overlap and the most left: about 9.

Confidence 35. The method assumes the reviewers miss things independently. They were given the same list of things to look for, so they share blind spots, and the true number left is likely higher than the table says.

The planted-defect test (PL) bears on this table only in part. Both model families found 16 of 16 single-line defects that contradict a docstring or a spec line, so the estimates above are not low because simple contradictions are missed. It says nothing about defects that sit between two files or in a gap in a spec, where most of the night's real findings are (P1-B, P2-A, SIM-C). There the shared blind spots stand: the clean room (CR) found one contradiction between code and spec (CR-A) and five spec gaps that no S or P row names (S2-E, S2-F and S1-E touch the same lines for other reasons), and the simulations measured the bar's error rates, which no reviewer did.

The X rows point the same way: reviewers of a planted copy, reading for other things, found 6 more real defects that the 22 earlier reviewers had missed, so the estimates above of what is left were not too high.

The re-test (RF) points the other way for the rows already written: 16 of 16 tier 1 rows survived an attempt to refute them. 10 of the 16 were narrowed, and the two wrong statements found were inside rows: S1-H's example (a month-end figure for a rule that has no month-end step) and P2-A's "never". The U slices, read for the first time, gave 17 new rows and 18 repeats of existing ones out of 37 candidates; none is tier 1.

The mutation test (MU) measures the other side, how much a wrong change would slip past the tests: 202 of 791 sampled one-line changes (26%) passed the suite, 156 of them real gaps by the runner's reading (20%). So the suite alone would miss about one wrong change in five, in the evidence bar, the stops and the simulator alike, and a fix that lands with only its own new test can move a number elsewhere unseen. The PL result (the suite caught 13 of 16 plants) was the kinder sample. A 74% kill rate says nothing about how many defects the code holds today; it says how many the tests would catch.

## Not checked

- In `scripts/`: the `.mjs` scripts, `scripts/pr/resolve.mjs` included, were read but not run. (`loop_generate.py`, `loop_archive.py` and `engine/generator.py` are now read: U4, U5.)
- The paper run against the real exchange calendar and IEX feed, the contents of the `paper-config` branch, and the daily simulation with its secrets missing (P3-E).
- Drawdown and cost figures on the scorecard; `backtest_figure` on real grid output.
- The 106 merged pull requests that had no review.
- The option fee rates in `config/options.yaml` against Alpaca's schedule, and the 0025 fit on real option bars. (The option paths inside `broker.py` are now read: U2.)
- The real Alpaca library: request building, paging, and whether its client reads an address from the environment. It is not installed here.
- The real exchange calendar (early closes, holidays). Only the fallback clock ran.
- Whether the real data files have a missing month (S1-E).
- What the AI trader is shown when it decides, and where its free-text reason is displayed or fed to a model.
- The size of S1-F, S1-H, S3-A and S3-B on real runs. Each needs a rerun, or paper fills.
- A clean-room rebuild of one backtest, and planted-defect recall. Both are now done in part (CR, PL). The parts of the simulator the clean room did not cover (`run_multi`, crypto, whole shares, the cash rate, options, RegimeFilter, Safety, the doubled-cost run) have since been read by script (U), not rebuilt. Still not checked: recall for defects that span two files or sit in a spec gap.
- The evidence bar after a first change, with costs and fragile marks, with a registry that grows during the run, and with Sharpes that change over time (SIM, "What this does and does not show").
- The mutation test sampled 791 of 3,203 points, so most lines were not mutated; `engine/tax.py`, `engine/stop.py` and `scripts/loop_scorecard.py` killed every mutant tried and `engine/ledger.py` killed 29 of 30 (its one survivor is harmless by the runner's reading), which is a sample, not a proof. The 82 tests that fail in a copy and six slow grid tests did not run against the mutants (MU, "Limits"); the six were rerun here for the survivors of the MU rows. Modules outside the 20 (for example `engine/fetch.py`, `engine/options.py`, `engine/generator.py`, the dashboard builder) were not mutated. The planted-copy reviewers' extra findings are now checked (X), apart from how often a daily crypto open gaps 0.5% (X-A) and the S1-H lag on real bars or a month-end rule.
- In the SIM2 section: a second change (the spec's "next comparison uses the new incumbent"), costs, the fragile limb, Sharpes that change over time and a registry that grows; spec 21's own measurement on its 8 real candidates and block-shuffled data, which needs the tuning window; the bootstrap; and the forward file's real correlations, on which the smallest detectable lead depends. Which `m` the loop would pass is not known, and every SIM2 answer turns on it.
- In the U slices, from the reviewers' own lists: whether Alpaca's daily crypto bar really ends at 00:00 UTC (if later, the crypto `known_at` is early); whether fetched opens are on the same price adjustment as paper fills, beyond P3-B; QuantConnect's own statistics; the real start dates of the SPY and QQQ files (U4-A); GitHub's real `base.sha` behaviour (U5-F); Safety with deposits or withdrawals; a missing weekend bar inside a crypto series; two `loop_generate` runs at once, a crash while it writes, and NaN metrics in its registry lines; whether `PAPER_RUN_ACTIVE` is set today; the AI-trader replay and the equity baselines beyond their dates.
- In the SIM re-test (RF): SIM-B's power sweep and its Sharpe 5 figure, fat tails, and changes after the first.
- In the TW section: what the analyst marked "unverified" (the PC scheduled task, whether it pulls `main` first, the charter's signing date), its chances and damage ranks, which are judgment, and 8 of its code citations only (3 were off and are fixed). The chunk numbers of specs 25 and 26 were read in the open plot's worktree, not on main, and may move before it lands.

## Cost

| Slice | Reviewer | Tokens | Tool calls | Minutes |
|---|---|---|---|---|
| S1 | Haiku | 151,661 | 16 | 3.8 |
| S1 | Sonnet | 127,618 | 18 | 3.3 |
| S1 | Opus | 131,165 | 21 | 3.5 |
| S2 | Sonnet | 110,611 | 11 | 2.0 |
| S2 | Opus | 124,967 | 14 | 3.0 |
| S3 | Sonnet | 112,103 | 13 | 1.8 |
| S3 | Opus | 128,976 | 20 | 3.9 |
| S4 | Sonnet | 131,411 | 21 | 2.9 |
| S4 | Opus | 151,286 | 25 | 4.1 |
| S5 | Sonnet | 130,141 | 16 | 2.5 |
| S5 | Opus | 143,668 | 28 | 3.9 |
| S6 | Sonnet | 137,702 | 19 | 3.3 |
| S6 | Opus | 162,335 | 31 | 4.2 |
| Plan check | Sonnet | 239,523 | 46 | 4.0 |
| P1 | Sonnet | 206,436 | not logged | not logged |
| P1 | Opus | 207,064 | not logged | not logged |
| P2 | Sonnet | 155,852 | not logged | not logged |
| P2 | Opus | 183,188 | not logged | not logged |
| P3 | Sonnet | 219,996 | not logged | not logged |
| P3 | Opus | 232,039 | not logged | not logged |
| P4 | Sonnet | 222,506 | not logged | not logged |
| P4 | Opus | 209,802 | not logged | not logged |
| P5 | Sonnet | 233,348 | not logged | not logged |
| P5 | Opus | 237,933 | not logged | not logged |
| Scripts findings merge | merge agent | 138,669 | not logged | not logged |
| CR clean room | Opus | 223,281 | not logged | not logged |
| SIM simulation | Opus | 219,021 | not logged | not logged |
| SIM simulation | Sonnet | 187,352 | not logged | not logged |
| PL planter | Sonnet | 228,243 | not logged | not logged |
| PL slice A | Sonnet | 178,106 | not logged | not logged |
| PL slice A | Opus | 178,495 | not logged | not logged |
| PL slice B | Sonnet | 206,087 | not logged | not logged |
| PL slice B | Opus | 221,646 | not logged | not logged |
| PL slice C | Sonnet | 209,597 | not logged | not logged |
| PL slice C | Opus | 248,125 | not logged | not logged |
| PL slice D | Sonnet | 215,683 | not logged | not logged |
| PL slice D | Opus | 187,896 | not logged | not logged |
| X extra-finding check | verifier | 235,700 | not logged | not logged |
| TW loop ranking and pre-mortem | analyst | 239,797 | not logged | not logged |
| SIM, CR and PL section writer | writer | 81,493 | not logged | not logged |
| X, TW and MU section writer | writer | 272,033 | not logged | not logged |
| Mutation test | runner | 197,638 | not logged | about 110 minutes of agent time, 57 of them running mutants |
| SIM2 paired-test simulation | runner | 295,471 | not logged | not logged |
| MU and SIM2 section writer (this section's writer) | writer | see pull request body | not logged | not logged |
| Total | 43 agents | 8,055,664 and the cell marked "see" | 299 (S slices and plan check only) | |

The P slices cost 2,108,164 tokens. The SIM, CR and PL work and the scripts merge cost 2,642,201, of which 1,645,635 for the eight planted-copy reviewers. The X check, the TW ranking and the SIM, CR and PL section writer cost 556,990 more, and the X, TW and MU section writer, the mutation test and the paired-test simulation 765,142 more. The total leaves out the writer of the MU and SIM2 sections (see the pull request body) and the sessions that ran the agents and wrote this file.

Plotting (not audit). The specs that plot these rows (24, then 25 and 26) were drafted by agents of their own. They are not part of the audit and not in the total above.

| Plot | Agent | Tokens |
|---|---|---|
| First plot (spec 24) | drafts | 511,502 |
| First plot (spec 24) | assembler | 284,734 |
| Second plot (specs 25 and 26) | drafts | 205,348 + 218,231 + 166,070 + 210,120 = 799,769 |
| Second plot (specs 25 and 26) | assembler | 317,925 |
| Plot cross-check | checker | 332,033 |
| Plot fix pass | fixer | 158,992 |
| Total | | 2,404,955 (first plot 796,236; second 1,117,694; cross-check and fix pass 491,025) |

Third pass (2026-12-08, after the first three). Subagent tokens, as reported to the writer of this update by the session that ran them. The RF and U rows are the work in this file's RF and U sections; the others are listed so the night's cost is in one place.

| Work | Agents | Tokens |
|---|---|---|
| Scout for the design search | 1 | 281,905 |
| Comment writers | 6 | 1,489,369 |
| Design search, implementer B | 1 | 220,199 |
| Design search, implementer A | 1 | 331,986 |
| Tier 1 re-test reviewers (RF) | 12 | 1,162,802 |
| Comment checkers | 6 | 1,458,434 |
| Reviewers of unchecked code (U) | 10 | 1,576,656 |
| Re-test of the four SIM rows (RF) | 1 | 128,275 |
| Design search, reconciler | 1 | 217,865 |
| Writer of the RF and U update | 1 | 339,068 |
| Design search, round 2 | 1 | 243,586 |
| Writer of the BD section | 1 | 356,638 |
| Total | 42 | 7,806,783 (RF and U: 2,867,733; the design search with its scout, reconciler and writer: 1,652,179) |

Not counted: the session that ran the agents, staged the proofs and spliced the sections.

Fourth pass (2026-12-08, after the third). The mutation run itself used processor time only.

| Work | Agents | Tokens |
|---|---|---|
| Readers of the 502 new survivors (Sonnet, one list each) | 4 | 626,839 (140,656; 187,627; 154,974; 143,582) |
| Second reader of the 27 highest ratings (Sonnet) | 1 | 174,358 |
| Plot of the third pass's rows, spec 27 (Opus; pull request 122) | 1 | 257,346 |
| Total | 6 | 1,058,543 |

Not counted: the session that ran the agents and wrote the section. The comparison with an outside skill pack the same day (693,206 tokens) is costed in its own file.

## What would show this is right

- Each confirmed row names a script anyone can rerun with `run_all.sh`.
- A fix for a row should arrive with a test in `tests/` that fails before it and passes after, in CI.
- S5-A, S5-C and S1-H can be checked against the broker: the account's order list, and the paper rescale date against the forward simulation's, once fills exist.
- S3-A can be checked on the loop's own files: the spread of Sharpes the evidence bar used on each day it ran.
- P4-A can be checked on the paper account's order list: small orders on most days, a sell after each up day and a buy after each down day.
- P1-A and P1-C can be checked on the `paper-config` branch: every commit that changes `paper_rules.yaml` should have a decision line with `changed` the same day.
- P2-A can be checked by rerunning the day's DSR with the challenger left out of the spread.
- SIM-A to SIM-F: the two checks of the fast copies against the real `evidence()` run in `run_all.sh`; the tables rerun with the commands in the SIM section. A third, independent simulation of the same code should land within a few points of both runs; here they agree within 5 points except where their correlation set-ups differ. On the loop's own files, from about March 2027: how often a change passes, and against what lead over the rule in force.
- CR: `cleanroom/compare.py fixed` with the four switches should print 28 matches, and `compare.py frozen` 15 differences. Once `docs/specs/sim-broker.md` says what the engine does, the CR-A spec reading and the engine should agree.
- PL-A to PL-C: each proposed test should fail with the planted line and pass on `main`.
- MU-A to MU-Z: each test named in a row's Defect column should fail under its mutant and pass on `main`. Rerunning the mutation test after spec 26's 26.22 (or `--only` the modules touched) should kill those mutants and raise the kill rate of their modules. MU-P to MU-Z were rerun after spec 28 on 2026-12-09 (`docs/experiments/analysis-mutation-rerun-spec28-2026-12-09.md`): the kill rate rose in all eight modules and every named mutant is killed except the equivalent ones of decision 4 and the lines 28.1 and 28.2 said not to chase.
- SIM2-A to SIM2-G: `sim-paired/check.py` and `degenerate.py` run in `run_all.sh`; the tables rerun with `proofs/sim-paired/README.md`, and V0 should again equal the SIM tables exactly. Once spec 21 is built, its own measurement should show the same climb with repeated looks (SIM2-A) and the same dependence on `m` (SIM2-B).
- X-A to X-F and the two new measurements of S1-H and S5-C: the proofs in `proofs/x/` run in `run_all.sh`. S1-H's 29% of Fridays can be checked on the paper account once fills exist: its rescale dates against the forward simulation's.
- RF and U: each script in `proofs/refute/` and `proofs/unchecked/` reruns from the repo root and prints the figure quoted in its row. `refute/SIM/sim3.py` takes a cell name, a path count, a look step and a seed.
- BD: the scripts under `proofs/bd/` rerun with the commands in the BD section's Rerun list, and `proofs/bd/reconcile/` pairs the two implementers' figures again. B0 and B1 should again equal the SIM and SIM2 tables exactly. If a design is ever chosen and built, its own measurement should land within the noise of the BD tables.

## Questions this raises for the owner

Not decided here. Limits and anything in `CHARTER.md` s9 are the owner's.

1. S5-A: should the paper loss stops and caps be measured on the $2,000 slice? Today no paper stop can fire.
2. S2-F: is the daily loss stop a share of the day's starting equity or of current equity?
3. S2-H: should the risk-per-trade limit apply in simulation, where orders carry no stop price?
4. S4-C: should the "holdout used once" rule be enforced in code before the holdout is opened?
5. S6-A: should the `--now` flag be removed from the AI decision script, or is there a use for it?
6. P4-A: is ADR-0024's $2,000 a fixed size traded every day (gains taken out, losses topped up from the account), or a starting stake that grows and shrinks with the strategy, as the simulator assumes? The pre-mortem (TW, rank 2) adds a third option: reset or close out the paper account so it holds only $2,000. It is decided with question 14 so that spec 24's 24.8 does not refuse buys after a loss. Spec 25's 25.11 waits on this answer. No favourite here: it is about the owner's money (interview rules, rule 12).
7. P4-D: should a pull request that changes `CHARTER.md`, `config/limits.yaml`, an ADR, a workflow, or deletes `config/STOP` be held for you, as ADR-0033 chose for plot files only? The pre-mortem (TW, rank 3) gives three options: `plot` only, as today; also `CHARTER.md`, `config/limits.yaml`, ADRs, workflows and `config/STOP`; or those plus `engine/governor.py`, `engine/overfit.py` and `scripts/loop_decision.py`. Its favourite is the third, because those files set what counts as evidence. Spec 25's 25.22 waits on this answer.
8. P1-F: should a rule whose fragile mark is not known (null) pass the "not fragile" limb of ADR-0036's evidence bar? The pre-mortem's favourite (TW, rank 1) is no: a null fails. Spec 25's 25.14 waits on this answer.
9. P1-C: may a decision whose rule before does not match the last decision's rule after (a break in the chain) be logged without the bar?
10. SIM-A to SIM-D: ADR-0036's "What would change this" names "the bar blocking every challenger for a long time" and "a cheaper test with the same false-pass rate". The simulations show the bar as coded passing no-edge changes in up to about half of the paths within 500 sessions, and at today's N passing no real edge within a year. Do you want ADR-0036 looked at again now, or after the paired-test numbers of spec 21 (open plot, not on main)? The pre-mortem (TW, rank 1) lists four options: keep ADR-0036 and accept that the rule will not change within a year; answer S3-A with option (a) or (b), an even harder bar; answer S3-A with option (c), where the challenger is left out of the spread and the limb fails closed on alike rules; or replace limb 4, by a new ADR, with a paired test once spec 21's 21.4 reports. No favourite is offered (interview rule 12). Spec 25 calls this question Q-bar. The paired-test simulation (SIM2) measured the last option: it fixes SIM-C (the test is on the lead) but not SIM-D (at m=1, 5% of no-edge paths pass by session 60 and 24% by 500, still rising), and SIM-A depends on which `m` the loop passes (23 to 40% by 500 at m=K, 0.2 to 8.7% at m=168; SIM2-B). It also measured option (c): it never passes with one challenger or highly correlated rules, but with 5 or 20 unlike challengers luck rises (58% of no-edge paths by 500 at Sharpe 0.7, against 21% today). That is a cost of option (c) the pre-mortem did not name.
11. SIM-C: once a first change has been made, should a challenger be compared with the rule it would replace rather than with the day-one shadow?
12. P1-B: should a rule's forward sessions count from the first daily simulation that scored it, rather than from 2026-12-03 for every rule? Today a rule added late meets the 60-session limb at once. The pre-mortem's favourite (TW, rank 1) is yes. Spec 25 calls this question Q-count; its 25.8 waits on the answer.
13. Charter s6: what does the review about three months after signing (about March 2027) judge? Options from the pre-mortem (TW, rank 1): as written, where "nothing passed" leads to a re-scope; the bar's power and the plumbing, not a forward pass; or a later date. By design no rule can pass the bar before about March 2027, so the first option judges a pass that cannot yet happen; the second judges no forward result; the third waits for one. No favourite is offered (interview rule 12).
14. ADR-0046 (paper limits measure the $2,000 slice; open plot, pull request 116): accept as written, accept with a different peak or tolerance, or reject? Spec 24's 24.8 waits on it, and it goes with question 6. No favourite here: it sets a limit (interview rules, rule 12).
15. How much of the AI allowance (charter s3, ADR-0009) goes to independent checks of the code? Options from the pre-mortem (TW, rank 3): nothing beyond `pr-review`; a monthly sliced audit with planted defects (this night's audit used about 5.4 million subagent tokens by the analyst's count, 8.1 million by the Cost section's); or a second reviewer model on every pull request that touches `engine/` or `scripts/loop_*`. No favourite here: it spends the owner's money (interview rules, rule 12).
16. BD: if limb 4 is changed at all (question 10), which numbers does it carry? The BD section measures each: `m` (the challengers in the file, the count at each look, or 168); a last look H or a single look L, and whether a challenger not passed by then is retired; the mixture width; a minimum lead `d`; a volatility band or a tested return lead against near-cash rules; and whether a late rule's sessions count from its first scoring (question 12). No favourite here: each sets how much risk of a false change is accepted and how long a real edge waits (interview rules, rule 12). Nothing is plotted for it.
