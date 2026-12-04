# 03 — Risk governor

> Plain code, outside the AI, sees every order before the
> broker does and can refuse any of them.

## Why

`ROADMAP.md` build step 2. The governor is what makes it safe
to let an agent propose trades at all. Nothing exists today
(checked 2026-12-04).

## Design

- **Package:** `src/fintech/governor/`. It imports no model
  client and no strategy code.
- **Limits come from one file.** `config/limits.yaml` is the
  only source of limits and of the blocked-symbol list. No
  limit value appears in code. The file does not exist until
  the owner's charter sets the numbers; tests use fixture
  files under `tests/`.
- **Fail closed.** A missing, unreadable or invalid limits file
  means every order is refused.
- **Blocked symbols.** Any order for a symbol on the blocked
  list is refused, in simulation and live. The owner's
  Anthropic shares are on that list (ADR-0003).
- **Every verdict is logged** to the event log (spec 02) as a
  `decision` or `refusal`, with the rule that fired.
- **Tests first.** The governor's tests are written from a
  fixture limits file before the governor itself.

## Contracts

- `Governor.check(order) -> Verdict` (allow, or refuse with a
  rule id and a plain-words reason).
- The schema of `config/limits.yaml`.

## Acceptance

- **A1** An order for a blocked symbol is refused in every
  mode, and the refusal is logged with its rule id.
- **A2** Every limit is read from the limits file; a missing or
  invalid file refuses every order.
- **A3** Each limit type in the schema has a test that passes
  just inside it and fails just outside it.
- **A4** Every `check` call writes one `decision` or `refusal`
  event.

## Open questions

- The limit values and the limit types the owner wants (charter,
  `ROADMAP.md` phase 4). The governor can be built and tested
  on fixtures before they exist; it refuses everything until
  the real file is written.

## Chunks
Measure: 4 open · 0 closed · next A5

Not chunked yet.
