# ADR-0010: Simulate and paper-trade every asset class except shorting; real money only where the gate passes

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

Round 2 asked which assets are in scope for version 1. The owner wants to "fan out and sim against everything I can to determine where it's best to put my money".

## Decision

ETFs, single stocks, crypto and options are all in scope for the simulator and paper trading. Shorting is excluded for now. Real money goes only into an asset and strategy that has passed the index gate (ADR-0007), each chosen by a later ADR.

## Options considered

- Stocks and ETFs: ETFs only; ETFs live with stocks on paper; ETFs and single stocks. Answered with the wider scope above.
- Crypto: out; paper only (chosen at first); in.
- Options: out (the research advises this for version 1); paper only (chosen at first); in.
- Shorting: not sure yet. Stays in Q4.

## Evidence

- `research/practitioner-pass.md`: Alpaca costs. Stocks and ETFs $0 commission; crypto about 0.15-0.25% per side (confidence 85).
- `findings-dump/DECISIONS.md` and the briefing advise leaving options out of version 1.
- Alpaca paper account read on 2026-12-02: options level 3, crypto active, shorting enabled.

## Consequences

- The engine supports several asset classes. Crypto trades 24/7 and options expire, so it needs calendars and expiry handling.
- More attempts mean more chance of a lucky false pass. ADR-0011 controls that.
- The first live stake ($500, ADR-0006) is too small to short in any case.

## What would change this

Simulation showing an asset class cannot be modelled honestly (for example, option fills); the owner deciding on shorting (Q4).
