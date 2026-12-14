One number with its label and one sub line. You provide: label, value (signed money or a count), sub line, state `up`, `down` or `unk`.

- Class `ck-tile`; add `up` or `down` to colour the number `good` or `bad`.
- The sign is always printed: `+$12.40`, `−$4.10` (U+2212). Colour never carries the direction alone.
- No record means `unk` and the words "No record yet". Never print `$0.00` for missing data.
- Add a `ck-dot` in the label when the tile belongs to one track.
- `dense` for counts inside a card.
