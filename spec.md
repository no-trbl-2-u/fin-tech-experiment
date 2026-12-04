# fintech: spec

Written 2026-12-04 at nexus adoption, from what the repo already is. It describes; it does not decide. `CHARTER.md` and the accepted ADRs are binding (`CLAUDE.md`), and where this file disagrees with them, they win.

## Product

In the owner's words (2026-12-04):

> I would like agent-driven trading run inside a simulator on at least a daily basis to generate data that gets used to recursively tune the agent's trading ability ultimately resulting in a project that autonomously trades on my behalf.

A paper-trading engine with a risk governor in plain code, and a daily loop in which Claude reads each day's simulation and paper results and changes the paper-trading rules (ADR-0030). The goal is to find a strategy that beats the S&P 500 in simulation and on paper before any real money moves (`CHARTER.md` s1).

## Audience

One person: the owner. Spare money, about one hour a week once runs are weekly (`CHARTER.md` s7). No other users, no accounts, no public surface.

## Scope

**Built** (details in `plan/CURRENT-STATE.md`):

- Append-only, hash-chained ledger.
- Risk governor that reads `config/limits.yaml` and fails closed; STOP flag.
- Simulated broker with spread and slippage; Alpaca paper adapter; reconciliation.
- Data layer with a clock gate; verified daily price files.
- Control strategies, backtest, metrics, grid runner, Monte Carlo.
- Daily paper run, forward simulation, alerts, weekly heartbeat.
- Check-in dashboards as Claude artifacts.

**Queued** (the specs in `plan/`):

- The stop flag failing closed on Windows, and the gate running on the owner's PC.
- Specs for the governor and the stop flag.
- Detecting deleted trailing ledger records.
- Notional buys on Alpaca paper, so paper matches the simulator.
- A simple options fill model.
- A QuantConnect re-run for finalists.
- The check-in dashboard as a static page in the repo.

**Later, and only by the owner's ADR:** the live adapter, a real-money broker, live keys, the first $500 stake (`CHARTER.md` s2, s3, s9).

**Never:** news trading (ADR-0012). Any trade in ANT (ADR-0003). Shorting, until a buy-only strategy passes stage 1 (ADR-0010). An agent placing a real order or moving money.

## Stack

Python 3.12. A small core of our own in `engine/` plus pyyaml, pandas, alpaca-py and exchange_calendars (ADR-0015). pytest. GitHub Actions for scheduled runs (ADR-0014). The nexus kit's own scripts are Node and pnpm.

## Contracts that must not break

- `config/limits.yaml`: the owner's limits. The governor reads it.
- The ledger's JSON Lines format and hash chain.
- Branches `paper-ledger`, `paper-config` and `daily-sim`, and the workflows that write them.
- The runners' command lines: `scripts/run_backtest.py`, `run_grid.py`, `daily_paper_run.py`, `fetch_bars.py`, `forward_sim.py`.
- The component contracts in `docs/specs/`.

## Non-goals

- No hosted service, no database, no paid data or hosting (`CHARTER.md` s3).
- No unattended AI with an API key (ADR-0020).
- No outside app with order permission (ADR-0026).
