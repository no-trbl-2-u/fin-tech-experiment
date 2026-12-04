# Test plan: four stages and gates

Rank 4 in `CLAUDE.md`. Numbers here are copied from `CHARTER.md` s1 and s5. If they ever differ, the charter wins.

## The gate (every stage)

A strategy passes only if, after costs and over the same dates as SPY (`CHARTER.md` s1, ADR-0019):

| Test | Pass if |
|---|---|
| Return | At least SPY's return (0 points behind) |
| Largest drop | At most 75% of SPY's largest drop |

Both at once. Pass and fail numbers are written in `docs/experiments/` before a run counts (`CHARTER.md` s5, `CLAUDE.md`). Reports show return before tax and after tax; tax never changes trades (ADR-0025).

## The four stages

| Stage | What | Inputs | Window | Source |
|---|---|---|---|---|
| 1. Backtest | Rules only, costs included, no AI | Daily bars in `data/raw/`, `config/limits.yaml`, `config/costs.yaml`, SPY as benchmark | Tuning: all available history minus the newest 2 years. Holdout: the newest 2 years, used once on the finalist the owner picks. | `CHARTER.md` s5; ADR-0011, 0019, 0024, 0025 |
| 2. AI on paper | AI proposes paper trades inside a session; the governor checks them | Live and later data | Data after the model's training cutoff only | `CHARTER.md` s5; ADR-0020 |
| 3. Paper trading | Full system, live prices, virtual $2,000 | Alpaca paper account, free IEX data | At least 1 month | `CHARTER.md` s3, s5; ADR-0006, 0022, 0024 |
| 4. Small live stake | $500, broker statement matches the ledger | Real account | Not set | `CHARTER.md` s5; ADR-0006 |

Stage 4 needs the owner to arm live trading and is blocked on Q6 and Q11 (`CHARTER.md` s4, s9).

## Stage 1 in detail

**Window.** Tuning history is everything available (Alpaca free ETF data starts 2016; crypto is shorter), less the newest 2 years. The holdout is fixed before tuning and is not a dashboard knob (ADR-0025). The grid runner removes holdout bars before any strategy sees them and refuses a holdout under 2 years (`docs/specs/grid.md`).

**Attempts.** Every asset-and-strategy pair and every knob combination counts, failures too (ADR-0011). A check-in grid has at most 50 combinations (ADR-0024). The runner refuses more, and refuses a grid whose size differs from the registered "grid size" (`docs/specs/grid.md`, `tests/test_grid.py`). A failed gate also counts as an attempt (ADR-0025).

**Before a run (pre-register).** Copy `docs/experiments/0000-template.md` to the next number and fill in, before the run (`docs/experiments/README.md`):

| Field | Content |
|---|---|
| hypothesis | One sentence that can be wrong |
| metric | What is measured, dates, SPY as benchmark, after costs |
| pass/fail numbers | The gate numbers above, as numbers, cited to the charter |
| data window | Data file, tuning dates, holdout dates, limits and costs files |
| attempt count so far | Including this run and all earlier tries |
| status | `shakedown` or `counts`; only the owner decides `counts` |

Limits (position, per-trade risk, daily stop) are locked per experiment before it runs (ADR-0017). After the run, fill in only "Result". Never edit the hypothesis, numbers or window after seeing a result; a changed idea is a new entry (`docs/experiments/README.md`).

**Check-in grid.** Register a grid, then run `scripts/run_grid.py` on the tuning window. Verdicts are labelled "tuning-window only, not a pass" (`docs/specs/grid.md`). The dashboard shows tuning years only (ADR-0019).

**Order of events for a finalist.**

1. Grid results on tuning years; owner picks one finalist (ADR-0019, ADR-0020).
2. Re-run the finalist on QuantConnect, independent, no account link (ADR-0026). A large gap in return or drawdown blocks it until explained.
3. Run the holdout once (ADR-0019, ADR-0025).
4. If both gate numbers pass, the owner advances the stage and an ADR records it (`ROADMAP.md` phase 6; ADR-0001 says only accepted ADRs bind).

## Failing and moving on

| Event | What happens | Source |
|---|---|---|
| Failed gate | Back one stage (paper fail goes to backtest, live fail goes to paper). The failure counts as an attempt. Not tuned around. | ADR-0025; `CHARTER.md` s5 |
| Same strategy fails the same stage again and again | A reason to revisit that rule | ADR-0025 |
| No pass 3 months after signing | Forced re-scope by a new ADR | `CHARTER.md` s6; ADR-0021 |
| Live loss of $125 on the first $500 | Back to paper | `CHARTER.md` s4; ADR-0021 |
| $2,000 total real losses | Experiment ends | `CHARTER.md` s4; ADR-0005 |

## Status today

- Only shakedown runs exist: 0001 (SPY buy and hold) and 0002 (SPY trend, 10 months). Both are `shakedown`, count for nothing, and used placeholder costs (`docs/experiments/`, `config/costs.yaml`).
- No counted run has happened. The grid runner is built and tested but has not been used.
- Known limit: costs are placeholders, so no result can count until they are measured or the owner accepts them. Not covered by any ADR; see `docs/QUESTIONS.md`.
