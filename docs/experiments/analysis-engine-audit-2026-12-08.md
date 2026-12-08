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

## Tiers

| Tier | Meaning | Rows |
|---|---|---|
| 1 | Reaches a run that happens today, and can change what is traded, what is counted as evidence, or whether a limit fires | 12 (6 S, 6 P) |
| 2 | Reaches a result or a run today; the effect is small, rare, conservative, or not yet measured | 48 (23 S, 25 P) |
| 3 | Real, but no caller reaches it today | 36 (23 S, 13 P) |
| 4 | No effect on a result | 25 (15 S, 10 P) |
| | All rows | 121 (67 S, 54 P) |

## Tier 1 at a glance

| Id | In one line |
|---|---|
| S5-A | The paper loss stops and position caps are worked out on the $100,000 account while the strategy trades a $2,000 slice, so none of them can fire. |
| S5-C | A second paper run after 00:00 UTC, or the scheduled run on a weekday market holiday, sends the same order again. |
| S4-A | A rule file with a key its strategy does not read is accepted and trades the default rule. |
| S3-A | The luck test stops counting the number of rules tried when the compared rules have nearly the same returns. |
| S1-H | The paper account acts on a week-end or month-end one session after the simulator does. |
| S6-A | An AI trader decision can be written after its session with an earlier time stamp. |
| P4-A | The paper run trades a fixed $2,000 every day: gains are sold off and losses topped up, which is not the strategy the simulator scores. |
| P1-A | A second loop run on the same day can change the paper rules with no evidence bar and no decision line. |
| P1-C | A change the bar refused trades the next day, logged as "kept", if the rule is not put back by hand. |
| P1-B | Every forward rule's sessions count from 2026-12-03, so a rule added late meets the 60-session limb at once. |
| P2-A | The challenger's own Sharpe sets most of the spread it is deflated against, so a real edge can never pass the luck limb and near-copies can. |
| P5-A | The check-in dashboard collapses rules that differ in vol target, tsmom or regime into one row and label. |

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

## Findings

One row per finding. Proof paths are under `analysis-engine-audit-2026-12-08/proofs/`. "S" is Sonnet, "O" is Opus, "H" is Haiku. Within each slice rows go by tier, then confidence. The P slices quote places in the plan by file and heading.

### S1 simulator core (`backtest.py`, `strategies.py`, `metrics.py`, `data.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S1-H | 1 | `scripts/daily_paper_run.py:59-69` against `engine/backtest.py:67-70` | The simulator marks Friday's close as a week-end because it knows the next session. The paper run on Friday evening does not: its flag turns on only when the calendar week has changed. Same for month-ends. | confirmed | H, writer, S (P4) | The rule in force rescales weekly. | Each weekly rescale reaches the paper account one session late. On 2026-11-30 the paper target was 0% where the simulator's was 100%, for one session. | `h_paper_flag_lag.py`, `pilot-haiku/final_bar_flag.py`, `p4-sonnet/t7.py` | new (`docs/specs/grid.md:17` records the two bases, not the lag; chunk 20.4 moves the run past midnight and keeps the flags' answers as they are) | 85 |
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
| S3-A | 1 | `engine/overfit.py:60-76` | When the trial Sharpes have no spread, the expected best Sharpe is 0 and the Deflated Sharpe becomes the plain probabilistic Sharpe, whatever the number of trials. The docstring says it returns nothing in that case. | confirmed | O | `scripts/loop_decision.py:200-202` (the evidence bar's luck limb), `scripts/loop_scorecard.py:789`. | With near-identical forward rules the bar can pass on an undeflated number: 0.79 against 0.008 in the proof at 1,000 trials. Size on real loop data not known. | `s3-opus/dsr_var0.py`, `p1-opus/t3_dsr.py`, `p2-sonnet/t3.py` | new | 85 |
| S3-F | 2 | `scripts/loop_decision.py:197-203` | The number of trials comes from the registry, but the spread of Sharpes comes from the few rules in the forward file, which move together. With alike rules the spread is understated and the Deflated Sharpe too high; with one unlike rule it is overstated and too low (P2-A). | confirmed | S, O (P1, P2) | Same callers as S3-A. | Either way, by a lot: with alike rules DSR 0.991 at N 10 and 0.980 at N 3,000; four unlike rules added take it to 0.000. | `p1-opus/t3_dsr.py`, `p2-sonnet/t3.py`, `p2-opus/t_dsr_mono.py` | known: `docs/specs/loop-log.md` "Overfitting in the scorecard" (the bias is not stated) | 80 |
| S3-B | 2 | `engine/montecarlo.py:62-77`; `engine/metrics.py:184` | The block bootstrap never wraps, so the first and last 20 days of a window are drawn about 1/20 as often as the middle. | confirmed | S, O | The grid's Monte Carlo column and the loss-basket intervals (`engine/grid.py:389`, `:404`). | A rule whose edge sits in the first or last month reads as weak: beat rate 0.06 at the edge against 0.68 in the middle for the same returns. | `s3-opus/mc2.py`, `s3-sonnet/a.py` | new | 90 |
| S3-C | 2 | `engine/montecarlo.py:16-19`, `:78-84` | The Monte Carlo "gate pass rate" tests two limbs. The gate has three (ADR-0035). Documented. | plausible | S, O | The dashboard column. | Overstates robustness for a rule that fails the third limb. | none | known: `docs/specs/grid.md:9` | 75 |
| S3-D | 2 | `engine/grid.py:397-399` | The "fragile" mark tests only total return at 2x costs. A rule that breaks the drop limb at 2x is not marked. The grid has no 4x run. Documented. | plausible | S, O | Every grid result. | Not known. | none | known: `plan/AUDIT.md` rows 14.3, 14.4 | 70 |
| S3-E | 2 | `engine/regime.py:28-35`, `:46` | A day's regime tag includes that day's own move. A crash day labels itself "down-volatile", so the post-mortem's regime on worst days is circular. No future data is used. | confirmed | S | `scripts/loop_postmortem.py:44`. | Worst-day labels lean to "down-volatile". | `s3-sonnet/b.py` | new (chunk 19.2 lags the tag for its own strategy only) | 85 |
| S3-G | 4 | `engine/grid.py:159-164` | The spec loader accepts Monte Carlo settings the replay refuses; the grid then stops mid-run. | confirmed | S, O | Grid specs. | No wrong number. | `s3-opus/misc.py` | new | 90 |

### S4 registry and holdout (`trials.py`, `holdout.py`, `loop_log.py`, `paper_rules.py`, `idea.py`, `provenance.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S4-A | 1 | `engine/paper_rules.py:42`, `:49-76` | A key the chosen strategy does not read is accepted, and the rule runs on the default: `trend` with `weeks: 26` trades trend 10 months. A repeated key takes the last value. `months: 010` loads as 8. | confirmed | S, O | `scripts/daily_paper_run.py:87` (the paper bot), `scripts/forward_sim.py:87-90`, the loop's rule loader. | A different rule from the one written is traded and scored, with no error. | `s4-opus/t4_rules.py`, `s4-sonnet/t3.py` | known in part: `plan/AUDIT.md` row 11.4 (keys not enforced). The repeated key and `010` are new | 90 |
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
| S5-A | 1 | `engine/alpaca_adapter.py:207-217` | The governor and the safety layer are given the whole $100,000 paper account. The strategy trades a $2,000 slice (ADR-0024), and only order size is scaled. Total loss is measured against $2,000 deposited, so it reads 0. | confirmed | S, O | `scripts/daily_paper_run.py:122`, every paper run. | The 3% daily stop, the $2,000 permanent stop, de-risk at 15% and halt at 22% cannot fire from the slice's losses: it can lose about $2,000, 2% of the account. Position caps are 50 times too loose. Paper profit numbers are not changed. | `s5-opus/s1_scaling.py`, `s5-sonnet/t1_scale.py` | known in part: `docs/specs/governor.md:118`; `plan/AUDIT.md` "Drawdown limits" (open owner question). The daily stop and the caps are not named | 95 |
| S5-C | 1 | `scripts/daily_paper_run.py:151-178`; `engine/alpaca_adapter.py:193-217` | The guard against a repeat order counts orders logged on the same UTC date, and positions leave out orders still waiting. A run at 23:43 UTC and another after midnight UTC send the same order twice. The schedule has no market calendar, so the run on a weekday holiday sends the previous evening's waiting order again; the workflow never passes `--cancel-stale`. | confirmed | O, S | The schedule runs at 23:43 UTC Monday to Friday; manual runs are allowed. The holiday path needs no manual step: 2026-12-25 and 2027-01-01. | Twice the target position. The governor does not stop it (S5-A). | `s5-opus/s3_double_order.py`, `s5-sonnet/t5_dup.py`, `p4-opus/t1_double_orders.py`, `p4-sonnet/t1.py` | new (chunk 20.4 counts by the ET date, which ends the after-midnight path; the holiday path stays) | 90 |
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
| S6-A | 1 | `scripts/ai_decision.py:110-113`; `engine/ai_trader.py:167-171` | The "written before the open" check trusts a time the writer supplies. With `--now` a decision for a session that has closed is written, stamped earlier, and replayed. The flag is documented; the spec calls the time "a statement in the file, not proof". | confirmed | S, O | The daily loop writes these files; `.claude/skills/daily-loop/SKILL.md:55` forbids the flag in words only. | If used, the AI trader's forward return could hold any amount of hindsight, and the file would not show it. Zero if never used. | `s6-opus/ai_check.py`, `s6-sonnet/ai_t.py` | known: `docs/specs/ai-trader.md:51`; `plan/AUDIT.md` row 12.1 (put to the owner) | 90 |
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
| P1-A | 1 | `scripts/loop_decision.py:269-271`; `.claude/skills/daily-loop/SKILL.md:48`, `:55` | The "already logged today" check runs before the rules are read and before the evidence bar. A second loop run on the same day can change `paper_rules.yaml`, gets exit 10, and the skill calls exit 10 "fine". Step 7 then commits and pushes `paper_rules.yaml` whatever happened. | confirmed | S, O | The daily loop. A second run the same day (a retry, or the owner asking) is enough. | A rule change reaches the paper bot with no bar and no decision line. | `p1-opus/t1_decision.py` (T1), `p1-sonnet/t_decision2.py` (2) | new | 80 |
| P1-B | 1 | `scripts/forward_sim.py:114-116`, `:369-375`; `scripts/loop_decision.py:174-177` | Every candidate and generated rule is simulated from 2026-12-03, whenever it was added. The 60-session limb counts that whole curve. A rule added on day 59, chosen after its forward curve was seen, meets the limb at once. The skill says a generated rule's forward days "count from the first daily simulation that scored it"; the code does not. | confirmed | O | The daily simulation and the evidence bar, every day. What decides tier 1: the limb is part of what is counted as evidence. No rule can pass it before about March 2027. | The bar's "out of sample" sessions include sessions used to pick the rule. Related to S3-A: the luck limb is the only part that counts the choice. | `p1-opus/t2_decision.py` (T4) | known in part: `docs/specs/loop-log.md` "Since the change" (each curve trades as if in use since 2026-12-03); that this fills the 60-session limb for a rule added later is not named | 70 |
| P1-C | 1 | `scripts/loop_decision.py:105-131`, `:266-273`; `.claude/skills/daily-loop/SKILL.md:49`, `:55` | The bar sees only `--before` and `--after`. Nothing ties `--before` to the last line's `rule_after`. If a refused change is not put back, the next day's `before.yaml` is the changed rule, and the line reads "kept". A corrupt decisions file is exit 2 before the bar, and the skill's step for it has no "restore the rule"; step 7 still pushes `paper_rules.yaml`. | confirmed | S, O | The daily loop. Needs one missed restore, or a corrupt log. | A change the bar refused trades from that evening, logged as "kept". | `p1-opus/t1_decision.py` (T2), `p1-opus/t7_decision.py` (T8), `p1-sonnet/t_decision2.py` (5), `p1-sonnet/t_decision3.py` | known in part: `docs/specs/loop-log.md` "Not covered" (a break in the chain is allowed); that it lets a refused change trade, and the corrupt-log exit before the bar, are not named | 65 |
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
| P2-A | 1 | `scripts/loop_decision.py:199-200`; `scripts/loop_scorecard.py:787-789`; `engine/overfit.py:60-76` | The spread of Sharpes behind the Deflated Sharpe comes from the few rules in the forward file, and the challenger is one of them. With 3 to 8 rules the challenger's own Sharpe sets most of the spread, so a stronger edge raises its own bar: with 8 rules the DSR rises only from 0.0075 to 0.56 as the yearly Sharpe goes from 3 to 61, while with the challenger left out it reaches 0.96 at 12. Six near-copies of a rule raise the DSR 50 to 130 times. A different defect from S3-A (no spread at all) and the measured form of S3-F. | confirmed | O | The evidence bar's luck limb and the scorecard, every day. What decides tier 1: it changes what is counted as evidence, through the same callers as S3-A. | The limb can be out of reach for a real edge, or reached by adding alike rules. | `p2-opus/t_dsr_mono.py`, `p2-opus/t_dsr_sweep.py`, `p2-opus/t_overfit.py` | known in part: `docs/specs/loop-log.md` "Overfitting in the scorecard" (the spread is that of the forward file's rules); the challenger's own share of it is not named. Widened by 19.3 | 85 |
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
| P3-I | 3 | `scripts/export_curves.py:30-32` | A combination with no stored match is skipped. With none matched it writes `[]` and says "all match stored results". | confirmed | S, O | No workflow or skill calls it. | An empty export reads as checked. | `p3-opus/t6_export.py`, `p3-sonnet/t6.py` | new | 75 |
| P3-J | 3 | `scripts/ai_decision.py:79-80`, `:94-96` | The decision file is written in place, not atomically. A crash mid-write leaves a half file: the rerun is exit 10 for that session, and `load_dir` then refuses the whole folder. A session any distance ahead is accepted. | confirmed | S, O | Needs a crash during the write. | The AI track stops until the file is fixed by hand. | `p3-opus/t7_ai2.py`, `p3-sonnet/t4.py` | known in part: `plan/AUDIT.md` row on `ai_decision` (whether a bad file should stop the folder is put to the owner); the half-written file is not named | 70 |
| P3-K | 4 | `scripts/forward_sim.py:233`; `engine/metrics.py` | A forward window with one day raises "need at least two points". | confirmed | O | Only the first day of a window, now past. | No file that day. | `p3-sonnet/t3.py` | new | 90 |

### P4 paper run, alerts, pull-request flow, seal (`daily_paper_run.py`, `alerts.py`, `pr_hold.py`, `pr_review_input.py`, `seal_holdout.py`, the workflows)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| P4-A | 1 | `scripts/daily_paper_run.py:142-143` | Equity is `min(account equity, 2000)` on every run, so the target is always $2,000 of exposure. A gain is sold back to $2,000 and a loss is topped up from the rest of the $100,000. Buy-and-hold becomes a fixed-dollar rebalance that sends an order on most days. The simulator lets the $2,000 compound. | confirmed | O | Every paper run; orders are on (`PAPER_RUN_ACTIVE` is true since 2026-12-06). | Paper trades a different strategy from the one simulated and scored, and the gap report compares the two. A holding worth $2,189 is cut by 1.81 shares ($199). Losses never stay lost, so with S5-A no loss limit can fire. | `p4-opus/t2_wrong_orders.py` (D, E), `p4-opus/t6_daily_stop.py` | new (ADR-0024 says "caps buying power at $2,000"; whether gains and losses carry is not written) | 75 |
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
| P5-A | 1 | `scripts/build_dashboard.py:36-42`, `:72-77`; `docs/checkins/template/dashboard.html` | A dashboard row is keyed by symbol, strategy letter and months or weeks. It drops `vol_target`, `tsmom`, `regime` and the limit dials. A vol-target buy-and-hold is labelled "buy and hold", tsmom 12 is "the monthly 12 rule", and two rows with one key collide: the page keeps the last while the headline ranks all. In the proof `passes()` is true for "QQQ with the monthly 12 rule" and false for another row with the same label. | confirmed | S, O | Check-in builds. What decides tier 1: the page is where the owner reads the gate per setting, and the next build's grids (0014, 0016, 0022) hold vol-target and tsmom rows. The built check-in 2 page is not affected. | The headline can name a setting the page does not show, or credit a pass to the wrong rule. | `p5-opus/t3_dash.py`, `p5-sonnet/t5_dash.py`, `p5-sonnet/t5b.js` | new | 85 |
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
| S1-H | P4 Sonnet | The size, for one month-end: on 2026-11-30 the paper target was 0% where the simulator's was 100%, for one session. Chunk 20.4 keeps the flags' answers as they are. | Effect, Proof and Plan edited |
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

## Against the plan

Assuming every open chunk is built as written:

- **No open chunk removes any of the 67 findings.** 37 are new. 30 are known: already written down as a chosen default, an accepted limit or an open owner question. 5 of those 30 are known only in part.
- Of the six tier 1 rows, three are new (S1-H, S3-A, S5-C) and three are known or known in part (S4-A, S5-A, S6-A).
- **No open chunk removes any of the 54 P findings either.** 30 are new, 2 known, 21 known in part, and 1 is covered by planned work (P4-J, by chunk 10.3). 1 is widened by planned work (P2-A, by 19.3).
- Of the six P tier 1 rows, three are new (P1-A, P4-A, P5-A) and three are known in part (P1-B, P1-C, P2-A). In each known-in-part case the plan writes down the behaviour but not the effect on the bar.
- Chunk 20.4 (the paper run moves to 01:15 UTC and counts orders by the ET date) ends the after-midnight path of S5-C and of P4-G. It leaves the holiday path of S5-C and the lag of S1-H as they are.

Planned work that would widen a finding:

| Planned work | Finding | How |
|---|---|---|
| Pull request 109, chunk 19.3 | S3-A, S3-F, P2-A | It adds generated neighbours of the leading rule to the forward file. Near-identical rules shrink the spread of Sharpes, the case in which the luck test stops deflating. Neighbours of the challenger also lift its own DSR (P2-A: 50 to 130 times with six near-copies). |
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

## Not checked

- In `scripts/`: `loop_generate.py`, `loop_archive.py` and the `engine/generator.py` they use; the `.mjs` scripts, `scripts/pr/resolve.mjs` included, were read but not run.
- The paper run against the real exchange calendar and IEX feed, the contents of the `paper-config` branch, and the daily simulation with its secrets missing (P3-E).
- Drawdown and cost figures on the scorecard; `backtest_figure` on real grid output.
- The 106 merged pull requests that had no review.
- The option paths inside `broker.py` (fills, fees, settlement at expiry).
- The real Alpaca library: request building, paging, and whether its client reads an address from the environment. It is not installed here.
- The real exchange calendar (early closes, holidays). Only the fallback clock ran.
- Whether the real data files have a missing month (S1-E).
- What the AI trader is shown when it decides, and where its free-text reason is displayed or fed to a model.
- The size of S1-F, S1-H, S3-A and S3-B on real runs. Each needs a rerun, or paper fills.
- A clean-room rebuild of one backtest, and planted-defect recall.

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
| Total | 24 agents | 4,091,331 | 299 (S slices and plan check only) | |

The P slices cost 2,108,164 tokens. The sessions that ran the agents and wrote this file are not in the total.

## What would show this is right

- Each confirmed row names a script anyone can rerun with `run_all.sh`.
- A fix for a row should arrive with a test in `tests/` that fails before it and passes after, in CI.
- S5-A, S5-C and S1-H can be checked against the broker: the account's order list, and the paper rescale date against the forward simulation's, once fills exist.
- S3-A can be checked on the loop's own files: the spread of Sharpes the evidence bar used on each day it ran.
- P4-A can be checked on the paper account's order list: small orders on most days, a sell after each up day and a buy after each down day.
- P1-A and P1-C can be checked on the `paper-config` branch: every commit that changes `paper_rules.yaml` should have a decision line with `changed` the same day.
- P2-A can be checked by rerunning the day's DSR with the challenger left out of the spread.

## Questions this raises for the owner

Not decided here. Limits and anything in `CHARTER.md` s9 are the owner's.

1. S5-A: should the paper loss stops and caps be measured on the $2,000 slice? Today no paper stop can fire.
2. S2-F: is the daily loss stop a share of the day's starting equity or of current equity?
3. S2-H: should the risk-per-trade limit apply in simulation, where orders carry no stop price?
4. S4-C: should the "holdout used once" rule be enforced in code before the holdout is opened?
5. S6-A: should the `--now` flag be removed from the AI decision script, or is there a use for it?
6. P4-A: is ADR-0024's $2,000 a fixed size traded every day (gains taken out, losses topped up from the account), or a starting stake that grows and shrinks with the strategy, as the simulator assumes?
7. P4-D: should a pull request that changes `CHARTER.md`, `config/limits.yaml`, an ADR, a workflow, or deletes `config/STOP` be held for you, as ADR-0033 chose for plot files only?
8. P1-F: should a rule whose fragile mark is not known (null) pass the "not fragile" limb of ADR-0036's evidence bar?
9. P1-C: may a decision whose rule before does not match the last decision's rule after (a break in the chain) be logged without the bar?
