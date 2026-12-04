# ADR-0005: Budget $2,000, refills at the owner's discretion, permanent stop at $2,000 lost

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

Round 1 asked how much real money the experiment may use and when it ends for good. These numbers go into the charter and `config/limits.yaml`.

## Decision

The budget is $2,000. The owner may refill after losses as they see fit. The experiment stops for good once total real-money losses reach $2,000, counting all deposits and refills ("$2,000 lost total, ever").

## Options considered

- Budget: $500, $2,000 (chosen), $5,000.
- Top-ups: never; once by a new ADR; any time. Owner's answer: "I'll refill as seen fit".
- Stop: $1,000, $2,000 (chosen), $4,000.
- Stop with refills: $2,000 lost total ever (chosen); $2,000 per refill; stop rises with refills.

## Evidence

- `research/practitioner-pass.md` line 20: shorting needs $2,000 of margin equity at any broker.
- Round 0: the money is spare and losing it all affects nothing else (`docs/interview/round-0.md`).

## Consequences

- Worst-case real loss is $2,000. Refills can extend the run but cannot raise that.
- The risk governor tracks cumulative realised and unrealised loss across all deposits.
- A $500 first stake (ADR-0006) is below the shorting minimum.

## What would change this

The owner choosing a different budget or stop in a new ADR.
