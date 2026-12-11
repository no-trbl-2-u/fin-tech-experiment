---
date: 2026-12-11
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
| 40 | Every trading session leaves a trace and every trade its analytics, so the weekly review can say why | [40-trading-analytics.md](40-trading-analytics.md) | planned | 10 left |
~~~

## Decisions
- **D?analytics-trace-counts-only** · 2026-12-11 · (proposed) The session trace is built from the session's own transcript file and keeps counts and times only; no message, tool input or tool output is copied, and no raw transcript is stored in the repo. *Why:* a transcript can hold anything a command printed; CLAUDE.md forbids keys in the repo and the repo is public. Confidence 85. Queue as `[needs-user-call]`.
- **D?analytics-scripts-write-records** · 2026-12-11 · (proposed) The call log is written by the scripts through one wrapper, not by the agent. *Why:* a record the agent must remember is missing on the day it matters. Confidence 85.
- **D?analytics-hypothetical-feeds-nothing** · 2026-12-11 · (proposed) What a passed-over candidate would have made is marked hypothetical and enters no result, gate, rule or attempt count. *Why:* it is picked after the fact, so counting it would be reading the answer first (ADR-0011, ADR-0037). Confidence 80. Queue as `[needs-user-call]`.
- **D?analytics-fail-soft** · 2026-12-11 · (proposed) A record that cannot be written never stops a session or an order. *Why:* the order path and the flatten matter more than their telemetry. Confidence 90.
- **D?analytics-per-track-files** · 2026-12-11 · (proposed) Each track's records sit in its own folder and no analytics code reads another track's; the weekly reader stays the one named exception. *Why:* ADR-0048 item 4. Confidence 85.
