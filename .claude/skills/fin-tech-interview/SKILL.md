---
name: fin-tech-interview
description: Run the next owner interview round for the fin-tech-experiment project (Roadmap phase 2): goals, money, scope, autonomy, risk limits and plan choice. Use when the owner asks to start or continue the interview, or when a roadmap step needs a decision that no ADR or charter covers.
---

# Fin-tech interview

Follow `docs/interview/RULES.md` for how to ask. This file says what to ask, in what order, and where the answers go.

## Before each round

1. Read `CLAUDE.md`, `ROADMAP.md`, `docs/adr/README.md`, `docs/QUESTIONS.md` and earlier `docs/interview/round-*.md`. Do not ask anything already settled.
2. Research in `findings-dump/` and `research/` is evidence to cite in a trade-off line. It is not a decision and its plans are not a menu the owner must choose from (ADR-0001).
3. Tell the owner which round this is, what it will settle and about how many questions it has.

## Who picks

- **Owner's money, risk and values** (how much, which assets, how much loss, what success means): give options in a logical order, with trade-offs and what the research found. Mark a favourite with reason, confidence and what would change it (owner, round 16; RULES 12). Claude is not a licensed adviser.
- **Engineering and process** (where it runs, tooling, approval mechanics, build order, test method): give a favourite with reason, confidence and what would change it.
- If a question is both, split it.

## Rounds

Each line is a topic, not final wording. Build the options at interview time from current facts.

### Round 0: Situation (discovery, through the dialog)

Asked first because the answers constrain everything after. Time horizon comes before any risk question.

- What the owner wants from this: the outcome that would make it worth doing, and what they would do next if it worked.
- Experience: any investing or trading so far, and what they actually did the last time something they held fell sharply.
- Horizon: when any of this money might be needed back.
- Capacity: if the account went to zero, what would be affected. Whether any of it is borrowed.
- Time: hours per week they will give to watching and tuning this.
- Comprehension check (teach-back): what the research concluded about news speed, and about AI agents against an index fund.

### Round 1: Goal and money

- Success: smaller crashes with index-like returns, beating the index, or learning by experiment. (owner picks)
- Total budget in dollars, and whether it is ever topped up after losses. (owner picks)
- The dollar loss at which the whole experiment stops for good. Ask in dollars first, then show it as a share of the budget. Check recovery maths by teach-back: after a 50% fall, a 100% gain is needed to get back. (owner picks)
- First live stake. (owner picks)
- Monthly ceiling for data, hosting and AI costs. (owner picks; show what each tier buys)
- Paper-trading period before real money. (favourite allowed: this is test method)

### Round 2: Focus and autonomy

- Asset classes in scope for version 1: index funds, individual stocks, crypto, options. (owner picks; show cost per round trip for each)
- Shorting and currency exchange: in, out, or parked until the account checks in phase 3. (favourite allowed on sequencing only)
- The news idea: main strategy, paper-only side experiment, risk brake only, or dropped. (owner picks; state the evidence plainly)
- Approval: every order on the phone, unattended after gates are passed, or unattended from the start. (owner picks the risk; favourite allowed on mechanics)
- Where it runs: the owner's PC or a small rented server. (favourite allowed)

### Round 3: Limits, pre-mortem, plan

- Risk per trade, largest single position, daily loss stop. Dollars first. (owner picks)
- Pre-mortem on the whole experiment, per RULES 23. Owner's reasons first.
- Kill criteria and review dates, per RULES 24.
- Plan: one of the researched plans, a combination, or something else. Ask for the owner's first instinct before showing options (hard to reverse). (owner picks)

## After each round

1. Play back the summary. Wait for the owner's corrections.
2. Write `docs/interview/round-N.md`: questions as asked, answers as given, date.
3. Write one ADR per settled decision with status Proposed, citing evidence by path. The owner accepts each one. Update `docs/adr/README.md`.
4. Add "Not sure yet" answers to `docs/QUESTIONS.md` with what is needed to answer them.
5. Add new terms to `docs/GLOSSARY.md`.
6. Note in `docs/interview/RULES.md` feedback any rule that got in the way or was missing.
