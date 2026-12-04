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
