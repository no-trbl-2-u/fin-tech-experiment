What happened on a track chart, and where. You provide: the day's events (time, kind, symbol, result) and the series the marks sit on.

- A mark is a 19px circle with one letter, on the line at the event's time: `B` buy, `S` sell, `×` stop-out, `!` refused, `•` note (an agent decision with no order).
- Colour follows the money rule: a buy is `ink`; a sell or stop-out is `good` or `bad` by the result of that trade; a refusal is `bad` outline on `card`; a note is `ink` outline on `card`. The letter always carries the meaning.
- The time a position was open is a `trough` band behind the line, from buy to exit (or to now).
- Level lines are dashed. Won/lost view: the day's high and low in `mute`. Price view: entry in `ink`, stop in `bad`, target in `good`, drawn only across the trade they belong to. Crypto has no target line.
- A limit crossing 75% is a dashed `warn` vertical with its label on top.
- The x axis is the session in UTC with hour ticks; the part of the session still to come stays empty.
- Crosshair: moving along the chart shows a vertical line, a dot and a dark tip with time, value and any event at that time.
- Every mark is a button. It opens `WhySheet` for that event. Never show a mark that has no reason behind it.
- Under the chart, one legend row of the five marks.
