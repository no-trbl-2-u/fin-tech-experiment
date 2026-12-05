# 03 — The ledger notices a missing tail

> Deleting the newest records from a ledger file is detected.

## Why

`engine/ledger.py` says it itself: deleting trailing records
cannot be detected from the file alone (checked 2026-12-04;
`plan/CURRENT-STATE.md` milestone 1). The hash chain catches an
edit or a gap in the middle, but a file cut short still
verifies. `engine/ledger_branch.py` already refuses a shorter
ledger when pushing `paper-ledger`; a local file has no such
check.

Checked 2026-12-04 against the code, before chunking:

- Nothing of this spec is built. `Ledger.append` writes the
  ledger file only; `Ledger.verify()` reads the ledger file
  only.
- There is no `docs/specs/ledger.md`. The ledger is described
  in its own docstring and one line of `engine/README.md`. A3
  needs the spec file, so the first chunk creates it.
- `Ledger.__init__` runs `verify()` only when the ledger file
  exists, and `append` raises `LedgerError` after a failed
  verify. A ledger file deleted whole would start again at
  `seq` 1 today.
- Callers: `scripts/daily_paper_run.py`,
  `scripts/run_backtest.py` (writes
  `results/<name>.ledger.jsonl`, tracked), `engine/grid.py` and
  `scripts/forward_sim.py` (temporary folders),
  `engine/ledger_branch.py` (verifies the old and the new file
  before a push).
- `paper-run.yml` loads `ledger.jsonl` from `paper-ledger` with
  no sidecar, uploads the whole `results/paper/` folder to the
  persist job, and commits `ledger.jsonl` only.

## Design

- **A head record kept beside the ledger.** After each append,
  the ledger writes its last `seq` and hash to a small sidecar
  file next to it. `verify()` compares the file's last record
  with the sidecar.
- **Fail closed, but stay usable.** A sidecar ahead of the
  file is a failed verify. A missing sidecar is reported as
  "tail not checked", not as a failure, so existing ledgers and
  the `paper-ledger` branch keep working.
- **The ledger file format does not change.**

Decisions made upfront (do not ask):

- **Name.** The sidecar is the ledger's path plus `.head`:
  `ledger.jsonl` has `ledger.jsonl.head`.
- **Format.** One line of the ledger's own canonical JSON
  (`_canonical`) and a newline: `{"hash":"<64 hex>","seq":<n>}`.
- **Writing.** `Ledger.append` writes the sidecar after the
  record is flushed and synced: a temporary file in the same
  folder, synced, then `os.replace`. A crash between the two
  writes leaves the sidecar one record behind, which is not a
  failure (next point).
- **`verify()` with a sidecar.** The chain is checked first, as
  today, and a chain failure is returned as today. Then, with
  `last` the file's last `seq` (0 for an empty or missing
  file) and `(s, h)` the sidecar's `seq` and hash:
  - `last < s`: failed, `first_bad_seq = last + 1` (the first
    missing record).
  - the record at `seq` `s` has another hash: failed,
    `first_bad_seq = s` (the tail was cut and written again).
  - the record at `s` has hash `h`, with `last >= s`: ok. The
    next append rewrites the sidecar.
  - the sidecar cannot be read or is not that one JSON object:
    failed, `first_bad_seq = last + 1`.
- **A missing ledger file with a sidecar** is a tail cut to
  nothing: `verify()` returns `(False, 1)`, and
  `Ledger.__init__` verifies whenever either file exists, so
  `append` refuses.
- **"Tail not checked"** is `Ledger.tail_state()`, a new method
  returning `"checked"` (sidecar present and it agrees),
  `"unchecked"` (no sidecar) or `"failed"`. `verify()` keeps
  its two-value return. No runner prints anything new.
- **Git.** `*.head` is not ignored. A run that commits a
  ledger under `results/` commits its sidecar with it.
- **What the sidecar does not catch**, to be said in
  `docs/specs/ledger.md`: someone who removes or rewrites both
  files. It catches a file cut short or half copied.

Not in this spec:

- Keeping a sidecar on the `paper-ledger` branch. That means
  editing `paper-run.yml`, and no chunk here edits a workflow.
  The branch's git history stays the second witness there, as
  `engine/ledger_branch.py` says.
- Catching `LedgerError` in `scripts/daily_paper_run.py`. A
  failed verify stops the run with the error, as it does today.

## Contracts

- The sidecar's name and format.
- `Ledger.verify()` keeps returning `(ok, first_bad_seq)`.
- The ledger's JSON Lines format and hash chain: the six
  fields, the canonical JSON, the hash. A change to either is
  the owner's call, not a chunk's.
- `python -m engine.ledger_branch OLD NEW`: arguments, exit
  codes and reasons as they are.

## Acceptance

- **A1** Appending keeps the sidecar equal to the last record,
  across reopen.
- **A2** A ledger with trailing records removed fails `verify`
  when its sidecar is present.
- **A3** A ledger with no sidecar verifies as before, and
  `docs/specs/` describes the sidecar.

## Open questions

(None.)

## Chunks
Measure: 3 open · 0 closed · next A4

- [ ] **03.1** Every append leaves a head record beside the
  ledger · S · closes A1 · needs —
  - Contract first: create `docs/specs/ledger.md`. It
    describes the ledger as built (fields, canonical JSON,
    hash chain, kinds, `append`, `verify`, iteration) and the
    sidecar's name and format from Design.
  - `engine/ledger.py`: `Ledger.append` writes the sidecar as
    Design says. `verify()` is not changed in this chunk.
  - Tests in `tests/test_ledger.py`: the sidecar equals the
    last record's `seq` and hash after one append, after
    several, and after reopening and appending again; a ledger
    with no sidecar gets one on its next append.
  - The ledger file is byte for byte what it was: a test pins
    the record's six keys and that a record's hash is still
    the hash of its canonical JSON. The existing tests in
    `tests/test_ledger.py` and `tests/test_ledger_branch.py`
    pass unedited.
  - Made-up records in `tmp_path` only. No network, no broker
    call, no bar data.
- [ ] **03.2** A ledger cut short fails verify; one with no
  sidecar verifies as before · M · closes A2, A3 · needs 03.1
  - `engine/ledger.py`: `verify()` follows the sidecar rules
    in Design, one test for each case there: tail removed,
    tail cut and written again, file ahead of the sidecar
    (ok), unreadable sidecar, ledger file missing with a
    sidecar, no sidecar (the result of today's `verify()`).
  - `Ledger.tail_state()` returns `"checked"`, `"unchecked"`
    or `"failed"`. `Ledger.__init__` verifies when either file
    exists, and `append` raises `LedgerError` after a failed
    tail check.
  - `engine/ledger_branch.py` is not edited. A test shows
    `prepare_update` accepts an old file with no sidecar and a
    new file with one, and refuses a new file cut short beside
    its sidecar.
  - Read `paper-run.yml` to confirm the flow in "Why" still
    holds. Do not edit it, or any other workflow.
  - `docs/specs/ledger.md` gains the `verify()` rules,
    `tail_state()` and what the sidecar does not catch.
    `engine/README.md`'s ledger line and the "Limit" sentence
    in `engine/ledger.py`'s docstring are brought up to date.
  - The ledger file format and `verify()`'s two-value return
    do not change. If either seems to need to, stop and put
    the question to the owner.
  - Made-up records in `tmp_path` only. No network, no broker
    call, no bar data.
