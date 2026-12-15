Bottom bar with a centre button that fans out the three tracks, for screens under 900px. You provide: the current view, and the `open` class while the fan is out.

- Five columns: Traders, Trends, the centre button, How, Real. Fixed to the bottom edge, 78px tall plus the device's bottom inset. Leave that much room under the page.
- The centre button is 64px, `ink`, raised 24px. It shows the three track marks; on a track view it shows that track's mark in `track-*-on-ink`.
- A tap adds `open`: three 62px buttons (ETF, Stock, Crypto) spring out to the upper left, top and upper right, 45 ms apart, over a scrim. A tap on the scrim or a track closes it.
- No sideways swipe anywhere. Every view is one or two taps.
- The current bar item sits on `trough` in `ink`; the rest are `mute`.
- Icons are 24px line icons, 2px stroke. Paths are in the preview; do not swap them for another set.
- Bar items and fan buttons are real links; the centre button is a `button` with `aria-expanded`.
