# Where the return leaks, and where the two loops are open (2026-12-08)

Reference material, not a decision (ADR-0001). Nothing here changes a rule, a limit or a plan file. Asked for by the owner on 2026-12-08: three suggestions for the trading, then what is missing in the two loops (trade, learn, update rules; and that loop, learn, update the AI infrastructure).

Tuning window only (2016-01-04 to 2024-12-02). No holdout bar was loaded: every rerun went through `engine.grid.run_grid`, which clamps at 2024-12-02. No new rule was tried and the attempt count does not move. One disclosure: while listing the trial registry, a read-only helper printed the `gate` summaries of the 0001 and 0002 rows, which span the holdout and are already marked exposed (ADR-0039). They are not used here.

Each number carries a confidence from 0 to 100. Sources are raw records: `results/*.json`, the `paper-config`, `daily-sim` and `paper-ledger` branches, the Alpaca paper account, the GitHub pull-request and Actions history. Dashboards, check-in summaries and `research/` were not used.

## The state today

| Fact | Number | Source | Conf |
|---|---|---|---|
| Paper account | $100,000, flat since 2026-12-01; 0 fills, 0 positions | Alpaca paper account, portfolio history and orders | 95 |
| One order pending | buy QQQ, $497.51, accepted 2026-12-07 23:47 UTC | Alpaca orders; `paper-ledger:ledger.jsonl` seq 5-6 | 95 |
| Forward sessions | 3 dates, so 2 days of returns | `daily-sim:forward/2026-12-07.json` | 95 |
| Loop decisions | 2, both `kept` | `paper-config:log/decisions.jsonl` | 95 |
| Rule in force | QQQ hold + 15% vol target | `paper-config:paper_rules.yaml` | 95 |
| The rule in force against the gate | return 2.212 against SPY 2.457: fails the return limb. Largest drop 17.9% against SPY 33.8%: passes that limb | `results/grid-0014.json` results[3] | 95 |
| Trial registry | 168 lines, 39 distinct rules; 72 of the lines are the same rules at 2x and 4x costs | `paper-config:log/trials.jsonl`, `engine.trials.counts` | 90 |

## Where the return goes

QQQ hold + 15% vol target against SPY buy-and-hold, total return over the tuning window. The steps are taken in order, so they do not add up cleanly.

| Step | Effect on total return | Source | Conf |
|---|---|---|---|
| Asset: QQQ in place of SPY | +1.560 (2.457 to 4.017) | `results/grid-0010.json` | 90 |
| Sizing: the 15% vol target | -1.790 (4.017 to 2.227); largest drop 35.0% to 17.9% | rerun at near-zero cost | 90 |
| Costs at 1x | -0.015 | same rerun at 1x | 85 |
| Idle cash earns nothing | -0.157 (cash at the 1-month T-bill rate gives 2.370) | rerun with `cash_rate=data/long/rf_daily.csv` | 85 |
| Tax at 24% (reported only; ADR-0025) | -0.480 (2.212 to 1.732); the benchmark is untaxed | `metrics.after_tax_total_return` | 85 |
| Average exposure to QQQ | about 0.53 | weekly beta on the underlying; mixes timing and size | 65 |

Sizing is the largest leak, tax is second, idle cash third. Costs are the smallest by a factor of ten or more.

## Three suggestions

Ranked by gain times odds over cost. Each is a test to register, not a change to make. None touches the holdout.

### 1. Test a higher vol target

- **Evidence.** The 15% target gives up 1.790 of return to cut the drop to 17.9%. The gate allows a drop up to 75% of SPY's, which is 25.4%. The rule uses half of that allowance and misses the return limb by 0.245.
- **Prediction.** QQQ hold with a vol target between 18% and 22% passes both the return limb and the drop limb on 2016-2024 and on the Nasdaq-100 history of 1986-2015. Confidence 55.
- **Test that can fail.** One registered experiment, three values stated before the run (0.18, 0.20, 0.22), both windows, at 1x and 2x costs. Three new lines in the trial registry.
- **Kill.** No value passes both windows, or every passing value is marked fragile at 2x costs.
- **Caution.** The audit put the 15% rule's chance of passing the gate on resampled data at 0.34, and QQQ's lead over SPY is hindsight on one asset in one decade.
- **Owner decision.** None to run the backtest. Making it the paper rule goes through ADR-0036 or the owner's override flag.

### 2. Pay the T-bill rate on idle cash

- **Evidence.** Measured, not estimated: 2.212 to 2.370 for the rule in force (about 14.0% to 14.6% a year), 1.757 to 1.841 for SPY weekly 26, 2.809 to 2.929 for QQQ weekly 26. On 1926-2015 it moved SPY weekly 26 from 9.52% to 10.71% a year, fail to pass (experiment 0021). The simulator already has the option (chunk 18.11), off by default.
- **Prediction.** About +0.6 points a year on the rule in force. Confidence 85 in simulation. It is not a signal, so it needs no luck test.
- **Test that can fail.** In paper, hold a T-bill fund for the idle share for 60 sessions and compare its return, after spread, with the simulator's cash line. BIL is active, tradable and fractionable at Alpaca (asset lookup, confidence 95).
- **Kill.** The paper cash sleeve earns less than zero after spread, or the extra orders cause refusals.
- **Owner decision.** Yes. A new symbol and a place on the position-cap exemption list (`config/limits.yaml`, ADR-0029).
- **Not enough alone.** With cash interest the rule in force is still 0.087 short of SPY.

### 3. Trade less often

- **Evidence.** The tax line (-0.480) is about 30 times the cost line (-0.015). The rule made 116 trades in the window, with the vol target moving in steps of 0.25 (`engine/strategies.py:211`).
- **Prediction.** A monthly rebalance or a wider step cuts trades by half or more and lifts after-tax return, with before-tax return and the drop inside the gate. Confidence 50.
- **Test that can fail.** One registered experiment, the variants stated before the run, reporting trades, before-tax and after-tax return and the drop.
- **Kill.** Before-tax return falls, or the drop limb fails.
- **Owner decision.** Yes, two. ADR-0025 says tax never affects trades, so acting on this needs a new ADR. And it only matters if the real account is taxable. Corrected 2026-12-08: `docs/ACCOUNT-FACTS.md` records that Alpaca individual live accounts are taxable only (confidence 75); the live venue is not decided (ADR-0004).

## Loop 1: trade, learn, update rules

### Cycle time

| Leg | Time | Source | Conf |
|---|---|---|---|
| Market close to forward file | about 0.5 h (`daily-sim` at 21:23 UTC) | `.github/workflows/daily-sim.yml` | 90 |
| Forward file to decision | about 1.4 h | commit times on `paper-config` | 85 |
| Signal to a fill the loop can see | about 2 days: order sent after the close, fill recorded by the next evening's run, read by the loop the day after | `scripts/daily_paper_run.py:123`, schedules | 70 |
| Decision to a rule change | never before 60 forward sessions, about March 2027 | ADR-0036 | 95 |

### The update step cannot fire

Recomputed with `engine/overfit.py`: `python results/analysis-loop-tightening-2026-12-08/power_check.py` (output in `power.json` beside it). The Deflated Sharpe bar of 0.95 on forward returns alone needs this observed yearly Sharpe:

| Forward sessions | N = 39 | N = 168 | N = 1000 |
|---|---|---|---|
| 60 | 3.96 | 4.08 | 4.21 |
| 252 (1 year) | 2.16 | 2.28 | 2.41 |
| 756 (3 years) | 1.46 | 1.58 | 1.71 |

Confidence 65: the spread of Sharpes across trials (2.134e-4 daily) comes from the audit, because grid rows in the registry carry no return series.

- The best Sharpe measured in this repo is 1.09, an upper bound with a 95% interval of 0.41 to 1.76 (`results/analysis-audit-2026-12-05/workflow-result.json`, stream 0).
- So no rule this project has found would pass the bar inside three years. The bar is doing its job against luck. The cost is that "update rules" is switched off.
- The number of trials is not what blocks it: going from 39 to 1,000 trials raises the bar by 0.25. The number of sessions is. A rule generator (plan 19) is cheap by this measure.

### Gaps

| Stage | What is missing | Evidence | Conf |
|---|---|---|---|
| Update | A test with power on the data there is. The bar tests one rule's Sharpe on forward days only. It does not test the challenger's return minus the incumbent's, and it gives no weight to the 9 years of backtest behind a rule. | `scripts/loop_decision.py:192-204` | 85 |
| Learn | No prediction is written down, so none can be checked. A decision holds a free-text `reason`. The AI trader holds `targets` and `reason`. Neither holds an expected result. | `engine/loop_log.py:31`, `paper-config:ai_trader/*.json` | 85 |
| Learn | The scorecard scores only `changed` decisions. There are none, so it scores nothing. | `scripts/loop_scorecard.py:743` | 85 |
| Learn | `postmortem.json` and its regime tags have no reader outside the script that writes them. | grep of `scripts/`, `engine/`, `.github/` | 90 |
| Learn | The scorecard and the simulation-gap report are deleted at the end of each run. A `kept` line records no limb values, so the distance from the bar is not tracked. | `daily-loop/SKILL.md` step 11; `scripts/loop_decision.py:284` | 85 |
| Trade | 0 fills after 4 sessions. `engine/reconcile.py` has no caller. The gap report has 0 rows. | `paper-ledger:ledger.jsonl`; grep | 90 |
| Trade | The paper order goes in after the close and fills at the next open. Whether the simulator fills at the same price is unmeasured until fills exist. | Alpaca order times | 70 |
| Repeat | The loop runs from the owner's PC. A missed day raises no alarm. 2 loop days ran in 3 sessions. | `paper-config` commit dates; `.github/workflows/heartbeat.yml` | 85 |
| New rules | 8 hand-written candidates. Ideas go to the owner, at most one a week. Plan 19 is not chunked. | `config/candidates.yaml`, `plan/19-rule-generator.md:60` | 90 |
| Registry | Forward lines are not refreshed as days are added. Cost-dial repeats count as trials. | `engine/trials.py:143` | 80 |

## Loop 2: loop 1, learn, update the AI infrastructure

### Measured

| Measure | Number | Source | Conf |
|---|---|---|---|
| Pull requests | 108 in 6 days; 107 merged | `gh api .../pulls` | 85 |
| Open to merge | median 2.0 min since PR 15; 76 of 107 in 5 min or less | same | 85 |
| `claude-review` status | on 2 of 108 pull requests, none since 2026-12-04 | commit statuses (PRs 31, 100, 107, 108 checked by hand) | 80 |
| Required check on `main` | `tests` only; ADR-0033 names `claude-review` too | reported by the read-only sweep | 70 |
| `tests` failures | 4 of 200 runs read (2.0%), all fixed before merge | Actions run list | 85 |
| Issues ever opened | 0 | `gh api .../issues` | 95 |
| Defects on record | about 32: plumbing 10, statistics 8, simulator realism 7, agent process 3, data 2, spec 2 | experiments, `plan/AUDIT.md`, the 2026-12-05 audit | 60 |
| Found by | the hand-run audit 8-10; reading grid results 4-5; first real runs or the owner 6-7; a failing CI test 3; the review agent 0 | same | 60 |
| Audit finding to merged fix | 12-18 h | PRs 88, 91-93 | 80 |
| Guard added per fix | a test or CI check about 80%; a skill rule 0; a guard for the whole class 2 | git log | 60 |

### Gaps

| Signal | Where it should go | Evidence it does not | Conf |
|---|---|---|---|
| Loop 1's own logs (decisions, trials, postmortem, forward files) | the skills that change the harness (`/expand`, `/iterate`, `/oversight`) | no skill or plan script reads them (grep of `skills/`, `scripts/*.mjs`, `scripts/plan`) | 90 |
| The audit, the detector that found the most | a schedule | it ran once, by hand | 85 |
| The built detectors | anything | `/iterate audit` 0 passes; `/critique` never (it needs a live site, and there is none); `/expand` never; 0 issues | 80 |
| Review results | the "reviews that pass everything" check of ADR-0033 | 2 reviews, both pass | 80 |
| Agent cost | a ledger for ADR-0009 | no tokens, time or model recorded per run or per chunk | 80 |
| A skill change | a before-and-after measure | 18 changes; the skill tests check that words exist | 80 |
| A defect class | a rule or a class-wide test | simulator realism broke four times on one day (0003, 0005, 0009, 0011), each found by reading results | 75 |
| A failed or missed scheduled run | the owner | `daily-sim`, `verify-data` and the PC loop have no failure alarm; the heartbeat is weekly with an 8-day limit; the stall alarm is not called from `heartbeat.yml` | 80 |
| Questions for the owner | answers | 59 `[needs-user-call]` rows, 3 closed | 80 |

## What would show this is right

- Each row names a file, a key or a command. The power table is `results/analysis-loop-tightening-2026-12-08/power_check.py`, which anyone can rerun.
- The broker's records and the ledger agree: one order, no fill.
- Each suggestion has a prediction and a kill line that later data settles.
- The Deflated Sharpe method: Bailey and Lopez de Prado (2014), "The Deflated Sharpe Ratio", Journal of Portfolio Management 40(5), the source ADR-0036 already cites.

## What the raw data cannot answer

- True costs and slippage: there are no fills.
- Any forward edge: 2 days of returns.
- A clean split of the gap to SPY that does not depend on the order of the steps.
- How long defects sat before they were found: the early history is squashed.
- Agent spend: it is not recorded.
- Where real money will be held. Corrected 2026-12-08: if it is an Alpaca individual account it is taxable (`docs/ACCOUNT-FACTS.md`).

## Questions this raises for the owner

Not decided here. Asked in round 6 on 2026-12-08: the answers are in `docs/interview/round-6.md`. Question 4 was not asked, because experiment 0021 already calls such side readings "Views (not attempts)".

1. Should the evidence bar also test a challenger against the incumbent on the same days, and count backtest history, so that a rule change is possible inside a year? (ADR-0036)
2. May a T-bill fund hold the idle cash in paper? (ADR-0029 list)
3. May turnover be tuned for tax, and is the real account taxable? (ADR-0025)
4. Do the cash-rate reruns in this file count toward the attempt count? They repeat registered rules with the 18.11 option on.
