# The Claude Design handoff, 2026-12-14

"Cockpit wireframes", as delivered by Claude Design on 2026-12-14, from the artifact https://claude.ai/artifact/VUsFJhSVbpkL3EkhAderWP (version 1797280152-bac0).
This folder is the **source of truth for the UI**: fidelity reviews diff the
app against it, and a screen that differs from its board is a bug in the
screen, not in the board.

- `manifest.json`: the pages, the boards, and every file with its size and
  sha256. The files stay byte for byte as delivered: edit one only to keep
  a gate green, log it under "Edits to the export", then run
  `node scripts/design/ingest.mjs rehash design/handoff/2026-12-14`.
- `port.json`: the port map, each board's file in the app, its skip with the
  reason, or the chunk it waits on (`node scripts/design/port-map.mjs check`).
- The boards are the design tool's documents, not app code: the port
  translates their runtime tags and support script, and never ships them.

## What is in this folder

Three artifacts, each byte for byte as it stood on 2026-12-14.

| Part | Files | Artifact | Version |
|---|---|---|---|
| Wireframes (the canvas) | `canvas.json`, `*.dc.html`, `ds/cockpit/tokens.json` | https://claude.ai/artifact/VUsFJhSVbpkL3EkhAderWP | 1797280152-bac0 |
| Interactive mockup | `mockup.html` (the artifact's `index.html`, renamed) | https://claude.ai/artifact/XrFnaZQfNRwZ9Th8vJwcff | 1797275022-cc27 |
| Design system "Cockpit" | `system/` (tokens, `components/bundle.css`, one folder per component) | https://claude.ai/artifact/UryZCordobbVWVCrWESXrD | 1797279889-4aac |

Which part wins when two differ: the mockup, then the design
system, then the wireframes. The owner signed off the mockup
("this is absolutely perfect for me", round 17) and the other
two were brought in line with it afterwards. Known differences
are listed in `docs/interview/round-17.md`, "Still open".

The mockup's numbers, events and reasons are samples. No sample
value goes into the app: the app shows records, or "No record
yet".

## Boards (30)

- **Not on the canvas** (30): `Main`, `Track`, `Trends`, `Architecture`, `Real`, `Phone-Overview`, `Phone-Track`, `Tabs`, `Nav-A`, `Nav-B`, `Nav-C`, `Nav-D`, `Why`, `Why-Phone`, `mockup`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`, `preview`

## Revisions

1. **2026-12-14, ingested** (artifact version 1797280152-bac0): 30 boards
   on 1 pages, 50 files. Port: chunk 41.5.

## Edits to the export

None yet. Each edit is a row: the file, what it was, what it is now, and
which gate needed it.

## Patterns not adopted

The port's close fills this in: every board pattern the app leaves out or
draws differently, with its reason.
