---
date: 2026-12-12
---

## Edit plan/bearings.md
~~~ old
- **ANT is refused in code, however the symbol is written**
  (`docs/specs/governor.md`, rules 3 and 3a). The governor and
~~~
~~~ new
- **A blocked symbol is refused however it is written**
  (`docs/specs/governor.md`, rules 3 and 3a). No symbol is
  blocked today: ADR-0061 lifted ADR-0003's block on ANT and
  both block lists are empty. The governor and
~~~
~~~ old
  (ADR-0042, proposed). Options on ANT stay refused. A change
~~~
~~~ new
  (ADR-0042, proposed). A change
~~~
~~~ old
7. **`config/limits.yaml` is the owner's.** ANT is off limits.
~~~
~~~ new
7. **`config/limits.yaml` is the owner's.**
~~~

## Decisions
- **D?ant-unblocked** · 2026-12-12 · ANT trades like any other stock; `ALWAYS_BLOCKED` and both limits files' `blocked_symbols` are empty and the block-list mechanism stays, tested with a made-up ticker. *Why:* the owner's word, ADR-0061 (supersedes ADR-0003).
