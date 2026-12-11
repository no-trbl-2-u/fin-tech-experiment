---
date: 2026-12-11
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
| 38 | A weekly review reads every track's paper record, shows it on one dashboard and suggests what to improve | [38-weekly-review.md](38-weekly-review.md) | planned | 8 left |
~~~

## Decisions
- **D?weekly-script-then-session** · 2026-12-11 · (proposed) The week's numbers come from `scripts/weekly_review.py`; the session writes only the retro and the suggestions, and the page builder refuses a retro with a number the weekly file does not hold. *Why:* two AI runs can add a week up differently; a script cannot. Confidence 80. Queue as `[needs-user-call]`.
- **D?weekly-combined-is-display-only** · 2026-12-11 · (proposed) The combined total is a sum on the page and in the weekly file; no gate, loop, registry or ledger reads it, and the tracks' own records stay apart. *Why:* the owner asked for a combined total (`docs/interview/round-12.md`) and ADR-0048 item 4 keeps the tracks' results apart; a read-only sum does both. Confidence 70. Queue as `[needs-user-call]`.
- **D?weekly-suggests-only** · 2026-12-11 · (proposed) The weekly session changes no rule, limit, config, skill or scheduled task and opens no plot; a suggestion becomes work only by the owner's word. *Why:* CLAUDE.md gives limits, scope and strategy choices to the owner, and ADR-0036 sets the bar for a rule change. Confidence 85.
- **D?weekly-week-is-saturday-utc** · 2026-12-11 · (proposed) The week runs Saturday 00:00 UTC to Saturday 00:00 UTC. *Why:* five stock sessions and seven crypto days ending 00:00 UTC both fit whole. Confidence 65. Queue as `[needs-user-call]`.
- **D?weekly-usage-not-measured** · 2026-12-11 · (proposed) Claude usage is `null` with a reason until a source exists; the held spend ledger (34.7) is not built for this. *Why:* no script can read the allowance today, and a guess on a cost page is worse than a gap. Confidence 75. Queue as `[needs-user-call]`.
