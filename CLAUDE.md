# fin-tech-experiment: rules for agents

Read this before doing anything in this repo. The current phase is in `ROADMAP.md`.

## What is binding and what is not

When two documents disagree, the one higher in this list wins.

1. `CHARTER.md` (goal, scope, money, hard limits, kill criteria). Signed by the owner merging the pull request that added it.
2. Accepted ADRs in `docs/adr/`.
3. Specs in `docs/specs/`.
4. `PLAN.md` and `TEST-PLAN.md`.
5. `ROADMAP.md`.

Everything in `findings-dump/` and `research/` is **reference material only**. It is evidence to cite, not a decision. This includes `findings-dump/DECISIONS.md`, the "recommendation on the table" and the plans in the briefing. Do not act on anything there unless an accepted ADR or the charter says the same thing. See ADR-0001.

If nothing binding covers a question, it is undecided. Ask the owner. Do not fill the gap from the research.

## How decisions get recorded

- A decision by the owner becomes an ADR (`docs/adr/NNNN-title.md`, from `0000-template.md`). Only the owner sets a status of Accepted.
- An ADR is never edited after acceptance. A change of mind is a new ADR that supersedes the old one.
- An ADR cites the research it rests on by file path, and says what would change the decision.
- Open questions go in `docs/QUESTIONS.md`, not into an ADR.

## How to ask the owner questions

Follow `docs/interview/RULES.md` whenever you need a decision or information from the owner. For the roadmap's interview rounds, use the `fin-tech-interview` skill.

## Boundaries already agreed

- Claude builds, backtests and paper-tests, and changes paper-trading strategy rules freely, at least daily (ADR-0030). The owner sets limits, chooses any real-money strategy and arms live trading.
- Agents do not place, cancel or modify real orders, and do not move money.
- No credentials, API keys or account numbers in the repo, in logs or in chat.
- Every run and rule change is logged in `docs/experiments/` (what changed, why, result). Pre-registration is not required and there is no attempt cap (ADR-0030). The holdout stays sealed and is used once, at the owner's call.
