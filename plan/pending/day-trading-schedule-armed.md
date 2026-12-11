---
date: 2026-12-11
---

## Decisions
- **D?dt-schedule-every-weekday** · 2026-12-11 · Decided by the owner (question dialog, 2026-12-11): the two tasks another session armed for 2026-12-11 (the day-trader paper session at 09:15 New York, the flatten at 15:47 New York) stay as they were set, repeating every weekday, Monday to Friday. This arms the every-market-day schedule of spec 35 A17 (chunk 35.11), which round 9 answer 2 and ADR-0051 item 4 had left waiting on the owner's word. The tasks fire on weekdays that are market holidays too; the session's `clock` check and the flatten script's closed-day exit handle those. Queue as `[needs-user-call]` for the owner to confirm the record.
