---
date: 2026-12-14
---

## Edit plan/README.md
~~~ old
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
~~~
~~~ new
| 34 | Stops in the daily simulator, five daily screens as candidates, and an agent spend ledger, each held on the owner's word | [34-held-stops-screens-spend.md](34-held-stops-screens-spend.md) | planned | 9 left |
| 41 | One cockpit site shows the three tracks live, their trends, and how each one works | [41-cockpit.md](41-cockpit.md) | planned | 11 left |
~~~

~~~ old
- **23** · waits for the owner to accept ADR-0043 (idle cash in a T-bill fund; PROPOSED on branch interview/round-6) · since: 2026-12-08 · until: ADR-0043 is Accepted · max_age: 14d
~~~
~~~ new
- **23** · waits for the owner to accept ADR-0043 (idle cash in a T-bill fund; PROPOSED on branch interview/round-6) · since: 2026-12-08 · until: ADR-0043 is Accepted · max_age: 14d
- **41** · a hosted site, a browser language and a broker key held at Cloudflare are each outside the locked stack: waits for the owner to accept ADR-0066 · since: 2026-12-14 · until: ADR-0066 is Accepted · max_age: 14d
~~~

## Decisions
- **D?cockpit-broker-is-the-source** · 2026-12-14 · (proposed) The cockpit rebuilds each $2,000 pot from the broker's own order list, split by `client_order_id` prefix; the ledgers are the second opinion and the only source of reasons and refusals. *Why:* the order list is live and complete, and a ledger reaches GitHub only when a session pushes it. Confidence 80. Queue as `[needs-user-call]`.
- **D?cockpit-browser-computes** · 2026-12-14 · (proposed) The Worker passes upstream bodies through without parsing and stores nothing but the real-money rows; every sum is done in the browser by `cockpit/public/core.js`. *Why:* the free plan allows 10 ms of CPU a request, and one tested module is easier to pin against the engine than two. Confidence 75. Queue as `[needs-user-call]`.
- **D?cockpit-day-is-utc** · 2026-12-14 · (proposed) The trend views cut every track's day at 00:00 UTC. *Why:* the crypto track trades all week on UTC days and a stock session ends at 21:00 UTC, so one boundary fits all three. Confidence 70. Queue as `[needs-user-call]`.
- **D?cockpit-engine-is-the-referee** · 2026-12-14 · (proposed) A test runs the page's sums and the engine's pot code on one ledger and fails on a cent of difference. *Why:* the owner should not have to trust a second set of sums written in a second language. Confidence 85.
- **D?cockpit-limits-file-is-generated** · 2026-12-14 · (proposed) The limits the page shows come from a committed file written by a script from `config/limits.yaml` and the track configs, and a test fails when the two differ. *Why:* the charter's rule that nobody retypes a limit. Confidence 85.
- **D?cockpit-git-integration-deploys** · 2026-12-14 · (proposed) Cloudflare's own Git integration deploys from `main`; no Cloudflare token goes into GitHub and no workflow changes. *Why:* one credential fewer to hold. Confidence 75. Queue as `[needs-user-call]`.
- **D?cockpit-default-poll-30s** · 2026-12-14 · (proposed) The page polls the broker every 30 seconds unless the owner picks 15 or 60 on the page, and the Worker keeps each upstream answer for 10 seconds. *Why:* the owner chose 15 to 60 seconds; 30 is the middle, and the 10 seconds keeps two open tabs to one broker call. Confidence 70. Queue as `[needs-user-call]`.
- **D?cockpit-number-unclaimed** · 2026-12-14 · Spec number 41 was taken without `claims.mjs claim`: the claim was refused because this cloud session loaded no project hooks, and the check was not skipped. No open pull request and no spec on `main` held 41 at the time. *Why:* the guard check is not one to switch off. Confidence 90 that 41 is free.
