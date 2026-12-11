# ADR-0058: The daily paper slice is a $2,000 starting stake that compounds: orders are sized from the slice's own equity

- Status: Proposed (owner's answer, 2026-12-11)
- Date: 2026-12-11
- Decided by: owner

## Context

ADR-0024 made the daily paper run trade a virtual $2,000 inside the $100,000 Alpaca paper account, and "the paper runner caps buying power at $2,000 regardless of the $100,000 balance". The code sizes every order on `min(account equity, 2000)` (`scripts/daily_paper_run.py:286`), and `engine/strategies.py:344` sets each target at weight × that amount ÷ price. So the slice is held at $2,000: a gain above it is sold off at the next rebalance and a loss is bought back from the account's other cash. The stock day-trading pot (ADR-0051) and the crypto pot (ADR-0056) instead size from their own equity, so their profit stays in. Spec 25 question 6 (finding P4-A) asked this and was unanswered. On 2026-12-11 the owner asked whether the buy and hold track compounds like the two day traders, and answered "Compound like the others".

## Decision

The daily paper run sizes its orders from the slice's own equity: $2,000 plus the slice's realised and unrealised gains and losses, as `engine/slice.py` already measures it each run (24.6). After a gain the slice trades more; after a loss it trades less; no money moves in or out of it. This is spec 25 question 6, option (c), and changes ADR-0024's "caps buying power at $2,000".

## Options considered

- (a) Capped at the lower of the slice's equity and $2,000: not chosen; gains are still trimmed.
- (b) Fixed $2,000 each day, as built: not chosen; it differs from the two day-trading pots and from the simulator.
- (c) A starting stake that follows the slice's equity: chosen (owner, 2026-12-11).
- (d) Reset the paper account to $2,000: not chosen; the account also holds the two day-trading pots.

## Evidence

- `scripts/daily_paper_run.py:286` and `engine/strategies.py:344`, read 2026-12-11.
- `plan/25-loop-and-paper-path-fixes.md` question 6 and A18; `plan/24-engine-audit-fixes.md` "Order sizing on the slice".
- The interview rules ask for no favourite on a money question (rule 12); this dialog marked (c) "Recommended", because the owner's standing preference is a recommendation on every question. Recorded so the owner can weigh it.

## Consequences

- The three tracks (buy and hold, stock day trader, crypto trader) each start at $2,000 and compound, so a comparison between them is like for like.
- The simulator already assumes a compounding stake, so the paper run and the simulation size the same way.
- The charter's limits still bound every order. ADR-0046 (in paper, the limits measure the $2,000 slice) is still Proposed; 24.8 stays held on it.

## What would change this

- The owner choosing a fixed or capped size, or a reset paper account.
- A slice equity that cannot be read reliably from the ledger (then the run must refuse to size, not fall back to $2,000).
