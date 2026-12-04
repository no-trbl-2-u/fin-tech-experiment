# Spec: the daily loop's decision record

Code: `engine/loop_log.py`. Status: draft. Plan: `plan/08-loop-scorecard.md` (chunk 08.1, acceptance A1). ADR-0030 (the daily loop changes the paper rules freely and logs why).

## What it does

Each loop day ends in one decision: the paper rules were kept, or they were changed. The loop appends that decision as one JSON line to `log/decisions.jsonl` on the `paper-config` branch. `engine/loop_log.py` checks a line, appends it and reads the file back. It is given a file path. It reads no git, no network and no market data.

## The line

One JSON object per line, UTF-8, ending in a newline (LF). All seven fields are required. Any other field is refused.

| Field | Type | Meaning |
|---|---|---|
| `date` | string, `YYYY-MM-DD` | The loop day. JSON has no date type, so it is an ISO string, and exactly that form: `2026-12-4`, `20261204` and a date with a time are refused. |
| `action` | `"kept"` or `"changed"` | What the loop did to the paper rules that day. |
| `rule_before` | rule object | The rule in use when the loop started. |
| `rule_after` | rule object | The rule in use when the loop finished. The same rule as `rule_before` when kept. |
| `reason` | string | One line, not empty, no line break. |
| `forward_days` | integer, 0 or more | Forward trading days in the forward file the loop read that day (its `days`). |
| `attempt_count` | integer, 0 or more | The running count of rules ever tried (ADR-0030), as of that day. |

Example:

```json
{"date": "2026-12-07", "action": "changed", "rule_before": {"strategy": "buyhold", "symbol": "QQQ", "vol_target": 0.15}, "rule_after": {"strategy": "trend_weekly", "symbol": "QQQ", "weeks": 26}, "reason": "weekly trend led on every forward day", "forward_days": 3, "attempt_count": 32}
```

`true` and `false` are not integers here, and neither is `3.0`.

## Rule objects

A rule object holds the trading keys only: `symbol`, `strategy`, and where they apply `months`, `weeks`, `vol_target`. This is the shape of an entry in `config/candidates.yaml` and of `results[].rule` in a forward file (`scripts/forward_sim.py`), so a decision's rule and a forward curve's rule are the same kind of object.

`set_on`, `set_by` and `reason` are not stored in a rule, and a stored rule that has one is refused. The decision line already says when (`date`) and why (`reason`), and a second copy could disagree with it. So no `set_on` is stored anywhere in the file.

The trading keys are checked by `engine.paper_rules.check`, the same check the paper bot uses: a bad strategy, symbol, `months`, `weeks` or `vol_target` is refused there, and the message is passed on under the field's name (`rule_after: strategy must be one of ...`).

### Comparing two rules: `rule_key`

`rule_key(rule)` returns a string, for example `QQQ hold + vol target 0.15` or `QQQ weekly 26`. Two rules have the same key exactly when `paper_rules.build` would run them as the same strategy. It is the only supported way to compare rules; comparing the objects with `==` is not.

These make no difference to the key:

- the order of the keys;
- `set_on`, `set_by`, `reason` (it accepts a full paper rules object and ignores them);
- a default written out or left out: `trend` is 10 months, `tsmom` is 12 months, `trend_weekly` is 40 weeks;
- a key the strategy does not read, such as `months` on `buyhold`;
- how a number is written: `0.15`, `0.150` and `0.15000000000000002` are one target, and so are `1` and `1.0`. The target is rounded to 6 decimals.

The names and defaults come from `paper_rules.label`; they are not copied into this module. The key is for matching, not for display: use `paper_rules.label` for text a person reads. A change to `label`'s wording changes the keys, which is harmless because keys are computed when needed and never stored.

To find a decision's curve in a forward file: `{rule_key(r["rule"]): r for r in forward["results"]}`, then look up `rule_key(decision["rule_after"])`.

## Rules for one line

`check(line, prev=None)` returns the line or raises `LoopLogError`. The message starts with the name of the field at fault, and the error's `field` attribute holds it.

1. The line is a JSON object with exactly the seven fields. A missing field is `<field>: missing`. Extra fields are `unknown fields: [...]`.
2. `date` is a real calendar date written `YYYY-MM-DD`.
3. `action` is `kept` or `changed`.
4. `rule_before` and `rule_after` are rule objects as above.
5. `kept` needs the two rules to have the same `rule_key`. `changed` needs them to differ. A rule rewritten with the same meaning (a default spelled out) is not a change. The error is on `action`.
6. `reason` is one non-empty line.
7. `forward_days` and `attempt_count` are integers, 0 or more.

## Rules between lines

Checked against the line before, by `check(line, prev)`, on every read and every append:

8. One line per loop day: a second line for the same `date` is refused.
9. Dates do not go backwards. A gap is fine (weekends, a day the loop did not run).
10. `attempt_count` never goes down. Staying the same is fine.

## Reading

`read(path)` returns a list of the lines as dicts, oldest first, with `date` still a string.

- A file that does not exist is an empty list.
- Every line is checked, with rules 1 to 10. The first bad line raises `LoopLogError` whose message starts `line N: ` and whose `line` attribute is N. A line is never skipped. A line that is not JSON, a blank line and a line that is not UTF-8 are bad lines.
- A file whose last line has no newline still reads. CRLF line ends still read.

## Appending

`append(path, decision)` returns the line as stored.

- It reads and checks the whole file first, then checks the new line against the last one. If anything fails, nothing is written and no folder is created.
- It refuses to append to a file whose last line has no newline, rather than join two lines into one.
- It writes exactly one line: the seven fields in the order of the table, text as UTF-8 (not `\u` escapes), one LF at the end. It creates the folder if it is missing. The file is opened for append only.
- Two conveniences, so the loop can pass what it has loaded: a `date` that is a `datetime.date` is stored as its ISO string, and a rule that is a full paper rules object (from `paper_rules.load`) is stored as its trading keys. `check` and `read` do not do this: a stored line must already be in the stored form.

## Not covered

- The scorecard (`scripts/loop_scorecard.py`, chunk 08.2) and its output. It gets its own section in this file when it is built, as do the benchmark note (08.4) and the luck panel's formula (08.5).
- Git. Fetching `paper-config`, committing and pushing the file are the daily-loop skill's job (chunk 08.3).
- Whether `rule_before` equals the previous line's `rule_after`. The rules can be changed between loop runs by hand, so a break in that chain is allowed.
- Whether `date` is a trading day, is on or after the forward start (2026-12-03), or is today.
- Whether `forward_days` goes down, or whether `attempt_count` is the true count. They are recorded as given.
- Tampering. The file is not hash-chained; its history is the branch's git history.
- Two writers at once. The loop is one run a day.

## Tests (`tests/test_loop_log.py`)

Small made-up lines and files in a temporary folder; no network, no git, no market data. Append then read gives the lines back; one UTF-8 line with a newline, fields in order, dates as strings; a missing file is empty; the repo's own `config/paper_rules.yaml` and a candidate can be logged. `trading_rule` drops who, when and why. `rule_key`: order, number spelling, defaults and unread keys make no difference; different rules differ; a forward file's `results[].rule` matches a decision's rule; a bad rule is refused. Each field missing, an unknown field, a line that is not an object; bad dates, actions, rules (under `rule_before` and `rule_after`, stored `set_on` included), reasons and counts, each refused by field name. `kept` with different rules and `changed` with equal ones. A second line for a date, a date going backwards, an `attempt_count` going down. A corrupt third line fails reading with `line 3` and stops an append with the file unchanged; a corrupt first line; a line that is not UTF-8; a file with no final newline reads but is not appended to; CRLF reads; a refused decision writes nothing; `append` leaves its argument alone.
