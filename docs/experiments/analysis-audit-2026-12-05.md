# Analysis: skeptic audit, 2026-12-05

An analysis, not an experiment. No new rule was tried on real data, so the attempt count stays 154. Registered rules were re-run on tuning-window data only (to 2024-12-02). Zero-edge null tests used synthetic prices. The sealed holdout (2024-12-03 to 2026-12-02) was not loaded; all six verifiers checked this.

- Date run: 2026-12-05
- How: 6 analysis streams (trials, gate, loop, fills, design, research), each checked by an adversarial verifier, then a synthesis step.
- Scripts and raw output: `results/analysis-audit-2026-12-05/` (`workflow-result.json` holds every finding, the verifier verdicts and the synthesis).
- Visual summary: the owner's private artifact "Auto-Trader Skeptic Audit".

## What changed

Nothing in the engine, config or rules, by the audit itself. This file and the results folder are its only additions.

What followed on 2026-12-06 is recorded elsewhere: the owner answered the six questions below (ADRs 0035 to 0039), and the daily loss stop went from 10% to 3% (`0020-daily-stop-3pct.md`).

## Findings (verifier corrections applied)

| Area | Finding | Confidence |
|---|---|---|
| Trials | 154 attempts, 38 distinct rules, 34 reproducible today, about 11 effective (mean correlation 0.70). | 85 |
| Overfitting | Rule in force (QQQ hold + 15% vol target): Sharpe 1.085 (95% CI 0.41 to 1.76). Deflated Sharpe 0.91 at N=154, 0.96 at N=34 (bar 0.95). PBO 0.75 to 0.85. | 75 |
| Gate | The rule in force fails the return limb on 2016-2024 (221% vs SPY 246%); its drawdown ratio is 0.53. The only pass (QQQ weekly 26, 0010) passes in 2 of 9 calendar years and fails with 2020 removed; bootstrap P(pass) is 0.29. | 85 |
| Loop | On zero-edge data the grid's pick-the-best step passes the gate in 19-30% of runs. Rule changes have no evidence bar. The verifier did not re-run these simulations, so treat them as an order of magnitude. | 60 |
| Paper power | 3 months of paper detects only about 79%/yr excess over SPY. An edge of Sharpe 0.3-0.5 needs decades of data. | 70 |
| Fills | No paper fills yet, so the gap between simulator and paper is unmeasured. Cost drag of the rule in force is about 5 bps/yr and does not decide the gate. | 85 |
| Loss spikes | Measured only by max drawdown. CVaR95, Ulcer and worst-21d disagree between rules. | 80 |
| Holdout | Result files for 0001 and 0002 run to 2026-12-02 and so span the holdout for SPY buy-and-hold and SPY 10-month trend. Only their start and end fields were read. | 85 |
| Reproducibility | Stored rows of 0003-0005, 0009 and 0011 (68 rows) do not reproduce with the current engine. | 75 |

## Proposed changes

Owner calls, now in `docs/QUESTIONS.md` (Q-AUD-1 to Q-AUD-6) with options and recommendations:

- the loss-spike measure;
- the evidence bar for daily rule changes;
- the purpose of paper trading and the review date;
- whether to accept the Proposed ADRs;
- the holdout status;
- runtime drawdown limits.

Engineering items are proposals, not yet built:

- trial registry;
- `engine/overfit.py`, promoted from `scripts/analyze_checkin.py`;
- a sealed holdout file;
- a loss-metric basket;
- data and commit hashes in result files;
- same-basis benchmarks.

They are listed in `plan/AUDIT.md` as `[needs-user-call]` rows.
