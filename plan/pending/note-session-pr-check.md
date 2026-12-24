---
date: 2026-12-24
---
## Notes

- ADR-0070 and ADR-0071 answer spec 43 question 7: the options records pull requests auto-merge, once `scripts/session_pr_check.py` finds them complete.
- Not covered: a session that opens no pull request. The options session of 2026-12-22 left no note or session records on `main`.

## Decisions

- **D?session-gap-explained** · 2026-12-24 · A session pull request with a missing analytics, calls, candidates, stamp or trace file still merges when its note says the record was not written. *Why:* the trader skills allow it, and #323 was such a day. `[needs-user-call]` Confidence 85.
