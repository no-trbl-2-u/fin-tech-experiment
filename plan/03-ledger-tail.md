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

## Contracts

- The sidecar's name and format.
- `Ledger.verify()` keeps returning `(ok, first_bad_seq)`.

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

Not chunked yet.
