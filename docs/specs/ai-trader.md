# Spec: the AI trader's decision file

Code: `engine/ai_trader.py`, `scripts/ai_decision.py`. Status: draft. Plan: `plan/12-agent-paper-trader.md` (chunk 12.1, acceptance A1). ADR-0020 point 4 (Claude proposes paper trades, the governor checks them). ADR-0034 (Proposed) is about who may write the file; nothing here depends on it.

## What it does

Once a day, before the next US session opens, Claude decides what the AI paper trader should hold in that session. The decision is one small JSON file. `scripts/ai_decision.py` is the only thing that writes it, and it refuses a file for a session that has already opened. `engine/ai_trader.py` checks a decision and reads a folder of them back.

Paper only. The file is the AI trader's only output. Nothing here places an order, calls a broker, calls a model, holds a key, or reads git, the network or market data. The paper bot never reads these files.

Not built yet: the replay of the files through the simulator (chunk 12.2, "Replay" below) and the forward file's entry (chunk 12.3).

## The file

`ai_trader/YYYY-MM-DD.json` on the `paper-config` branch, named for the session it is for. One JSON object, UTF-8. All four fields are required. Any other field is refused, and so is a field or a symbol given twice.

| Field | Type | Meaning |
|---|---|---|
| `session` | string, `YYYY-MM-DD` | The XNYS session the targets are for. Exactly that form. It must be a session (not a weekend, not a holiday), on or after 2026-12-03, and equal to the file name. |
| `written_at` | string, `YYYY-MM-DDTHH:MM:SSZ` | The UTC instant the writer stamped. Exactly that form: whole seconds, a `T`, a final `Z`. It must be before the session's open. |
| `targets` | object | Symbol to share of the account. `{}` is "all cash". |
| `reason` | string | One line, not empty, no line break. |

Example:

```json
{
  "session": "2026-12-07",
  "written_at": "2026-12-07T14:29:00Z",
  "targets": {"QQQ": 0.6, "SPY": 0.3},
  "reason": "made up: trend still up, keep some cash"
}
```

### `targets`

- A symbol is one US equity ticker in the shape `engine.paper_rules.check` accepts: letters only, capitals only, at most 5.
- A symbol in `engine.governor.ALWAYS_BLOCKED` (ANT: `CHARTER.md` s2, ADR-0003) is refused by name, whatever the allowed list says.
- A share is a JSON number above 0 and at most 1. `true`, `false`, a string, `NaN` and an infinity are refused. A share of 0 is refused: to hold none of a symbol, leave it out.
- The shares sum to at most 1 (long only, no leverage). A sum up to `1e-9` above 1 is taken as 1, so `0.1 + 0.2 + 0.7` passes.
- With an allowed list (below), a symbol not on it is refused by name.

### Allowed symbols

A symbol must be `SPY`, the symbol of the rule in use, or the symbol of a candidate: those are the symbols the daily simulation fetches bars for. `allowed_symbols(rule, candidates)` builds the set from a rules mapping (`config/paper_rules.yaml`) and the candidates list (`config/candidates.yaml`). The writer always applies it. `check` and `load_dir` apply it when they are given the set.

### The session's open

`session_open(day)` is the XNYS open as a UTC instant, from `exchange_calendars`, the same calendar `engine.data.SessionClock` uses for the close. If the calendar is not installed, or the lookup fails, the decision is refused: there is no fixed-time fallback.

`written_at` is the writer's own clock, or `--now`. It is a statement in the file, not proof: a file edited by hand could carry any time. The proof that a file existed before the open is its commit on `paper-config`, which this code does not read.

## Checking: `engine/ai_trader.py`

- `check(decision, symbols=None, name=None)` returns the decision or raises `AITraderError`. `symbols` is the allowed set, or `None` to skip that one check. `name` is the file's name; when given, `session` must match it.
- `load_dir(path, symbols=None)` reads every file in a folder and returns the checked decisions as a list, oldest session first. An empty folder is an empty list. Every entry must be a file named `YYYY-MM-DD.json`: anything else in the folder is refused, and so is a folder that does not exist.
- `AITraderError` is a `ValueError`. Its message is `<field>: <what is wrong>`, and from `load_dir` it is `<file name>: <field>: <what is wrong>`. It has two attributes: `field` (`session`, `written_at`, `targets`, `reason`, `decision` for the object as a whole, `file` for a file that cannot be read or is misnamed, `dir` for the folder) and `file` (the file's name, or `None`). A refused symbol is named in the message: `targets: ANT: ...`.
- Checks run in a fixed order: the object and its fields, `session`, `written_at`, `targets`, `reason`. The first failure is the one reported.

## Writing: `scripts/ai_decision.py`

```
python scripts/ai_decision.py --dir <folder> --session YYYY-MM-DD --targets '<json>' \
    --reason "<line>" --rules <file> --candidates <file> [--now <UTC time>]
```

| Flag | Meaning |
|---|---|
| `--dir` | The `ai_trader` folder. Made if it does not exist. |
| `--session` | The session the decision is for. |
| `--targets` | The `targets` object as JSON text. |
| `--reason` | One line. |
| `--rules` | The rules file in use (`config/paper_rules.yaml`). |
| `--candidates` | The candidates file (`config/candidates.yaml`). |
| `--now` | The instant to treat as now, `YYYY-MM-DDTHH:MM:SSZ`. Default: the PC's clock. Tests pass it. |

The writer stamps `written_at` itself (now, cut to the whole second) and writes `<dir>/<session>.json`. There is no flag that sets `written_at` apart from now, none that overwrites, and none that skips a check.

| Exit | Meaning | Output |
|---|---|---|
| 0 | the file is written | stdout: one line, `ai_decision: wrote <path>: ...` |
| 10 | that session's file already exists; it is left exactly as it was | stdout: one line, `ai_decision: already written: ...` |
| 2 | refused; nothing is written | stderr: one line, `ai_decision: refused: <field>: ...` |

Exit 2 covers: the session's open is at or before now; `--session` is not a date in that form, not a session, or before 2026-12-03; a bad `--targets` (not JSON, not an object, a bad symbol, ANT, a symbol not allowed, a bad share, a sum above 1); a bad `--reason`; a bad `--now`; a `--rules` or `--candidates` file that cannot be read or fails `engine.paper_rules.check`; a missing or unknown flag.

Order: `--session`'s form is checked first (exit 2). Then the existing file (exit 10), so a second run on the same day is exit 10 even after the open. Then everything else (exit 2). The file is created with an exclusive open, so two runs at once cannot both write it.

The decision file is never written by hand, and never backdated. A day with no file is a day the AI trader holds.

## Replay

Chunk 12.2. Not built.
