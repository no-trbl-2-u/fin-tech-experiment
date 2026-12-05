# ADR-0034: A scheduled Claude run may write the AI trader's daily decision file

- Status: Accepted
- Date: 2026-12-04 (accepted by the owner 2026-12-05)
- Decided by: owner

## Context

Spec 12 (`plan/12-agent-paper-trader.md`) adds an AI paper trader to the forward simulation. Once a day Claude writes a decision file: target holdings and a reason. Plain code then replays that file through the same simulator and governor as any rule. Nothing in it reaches a broker.

ADR-0020 point 4 says the AI paper trial runs "inside these sessions", and point 5 says "No unattended AI and no API key". The daily loop runs as a scheduled task with nobody present, so chunk 12.4 could not be built without the owner's answer.

Asked on 2026-12-04 whether a scheduled, unattended Claude run may write that file, the owner answered: "Yes, on the subscription".

## Decision

1. A scheduled Claude Code session, on the owner's subscription and with no API key, may write the AI trader's daily decision file with nobody present.
2. The decision file is the AI trader's only output. It goes to the `paper-config` branch. Code checks it and refuses a file dated for a session that has already opened.
3. The AI trader is scored in the simulator only. It never reaches the paper account, a broker, a connector or an outside app (ADR-0026 stands).
4. ADR-0020 point 5 still rules out an API key. This ADR replaces "no unattended AI" for this one file only.

## Options considered

- Yes, on the subscription (chosen).
- Only with the owner present: the AI trader would skip every day the owner is away, and those days count as "hold".
- Not sure yet: chunk 12.4 stays held.

## Evidence

- `research/pitch-sweep-2026-12-04/README.md`: the sweep's findings on AI traders are mixed to discouraging; no public AI agent has beaten buy-and-hold after costs over six months or more (`research/verify/V5-strategy-edge.md` (g)). This is why the trader is scored on paper in the simulator and nowhere else.
- No evidence was gathered on how an unattended run fails in practice. The first weeks of decision files are that evidence.

## Consequences

- Chunk 12.4 can be built: the daily loop writes one decision file a day.
- A day the scheduled run fails is a "hold" day for the AI trader; it cannot be backfilled.
- The AI trader counts as one rule tried in the luck panel.
- Nothing changes for real money: arming live trading and choosing a real-money strategy stay the owner's (`CHARTER.md` s9).

## What would change this

A decision file that the checker lets through and should not have. Any path from the decision file to an order outside the simulator. A wish to let the AI trader drive the paper account (a new ADR).
