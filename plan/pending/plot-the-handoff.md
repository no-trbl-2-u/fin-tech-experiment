---
date: 2026-12-14
---
## Add plan/41-cockpit.md
~~~ section Design
**The design is in the repository** (owner, round 17, bundle 9,
2026-12-14). `design/handoff/2026-12-14/` holds the three
artifacts byte for byte: the wireframes (`*.dc.html`,
`canvas.json`), the interactive mockup (`mockup.html`) and the
design system (`system/`). Its `README.md` names each
artifact's link and version; its `port.json` names the chunk
that builds each board. Every chunk that draws a view reads its
board and the mockup first. Where two parts differ the mockup
wins, then the design system, then the wireframes. The mockup's
numbers, events and reasons are samples: none goes into the
app.
~~~
~~~ acceptance
- **A?handoff** `design/handoff/2026-12-14/port.json` names,
  for every board, the files that draw it or the reason it is
  skipped, none is left pending, and a test runs
  `node scripts/design/port-map.mjs check` and fails when it
  fails.
~~~
~~~ chunks
- [ ] **41.?port** The port map, complete and checked · S · closes A?handoff · needs 41.6, 41.7, 41.9
  - `tests/test_cockpit_handoff.py`; each view chunk maps its
    own boards when it lands, this chunk closes what is left.
    It is built after the reason sheet chunk of
    `plan/pending/plot-reason-sheet.md`, which maps the two
    `Why` boards.
~~~
