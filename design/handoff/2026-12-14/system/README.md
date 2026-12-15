Build the cockpit with these tokens and the fourteen components. Plain HTML and CSS; no framework. Load `tokens.css`, then `components/bundle.css`, and put class `ck` on `body`.

## Words

- Number first, label second. "+$12.40" then "Daily ETF loop, today".
- Always print the sign. Wins `+`, losses `−` (U+2212). Colour is a second signal, never the only one.
- Missing data reads "No record yet". Never `$0.00`, never a dash.
- Every paper number group carries the `PAPER` badge. Real money never does.
- Times are UTC, 24-hour, with seconds on the tape: `14:31:07`. The day starts 00:00 UTC.
- Track names in full: "Daily ETF loop", "Stock day trader", "Crypto day trader". Short forms ETF, Stock, Crypto only in keys.
- Sentence case. No emoji. No exclamation marks.
- Uppercase only in `eyebrow` and `badge`.

## Colour

- Ground `bg`, surfaces `card`, text `ink`, labels `mute`, borders `rule`.
- `good` and `bad` mean money won and lost, or pass and fail. Nothing else. They share a lightness, so each use carries a sign or a word.
- `warn` means stale, near a limit, or paper.
- A track owns one colour and one dot shape everywhere: `track-etf` circle, `track-stock` square, `track-crypto` diamond.
- `spy` is the yardstick line only. Set its label in `mute`.
- Track colours go on lines, bars and dots. Text on them is not allowed; text beside them is `ink`.
- `trough` is the empty part of a bar.
- Light and dark follow the device. Every text colour holds 4.5:1 on `bg` and `card` in both.

## Type

- One family, `sans` (the system face). `mono` only for tape rows.
- Numbers use tabular figures.
- `display` once per view. `title` opens a section under a 2px `ink` top rule. `eyebrow` opens a card.
- `kpi` is the single number of a tile; `kpi-sm` in dense tiles.

## Space and shape

- Cards and tiles: padding `space-md` by `space-lg`, radius `radius-lg`, 1px `rule` border. No shadows.
- Grid gap `space-md`. Sections `space-2xl` apart.
- Chips, stamps and badges are pills (`radius-pill`). Bars use `radius-sm`.
- Phone first: one column at 390px, tiles two-up. From 900px, three track columns.

## Charts

- One line per track in its colour, 2px. SPY in `spy`, 1.5px, dashed.
- Label lines at their right end with the track name; do not rely on a colour key alone.
- Zero line in `ink`, 1px. Grid lines in `rule`.
- Y axis starts where the data needs; money axes always include zero.
- A track chart of today runs on the session clock (UTC) and carries `ChartMarks`: every buy, sell, stop-out, refusal and agent note, each a button that opens `WhySheet`.
- Two views of a track's day: won and lost in dollars, and the price of one symbol with its entry, stop and target lines.

## Motion

Motion says that something changed, or answers a touch. Never decoration. The page is complete at rest.

- Live: on each poll the `Stamp` dot beats once, a changed number counts to its new value in about 500 ms over a brief `good` or `bad` wash, chart lines move to the new point, a new `TapeRow` slides in from the top.
- Opening a view: its parts rise 10px, 40 ms apart; rings and bars fill; the trend line draws once.
- Touch: anything pressable shrinks to 95% while held (`ck-tap`). The `PhoneNav` fan springs out.
- One spring for movement: `cubic-bezier(.3,1.4,.5,1)`, 300 to 600 ms. Fades are 200 ms.
- Nothing loops, and there is no refresh progress line: the `Stamp` beat is the sign of a poll. All of it stops under `prefers-reduced-motion`.

## Pictures before words

- A number, a line, a ring or a bar first; a label of one to three words second. No sentences on a tile.
- Every money figure has a small line chart beside it where there is history.
- Sentences are for decisions only: what was asked, why, what the governor said.

## Navigation

- Four views in the navigation: Traders (all three tracks, and the way into each), Trends, Architecture, Real money.
- 900px and wider: `Tabs` (four folder tabs) joined to one bordered `ck-panel` that holds the view. A track view has the close button at the panel's upper right.
- Under 900px: `PhoneNav` (bottom bar and track fan). No tab row, no sideways swipe, no close button.

## Freshness and checks

- Every card that shows broker or ledger data carries a `Stamp`.
- The `Check` strip sits under the header on every view: Positions, Money, Ledgers.

## Icons

Eight 24px line icons, 2px stroke, for navigation only: Traders, Trends, Architecture, Real money, the three tracks together, and the three track marks (circle, square, diamond, filled in the track colour). Paths are in the `Tabs`, `PhoneNav` and `StepCard` previews. No other icons, no emoji. Marks elsewhere are the track dots, the stamp dot, the check tick and text signs.
