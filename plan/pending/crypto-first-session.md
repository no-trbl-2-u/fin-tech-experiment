---
date: 2026-12-11
---

## Decisions
- **D?cpt-first-session** · 2026-12-11 · (chunk 37.11) The dry session ran 19:22 to 19:53 UTC; on the owner's word ("Test dry buy, then live", `docs/interview/round-14-crypto-first-session.md`) one decision was written as a plumbing test with no setup, labelled so in its reason, and sent with `--dry` only; then live paper ran 19:53 to 21:00 UTC with no setup and no order. CDT-0001's Result now holds both parts; the schedule's arming and the month's record stay pending. *Why:* the scheduled task `Crypto: Trader 8h (Paper)` runs dry until a dry session is recorded on main; with this on main its 12:52 UTC run sends paper orders. Confidence 85.
- **D?cpt-ledger-branch-push** · 2026-12-11 · The owner allowed this chat session to push `crypto-ledger` (created 19:53 UTC, commit 52ad4be, one dry note). *Why:* the 23:52 UTC flatten task reads the pot from that branch.
- **D?cpt-two-sessions** · 2026-12-11 · `[needs-user-call]` A run of the scheduled task ran dry on the same pot while this session traded live paper (its checkout lacked the feed fix; it sent nothing and pushed no ledger). Nothing in spec 37 stops two sessions on one pot at once; a session lock on the ledger branch would. Not built: owner's call whether to plot it. Confidence 70.
