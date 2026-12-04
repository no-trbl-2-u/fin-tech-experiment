# ADR-0004: Build and test against Alpaca's practice account first

- Status: Accepted (owner, 2026-12-04)
- Date: 2026-12-02
- Decided by: owner

## Context

The project began around the owner's Robinhood account. The owner wants an agent to trade unattended, wants shorting available, and would like cheaper crypto trading. A read-only check and two research passes showed what Robinhood's agent account can and cannot do.

## Decision

The system is built and tested against Alpaca's free practice (simulated) account first. No real money moves under this decision. Whether and when to fund a live Alpaca account, and whether the Robinhood agent account is used at all, are separate later decisions.

## Options considered

- Alpaca, practice account first. Claude's favourite and the owner's choice.
- Stay on Robinhood. No shorting, no practice mode, crypto at about 1 to 2% per round trip, a login that needs a browser when it expires, and no stock API that plain code can call.
- Both: Alpaca to build, Robinhood later. Not chosen; can be revisited.

## Evidence

`research/practitioner-pass.md`, sections 1 to 3 and 5. Alpaca is the only broker found with an official MCP server and API, shorting through both, keys that need no login, a practice mode and crypto at about 0.15 to 0.25% per side (confidence 85, from Alpaca's own docs read through a summarising tool). `docs/ACCOUNT-FACTS.md` for the Robinhood account.

Weak points: Alpaca had repeated API outages in 2026; its practice fills are simulated from quotes and flatter results; whether its practice account allows shorting is not documented; its terms on AI-driven trading have not been read.

## Consequences

- The owner opens the Alpaca account. Agents do not create accounts or handle its keys in chat.
- Shorting becomes possible but is not yet in scope. It needs a margin account with $2,000 at any broker. Round 2 decides.
- Plain code can place orders through an API, which allows the "AI proposes, code disposes" design. That design choice gets its own ADR in phase 5.
- Our own simulator is still needed. Alpaca's practice account is a second check, not a replacement.
- The simulator and risk governor stay broker-neutral so a later change of broker touches only the adapter.

## What would change this

Alpaca's terms forbidding AI-driven or automated trading; outages that make it unusable; a phase 3 finding that shorting or crypto does not work as documented for a small individual account.
