---
date: 2026-12-11
---

## Edit plan/25-loop-and-paper-path-fixes.md
~~~ old
  - Default taken: none. 25.3 pins and measures (A7 gives the
    drift between (b) and (c) on synthetic paths); 25.11 is
    held.
~~~
~~~ new
  - **Answered 2026-12-11: (c)**, "Compound like the others"
    (`docs/interview/round-13-paper-sizing.md`, ADR-0058
    Proposed). 25.11 builds it.
~~~

## Edit plan/25-loop-and-paper-path-fixes.md
~~~ old
- **A18** Paper order sizing follows the owner's answer to
  question 6: under (a) the spec text and the gap report say
  "fixed dollars"; under (b) after a $1,000 slice loss the next
  target is $1,000 of exposure, not $2,000; under (c) the same,
  and after a gain the target stops at $2,000. The simulator's
  numbers do not change in any option. (P4-A; held)
~~~
~~~ new
- **A18** Paper order sizing follows the owner's answer to
  question 6, (c) a compounding stake (ADR-0058): orders are
  sized from the slice's own equity, so after a $1,000 slice
  loss the next target is $1,000 of exposure and after a $200
  gain it is $2,200, not $2,000; a slice equity that cannot be
  read refuses to size rather than fall back to $2,000. The
  simulator's numbers do not change. (P4-A)
~~~

## Edit plan/25-loop-and-paper-path-fixes.md
~~~ old
- [ ] **25.11** Paper order sizing follows the owner's answer to question 6 · M · closes A18 · needs —
  - Finding P4-A. Held on question 6 (money; ADR-0024 "caps buying
    power"). After spec 24's 24.6.
~~~
~~~ new
- [ ] **25.11** Paper order sizing follows the owner's answer to question 6 · M · closes A18 · needs —
  - Finding P4-A. Question 6 answered (c), 2026-12-11 (ADR-0058).
    After spec 24's 24.6 (archived 2026-12-09).
~~~

## Edit plan/README.md
~~~ old
- **25.11** · question 6 (money): paper sizing, a fixed $2,000 or a stake that compounds; answer with ADR-0046 · since: 2026-12-08 · until: the owner answers question 6 · max_age: 14d
~~~
~~~ new
~~~

## Edit plan/README.md
~~~ old
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
~~~
~~~ new
- **99.13** · automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×), spec 99's ladder chunk.
- **25.11** · paper sizing: the buy and hold slice compounds from its own equity (ADR-0058)
~~~

## Decisions
- **D?q6-compound** · 2026-12-11 · (owner) The daily paper slice is a $2,000 starting stake that compounds: orders are sized from the slice's own equity, not `min(account, 2000)`. Spec 25 question 6 (c); ADR-0058 (Proposed) changes ADR-0024. *Why:* the owner's answer, "Compound like the others", so the three tracks compare like for like. *Would change it:* the owner choosing a fixed or capped size. Note: the dialog marked this option "Recommended" (owner's standing preference) although interview rule 12 asks for no favourite on money.
