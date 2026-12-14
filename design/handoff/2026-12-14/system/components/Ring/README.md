How much of one limit is used, as a ring: the at-a-glance form of `Gauge`. You provide: limit name, used value, limit value (from `limits.json`, never typed in).

- Same steps as `Gauge`: `ink` below 75%, `warn` from 75% (`near`), `bad` at 100% (`hit`).
- The percentage sits in the middle; the name and both numbers ("8.2 of 10%") sit under it. Colour is never the only signal.
- Set `stroke-dashoffset` to 213.6 x (1 - used share). The ring fills once when the view opens.
- Three rings in a row on a track view. `sm` (54px, no caption) on an overview track card, showing that track's most-used limit.
- Use `Gauge` where the words matter more than the glance.
