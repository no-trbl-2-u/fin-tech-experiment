One order, fill, refusal or note. You provide: UTC time, track, kind, symbol, quantity and price or the short reason.

- Columns: time, track dot, kind, symbol, detail, status. Mono, tabular.
- Kind is a word in a pill: `BUY` in `ink`; `SELL` and `STOP-OUT` in `good` or `bad` by the result of that trade (class `won` or `lost`); `REFUSED` in `bad`; an agent note in `mute`.
- Newest row on top. A row that just arrived gets `new`.
- Each row is a button that opens `WhySheet` for that event.
- Bracket legs sit under their parent order and carry the parent track.
