# Test plan: four stages and gates

Rank 4 in `CLAUDE.md`. Numbers here are copied from `CHARTER.md` s1 and s5. If they ever differ, the charter wins.

## The gate (every stage)

A strategy passes only if, after costs and over the same dates as SPY (`CHARTER.md` s1, ADR-0019):

| Test | Pass if |
|---|---|
| Return | At least SPY's return (0 points behind) |
| Largest drop | At most 75% of SPY's largest drop |
| Tail loss (CVaR95) | CVaR95 of daily returns at most 75% of SPY's CVaR95 over the same dates (ADR-0035) |

All three at once. Reported, not gated: rolling-21-day CVaR95, Ulcer index, worst 21-day return, time under water, Calmar (ADR-0035). Pass and fail numbers are written in `docs/experiments/` with each run (`CHARTER.md` s5; ADR-0030: no pre-registration is required). Reports show return before tax and after tax; tax never changes trades (ADR-0025).

## The four stages

| Stage | What | Inputs | Window | Source |
|---|---|---|---|---|
| 1. Backtest | Rules only, costs included, no AI | Daily bars in `data/raw/`, `config/limits.yaml`, `config/costs.yaml`, SPY as benchmark | Tuning: all available history minus the newest 2 years. Holdout: the newest 2 years, used once on the finalist the owner picks. | `CHARTER.md` s5; ADR-0011, 0019, 0024, 0025 |
| 2. AI on paper | AI proposes paper trades inside a session; the governor checks them | Live and later data | Data after the model's training cutoff only | `CHARTER.md` s5; ADR-0020 |
| 3. Paper trading | Full system, live prices, virtual $2,000. A plumbing and gross-failure check, not an edge test (ADR-0037) | Alpaca paper account, free IEX data | At least 1 month | `CHARTER.md` s3, s5; ADR-0006, 0022, 0024, 0037 |
| 4. Live stake | $2,000 a track, broker statement matches the ledger | Real account | Not set | `CHARTER.md` s5; ADR-0064 |

Stage 4 needs the owner to arm live trading and is blocked on Q6 and Q11 (`CHARTER.md` s4, s9).

## Stage 3 in detail (ADR-0037)

Stage 3 passes on three checks:

- At least 30 paper fills, to measure the gap between simulated and paper fills.
- Drawdown at most 75% of SPY's over the same dates.
- Return shortfall against SPY inside the tracking-error confidence interval.

It does not require beating SPY on return. A few months of paper cannot show an edge. Edge evidence comes from long-history replication and the forward record. The minimum stays 1 month (ADR-0006).

Power (source: `results/analysis-audit-2026-12-05/workflow-result.json`, research stream; Lo 2002). Excess return over SPY that paper can detect at 80% power:

| Paper length | Detectable excess over SPY |
|---|---|
| 3 months | about 79% a year |
| 12 months | about 40% a year |

Years of daily data needed to detect an information ratio edge:

| IR edge | Years needed |
|---|---|
| 0.3 | about 72 |
| 0.4 | about 42 |
| 0.5 | about 28 |

Runtime limits in paper and live (ADR-0038): daily loss stop 3%. De-risk to 50% exposure at 15% below peak, until back within 10% of peak. Halt at 22% below peak, latched until the owner clears it. A permanent stop latches.

## Stage 1 in detail

**Window.** Tuning history is everything available (Alpaca free ETF data starts 2016; crypto is shorter), less the newest 2 years. The holdout is fixed before tuning and is not a dashboard knob (ADR-0025). The grid runner removes holdout bars before any strategy sees them and refuses a holdout under 2 years (`docs/specs/grid.md`).

**Attempts.** Every asset-and-strategy pair and every knob combination counts, failures too (ADR-0011). The 50-combination check-in grid cap (ADR-0024) is lifted by ADR-0030; the runner's size check against the registered grid size stays. The runner refuses a grid whose size differs from the registered "grid size" (`docs/specs/grid.md`, `tests/test_grid.py`). A failed gate also counts as an attempt (ADR-0025).

**Before a run (log it).** Pre-registration is not required and there is no attempt cap (ADR-0030); the attempt count is still reported. Copy `docs/experiments/0000-template.md` to the next number and fill it in before the run (`docs/experiments/README.md`):

| Field | Content |
|---|---|
| hypothesis | One sentence that can be wrong |
| metric | What is measured, dates, SPY as benchmark, after costs |
| pass/fail numbers | The gate numbers above, as numbers, cited to the charter |
| data window | Data file, tuning dates, holdout dates, limits and costs files |
| attempt count so far | Including this run and all earlier tries |
| status | `shakedown` or `counts`; new entries default to `counts` (ADR-0030) |

Limits (position, per-trade risk, daily stop 3% per ADR-0038) are locked per experiment before it runs (ADR-0017). After the run, fill in only "Result". Never edit the hypothesis, numbers or window after seeing a result; a changed idea is a new entry (`docs/experiments/README.md`).

**Check-in grid.** Register a grid, then run `scripts/run_grid.py` on the tuning window. Verdicts are labelled "tuning-window only, not a pass" (`docs/specs/grid.md`). The dashboard shows tuning years only (ADR-0019).

**Order of events for a finalist.**

1. Grid results on tuning years; owner picks one finalist (ADR-0019, ADR-0020).
2. Re-run the finalist on QuantConnect, independent, no account link (ADR-0026). A large gap in return or drawdown blocks it until explained.
3. Run the holdout once (ADR-0019, ADR-0025). The holdout bars sit in a sealed file (ADR-0039). SPY buy-and-hold and SPY 10-month trend are exposed: experiments 0001 and 0002 spanned the holdout.
4. If both gate numbers pass, the owner advances the stage and an ADR records it (`ROADMAP.md` phase 6; ADR-0001 says only accepted ADRs bind).

## Failing and moving on

| Event | What happens | Source |
|---|---|---|
| Failed gate | Back one stage (paper fail goes to backtest, live fail goes to paper). The failure counts as an attempt. Not tuned around. Paper rule changes follow the ADR-0036 evidence bar. | ADR-0025; `CHARTER.md` s5 |
| Same strategy fails the same stage again and again | A reason to revisit that rule | ADR-0025 |
| No pass 3 months after signing | Forced re-scope by a new ADR | `CHARTER.md` s6; ADR-0021 |
| A live track 25% below the money put into it ($500 on $2,000) | That track back to paper | `CHARTER.md` s4; ADR-0064 |
| A live track worth less than half the money put into it | That track ends for good | `CHARTER.md` s4; ADR-0064 |
| $2,000 total real losses | Experiment ends | `CHARTER.md` s4; ADR-0005 |

## Status today

- Experiments 0001-0020 are logged in `docs/experiments/README.md`; most are `shakedown`. 0001 and 0002 used placeholder costs and their result files span the sealed holdout (ADR-0039): do not use them as evidence.
- The daily paper loop runs under ADR-0030, with rule changes held to the ADR-0036 bar (at least 60 forward sessions for a challenger, at least 20-session dwell, at most 1 change per 20 sessions, Deflated Sharpe at least 0.95 with the trial-registry N, beat a 'never change' shadow, not fragile at 2x costs; owner override).
- Known limit: costs are placeholders, so no result can count until they are measured or the owner accepts them. Not covered by any ADR; see `docs/QUESTIONS.md`.
