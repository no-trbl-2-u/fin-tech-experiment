---
date: 2026-12-10
---

## Decisions
- **D?dt-pack-role** · 2026-12-10 · The day-trader-skill pack joins the day-trading track as a reference: our engine replays its rules from their plain-words description, and plan 29's past-data run is the simulation that scores them. Nothing of the pack is imported into the engine; it stays installed outside it for manual play (ADR-0028 item 5). *Why:* the owner left the choice to Claude (`docs/interview/round-7.md`, question 1); the pack reads Yahoo bars, has no cost model and is built around a person approving each order, so it cannot run unattended or be scored against SPY as it is (`docs/experiments/analysis-day-trader-skill-2026-12-08.md`). Confidence 70. Queue as `[needs-user-call]`.
- **D?dt-adr-0048-proposed** · 2026-12-10 · ADR-0048 (a day-trading track: simulated first, then paper orders on the existing paper account) is Proposed from the owner's round-7 answers. Only the owner accepts it. No paper-stage spec is plotted until it is accepted and its open items (pot size, loss limits, who sends orders and when, the live bar feed) are answered. Queue as `[needs-user-call]`.
