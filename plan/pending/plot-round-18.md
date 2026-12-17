---
date: 2026-12-17
---

## Notes
- Interview round 18 (`docs/interview/round-18.md`, 2026-12-17): the owner accepted ADR-0043 (idle cash in a T-bill fund) and ADR-0063 (crypto per-coin cap, 25%), kept six other limits as they are, asked for the ADR-0038 drawdown numbers to be written into `config/limits.yaml`, and for the charter's order-limits line to be fixed. This file carries the plan side of that.
- Spec 23 leaves the Held lane: its only hold was ADR-0043. BIL is on `index_etf_symbols` in `config/limits.yaml` (the owner's word in round 18), which was the second owner step of spec 23. The other two owner steps stand: merging the workflow edits its chunks propose, and BIL's history if the building session has no data credentials. Nothing of spec 23 is built here.
- The four drawdown keys are in `config/limits.yaml` with the numbers the code carried (15, 10, 22, 0.5). No behaviour changes. The other defaults of the `plan/AUDIT.md` row "Drawdown limits: values live in code until you add the keys, and what clearing a halt does" are not answered by round 18.
- Experiment 0030 (`docs/experiments/0030-vol-target-finer-weight-steps.md`) ran the two finer weight steps the owner asked to see. Nothing is adopted; the decision is open question Q-R18-2.
- `plan/pending/footgun-crypto-qty-step.md` was 514 bytes on its first line against the 500 limit, so the plan check was red on `main`. Five words that repeated the subject were cut from it ("of coin quantities"); nothing else in it changed.

## Decisions
- **D?drawdown-defaults-stay-in-code** · 2026-12-17 · `engine/governor.py` keeps `DRAWDOWN_DEFAULTS` after the four keys went into `config/limits.yaml`; a limits file without the keys still gets 15, 10, 22 and 0.5. *Why:* the two day-trading pots and many tests build a limits file without those keys, and making the keys required is a change to every one of them that the owner did not ask for. *Would change it:* the owner wanting a missing key to fail closed, as the other limits do (`agents.md` rule 7: "No limit value in code"). Confidence 70. `[needs-user-call]`
- **D?bil-on-the-etf-exempt-list** · 2026-12-17 · BIL went onto `index_etf_symbols`, the list spec 23 names, not a new key. *Why:* the governor exempts a `us_equity` order whose symbol is on that list, which is what the cash fund needs; a new key would be new governor code. The list's name now covers a fund that is not an index ETF. Confidence 80.
- **D?step-sim-one-window** · 2026-12-17 · Experiment 0030 ran the ETF window only, not the long-history window 0028 also ran. *Why:* the owner asked for a reading before deciding; the long history uses stand-in data on another cash basis and would double the attempts. *Would change it:* the owner wanting both before choosing a step. Confidence 60. `[needs-user-call]`

## Edit plan/README.md
~~~ old
- **23** · waits for the owner to accept ADR-0043 (idle cash in a T-bill fund; PROPOSED on branch interview/round-6) · since: 2026-12-08 · until: ADR-0043 is Accepted · max_age: 14d
- **24.5** · engine audit S3-A fix: changes how hard ADR-0036 limb 4 is · since: 2026-12-08 · until: the owner answers the S3-A question · max_age: 14d
~~~
~~~ new
- **24.5** · engine audit S3-A fix: changes how hard ADR-0036 limb 4 is · since: 2026-12-08 · until: the owner answers the S3-A question · max_age: 14d
~~~

## Edit plan/AUDIT.md
~~~ old
  - clearing a halt (deleting its file) does not reset the peak: if equity is still 22% below the old peak the halt sets again at the next run.
~~~
~~~ new
  - clearing a halt (deleting its file) does not reset the peak: if equity is still 22% below the old peak the halt sets again at the next run.
- owner (round 18, 2026-12-17): "Keep -15% and -22%, and write them into the limits file". The four keys are in `config/limits.yaml` with the same numbers (15, 10, 22, 0.5). The other four defaults of this row are not answered.
~~~
