# ADR-0044: Crypto is simulated first, then traded inside the same sleeve as the other trades

- Status: Proposed
- Date: 2026-12-08
- Decided by: owner (round 6, `docs/interview/round-6.md`, item 2)

## Context

ADR-0010 puts crypto in scope for the simulator and for paper trading. Nothing trades it. The daily loop's eight candidates are all SPY or QQQ, and the one Bitcoin baseline in the daily simulation has never produced a number. The owner asked how to get crypto working. The sleeve is the virtual $2,000 the engine trades inside the paper account (ADR-0024).

## Decision

For now crypto rules run in the daily simulation only, and no crypto order is sent. The end state is crypto traded alongside the other trades inside the same $2,000 sleeve. There is no second sleeve. The owner's words: "For now, simulate only, but ultimately, I don't want them separate. I want it being traded alongside the other trades using the same 2k".

## Options considered

- Simulate only for now, the same sleeve later (chosen).
- A second paper sleeve for crypto: real paper fills sooner. The owner does not want them separate.
- Replace the QQQ rule with a crypto rule: the ADR-0036 bar blocks a change until about March 2027.

## Evidence

- BTC and ETH, held or on a 26-week trend, each failed the gate's drop limb on 2021-2024: drawdowns 1.6x to 3.2x SPY's against a limit of 0.75x (`docs/experiments/0012-crypto-grid.md`). About four years of data; weak either way.
- The crypto spread and slippage in `config/costs.yaml` are guesses. No crypto result counts as evidence until they are measured.
- BTC/USD is active and tradable in the Alpaca paper account (asset lookup, 2026-12-08; confidence 95).

## Consequences

- Plan spec 20 makes a crypto pair a candidate in the forward simulation and guards the paper run against a crypto rule.
- The same sleeve needs a paper run that holds several symbols of two asset classes. It holds one US stock symbol today. That work is not queued until a crypto rule passes the gate.
- Before any crypto order: limits for a mixed sleeve, the split between stocks and crypto, the day boundary for the daily loss stop, and weekend running. Each is the owner's.

## What would change this

- A crypto rule passing the gate: the mixed sleeve is then planned.
- Measured crypto costs far above the guesses.
- The owner wanting paper fills before a rule passes.
