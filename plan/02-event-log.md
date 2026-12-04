# 02 — Event log

> Every decision, order, fill and refusal is written once to an
> append-only log that can prove it has not been edited.

Agent-facing spec. **This is the canonical sibling: every later
component spec (governor, broker, data, strategies) mirrors its
structure** (one sub-package, typed records, a CLI verb, tests
beside the code), so spend extra care here.

## Why

`ROADMAP.md` puts the log first in the build order: nothing
else may act until what it does is recorded. Nothing exists
today (checked 2026-12-04). The log is also what the owner and
the later tuning loop read to see what the system did.

## Design

**Package:** `src/fintech/log/`.

**Storage.** JSON Lines, one event per line, UTF-8, one file per
UTC day: `var/log/YYYY-MM-DD.jsonl` (under `FINTECH_DATA_DIR`
when set). Files are opened in append mode only. No code path
rewrites, truncates or deletes a log file.

**Event record.**

| Field | Type | Meaning |
|---|---|---|
| `seq` | int | 1-based, gapless across files |
| `ts` | str | wall-clock time written, UTC, ISO 8601 |
| `sim_ts` | str or null | simulated time, when in a simulation |
| `run_id` | str | which run wrote it |
| `kind` | str | `decision`, `order`, `fill`, `refusal`, `note` |
| `payload` | object | kind-specific, validated per kind |
| `prev_hash` | str | `hash` of the previous event, or 64 zeros |
| `hash` | str | SHA-256 over the canonical JSON of the other fields |

**API.**

| Call | Does |
|---|---|
| `EventLog(dir).append(kind, payload, *, run_id, sim_ts=None)` | validates, assigns `seq` and hashes, writes one line, flushes, returns the event |
| `EventLog(dir).read(since_seq=1)` | iterates events in order |
| `EventLog(dir).verify()` | walks the chain; returns the first break or none |

**CLI.** `python -m fintech log tail [-n N]` and `python -m
fintech log verify` (exit 0 clean, 1 on a break, naming the
`seq` and file).

**States.** Empty log: `tail` prints nothing and exits 0;
`verify` exits 0. Broken chain: `append` refuses to write and
says where the break is.

Decisions made upfront (do not ask):

- One writer at a time. A lock file in the log directory; a
  second writer fails loudly and does not wait.
- Canonical JSON is sorted keys, no extra whitespace, UTF-8.
- Unknown `kind` is an error, never written.
- Payload schemas are plain dataclasses with explicit
  validation. No schema library is added for this.
- Amounts in payloads are decimal strings, never floats.

## Contracts

- The file format and field names above. Later specs add
  payload kinds; they never change existing fields.
- CLI verbs `log tail` and `log verify` and their exit codes.

## Acceptance

- **A1** `append` writes exactly one line per event, never
  modifies earlier bytes, and a reopened log continues `seq`
  and the hash chain across day files.
- **A2** `verify` detects an edited, deleted, inserted or
  reordered line and reports the first bad `seq`; `append`
  refuses to extend a broken chain.
- **A3** `log tail` and `log verify` meet their contract, an
  unknown kind or an invalid payload is rejected, and a second
  concurrent writer fails loudly.

## Open questions

(None.)

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **02.1** Append and read with gapless `seq` across day
  files · M · closes A1 · needs 01.3
- [ ] **02.2** Hash chain, `verify`, and refusal to extend a
  broken chain · S · closes A2 · needs 02.1
- [ ] **02.3** CLI verbs, payload validation and the writer
  lock · S · closes A3 · needs 02.2
