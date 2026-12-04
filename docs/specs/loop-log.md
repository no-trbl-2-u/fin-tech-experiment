# Spec: the daily loop's decision record

Code: `engine/loop_log.py`, `scripts/loop_decision.py`, `scripts/loop_scorecard.py`. Status: draft. Plan: `plan/08-loop-scorecard.md` (chunks 08.1 to 08.3, acceptance A1 to A4). ADR-0030 (the daily loop changes the paper rules freely and logs why).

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

## Writing a line

Code: `scripts/loop_decision.py` (chunk 08.3, acceptance A4). The module above has no command line, and the daily-loop skill never writes a line by hand: it calls this script once a day, after it has decided.

```
python3 scripts/loop_decision.py --log log/decisions.jsonl --date 2026-12-07 --before before.yaml --after paper_rules.yaml --reason "one line" --forward results/forward/2026-12-07.json --new-rules-tried 2 --first-count 154
```

| Flag | Meaning |
|---|---|
| `--log` | The decision record. Made, with its folder, if it does not exist. |
| `--date` | The loop day, `YYYY-MM-DD`. |
| `--before` | The rules file in use when the loop started: a copy the loop takes before it edits anything. |
| `--after` | The rules file in use now. |
| `--reason` | One line. |
| `--forward` or `--forward-days` | Exactly one of the two. `--forward` is the forward file read that day, and its `days` is logged; `--forward-days N` is for a day with no forward file. |
| `--new-rules-tried` | How many rules were tried that day that had never been tried before. 0 or more. |
| `--first-count` | The attempt count before the record's first line: the number in `docs/experiments/README.md`, 154 on 2026-12-04. |

A rules file is `config/paper_rules.yaml`'s shape; `set_on`, `set_by` and `reason` are dropped, so the line stores the trading keys only. One candidate-style mapping without them is accepted too. Each is checked with `rule_key`.

The script works out two fields itself:

- `action` is `kept` when the two files have the same `rule_key`, else `changed`. A new `reason` or `set_on`, or a default written out, is not a change.
- `attempt_count` is the last line's count plus `--new-rules-tried`. On the first line it is `--first-count` plus `--new-rules-tried`, and `--first-count` is required. On every later line `--first-count` is ignored and the output says so, so the loop can pass the same command every day.

Exit codes (the convention of `scripts/alerts.py`):

- **0**: one line written, by `loop_log.append`. One line on stdout says what was logged, for example `loop_decision: logged 2026-12-07 changed: QQQ hold + vol target 15% -> QQQ weekly 26; attempt count 156 (154 + 2); 3 forward days -> log/decisions.jsonl`.
- **10**: already logged today. The record's last line has this date. Nothing is written and the line that is there is not altered. The loop treats this as fine.
- **2**: bad input, one line on stderr starting `loop_decision: bad input:`, nothing written and no folder made. The message names the flag or field at fault (`before:`, `after:`, `forward:`, `forward-days:`, `new-rules-tried:`, `first-count:`, `date:`, `reason:`). A corrupt record reads `decisions file: line N: ...`; this is checked first, so a corrupt record is exit 2 even on a day that has a line. A record whose last line has no newline is refused the same way. A missing flag, or both of `--forward` and `--forward-days`, is also exit 2 (the argument parser's).

On a corrupt record the loop reports the line number, writes no decision line that day and leaves the file for the owner.

### Tests (`tests/test_loop_decision.py`, `tests/test_daily_loop_skill.py`)

Made-up rules files and lines in a temporary folder; no network, no git. A kept first line and its count from `--first-count`; `changed` derived from two different rules; a full rules file stored as trading keys only and read back by `loop_log.read`; the same rule written differently is `kept`; a candidate-style rule; a later line counts from the line before; `--first-count` ignored on a later line; `days` taken from a forward file; the pure function writes nothing. Exit 10 with the file unchanged. Exit 2 with nothing written and the flag named for: no `--first-count` on the first line, a bad date, reason, count, rules file or forward file, a date before the last line, a corrupt third line (also on a day that has a line), a record with no final newline. The script run as a command.

`tests/test_daily_loop_skill.py` reads the skill's text and checks that it still holds every hard limit and valid front matter; that the scorecard step comes before the deciding step, names the exit code, "no scorecard today" and never reading an older file; that it says the scorecard is information, not a gate; that a replaced rule stays in `candidates.yaml`; that the decision line is written by the script, never by hand, with exit 10 and the corrupt-record rule; that every flag the skill passes exists in the two scripts; and that the dashboard step shows the scorecard. It checks words, not what an agent then does.

## Not covered

- The luck panel's formula (08.5). It gets its own section in this file when it is built. The scorecard is described under "Scorecard" below, the benchmark's price series under "Price series".
- Git. Fetching `paper-config`, committing and pushing the file are the daily-loop skill's job (`.claude/skills/daily-loop/SKILL.md`).
- Whether `rule_before` equals the previous line's `rule_after`. The rules can be changed between loop runs by hand, so a break in that chain is allowed.
- Whether `date` is a trading day, is on or after the forward start (2026-12-03), or is today.
- Whether `forward_days` goes down, or whether `attempt_count` is the true count. They are recorded as given.
- Tampering. The file is not hash-chained; its history is the branch's git history.
- Two writers at once. The loop is one run a day.

## Tests (`tests/test_loop_log.py`)

Small made-up lines and files in a temporary folder; no network, no git, no market data. Append then read gives the lines back; one UTF-8 line with a newline, fields in order, dates as strings; a missing file is empty; the repo's own `config/paper_rules.yaml` and a candidate can be logged. `trading_rule` drops who, when and why. `rule_key`: order, number spelling, defaults and unread keys make no difference; different rules differ; a forward file's `results[].rule` matches a decision's rule; a bad rule is refused. Each field missing, an unknown field, a line that is not an object; bad dates, actions, rules (under `rule_before` and `rule_after`, stored `set_on` included), reasons and counts, each refused by field name. `kept` with different rules and `changed` with equal ones. A second line for a date, a date going backwards, an `attempt_count` going down. A corrupt third line fails reading with `line 3` and stops an append with the file unchanged; a corrupt first line; a line that is not UTF-8; a file with no final newline reads but is not appended to; CRLF reads; a refused decision writes nothing; `append` leaves its argument alone.

## Scorecard

Code: `scripts/loop_scorecard.py` (chunk 08.2, acceptance A2 and A3). It answers one question for each change the loop made: on the forward days since, did the new rule do better than the rule it replaced?

```
python3 scripts/loop_scorecard.py --decisions log/decisions.jsonl --forward results/forward/2026-12-04.json --out results/scorecard.json
```

It is information only (ADR-0030). It never blocks a change, and it exits 0 on every valid run, including one where no change helped. It reads no network, no git and no market data.

### Inputs

- `--decisions`: the decision record above, read with `loop_log.read`. A file that does not exist is an empty record: zero decisions, not an error.
- `--forward`: one forward file as `scripts/forward_sim.py` writes it, normally the newest. These fields are read: `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_curve`, and for each entry of `results` its `rule` and `curve`; and, when they are there, `benchmark_series` and `series` (see "Price series"). A curve is a list of `[date, equity]` pairs. Every other field is ignored, `total_return` included.
- `--out`: where the scorecard is written. The folder is created if it is missing.

### What a curve point is

`forward_sim.py` takes its curves from `engine.backtest.run`, which records one point per session: the equity at that day's close, after that day's fills at the open. So `[D, e]` means "worth `e` at the close of D". Every curve starts with a fresh $2,000 on 2026-12-03, whatever day the rule was adopted. The file's `total_return` is therefore the return since 2026-12-03, not since a change, and the scorecard never reads it.

### Since the change

A decision dated D is made after D's close. Its returns run from the close of D to the close of the file's last day:

- **Base point**: the curve's value on the last curve day on or before D. For a trading day that is D itself. For a decision made on a weekend or holiday it is the close before it, which is what the rule was worth when the decision was made.
- **End point**: the curve's value on its last day.
- **Return**: `end / base - 1`, a plain fraction (`0.0123` is 1.23%), rounded to 6 decimals.
- `days_scored` is the number of curve days after the base day. `from_date` and `to_date` are the two days used.

This matches the plan's "from the day after the change to the last day": the first day counted is the first close after the decision. D's own move is left out because both rules' curves already held it when the loop chose.

The same two days are used for the new rule, the old rule and the benchmark. That is only sound when all three curves have the same dates, so a forward file where any result's curve dates differ from the benchmark curve's is refused (see "Bad input").

The returns compare the two rules' own forward simulations over the same days. They are not the paper account's return: each simulated curve trades as if the rule had been in use since 2026-12-03.

### The three outcomes of a change

Each `changed` decision gets exactly one `status`, tested in this order:

1. `not scored yet`: there is no forward day after the decision. That is: D is the curve's last day or later, D is before the curve's first day (no base point), or the forward file has no days. `days_scored` is 0, and every return, `helped` and `beat_benchmark` are `null`.
2. `not tracked`: the old rule, the new rule or both have no curve in the forward file. A rule is matched to a curve with `loop_log.rule_key`, never by comparing objects. The missing rule's `return` is `null`, never zero; the rule that has a curve, and the benchmark, still get their returns.
3. `scored`: both rules have curves and at least one day has passed.

A change that is both too recent and has an untracked rule counts once, as `not scored yet`. Its `new_rule.status` and `old_rule.status` still say which rule has no curve.

Two entries in `results` can have the same `rule_key` (a default written out in one and left out in the other). They are one rule and must have the same curve; the first is used. If their curves differ, the file is refused.

### `helped` and `beat_benchmark`

- `helped` is `true` when the new rule's return is strictly greater than the old rule's, `false` when it is equal or lower, and `null` when the change is not `scored`. `null` means unknown. It is never counted as not helping.
- `beat_benchmark` is `true` when the new rule's return is strictly greater than the benchmark's, `false` when equal or lower, and `null` when the new rule is not tracked or the change is not scored yet. It can be known when `helped` is not (old rule untracked). It is also `null` on every change when the benchmark's price series is not known to include dividends (see "Price series"): `true` or `false` is only ever said against a benchmark with dividends.
- Both compare the rounded returns that are printed, so the file never shows two equal numbers with `helped: true`.

The benchmark is whatever the forward file names in `benchmark` (today `SPY`, run as "SPY hold" through the same engine). The symbol is copied from the file, not written into the script.

### Price series (chunk 08.4, acceptance A5)

The benchmark is meant to be SPY with dividends reinvested (`plan/08-loop-scorecard.md`). The scorecard does not assume it: it reports which price series the forward file says it used.

**Where the fact comes from.** `scripts/fetch_bars.py` writes `<SYMBOL>.meta.json` beside each `<SYMBOL>.csv` with the `feed` and `adjustment` it asked Alpaca for (`docs/specs/fetch.md`). `scripts/forward_sim.py` reads that file for every symbol it loads and adds two fields to the forward file. Every other field of the forward file is as before.

```json
"benchmark_series": {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": true},
"series": {"SPY": {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": true},
           "QQQ": {"symbol": "QQQ", "feed": "iex", "adjustment": "all", "dividends": true}}
```

- `series` has one entry per symbol loaded: the benchmark and every candidate's symbol. `benchmark_series` is the benchmark's entry. Both are written also when there are no forward days yet.
- `dividends` is `true` for adjustment `dividend` or `all`, `false` for `raw` or `split` (`engine.fetch.includes_dividends`).
- With no meta file, one that is not JSON, one for another symbol or a crypto fetch, or one whose adjustment is not one of the four, the entry is `{"symbol": ..., "feed": "unknown", "adjustment": "unknown", "dividends": null}`. Unknown is never reported as true. A meta file with a good adjustment and no feed keeps the adjustment and reads `feed` `"unknown"`.
- The simulation also prints one line, for example `benchmark SPY: feed iex, adjustment all, dividends yes`.

"With dividends reinvested" means the bars are dividend-adjusted prices: Alpaca scales earlier prices down by each dividend, so a return between two days of the series is close to the return with each dividend put back into the shares. It is not a separate cash-dividend simulation.

**Rules and the benchmark use the same series.** A rule that holds a dividend-paying symbol is simulated on that symbol's bars, and the daily simulation fetches every symbol in one loop with the same flags (`.github/workflows/daily-sim.yml`: `--feed iex --adjustment all`). So a rule's return and the benchmark's are the same kind of number. The scorecard checks this instead of trusting it: if any entry of `series` has another `adjustment` than the benchmark's, the forward file is bad input (exit 2, message starting `series.<SYMBOL>`). An unknown series beside a known one counts as different. All unknown, or all the same adjustment without dividends, is not a mismatch: the scorecard is written and no beat is claimed. Feeds are not compared.

**What the scorecard reports.** `forward.benchmark_series` (the checked object: `symbol`, `feed`, `adjustment`, `dividends`) and `forward.benchmark_note`, one of three sentences:

| `dividends` | `benchmark_note` | `beat_benchmark` |
|---|---|---|
| `true` | `SPY with dividends reinvested (iex, adjustment all)` | `true`, `false` or `null`, as above |
| `false` | `SPY without dividends (iex, adjustment raw): this understates the benchmark, so no beat is claimed` | `null` on every change |
| `null` | `SPY, price series unknown: no beat is claimed` | `null` on every change |

Only `beat_benchmark` changes. The returns, `changes[].benchmark.return` included, `helped`, every status and the totals are the same whatever the series: they compare the rules' own curves. The command also prints `loop_scorecard: benchmark: <note>`.

A forward file from before this chunk has neither field. It is still valid input and reads as unknown.

**Schema.** These are new fields, which alone would not raise `schema`. But `beat_benchmark` changed meaning: under schema 1, `true` meant "the new rule's return is above the benchmark's, whatever series that was"; from schema 2, `true` or `false` also says the benchmark includes dividends, and the same inputs that gave `true` under 1 can give `null`. So `schema` is `2`. Nothing in the repo read `schema` 1 by number.

### Output

One JSON object with four named sections, in this order. Later chunks add sections or fields; they do not rename or remove these. `schema` goes up only when a field here changes meaning.

| Field | Meaning |
|---|---|
| `schema` | Integer, `2` (see "Price series", Schema). |
| `forward.forward_start`, `forward.last_date`, `forward.days`, `forward.benchmark` | Copied from the forward file. |
| `forward.min_days` | `20`: the number of forward days under which `too_few_days` is true. |
| `forward.benchmark_series` | `symbol`, `feed`, `adjustment`, `dividends` (`true`, `false` or `null`) of the benchmark's bars, from the forward file; all unknown when the file does not say. |
| `forward.benchmark_note` | One sentence saying the same, and that no beat is claimed when `dividends` is not `true`. |
| `totals.decisions` | Lines in the decision record. |
| `totals.kept` | Lines with `action` `kept`. Counted, never scored. |
| `totals.changes_made` | Lines with `action` `changed`. |
| `totals.changes_scored` | Changes with status `scored`. |
| `totals.changes_helped` | Changes with `helped` `true`. Always out of `changes_scored`. |
| `totals.changes_not_tracked` | Changes with status `not tracked`. |
| `totals.changes_not_scored_yet` | Changes with status `not scored yet`. |
| `totals.forward_days` | The forward file's `days`. |
| `totals.too_few_days` | `true` when `forward_days` is under 20. 20 trading days is about one month, the minimum paper period in `CHARTER.md` stage 3. |
| `changes` | One object per `changed` decision, oldest first. |
| `changes[].date`, `changes[].reason` | Copied from the decision line. |
| `changes[].status` | `scored`, `not tracked` or `not scored yet`. |
| `changes[].from_date`, `changes[].to_date` | The base day and the end day. Both `null` when not scored yet. |
| `changes[].days_scored` | Forward days after the base day. 0 when not scored yet. |
| `changes[].new_rule`, `changes[].old_rule` | `rule` (the decision's rule object), `label` (`paper_rules.label`, for display), `status` (`tracked` or `not tracked`), `return` (fraction or `null`). |
| `changes[].benchmark` | `symbol` (from the forward file) and `return` (fraction, or `null` when not scored yet). |
| `changes[].helped`, `changes[].beat_benchmark` | `true`, `false` or `null`, as above. |

The totals always add up: `decisions = kept + changes_made`, and `changes_made = changes_scored + changes_not_tracked + changes_not_scored_yet`.

Example, one change on 2026-12-04 and a forward file ending 2026-12-09:

```json
{
 "schema": 2,
 "forward": {"forward_start": "2026-12-03", "last_date": "2026-12-09", "days": 5, "benchmark": "SPY", "min_days": 20,
  "benchmark_series": {"symbol": "SPY", "feed": "iex", "adjustment": "all", "dividends": true},
  "benchmark_note": "SPY with dividends reinvested (iex, adjustment all)"},
 "totals": {"decisions": 2, "kept": 1, "changes_made": 1, "changes_scored": 1, "changes_helped": 1,
  "changes_not_tracked": 0, "changes_not_scored_yet": 0, "forward_days": 5, "too_few_days": true},
 "changes": [
  {"date": "2026-12-04", "reason": "weekly trend led on every forward day", "status": "scored",
   "from_date": "2026-12-04", "to_date": "2026-12-09", "days_scored": 3,
   "new_rule": {"rule": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26}, "label": "QQQ weekly 26", "status": "tracked", "return": 0.21},
   "old_rule": {"rule": {"symbol": "QQQ", "strategy": "buyhold"}, "label": "QQQ hold", "status": "tracked", "return": 0.155},
   "benchmark": {"symbol": "SPY", "return": 0.05},
   "helped": true, "beat_benchmark": true}
 ]
}
```

(The file itself is written with one key per line; it is folded here to fit.)

The output is deterministic: keys in the order above, LF line ends, one final newline, no timestamp, no file path. The same inputs give the same bytes.

### Bad input

Exit 2, one line on stderr starting `loop_scorecard: bad input:`, and the output file is neither written nor changed (the convention of `scripts/alerts.py`). An earlier scorecard at `--out` stays as it was. These are bad input:

- The decisions file exists but cannot be read, or `loop_log.read` refuses a line. The message carries its `line N`.
- The forward file is missing, unreadable, not JSON or not an object.
- A required field is missing or of the wrong type: `forward_start`, `last_date`, `days`, `benchmark`, `results`; `benchmark_curve` when `days` is above 0; `rule` and `curve` in each result. The message starts with the field, for example `results[1].curve: ...`.
- A curve that is not a list of `[date, equity]` pairs with ISO dates going forward and each equity a finite number above 0.
- `days` is not the benchmark curve's length, or `last_date` is not its last day.
- A result's curve whose dates are not exactly the benchmark curve's. This is checked for every result, also one no decision uses.
- A result's `rule` that `rule_key` refuses.
- Two results with one `rule_key` and different curves.
- `benchmark_series` or an entry of `series` that is not an object with `symbol`, `feed`, `adjustment` and `dividends`; that names another symbol than its place says; or whose `dividends` is not what its `adjustment` means (`true` beside `raw` or `unknown` is refused, so a hand-made file cannot claim dividends).
- `series` without `benchmark_series`, without an entry for the benchmark or for a result's symbol, or whose benchmark entry is not `benchmark_series`.
- An entry of `series` with another `adjustment` than the benchmark's (see "Price series"). Like a curve with other dates, it means "fix the data": there is no scorecard until every symbol is fetched the same way.

A forward file with `days` 0 (no `benchmark_curve`, `last_date` null, empty `results`) is valid: every change is `not scored yet`.

The scorecard is built in memory first. It is then written to a temporary file in the output folder and renamed over `--out`, so a run that fails leaves no half-written file.

### Not covered by the scorecard

- The luck panel: rules tried, the backtest-to-forward gap, months needed (08.5).
- Whether the bars really are what their meta file says. The series is the fetch's own record of what it asked for; a CSV replaced by hand beside an old meta file is not detected. Splits: adjustment `dividend` counts dividends in but not splits.
- Showing `benchmark_note` on the dashboard. The skill's text does not name it yet (08.5 revisits the dashboard).
- Calling it each day and showing it on the dashboard. That is the daily-loop skill's text (steps 5 and 8), which also keeps a replaced rule in `candidates.yaml`; a rule dropped from that file leaves the forward file and its changes read `not tracked`.
- A change whose old or new rule was tracked on some earlier day but is not in this forward file. Only the one file given is read.
- Whether a decision's date is a trading day or is before `forward_start`. A date before the first curve day reads `not scored yet`.
- Risk. `helped` compares returns only, not drawdown.

### Tests (`tests/test_loop_scorecard.py`)

Made-up decision lines and forward dicts built in the test; no network, no market data, no dates inside the holdout. One change with its three returns, `helped` and `beat_benchmark`; the return is the ratio of two curve points and the file's `total_return` never appears; a tie is not a help; the benchmark symbol comes from the file. An old rule without a curve and a new rule without one read `not tracked` with `null`, never zero. A change on the last day, after it, before the first day, and a forward file with no days are `not scored yet`. A change on a Saturday scores from Friday's close. Two results with one key are one curve, and are refused when their curves differ. Totals with zero, one and several changes, and that they add up; `too_few_days` at 0, 19, 20 and 21 days. The section order, the schema number and the field order; rounding to 6 decimals; the inputs are not altered. Each kind of bad forward file is refused by field name. The command line: the happy path, exit 0 when nothing helped, byte-identical output on a second run, an absent decisions file, and exit 2 with the old output untouched and no temporary file for a malformed decisions file, an unreadable one, a missing field, mismatched curve dates, and a forward file that is not JSON or not there. One test scores a file that `forward_sim.py` itself wrote, so the field names are the real ones.

Price series (08.4): the note and the series for a benchmark with dividends (`all`, `dividend`), without (`raw`, `split`) and unknown; without dividends or unknown, every `beat_benchmark` is `null` while returns, `helped`, statuses and totals equal the with-dividends run; a forward file without the two fields still scores and reads unknown; a symbol with another adjustment than the benchmark's (unknown included) is refused by `series.<SYMBOL>` and exits 2 from the command line; each malformed series field is refused by name; `benchmark_series` alone is enough; the command prints the note. A5: `test_a_data_file_without_dividends_is_reported_as_such` writes bars and meta with `engine.fetch.write_bars` as adjustment `raw`, runs `forward_sim.py` on them and scores the result: no dividends, the note says so, no beat. `tests/test_forward_sim.py` covers the forward file's side: true for `all` and `dividend`, false for `raw` and `split`, unknown for a missing or unreadable meta file, one entry per symbol loaded, the fields present with no forward days, and every earlier field unchanged.
