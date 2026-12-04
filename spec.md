# fintech: spec

Status: v0 draft, foundation batch only (2026-12-04). Spine and surface sections are added by the next two pre-spec batches.

Pre-spec interview ran on 2026-12-04; AskUserQuestion was permitted under the pre-spec carve-out. From the final pre-spec commit forward, autonomy resumes.

## Pitch

In the owner's words (2026-12-04):

> I would like agent-driven trading run inside a simulator on at least a daily basis to generate data that gets used to recursively tune the agent's trading ability ultimately resulting in a project that autonomously trades on my behalf.

One line: an AI trading agent that practises in a simulator every day, is tuned on what those runs show, and ends as a system that trades for the owner unattended.

## Audience

One persona: the owner. One person, spare money that is never needed back, daily check-ins early on and about one hour a week once it runs smoothly (`docs/interview/round-0.md`). There are no other users, no accounts and no public surface.

## Goal and yardsticks

- Goal: end the first year ahead of a savings account (ADR-0002, proposed).
- Two yardsticks: a savings rate (the goal) and an index fund (what doing nothing would have earned).

## Version 1 scope: the harness

Version 1 is ROADMAP build steps 1 to 5. It trades no chosen strategy and touches no real money.

1. Append-only log of every decision, order and fill.
2. Risk governor in plain code, outside the AI, able to refuse any order. It refuses any order for the owner's Anthropic shares (ADR-0003, proposed).
3. Simulated broker with spread, slippage and tax.
4. Data layer with a clock gate: a strategy at simulated 10:00 sees only data stamped before 10:00.
5. Two control strategies: buy and hold, and a simple trend rule.

Built and tested against the project's own simulator, with Alpaca's practice account as a second check (ADR-0004, proposed).

## Out of version 1

- The AI agent trading in the simulator, and the daily run that feeds its tuning. This is the centre of the pitch and the first thing after version 1.
- The chosen strategy (build step 6).
- The cockpit (build step 7).
- The live broker adapter and any real-money trading (build step 8).
- Options, shorting and crypto, until the owner's interview settles asset scope.

## Data

Local files on the owner's PC: the append-only log and price data as files or SQLite, kept outside git. No hosted database. In nexus's terms the data variant is `none`.

## Open, and not decided by this spec

These belong to the owner's interview (`ROADMAP.md` phase 2) and `docs/QUESTIONS.md`. The spec does not fill them.

- Budget and hard limits (charter, phase 4).
- Asset scope, shorting (Q4) and crypto (Q5).
- Approval mode: unattended from the start, or after the test gates (Q3).
- Which strategy the agent trades.
- How "recursively tune" is kept from fitting noise. ROADMAP foundation 2 says every tuning attempt is counted and capped, and that AI decisions are scored only on data after the model's training cutoff. The pitch asks for continuous tuning. The two have to be reconciled before the tuning loop is specced.

## Boundaries carried from CLAUDE.md

- Agents do not place, cancel or modify real orders, and do not move money. The owner arms live trading.
- No credentials, API keys or account numbers in the repo, in logs or in chat.
- No test result counts unless its hypothesis and pass/fail numbers were written down before the run.
