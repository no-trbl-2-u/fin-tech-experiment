# ADR-0061: ANT trades like any other stock; no symbol is blocked by name

- Status: Accepted (owner, 2026-12-12: the owner's words in chat, and the owner's merge of the pull request that adds this file)
- Date: 2026-12-12
- Decided by: owner
- Supersedes: ADR-0003

## Context

ADR-0003 (2026-12-02) put the owner's Anthropic shares off limits and had the governor refuse every order in the symbol ANT, in simulation, paper and live, "for any broker". The project was then planned for Robinhood, where the owner holds those shares. The broker since chosen for build and test is Alpaca (ADR-0004), and the system has no order path to Robinhood.

The owner, 2026-12-12: "Originally I built this project for Robinhood and I own ANT (Anthropic) Shares and I didn't want them to be sold. We're on Alpaca now, so there's no reason to not buy/sell ANT. So I want that rule removed." Asked how far the removal goes, the owner chose "Remove fully".

## Decision

ANT is an ordinary symbol. The governor no longer refuses it or option contracts on it, in simulation, paper and live. No symbol is blocked by name: `config/limits.yaml` and `config/limits.shakedown.yaml` carry an empty `blocked_symbols` list, and the list built into the code (`ALWAYS_BLOCKED` in `engine/governor.py`) is empty. Every other limit applies to ANT as to any stock.

The owner's own Anthropic shares stay out of reach by where they are held, not by a symbol rule: they sit at Robinhood, and no part of this system sends an order there.

## Options considered

- Remove fully (chosen): one rule for every symbol; the day trader, the crypto and daily tracks and the AI trader may name ANT.
- Paper and simulation only, ANT still refused live: not chosen by the owner.
- Shares only, options on ANT still refused: not chosen by the owner.
- Keep ADR-0003: its reason (the shares could be sold by the system) does not hold on a broker that does not hold them.

## Evidence

- `docs/adr/0003-anthropic-shares-off-limits.md`: the block was by symbol and so also stopped the system trading ANT in its own account; that was intended then.
- `docs/adr/0004-build-against-alpaca-practice-account.md`: Alpaca paper account for build and test; a real-money broker is a later ADR.
- `CLAUDE.md`, "Boundaries already agreed": agents place no real orders and move no money, whatever the symbol.
- Weak or missing: nothing here measures whether trading ANT helps any strategy. This ADR removes a refusal; it chooses no trade.

## Consequences

- The block-list mechanism stays (`blocked_symbols`, `ALWAYS_BLOCKED`, the option-underlying and spelling checks of `docs/specs/governor.md` rule 3); both lists are empty. Its tests use a made-up ticker.
- `CHARTER.md` s2 changes in the same pull request: the "Off limits" row now says nothing is off limits by symbol. The owner's merge signs it.
- The skills' "Never touch ANT" lines and the pull-request review's automatic fail for "a trade in ANT" go.
- The scheduled tasks' prompts still say "Never touch ANT"; they are stricter than this ADR until the owner edits them in the Claude app.
- If the real-money broker chosen later is one that holds the owner's shares, this ADR does not protect them. That choice needs its own ADR (ADR-0010), and it must say how the shares are kept apart.

## What would change this

The owner moving the Anthropic shares into an account this system can send orders to, or choosing such an account as the real-money broker. Only the owner, in a new ADR.
