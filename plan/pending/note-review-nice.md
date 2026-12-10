---
date: 2026-12-10
---

## Notes
- Review follow-ups rated NICE only, not plotted (session triage of the adversary reviews, main at e2091a0), for a later triage; each is one chunk if taken. Bundle, spec, items:
  - B7 mutation record follow-ups, spec 32 (before 32.7): PR180-M1, PR180-L5, PR181-fg (leave the PR180-M2 rows to the priority plot).
  - B9 intraday attempts and clock, spec 29 (disjoint from the hardening chunks): PR178-M2 (a duplicate key is refused before `attempt:false` is filtered), PR178-M3 (cache the XNYS calendar; 0.73 s a call).
  - B10 runner error paths, spec 26 (files are CRLF, keep it): PR161-M1 / 26runs-c, PR161-L1, PR169-M1, PR161-L3, test-s2.
  - B11 paired measure script, spec 21 (inside 21.4, before the full run): 21.3-M, 21.3-L1.
  - B12 ai_decision temp file, spec 26: PR163-M, 26chk-a.
  - B13 scorecard notes and pins, spec 25: PR160-M1 (tolerance is the owner's), PR160-M2, PR160-M3, PR179-L3.
  - B14 bar-watch hygiene, spec 26: PR177-b, PR177-d.
  - Also left out: B2 (reconcile and starting-cash note, spec 31; waits on the owner's PR175-M1 remedy) and B15 (crypto weights test; in the weights-test chunk of the review-priority plot).
- 90 items of the 165 in the session triage were rated DROP, by category: cosmetic or wording only, unreachable, already fixed on main, and obsolete (a recorded note or a process remark, not a defect).
