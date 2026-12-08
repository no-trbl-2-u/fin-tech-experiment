# Engine audit: defects found by independent reviewers (2026-12-08)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit, code or a plan file. Asked for by the owner on 2026-12-08: verify the simulator and the decision rule the project rests on, and put every finding in one file so each can be plotted.

No rule was tried and the attempt count does not move. No real bar was loaded: every proof runs on hand-built data with fake clients. No network or broker call was made. The holdout stays sealed.

## Method

- `engine/` is cut into 6 slices. Each slice was read by two or three reviewers that could not see each other's work, `plan/`, or the earlier analysis files.
- A finding is **confirmed** only when a script with a hand-known answer prints the wrong output. **Plausible** means reasoned from the code and not run.
- The scripts are in `analysis-engine-audit-2026-12-08/proofs/`. Rerun all of them from the repo root with `bash docs/experiments/analysis-engine-audit-2026-12-08/proofs/run_all.sh`. Output goes to `/tmp/engine-audit-proofs/logs/`. 70 scripts run in about 70 seconds. One (`s6-sonnet/ai_t.py`) ends in an error on purpose: the crash is finding S6-C.
- The session that wrote this file reran every script and read the output behind each tier 1 and tier 2 row.
- The **Plan** column says whether `plan/` or an open pull request already covers the finding, assuming every open chunk is built. "Known" means the behaviour is already written down as a chosen default, an accepted limit or an open owner question, and no planned work changes it. A separate reviewer read all of `plan/`, pull requests 109 and 110 and the 2026-12-05 audit to fill this column; the writing session checked its quotes for the tier 1 rows.
- **Conf** is confidence, 0 to 100, that the defect is real as stated.

## Tiers

| Tier | Meaning | Rows |
|---|---|---|
| 1 | Reaches a run that happens today, and can change what is traded, what is counted as evidence, or whether a limit fires | 6 |
| 2 | Reaches a result or a run today; the effect is small, rare, conservative, or not yet measured | 23 |
| 3 | Real, but no caller reaches it today | 23 |
| 4 | No effect on a result | 15 |

## Tier 1 at a glance

| Id | In one line |
|---|---|
| S5-A | The paper loss stops and position caps are worked out on the $100,000 account while the strategy trades a $2,000 slice, so none of them can fire. |
| S5-C | A second paper run after 00:00 UTC sends the same order again. The scheduled run is at 23:43 UTC. |
| S4-A | A rule file with a key its strategy does not read is accepted and trades the default rule. |
| S3-A | The luck test stops counting the number of rules tried when the compared rules have nearly the same returns. |
| S1-H | The paper account acts on a week-end or month-end one session after the simulator does. |
| S6-A | An AI trader decision can be written after its session with an earlier time stamp. |

## What was checked and found correct

Each line was tested by script by at least two reviewers.

- **No look-ahead in the simulator.** A signal at the close of day D fills at the open of D+1. The broker refuses a fill on the signal's own bar. Confidence 80.
- **Costs are on the right side.** Buys fill above the open and sells below it; fees are charged on both sides; cash and realised profit match hand figures.
- **The statistics are right as formulas.** Probabilistic and Deflated Sharpe match Bailey and Lopez de Prado. On pure noise the Deflated Sharpe bar of 0.95 passed 0 or 1 of 300 to 600 runs. The overfitting probability reads about 0.5 on noise and 0.02 with one true edge among ten.
- **The holdout cut is right.** The clamp keeps 2024-12-02 and drops 2024-12-03 everywhere it is applied, and fails closed on a wrong date type.
- **No path to a live account was found.** The adapter refuses anything but paper, builds the client with paper on, and reads no address from the environment. No key value reaches a message or the ledger. Not run against the real Alpaca library, which is not installed here.
- **The option formula is right for what it claims** (European, no dividends): textbook values and put-call parity hold.
- **The AI trader cannot change a rule or a limit**, and with honest time stamps its replay has no look-ahead.

## Findings

One row per finding. Proof paths are under `analysis-engine-audit-2026-12-08/proofs/`. "S" is Sonnet, "O" is Opus, "H" is Haiku.

### S1 simulator core (`backtest.py`, `strategies.py`, `metrics.py`, `data.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S1-H | 1 | `scripts/daily_paper_run.py:59-69` against `engine/backtest.py:67-70` | The simulator marks Friday's close as a week-end because it knows the next session. The paper run on Friday evening does not: its flag turns on only when the calendar week has changed. Same for month-ends. | confirmed | H, writer | The rule in force rescales weekly. | Each weekly rescale reaches the paper account one session late. Size not measured: no fills yet. | `h_paper_flag_lag.py`, `pilot-haiku/final_bar_flag.py` | new (`docs/specs/grid.md:17` records the two bases, not the lag) | 85 |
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
| S3-A | 1 | `engine/overfit.py:60-76` | When the trial Sharpes have no spread, the expected best Sharpe is 0 and the Deflated Sharpe becomes the plain probabilistic Sharpe, whatever the number of trials. The docstring says it returns nothing in that case. | confirmed | O | `scripts/loop_decision.py:200-202` (the evidence bar's luck limb), `scripts/loop_scorecard.py:789`. | With near-identical forward rules the bar can pass on an undeflated number: 0.79 against 0.008 in the proof at 1,000 trials. Size on real loop data not known. | `s3-opus/dsr_var0.py` | new | 85 |
| S3-F | 2 | `scripts/loop_decision.py:197-203` | The number of trials comes from the registry, but the spread of Sharpes comes from the few rules in the forward file, which move together. The spread is likely understated, so the Deflated Sharpe is likely too high. | plausible | S | Same callers as S3-A. | Optimistic; size not known. | none | known: `docs/specs/loop-log.md:1180` (the bias is not stated) | 60 |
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
| S4-D | 2 | `engine/trials.py:143-145` | A try is identified by source, run id, rule and window start only. A rerun under the same id with a different end, capital or costs, or any two runs with no id, count once. | confirmed | S, O | `scripts/loop_decision.py:239`. No collision in the 159 stored lines. | Tries are undercounted for reruns. | `s4-opus/t2_grid_identity.py`, `s4-sonnet/t1.py` | known: `docs/specs/loop-log.md:1136`; pull request 110 | 90 |
| S4-H | 2 | `engine/trials.py:293-307` | A forward line keeps the returns of the day it was first seen. With under 20 days the rules never group, so the "effective" count stays too high. Documented. | confirmed | S, O | The loop's trial counts. | Conservative. | `s4-opus/t1_trials.py`, `s4-sonnet/t3.py` | known: pull request 110 | 90 |
| S4-E | 3 | `engine/trials.py:278-281`; `scripts/run_backtest.py:157-167` | A trend backtest's lookback is not written to its result, so every trend backtest registers as "trend 10m". | confirmed | O | Nil today. | A future non-default trend run is mislabelled, and undercounted if it shares an id. | `s4-opus/t1_trials.py` | new | 90 |
| S4-F | 3 | `engine/trials.py:143-145` | The same rule written as 1 and 1.0, or with a default spelled out, counts as two tries. | confirmed | S, O | Via edits to the candidates file. | Small overcount. | `s4-opus/t1_trials.py` | new | 90 |
| S4-G | 3 | `engine/trials.py:55-73` | For a crypto or rotate rule the "distinct" key falls back to raw text, so spelling matters, and a reason field makes two rules of one. | confirmed | S, O | `results/grid-0012.json` (BTC rows). | Can inflate "distinct". Conservative. | `s4-opus/t8_key.py`, `s4-sonnet/t1.py` | new | 85 |
| S4-I | 3 | `engine/trials.py:181-193`; `engine/loop_log.py:177-203` | Read-then-append with no lock. Two writers at once double a registry line, or write two decisions for one day, after which the decision log cannot be read. | confirmed with forced timing | S, O | Needs two runs at the same moment. | The log is blocked until fixed by hand. | `s4-opus/t5_looplog.py`, `s4-sonnet/t2.py` | known in part: `docs/specs/loop-log.md:140` (decision log). The registry is new | 85 |
| S4-J | 3 | `engine/trials.py:101-140` | A registry line is not checked against the tuning end. | confirmed | S | No: the loaders clamp first. | No second guard. | `s4-sonnet/t1.py` | new | 85 |
| S4-K | 3 | `engine/holdout.py:90-111`; `scripts/seal_holdout.py:62-79` | Sealing appends to the sealed file before it rewrites the tuning file. A crash between the two, or running the by-revision seal twice, duplicates sealed rows. | plausible | S | Owner-run only. | Duplicate rows in the sealed file. | none | new | 60 |
| S4-L | 4 | `engine/paper_rules.py:49-71`; `engine/idea.py:117-132` | A full-width ticker passes the block list by name. | confirmed | S | The broker would reject it. | Low. | `s4-sonnet/t3.py` | known: `plan/AUDIT.md` row 02.4 | 85 |
| S4-M | 4 | `engine/idea.py:36`, `:63-75` | The idea screen matches "holdout" but not "hold-out". Documented as a light screen. | confirmed | O | Files a candidate row only. | Low. | `s4-opus/t7_idea.py` | known: `docs/specs/idea-record.md:92` | 85 |
| S4-N | 4 | `engine/provenance.py` | The "engine changed" mark covers `engine/` and `scripts/`, not `config/`. Documented. | plausible, by reading | S, O | Result provenance. | A cost-file edit does not show as a changed engine. | none | known: `plan/notes.md` 18.9 | 60 |

### S5 paper-trading path (`alpaca_adapter.py`, `ledger.py`, `ledger_branch.py`, `reconcile.py`, `sim_gap.py`, `envkeys.py`)

| Id | Tier | Where | Defect | Verdict | By | Reach today | Effect | Proof | Plan | Conf |
|---|---|---|---|---|---|---|---|---|---|---|
| S5-A | 1 | `engine/alpaca_adapter.py:207-217` | The governor and the safety layer are given the whole $100,000 paper account. The strategy trades a $2,000 slice (ADR-0024), and only order size is scaled. Total loss is measured against $2,000 deposited, so it reads 0. | confirmed | S, O | `scripts/daily_paper_run.py:122`, every paper run. | The 3% daily stop, the $2,000 permanent stop, de-risk at 15% and halt at 22% cannot fire from the slice's losses: it can lose about $2,000, 2% of the account. Position caps are 50 times too loose. Paper profit numbers are not changed. | `s5-opus/s1_scaling.py`, `s5-sonnet/t1_scale.py` | known in part: `docs/specs/governor.md:118`; `plan/AUDIT.md` "Drawdown limits" (open owner question). The daily stop and the caps are not named | 95 |
| S5-C | 1 | `scripts/daily_paper_run.py:151-178`; `engine/alpaca_adapter.py:193-217` | The guard against a repeat order counts orders logged on the same UTC date, and positions leave out orders still waiting. A run at 23:43 UTC and another after midnight UTC send the same order twice. | confirmed | O, S | The schedule runs at 23:43 UTC; manual runs are allowed. | Twice the target position. The governor does not stop it (S5-A). | `s5-opus/s3_double_order.py`, `s5-sonnet/t5_dup.py` | new | 90 |
| S5-B | 2 | `engine/alpaca_adapter.py:256-260`, `:289-308` | If the send call fails after Alpaca took the order (a timeout), the order is logged as refused and never looked up again. Its fills never reach the ledger. | confirmed | S, O | Every paper submit; rare. | Ledger and broker drift apart with no count. | `s5-opus/s2_ambiguous_submit.py`, `s5-sonnet/t2_timeout.py` | new | 90 |
| S5-D | 2 | `engine/reconcile.py:32-69` | The check that the ledger matches the broker has no caller. `scripts/alerts.py:80` reads records that nothing writes. | confirmed by search | S, O | Never runs. | Drift such as S5-B goes unseen. | none | known: pull request 110 | 95 |
| S5-F | 2 | `.github/workflows/paper-run.yml` | The ledger is saved to its branch only when the run job succeeds. A run that fails after sending orders loses their records, and the next run can send them again. | plausible | S, O | Only on a crash after a send. | A repeat order. | none | new | 65 |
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
| S6-K | 2 | `engine/fetch.py:100-112` | Fetched bars are not checked for a high below the low, for missing sessions, or for a first bar later than the start asked for. | confirmed | S | The daily fetch. | A dropped page or a late feed start is stored with no warning. Feeds S1-E and S1-G. | `s6-sonnet/fetch_t.py` | new | 85 |
| S6-L | 2 | `engine/fetch.py:196-207` | Reading a file back, a repeated date keeps the last row, so the file comparison can report a match on a file that holds a wrong duplicate row. | confirmed | O | `scripts/fetch_bars.py:59-73`, `scripts/fetch_option_bars.py:193-198`. | A data check can pass on a bad file. | `s6-opus/cmp_dup.py` | new | 85 |
| S6-G | 3 | `engine/options.py:175`, `:192-202` | On its expiry day an option is priced at intrinsic value at the open, and a far out-of-the-money option prices at exactly 0. Either can be bought for nothing. | confirmed | S, O | No caller trades options. | A free option worth a few dollars a share to any rule that buys on expiry day. | `s6-opus/opt_check.py`, `s6-sonnet/opt_t.py` | known in part: `docs/specs/options-fill.md:23` (intrinsic at expiry). The free purchase is not stated | 90 |
| S6-H | 3 | `engine/options.py:138-142`; `engine/broker.py:243`, `:371-374` | Nothing checks that the underlying bars are unadjusted. Adjusted old bars and a real strike price do not match. | plausible | S | No option runner. | A shifted spot against the strike. | none | new | 60 |
| S6-I | 3 | `engine/fetch.py:115-145` | The fetch does not trim rows to the dates asked for, and it stores today's still-forming bar as a finished one. | confirmed | S, O | Readers hide the bar by its known time. A file fetched mid-session and read after the close is not protected. | Not known. | `s6-opus/fetch_check.py`, `s6-sonnet/fetch_t.py` | new | 85 |
| S6-J | 3 | `engine/fetch.py:164-193` | The writer accepts bars after 2024-12-02 into any path. | confirmed | S | The tuning loaders clamp. | No leak today; the file itself is not sealed. | `s6-sonnet/fetch_t.py` | known: `docs/specs/fetch.md:15` | 85 |
| S6-M | 3 | `engine/fetch.py:176-192` | The data file is written before its description file, and the description holds no hash of the data. | confirmed | S | The fetch command never overwrites. | A new file beside an old label. | `s6-sonnet/fetch_t.py` | new | 80 |
| S6-C | 4 | `engine/ai_trader.py:133` | A very large whole number as a weight raises an error the replay does not catch, which stops the forward simulation. | confirmed | S | A hand-written file only. | A crash, not a wrong number. | `s6-sonnet/ai_t2.py` | new | 90 |
| S6-D | 4 | `engine/ai_trader.py:245-269` | The replay drops a bad decision and holds the old weights; the folder loader refuses the whole log. Documented. | confirmed | S | The replay is reached only after the loader. | None today. | `s6-sonnet/ai_t.py` | known: `plan/AUDIT.md` rows 12.1, 12.2 | 80 |
| S6-N | 4 | `engine/ai_trader.py:138`; `engine/fetch.py:155-156` | Weights may sum to 1 plus one part in a billion. Numbers are written with 10 significant digits. | confirmed | S | Yes. | Negligible. | `s6-sonnet/ai_t.py`, `s6-sonnet/fetch_t.py` | known: `docs/specs/ai-trader.md:40` | 90 |

## Against the plan

Assuming every open chunk is built as written:

- **No open chunk removes any of the 67 findings.** 37 are new. 30 are known: already written down as a chosen default, an accepted limit or an open owner question. 5 of those 30 are known only in part.
- Of the six tier 1 rows, three are new (S1-H, S3-A, S5-C) and three are known or known in part (S4-A, S5-A, S6-A).

Planned work that would widen a finding:

| Planned work | Finding | How |
|---|---|---|
| Pull request 109, chunk 19.3 | S3-A, S3-F | It adds generated neighbours of the leading rule to the forward file. Near-identical rules shrink the spread of Sharpes, the case in which the luck test stops deflating. |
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

Confidence 35. The method assumes the reviewers miss things independently. They were given the same list of things to look for, so they share blind spots, and the true number left is likely higher than the table says.

## Not checked

- `scripts/` as a whole (about 5,000 lines), apart from the call sites named above. The loop's decision, scorecard and forward simulation scripts are the largest unread part.
- The 106 merged pull requests that had no review.
- The option paths inside `broker.py` (fills, fees, settlement at expiry).
- The real Alpaca library: request building, paging, and whether its client reads an address from the environment. It is not installed here.
- The real exchange calendar (early closes, holidays). Only the fallback clock ran.
- Whether the real data files have a missing month (S1-E).
- What the AI trader is shown when it decides, and where its free-text reason is displayed or fed to a model.
- A crash in the middle of sealing the holdout (S4-K).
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
| Total | 14 agents | 1,983,167 | 299 | |

The session that ran the agents and wrote this file is not in the total.

## What would show this is right

- Each confirmed row names a script anyone can rerun with `run_all.sh`.
- A fix for a row should arrive with a test in `tests/` that fails before it and passes after, in CI.
- S5-A, S5-C and S1-H can be checked against the broker: the account's order list, and the paper rescale date against the forward simulation's, once fills exist.
- S3-A can be checked on the loop's own files: the spread of Sharpes the evidence bar used on each day it ran.

## Questions this raises for the owner

Not decided here. Limits and anything in `CHARTER.md` s9 are the owner's.

1. S5-A: should the paper loss stops and caps be measured on the $2,000 slice? Today no paper stop can fire.
2. S2-F: is the daily loss stop a share of the day's starting equity or of current equity?
3. S2-H: should the risk-per-trade limit apply in simulation, where orders carry no stop price?
4. S4-C: should the "holdout used once" rule be enforced in code before the holdout is opened?
5. S6-A: should the `--now` flag be removed from the AI decision script, or is there a use for it?
