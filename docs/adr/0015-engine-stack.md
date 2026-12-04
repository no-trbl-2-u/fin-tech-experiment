# ADR-0015: Engine stack is a small Python core of our own plus four light libraries

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The owner asked to check existing open-source projects before building ("make sure we're not reinventing the wheel"), then asked which option allows the most customization.

## Decision

Python. Reuse `alpaca-py` (Alpaca data and paper orders), `exchange_calendars` (market sessions) and `quantstats` or `empyrical-reloaded` (drawdown and SPY comparison). Write ourselves: the append-only log, risk governor, simulated broker, clock-gated data layer and control strategies.

## Options considered

- Survey stack (chosen; Claude's favourite, confidence 80): most customization, MIT or Apache licences, light on RAM. About 600 lines are ours.
- NautilusTrader: best fill realism, customizable inside its rules; no Alpaca adapter, about 170 MB, steep.
- Lumibot: least code, Alpaca paper built in; GPL-3.0, heavy dependencies, fills outside our control.
- QuantConnect LEAN: mature; needs Docker and .NET, no slippage in Alpaca backtests, and a paid tier to run live locally.

## Evidence

`research/repo-survey.md` (2026-12-02): licences and release dates from PyPI; GitHub pages through a summarising tool; RAM not measured. Comparison page: claude.ai artifact "Engine Stack Options" (private).

## Consequences

- Every safety rule is in code we test.
- The simulated broker has to model spread, slippage and tax itself.
- Options and shorting need more simulation work later.

## What would change this

Options or shorting needing order-level fills we cannot model simply (then NautilusTrader); Alpaca terms or outages (ADR-0004).
