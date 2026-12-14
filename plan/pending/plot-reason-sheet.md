---
date: 2026-12-14
---
## Add plan/41-cockpit.md
~~~ section Design
**Marks, the reason sheet and the step card** (owner, round 17,
bundles 6 and 7, 2026-12-14; the mockup, the wireframes and
the design system named there). A track's day chart runs on the
session clock in UTC and carries one mark for each buy, sell,
stop-out, refusal and agent note. A mark, a tape row or a
decision card opens the reason sheet: who asked, what the
governor said, what the broker did, and the reason. The page
never writes a reason: it shows the record's own words, or "No
reason on record". On `#architecture`, picking a step shows a
card under the lanes with that step's text, facts and picture.
Navigation follows the wireframes: four folder tabs joined to a
panel from 900px, a bottom bar with a track fan under it. The
hash names of the views do not change.
~~~
~~~ acceptance
- **A?marks** Each track view's day chart runs on the session
  clock in UTC and shows one mark for each buy, sell, stop-out,
  refusal and agent note of that track, the time a position was
  open, a readout of time and value at the pointer, and two
  views: dollars won and lost, and the price of one symbol with
  its entry, stop and target lines (no target line on the
  crypto track).
- **A?why** Each mark, tape row and decision card opens a sheet
  that shows who asked, the governor's verdict, the broker's
  result and the reason as the record holds it (the rule line,
  the decision's `reason`, the refusal's `reasons`); an event
  whose record holds no reason shows "No reason on record", and
  a test fails when the page shows reason text that is not in
  the fixture's records.
- **A?step** On `#architecture`, picking a step shows a card
  under the lanes with that step's text, facts and picture from
  `architecture.json`, and the test of the diagram's file names
  also covers every file a card names.
~~~
~~~ chunks
- [ ] **41.?marks** Chart marks and the two chart views · M · closes A?marks · needs 41.5
  - `events(orders, ledger)` in `core.js`: one list for the
    chart, the tape and the decision cards, each event with its
    kind, time, track and the ids of its records.
- [ ] **41.?why** The reason sheet · M · closes A?why · needs 41.?marks
  - Built on what the ledgers write today. Fields they do not
    write are the open question below, not this chunk.
- [ ] **41.?step** The architecture step card · S · closes A?step · needs 41.7
~~~
~~~ questions
- The reason sheet wants fields the ledgers do not write today
  (`docs/interview/round-17.md`, bundle 7): a refusal's limit,
  value and order size as fields; the inputs behind the ETF
  target weight; an exit reason on a crypto stop fill and on a
  flatten; an agent's "hold". Which does a ledger writer add,
  and which does the page work out from `limits.json`? The
  owner set this aside for the build. Default: the sheet shows
  what the record holds and "No reason on record" for the
  rest; a change to a ledger writer is plotted on its own
  after the owner's answer.
~~~
