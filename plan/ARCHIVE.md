# Archive

> Append-only: one line per finished chunk, added in the commit
> that closes it. Never edited or reordered. Mark this file
> `merge=union` in `.gitattributes` so parallel closes never
> conflict.

---

Format: `- <date> · <chunk> · <what now works, ≤ 10 words> ·
<commit or range>`. A finished spec gets one more line,
`- <date> · <NN> · spec complete: <title> · absorbed into
identity · deleted in <sha>`; recover its text with
`git log --diff-filter=D -- plan/<NN>-*.md`. A spec `/expand`
promoted on its own and vetoed in its window leaves as
`- <date> · <NN> · spec vetoed: <title> (#<issue>) · plan
only` (`/march`'s veto sweep writes it).
- 2026-12-04 · 01.1 · Stop flag fails closed on Windows; full suite passes · 5d6baee4..9569fa93
- 2026-12-04 · 02.1 · Governor has a written spec: every rule, key, test · 69acc9aa..96a3fdfb
- 2026-12-04 · 08.1 · Decision record: one checked line per loop day · 3fe6fd2d..3fe6fd2d
- 2026-12-04 · 10.1 · Hold rule answers plot or auto from changed files · 421aaca7..421aaca7
- 2026-12-04 · 01.2 · pnpm verify runs green on Windows from .venv · 77f35e14..77f35e14
- 2026-12-04 · 09.3 · Main requires the tests check; auto-merge allowed · 33888838..33888838
- 2026-12-04 · 01 · spec complete: The gate is green on the owner's PC · absorbed into bearings · deleted in the settle commit after 424e8a1
- 2026-12-04 · 08.2 · Scorecard scores each rule change against old rule, SPY · 14bdb823..14bdb823
- 2026-12-04 · 08.3 · Daily loop logs decisions, reads scorecard before deciding · 732265b8..bd21aade
- 2026-12-04 · 08.4 · Scorecard names the benchmark series; no beat without dividends · bdf678e1..bdf678e1
- 2026-12-04 · 09.1 · Loop workflows exist, switched off, with no trading secret · 6ff02c8b..fa1dd704
- 2026-12-04 · 10.2 · Review skill posts the check, labels plots, switches auto-merge · 685a704d..685a704d
- 2026-12-04 · 02.2 · Stop-flag spec covers the flag, its readers, the kill switch · ac4a5a16..868aff4d
- 2026-12-04 · 02.3 · Alerts report an uncheckable stop flag as set · 3bb42447..3bb42447
- 2026-12-04 · 02.4 · ANT stays blocked however the symbol is written · 84a8bc21..45e327a7
- 2026-12-04 · 08.5 · Scorecard and dashboard show the luck panel · 630de3d3..f2ef87cd
- 2026-12-04 · 02 · spec complete: Specs for the governor and the stop flag · absorbed into bearings · deleted in the settle commit after e86b15e
- 2026-12-04 · 08 · spec complete: The daily loop keeps score of its own rule changes · absorbed into bearings · deleted in the settle commit after e86b15e
