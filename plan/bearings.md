# Bearings: fintech

Stub from the pre-spec interview (2026-12-04). Adoption replaces this with the full nexus bearings.

- **Project:** fintech (repo `fin-tech-experiment`)
- **Surface:** none public. A local tool for one owner. A cockpit comes after version 1.
- **Stack:** Python for the trading system. Node and pnpm for the nexus kit's scripts. Framework, test runner and libraries not pinned (phase 5 tooling ADRs).
- **Data variant:** `none`. Local files or SQLite on the owner's PC, outside git.
- **Auth:** none. Single local user.
- **Identity tiers, anti-abuse, moderation:** not applicable.
- **Hosting:** none. Runs on the owner's PC on a schedule. GitHub Actions and Cloudflare are later options; action minutes on the private repo are a budget.
- **Visual system:** none in version 1.
- **Voice:** plain words, short sentences, every term defined the first time it appears.
- **Cadence:** not applicable to version 1. After it, a simulator run at least daily.

## Hard rules

- Agents do not place, cancel or modify real orders, and do not move money.
- No credentials, API keys or account numbers in the repo, in logs or in chat.
- The risk governor refuses any order for the owner's Anthropic shares, in simulation and live.
- No test result counts unless its hypothesis and pass/fail numbers were written down before the run.
- A new "law" (anything that would be an ADR) is proposed to the owner before it takes effect.
- Changes land as pull requests (contributor mode).
