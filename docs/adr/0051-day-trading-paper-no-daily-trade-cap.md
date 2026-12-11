# ADR-0051: The day-trading paper stage has no daily trade cap

- Status: Proposed
- Date: 2026-12-11
- Decided by: owner (stated in chat 2026-12-11; becomes Accepted only when the owner sets it)

## Context

ADR-0049 item 2 set at most 3 trades a day for the day-trading paper pot. The owner said the point of the day trader is to buy and sell frequently, and chose "drop the cap" when asked.

## Decision

Supersedes ADR-0049 item 2 for the trade-count limit only. `config/daytrade.yaml` sets `max_trades_per_day: null`: no daily cap on entries. Every other ADR-0049 limit stays: 0.5% of the pot at risk a trade ($10), $500 per position, long only, whole shares, the entry window, and the charter's drawdown stops (daily loss stop, de-risk, halt). A positive integer in the key sets a cap again.

## Options considered

- Keep 3: rejected by the owner.
- Raise to a larger number: not chosen by the owner.
- No cap: chosen.

## Evidence

- `docs/adr/0049-ai-day-trading-paper-stage.md` item 2 (the cap being replaced).
- `docs/experiments/analysis-day-trader-skill-2026-12-08.md`: the pack's own example averages -0.062 R before costs on 28 trades. More trades means more cost drag and no evidence of an edge. Confidence 60 that this matters at paper scale.
- Missing: no past-data test of an AI that picks day trades at a higher count.

## Consequences

- Entries are limited only by cash, the $500 position cap, the entry window and the loss latches. The daily loss stop ($60) now does the work the trade cap did.
- `status` shows `trades_remaining: null` and `max_trades_per_day: null`.
- The dry session has no trade-count limit on `buy --dry` calls; the skill says to use judgement.
- Code: `engine/daytrade/config.py` and `pot.py` accept null. Tests pin a cap of 3 to keep their numbers.

## What would change this

A day-trading paper result that shows cost drag or loss-stop hits driven by trade count; the owner asking for a cap.
