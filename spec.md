# fintech: spec

Status: v1 of the spec, from the pre-spec interview of 2026-12-04 (two batches: foundation, then spine and surface merged).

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

## Stack

- Language: Python. Alpaca's official SDK (`alpaca-py`) is Python.
- The nexus kit's own scripts run on Node and pnpm, so the repo carries two toolchains.
- Framework, test runner, backtesting library and data vendors are not pinned. They are tooling ADRs (ROADMAP phase 5) and the first build chunks.

## Where it runs

In the owner's words: "This PC for now, but the GH repo is configured to handle GH actions, so we can do it there as well. We also have cloudflare if we need an intermediary for data storage. The GH repo is private, so we'll just have to be cognizant of the action minutes."

- Now: the owner's PC, on a schedule, beside the local log and price files.
- Later options, not built in version 1: GitHub Actions for the runs (private repo, so action minutes are a budget), Cloudflare as a data store between the two.
- No public deploy. Nothing is hosted.

## The tuning loop (after version 1)

Asked how daily simulator results may change the agent, the owner answered:

> Everything, literally everything, the nexus harness, the rules engine, everything. (The only caveat is that if the agent discovers a "law" to add to the ADR, it needs to be run past me first)

- The agent may change any part of the system from simulator results, including the nexus harness and the rules engine.
- A new "law", meaning anything that would be recorded as an ADR, is proposed to the owner first.

Claude's reading, not the owner's words, and logged for confirmation in `plan/AUDIT.md`:

- Existing ADRs and the CLAUDE.md boundaries are already laws, so the loop does not change them on its own: the Anthropic-share block, no real orders by agents, no credentials in the repo.
- Free tuning and counted tests can coexist. The loop tunes freely; a result only counts toward a stage gate if its hypothesis and pass/fail numbers were written before the run and it is scored on data the agent was not tuned on.

## Not applicable to this product

No sign-in, no user tiers, no user-generated content, no moderation, no hosting provider, no visual system in version 1 (the cockpit is later), no content cadence. Voice for anything written to the owner: plain words, short sentences, every term defined the first time it appears.

## Open, and not decided by this spec

These belong to the owner's interview (`ROADMAP.md` phase 2) and `docs/QUESTIONS.md`. The spec does not fill them.

- Budget and hard limits (charter, phase 4).
- Asset scope, shorting (Q4) and crypto (Q5).
- Approval mode: unattended from the start, or after the test gates (Q3).
- Which strategy the agent trades.
- Whether "everything" in the tuning answer covers the risk governor's limits (see Claude's reading above).

## Boundaries carried from CLAUDE.md

- Agents do not place, cancel or modify real orders, and do not move money. The owner arms live trading.
- No credentials, API keys or account numbers in the repo, in logs or in chat.
- No test result counts unless its hypothesis and pass/fail numbers were written down before the run.
