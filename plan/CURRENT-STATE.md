# Current state — 2026-12-04

> Baseline at nexus adoption. This was `PLAN.md` until
> 2026-12-04 (ADR-0031, proposed); its tables are kept below as
> written. It is history: the loop does not maintain it. What
> is still to build lives in `plan/README.md` and the specs
> beside it. If this file disagrees with the charter, an
> accepted ADR or a spec, they win.

## Checked at adoption

- Stack: Python 3.12, a small core of our own in `engine/` plus pyyaml, pandas, alpaca-py and exchange_calendars (ADR-0015). Tests: pytest.
- Tests: 326. On the owner's PC (Windows, Python 3.14) 325 pass and 1 fails: `test_unreadable_stop_flag_counts_as_stopped`. The stop flag reads as "not stopped" on Windows when its parent path is a file. Spec 01 fixes it.
- CI: `tests.yml` runs pytest on every pull request and push to `main` (ADR-0016). The GitHub API reports `main` as not protected, so the check is not required to merge.
- Runs: GitHub Actions workflows `paper-run`, `daily-sim`, `heartbeat`, `verify-data`. The daily loop skill (ADR-0030, proposed) tunes the paper rules on the `paper-config` branch.
- Data: 6 verified symbols in `data/verified/`, 5 long-history series in `data/long/`.
- Experiments: 17 entries in `docs/experiments/`; attempt count 154.
- Rows below that have gone stale since they were written: grids have been run (`results/grid-0003.json` to `grid-0016.json`); more than SPY is stored; ADR-0030 removed pre-registration and the attempt cap.

## Conventions worth keeping

- One module per component in `engine/`, one spec per component in `docs/specs/`, one test file per module.
- Amounts and limits come from `config/`, never from code. The governor fails closed.
- Commit subjects are free-form sentences. Each run is logged in `docs/experiments/`.
- No network and no broker calls in tests.

## The plan as it stood (from PLAN.md)

Status judged from the code and tests in the repo on 2026-12-04. Build order comes from `ROADMAP.md` phase 5.

## Ground rules (from the charter)

- Paper only. Claude builds, backtests, paper-tests. Agents never place real orders or move money (`CHARTER.md` s8, s2).
- The risk governor is plain code outside the AI and fails closed (`CHARTER.md` s4, ADR-0013). Limits live in `config/limits.yaml` (`CHARTER.md` s4).
- Free data and hosting only (`CHARTER.md` s3, ADR-0009, ADR-0022).
- Every run is registered in `docs/experiments/` first; every combo is an attempt (`CLAUDE.md`, ADR-0011).

## Milestones

| # | Milestone | Status | Spec | Code and tests (evidence) | What is left |
|---|---|---|---|---|---|
| 1 | Append-only log of decisions, orders, fills | Done | `docs/specs/reconcile.md`, `fetch.md` (ledger branch) | `engine/ledger.py`, `engine/ledger_branch.py`; `tests/test_ledger.py`, `test_ledger_branch.py` | Known gap: deleted trailing records not detected (`engine/README.md`). |
| 2 | Risk governor | Done (limits still stand-ins in part) | none dedicated; `docs/specs/sim-broker.md` | `engine/governor.py`, `config/limits.yaml`, `engine/stop.py`; `tests/test_governor.py` | Max order size and orders per day are stand-ins; a drawdown halt is undecided (`CHARTER.md` s9). Specs for governor and stop flag are missing. |
| 3 | Simulated broker with spread, slippage, tax | Partly | `docs/specs/sim-broker.md` | `engine/broker.py`, `config/costs.yaml`; `tests/test_broker.py`, `test_fractional_crypto.py` | Costs are placeholders, not measured. Tax is a flat rate in `tax_report()` only. See items A and B below. |
| 4 | Data layer with clock gate | Done | `docs/specs/data-clock-gate.md`, `fetch.md` | `engine/data.py`, `engine/fetch.py`, `scripts/fetch_bars.py`, `data/raw/spy_daily.csv`; `tests/test_data.py`, `test_fetch.py` | SPY file was hand-copied; verify with `fetch_bars.py --compare`. Crypto day boundary unchecked. Only SPY is stored. ADR-0023 T3 asks for a verified CSV per symbol. |
| 5 | Control strategies: buy and hold, trend | Done | `docs/specs/strategies.md`, `backtest-metrics.md` | `engine/strategies.py`, `engine/backtest.py`, `engine/metrics.py`, `scripts/run_backtest.py`; `tests/test_strategies.py`, `test_backtest.py`, `test_metrics.py`, `test_run_backtest.py` | Shakedown runs 0001 and 0002 only; they count for nothing (`docs/experiments/`). |
| 5b | Check-in grid runner (50 cap, holdout fence) | Done | `docs/specs/grid.md`, `docs/checkins/README.md` | `engine/grid.py`, `scripts/run_grid.py`; `tests/test_grid.py` (50 cap, holdout never touched, size must match registration) | No grid has been run yet. Dials today: position, daily stop, per-trade risk, cost multiplier, plus the tax dial (reports only). |
| 6 | The chosen strategy | Not started | none | none | Owner picks later, from dashboard results (ADR-0020). |
| 7 | Cockpit: results vs index, limits, STOP | Partly | `docs/specs/alerts.md` | STOP flag `engine/stop.py`; alerts `scripts/alerts.py`, `tests/test_alerts.py`; no dashboard code | Check-in dashboard (item C). |
| 8 | Live adapter | Not started | none | `engine/alpaca_adapter.py` is paper only and refuses `mode` other than paper | Item F. |
| P | Paper-trading plumbing | Done, manual only | `alpaca-adapter.md`, `daily-run.md`, `reconcile.md`, `alerts.md` | `engine/alpaca_adapter.py`, `engine/reconcile.py`, `scripts/daily_paper_run.py`, `.github/workflows/paper-run.yml`, `tests.yml`; `tests/test_alpaca_adapter.py`, `test_daily_paper_run.py`, `test_reconcile.py` | Schedule is commented out; only the owner enables it (`paper-run.yml`, ADR-0013/0016). Virtual $2,000 cap is in the runner (ADR-0024). |

Tests gate every merge to `main` (`tests.yml`, ADR-0016).

## Items still to build

| Item | Source | Status | Evidence | What is left |
|---|---|---|---|---|
| A. Tax dial, pre-tax and after-tax columns | ADR-0025; `CHARTER.md` s3 | Done in grid; dashboard pending | `after_tax_return()` in `engine/metrics.py`; grid output `tax_dial` and per-result `after_tax_total_return`, `realised_pnl`; `tests/test_metrics.py`, `tests/test_grid.py`; `docs/specs/grid.md` | Show it in the dashboard (item C). Flat rate on net realised gains; no carry-forward or wash sales. |
| B. Simple options fill model | ADR-0023 D11; ADR-0010 | Not started | The governor knows an options x100 multiplier (`engine/governor.py`); no option fills in `engine/broker.py` | Write a spec, then a simple fill model of our own. Revisit NautilusTrader only if it misleads (ADR-0023). |
| C. Check-in dashboard artifact | ADR-0020 (3); ADR-0022 T6 stage 1; `CHARTER.md` s7 | Done for check-in 1 | `docs/checkins/2026-12-04-dashboard.html` (published as a Claude artifact), data from `results/grid-0006.json` | Repeat per check-in. Stage 2 (static page in the repo) later. |
| D. QuantConnect finalist re-run | ADR-0026 | Not started | No code or spec | Only for the finalist, before the holdout. Rules must port to Python/LEAN. No account link, no orders. A large gap in return or drawdown blocks the finalist until explained. Cost not yet checked. |
| E. Weekly checker | ADR-0023 T12; ADR-0022 T7; `CHARTER.md` s6 | Done in code, dormant | `.github/workflows/heartbeat.yml` already covers it: Mondays 14:17 UTC, opens or updates a GitHub issue if the last ledger record is over 8 days old. It checks nothing unless repo variable `PAPER_RUN_ACTIVE` is `true`. `docs/specs/alerts.md` describes it. | Nothing to build. The owner sets `PAPER_RUN_ACTIVE` when paper-run is scheduled. No test covers the workflow. |
| F. Live adapter | `CHARTER.md` s2, s4, s9; ADR-0006, ADR-0013 | Not started, later | Paper adapter refuses live (`docs/specs/alpaca-adapter.md`) | Blocked on Q6 and Q11 (`docs/QUESTIONS.md`) and a passed gate. Armed by the owner only. |
| G. Notional buys on Alpaca | Experiment 0005; `engine/broker.py` | Sim done | The sim fills what the cash buys when the open is higher than the signal close | `engine/alpaca_adapter.py` still sends qty orders; switch fractional buys to notional market orders so paper matches the sim. |

## Undecided (do not build around these; ask the owner)

- Max order size and orders per day; a drawdown halt (`CHARTER.md` s9).
- Real-money broker, live keys, live runtime, SMS service, filing taxes: Q6, Q11 in `docs/QUESTIONS.md`.
- Shorting: Q4. Monthly ceiling for data and hosting: Q7.
- Real cost numbers (spread, slippage) and the options fill details: not covered by any ADR or spec.
- The QuantConnect plan and its cost (ADR-0026 says not yet checked).
- Tolerance for reconciliation (`docs/specs/reconcile.md`).
