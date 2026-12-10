# 99 · Guard the traps: automate every footgun seen twice

**Why:** a trap seen twice gets automated, never logged again. Settle opens this spec when an open footgun
reaches 2×, adds one chunk per footgun with its entry in the Asap lane, and removes the spec and its rows when
its last chunk closes. Write nothing else here.

## Acceptance

- **A2** `crlf-broker-py` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A3** `pbo-alike-exact-equality` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A4** `pbo-note-slot-shared` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A5** `helped-note-scored-only` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A6** `dsr-bar-import-binding` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A7** `real-evidence-cache` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A8** `power-falls-with-edge-n168` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A9** `vol-target-window-pin-needs-prefix` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A10** `mutation-partial-sell-needs-two-sells` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A11** `mutation-age-needs-an-edge-case` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A12** `test-file-global-names-shadow` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.
- **A13** `cluster-pin-needs-multi-member-pairs` is guarded: a test, hook or lint fails on the trap, and its footgun line says `guarded by` it.

## Chunks
Measure: 12 open · 1 closed · next A14

- [ ] **99.13** Automate footgun `cluster-pin-needs-multi-member-pairs` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A13 · needs —
- [ ] **99.12** Automate footgun `test-file-global-names-shadow` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A12 · needs —
- [ ] **99.11** Automate footgun `mutation-age-needs-an-edge-case` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A11 · needs —
- [ ] **99.10** Automate footgun `mutation-partial-sell-needs-two-sells` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A10 · needs —
- [ ] **99.9** Automate footgun `vol-target-window-pin-needs-prefix` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A9 · needs —
- [ ] **99.8** Automate footgun `power-falls-with-edge-n168` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A8 · needs —
- [ ] **99.7** Automate footgun `real-evidence-cache` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A7 · needs —
- [ ] **99.6** Automate footgun `dsr-bar-import-binding` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A6 · needs —
- [ ] **99.5** Automate footgun `helped-note-scored-only` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A5 · needs —
- [ ] **99.4** Automate footgun `pbo-note-slot-shared` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A4 · needs —
- [ ] **99.3** Automate footgun `pbo-alike-exact-equality` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A3 · needs —
- [ ] **99.2** Automate footgun `crlf-broker-py` (seen 2×): a test, hook or lint, then mark it guarded · S · closes A2 · needs —
