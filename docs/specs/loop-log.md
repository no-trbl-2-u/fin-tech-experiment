# Spec: the daily loop's decision record

Code: `engine/loop_log.py`, `scripts/loop_decision.py`, `scripts/loop_scorecard.py`. Status: draft. Plan: spec 08 (complete 2026-12-04, `plan/ARCHIVE.md`) (chunks 08.1 to 08.5, acceptance A1 to A7). ADR-0030 (the daily loop changes the paper rules freely and logs why).

## What it does

Each loop day ends in one decision: the paper rules were kept, or they were changed. The loop appends that decision as one JSON line to `log/decisions.jsonl` on the `paper-config` branch. `engine/loop_log.py` checks a line, appends it and reads the file back. It is given a file path. It reads no git, no network and no market data.

## The line

One JSON object per line, UTF-8, ending in a newline (LF). All seven fields are required. One optional field, `evidence`, may follow them on a `changed` line (chunk 18.7, "Evidence bar" below). A second optional field, `scripts_commit` (chunk 26.21, A50), may follow on any line: the commit of `origin/main` the loop ran its scripts from, 7 to 40 lowercase hex characters, or the word `checkout` when the fetch failed and the scripts ran from the checkout. A third optional field, `expected` (chunk 31.6, A14), may follow on any line: the loop's prediction, written before the result exists (see "The prediction" below). Any other field is refused.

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

## The prediction (chunk 31.6, A14, D149)

`expected` is an object with exactly three keys:

| Key | Type | Meaning |
|---|---|---|
| `claim` | `"beats_before"` or `"beats_benchmark"` | `beats_before`: the new rule does better than the old one over the horizon (a `changed` line only: a `kept` line has no old rule to beat). `beats_benchmark`: the rule in use does better than the benchmark. |
| `horizon_sessions` | integer, 1 to 252 | How many sessions after the base point the claim is about. |
| `confidence` | integer, 0 to 100 | The loop's own percent chance that the claim holds. |

It is written before the result exists and never edited (the record is append-only). It gates nothing: the evidence bar alone decides a change (ADR-0036), and a line without it is as valid as ever. The weekly readback checks it once the horizon is reached (chunk 31.7, with the scorecard's own return rule and rounding). `true` and `false` are not integers here, and neither is `20.0`.

## Rules for one line

`check(line, prev=None)` returns the line or raises `LoopLogError`. The message starts with the name of the field at fault, and the error's `field` attribute holds it.

1. The line is a JSON object with exactly the seven fields (and, at most, the optional ones above). A missing field is `<field>: missing`. Extra fields are `unknown fields: [...]`.
2. `date` is a real calendar date written `YYYY-MM-DD`.
3. `action` is `kept` or `changed`.
4. `rule_before` and `rule_after` are rule objects as above.
5. `kept` needs the two rules to have the same `rule_key`. `changed` needs them to differ. A rule rewritten with the same meaning (a default spelled out) is not a change. The error is on `action`.
6. `reason` is one non-empty line.
7. `forward_days` and `attempt_count` are integers, 0 or more.
8. `expected`, when there, is an object with exactly `claim` (`beats_before` on a `changed` line, or `beats_benchmark`), `horizon_sessions` (integer, 1 to 252) and `confidence` (integer, 0 to 100). A missing or extra key, a wrong type or range, a boolean for a number, or `beats_before` on a `kept` line is `expected: <why>`.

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
| `--scripts-commit` | Optional (26.21). The commit the scripts ran from (`git -C <main> rev-parse --short HEAD`), or `checkout`. Stored in the line as `scripts_commit`; a value that is neither is exit 2. |
| `--expect`, `--expect-sessions`, `--expect-confidence` | Optional (31.6, A14), all three or none (one or two is exit 2, nothing written). The loop's prediction: the claim (`beats_before` on a changed line, or `beats_benchmark`), the horizon in sessions (1 to 252) and the confidence (0 to 100). Stored in the line as `expected`, after the other fields; a value out of range is exit 2 naming `expected`. It gates nothing. |
| `--first-count` | The attempt count before the record's first line: the number in `docs/experiments/README.md`, 154 on 2026-12-04. |

A rules file is `config/paper_rules.yaml`'s shape; `set_on`, `set_by` and `reason` are dropped, so the line stores the trading keys only. One candidate-style mapping without them is accepted too. Each is checked with `rule_key`.

The script works out two fields itself:

- `action` is `kept` when the two files have the same `rule_key`, else `changed`. A new `reason` or `set_on`, or a default written out, is not a change.
- `attempt_count` is the last line's count plus `--new-rules-tried`. On the first line it is `--first-count` plus `--new-rules-tried`, and `--first-count` is required. On every later line `--first-count` is ignored and the output says so, so the loop can pass the same command every day.

Exit codes (the convention of `scripts/alerts.py`):

- **0**: one line written, by `loop_log.append`. One line on stdout says what was logged, for example `loop_decision: logged 2026-12-07 changed: QQQ hold + vol target 15% -> QQQ weekly 26; attempt count 156 (154 + 2); 3 forward days -> log/decisions.jsonl`.
- **10**: already logged today. The record's last line has this date and `--after` is that line's `rule_after` by `rule_key`. Nothing is written and the line that is there is not altered. The loop treats this as fine.
- **2, "already logged today"** (D38, P1-A): the record's last line has this date but `--after` differs by `rule_key` from that line's `rule_after`. The message on stderr is `loop_decision: already logged today: ...`, names both rules and says to put the rules file back. Nothing is written. A second run cannot change the rules file unseen.
- **2, future date** (D42, P1-D): `--date` is after today's New York date (`engine.loop_log.today_ny`, the clock passed in by a test). `date: <day> is after today's New York date, <today>; nothing written`. One future line would stand as the last line, and every real day after it would be "a date before the last line"; so it is refused, and the next real day logs normally. A `--date` of today's New York date is allowed.
- **2**: bad input, one line on stderr starting `loop_decision: bad input:`, nothing written and no folder made. The message names the flag or field at fault (`before:`, `after:`, `forward:`, `forward-days:`, `new-rules-tried:`, `first-count:`, `date:`, `reason:`). A corrupt record reads `decisions file: line N: ...`; this is checked first, so a corrupt record is exit 2 even on a day that has a line. A record whose last line has no newline is refused the same way, before the trial registry or the record is touched (P1-I): with `--trials`, the registry is byte-identical after the run. A missing flag, or both of `--forward` and `--forward-days`, is also exit 2 (the argument parser's).

On a corrupt record the loop reports the line number, writes no decision line that day and leaves the file for the owner.

### `--check-rules` (D39, P1-A, P1-C)

`loop_decision.py --check-rules <rules file> --log <log> --date D` writes nothing and needs only those three flags. The skill runs it just before it commits `paper_rules.yaml`. A change the bar refused leaves the rules file changed with no line behind it, and a corrupt record leaves no line either; this check is what catches both.

- **0**: the rules file's `rule_key` equals the log's last line's `rule_after`, and that line is dated D. One line on stdout.
- **2**: anything else, one line on stderr starting `loop_decision: bad input:`. The last line is another day, or its `rule_after` differs: the message names the file's rule and the logged rule, and says to put the rules file back. An empty or missing log: `no logged day`. A corrupt record (`decisions file: line N: ...`), a record with no final newline, or a bad rules file (`check-rules:`). A missing `--log` or `--date` is the argument parser's exit 2.

Tests: in `tests/test_loop_decision.py`, `test_check_rules_*` (the logged rule passes, also written differently; the proof's sequence of a refused change with the rule not put back, p1-opus `t1_decision.py` T2 and p1-sonnet `t_decision2.py` case 5; another day; a different rule on the logged day; no logged day; a corrupt record, p1-opus `t7_decision.py` T8; no final newline; a bad rules file or a missing flag).

### Tests (`tests/test_loop_decision.py`, `tests/test_daily_loop_skill.py`)

Made-up rules files and lines in a temporary folder; no network, no git. A kept first line and its count from `--first-count`; `changed` derived from two different rules; a full rules file stored as trading keys only and read back by `loop_log.read`; the same rule written differently is `kept`; a candidate-style rule; a later line counts from the line before; `--first-count` ignored on a later line; `days` taken from a forward file; the pure function writes nothing. Exit 10 with the file unchanged. Exit 2 with nothing written and the flag named for: no `--first-count` on the first line, a bad date, reason, count, rules file or forward file, a date before the last line, a corrupt third line (also on a day that has a line), a record with no final newline (and, with `--trials`, the registry unchanged). A second run on a logged day: the same rule is exit 10, a different `--after` is exit 2 naming both rules, compared with the last line's `rule_after` and not its `rule_before`. The script run as a command.

`tests/test_daily_loop_skill.py` reads the skill's text and checks that it still holds every hard limit and valid front matter; that the scorecard step comes before the deciding step, names the exit code, "no scorecard today" and never reading an older file; that it says the scorecard is information, not a gate; that a replaced rule stays in `candidates.yaml`; that the decision line is written by the script, never by hand, with exit 10 and the corrupt-record rule; that every flag the skill passes exists in the two scripts; and that the dashboard step shows the scorecard. It checks words, not what an agent then does.

25.2 adds four tests to it: `test_a4_the_rules_check_runs_before_paper_rules_is_committed_with_every_flag`, `test_a4_exit_2_of_the_check_puts_before_yaml_back_pushes_no_rule_change_and_reports`, `test_a4_the_exit_10_and_corrupt_log_steps_say_to_put_the_rule_back` and `test_a5_results_dir_comes_from_a_checkout_of_origin_main_fetched_in_the_same_run` (step 4's detached `<main>` checkout of `origin/main`, step 7's `--results-dir <main>/results`).

31.6 (A14, A15) adds: `test_31_6_a14_*` in `tests/test_loop_log.py` (the shape, each refusal by field name) and `tests/test_loop_decision.py` (the three flags, all three or none, read back); `test_31_6_a15_step_7_passes_the_three_prediction_flags_on_every_line_and_says_it_gates_nothing` in `tests/test_daily_loop_skill.py` (step 7 passes the flags on every line, says the prediction is written before the result exists, never edited, and gates nothing).

## Not covered

- The scorecard is described under "Scorecard" below, the benchmark's price series under "Price series", the luck panel and its formula under "Luck panel".
- Git. Fetching `paper-config`, committing and pushing the file are the daily-loop skill's job (`.claude/skills/daily-loop/SKILL.md`).
- Whether `rule_before` equals the previous line's `rule_after`. The rules can be changed between loop runs by hand, so a break in that chain is allowed.
- Whether `date` is a trading day or is on or after the forward start (2026-12-03). It may not be after today's New York date (D42, "Writing a line"); it may be before it.
- Whether `forward_days` goes down, or whether `attempt_count` is the true count. They are recorded as given.
- Tampering. The file is not hash-chained; its history is the branch's git history.
- Two writers at once. The loop is one run a day.

## Tests (`tests/test_loop_log.py`)

Small made-up lines and files in a temporary folder; no network, no git, no market data. Append then read gives the lines back; one UTF-8 line with a newline, fields in order, dates as strings; a missing file is empty; the repo's own `config/paper_rules.yaml` and a candidate can be logged. `trading_rule` drops who, when and why. `rule_key`: order, number spelling, defaults and unread keys make no difference; different rules differ; a forward file's `results[].rule` matches a decision's rule; a bad rule is refused. Each field missing, an unknown field, a line that is not an object; bad dates, actions, rules (under `rule_before` and `rule_after`, stored `set_on` included), reasons and counts, each refused by field name. `kept` with different rules and `changed` with equal ones. A second line for a date, a date going backwards, an `attempt_count` going down. A corrupt third line fails reading with `line 3` and stops an append with the file unchanged; a corrupt first line; a line that is not UTF-8; a file with no final newline reads but is not appended to; CRLF reads; a refused decision writes nothing; `append` leaves its argument alone.

## Scorecard

Code: `scripts/loop_scorecard.py` (chunk 08.2, acceptance A2 and A3). It answers one question for each change the loop made: on the forward days since, did the new rule do better than the rule it replaced?

```
python3 scripts/loop_scorecard.py --decisions log/decisions.jsonl --forward results/forward/2026-12-04.json --out results/scorecard.json [--backtest results/grid-0014.json] [--tax <file>] [--date YYYY-MM-DD]
```

It is information only (ADR-0030). It never blocks a change, and it exits 0 on every valid run, including one where no change helped. It reads no network, no git and no market data.

### Inputs

- `--decisions`: the decision record above, read with `loop_log.read`. A file that does not exist is an empty record: zero decisions, not an error.
- `--forward`: one forward file as `scripts/forward_sim.py` writes it, normally the newest. These fields are read: `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_curve`, and for each entry of `results` its `rule` and `curve`; and, when they are there, `benchmark_series` and `series` (see "Price series"). A curve is a list of `[date, equity]` pairs. Since chunk 15.4 the `baselines` list is read too, when it is there: each entry's `id`, `label`, `status`, `reason` and `curve` (see "Baselines in the scorecard"). Every other field is ignored, `total_return` included, a baseline's too. Also taken in and not read: `costs_used`, `cost_model` and each result's `stressed` and `fragile` (chunk 14.3, "Cost sweep in the forward file"). Since chunk 12.3 `results` may hold the AI trader's entry (`"kind": "ai_trader"`): its `kind` and `curve` are read and its `rule` must be `null` (see "AI trader in the forward file", What the scorecard does with it). Since chunk 12.5 that entry's `decisions`, `fills` and `refusals` and the top-level `ai_trader_note` are read too, for the `ai_trader` section only (see "AI trader in the scorecard").
- `--out`: where the scorecard is written. The folder is created if it is missing.
- `--backtest`: optional. A `scripts/run_grid.py` output that holds the rule in use; only the luck panel reads it (see "Luck panel", The backtest figure).
- `--tax`: optional, since chunk 14.5. A YAML file holding `short_term_tax_rate`; with it the scorecard gains a last section, `after_tax`, and reads three more fields of the forward file (`realised_pnl`, `start_equity`, `end_equity`, in each rule's result and in `benchmark_result`). Without it no tax file is read, those fields are not read, and the scorecard is byte for byte what it was. There is no default path. See "After tax in the scorecard".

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

The benchmark is meant to be SPY with dividends reinvested (spec 08 (complete 2026-12-04, `plan/ARCHIVE.md`)). The scorecard does not assume it: it reports which price series the forward file says it used.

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

One JSON object with seven named sections, in this order: `schema`, `forward`, `totals`, `luck`, `changes`, `baselines`, `ai_trader`. Later chunks add sections or fields; they do not rename or remove these. `schema` goes up only when a field here changes meaning.

| Field | Meaning |
|---|---|
| `schema` | Integer, `3` (see "Luck panel", Schema; `2` from 08.4, see "Price series", Schema). |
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
| `luck` | The luck panel for the rule in use, since 08.5: see "Luck panel" for its fields. An added section, which left `schema` at `2`; 16.1 changed what two of its fields mean, so `schema` is `3`. 16.3 added `luck.rule_note` and left it at `3`. |
| `changes` | One object per `changed` decision, oldest first. |
| `changes[].date`, `changes[].reason` | Copied from the decision line. |
| `changes[].status` | `scored`, `not tracked` or `not scored yet`. |
| `changes[].from_date`, `changes[].to_date` | The base day and the end day. Both `null` when not scored yet. |
| `changes[].days_scored` | Forward days after the base day. 0 when not scored yet. |
| `changes[].new_rule`, `changes[].old_rule` | `rule` (the decision's rule object), `label` (`paper_rules.label`, for display), `status` (`tracked` or `not tracked`), `return` (fraction or `null`). |
| `changes[].benchmark` | `symbol` (from the forward file) and `return` (fraction, or `null` when not scored yet). |
| `changes[].helped`, `changes[].beat_benchmark` | `true`, `false` or `null`, as above. |
| `changes[].helped_note` | Only on a `scored` change, last in the record: "helped is return only: it leaves out the cost and the tax of the switch itself, which neither curve carries." `helped` compares the two simulated curves' returns; the switch's own trading cost and tax are not in either, and no estimate of them is made (D49). Other changes have no such key. |
| `baselines` | Whether the rule in use is ahead of each baseline, since 15.4: see "Baselines in the scorecard" for its fields. An added section, which left `schema` at `3`. The example below is from before it. |
| `ai_trader` | The AI paper trader beside the rules, since 12.5: see "AI trader in the scorecard" for its fields. Always there, and the last of the seven. An added section, which left `schema` at `3`. The example below is from before it. |
| `after_tax` | Only with `--tax`, since 14.5, and then the last section, after `ai_trader`: the tax rate and each rule's and the benchmark's return before and after tax. See "After tax in the scorecard". An added section, which left `schema` at `3`. Without `--tax` the key is absent. |

The totals always add up: `decisions = kept + changes_made`, and `changes_made = changes_scored + changes_not_tracked + changes_not_scored_yet`.

Example, one change on 2026-12-04 and a forward file ending 2026-12-09:

```json
{
 "schema": 3,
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
- A result's `rule` that `rule_key` refuses. The AI trader's entry (`"kind": "ai_trader"`) is the one exception: its `rule` is not handed to `rule_key`.
- An AI trader's entry whose `rule` is not `null`, or a second such entry. Its curve is checked like any result's: missing, malformed or on other dates than the benchmark curve's is bad input.
- Two results with one `rule_key` and different curves.
- `benchmark_series` or an entry of `series` that is not an object with `symbol`, `feed`, `adjustment` and `dividends`; that names another symbol than its place says; or whose `dividends` is not what its `adjustment` means (`true` beside `raw` or `unknown` is refused, so a hand-made file cannot claim dividends).
- `series` without `benchmark_series`, without an entry for the benchmark or for a rule's symbol, or whose benchmark entry is not `benchmark_series`.
- An entry of `series` with another `adjustment` than the benchmark's (see "Price series"). Like a curve with other dates, it means "fix the data": there is no scorecard until every symbol is fetched the same way.
- `baselines` that is not a list; an entry that is not an object, has no `id`, `label` or `status`, repeats an `id`, or has a `status` other than `ran`, `no bars` and `not built`; a `ran` entry whose `curve` is missing, malformed or not on exactly the benchmark curve's dates; any other entry without a `reason`. The message starts with the field, for example `baselines[0].curve: ...`. A file with no `baselines` key is not bad input.

- `--backtest` names a file that is missing, unreadable, not JSON, or not the shape `run_grid.py` writes (see "Luck panel"). The message starts `backtest`.

A forward file with `days` 0 (no `benchmark_curve`, `last_date` null, empty `results`) is valid: every change is `not scored yet`. So is one whose results are marked and whose curves are empty (as `forward_sim.py` writes before its first day): exit 0, every figure null, each section with its note (A46).

The scorecard is built in memory first. It is then written to a temporary file in the output folder and renamed over `--out`, so a run that fails leaves no half-written file.

### Age of the forward file (25.12, A21, P2-E)

With `--date` (the loop's ET date) the `forward` section gets two more keys after `benchmark_note`: `stale` and `note`. `stale` is true when `last_date` is before the last US session before `--date`. `note` is plain sentences, or null: `forward file is stale: its last date is 2026-12-09, before 2026-12-11, the last US session before 2026-12-14.`; `N sessions missing from the curve: <dates>.` for a session between the first and last curve date (holidays are not sessions) with no point; `forward_start <d> is not the first curve date, <d>.`. The command line prints the note on one more line. Without `--date` the card and the printed lines are byte for byte what they were, and no other section changes. A bad `--date` is exit 2.

### Not covered by the scorecard

- Whether the bars really are what their meta file says. The series is the fetch's own record of what it asked for; a CSV replaced by hand beside an old meta file is not detected. Splits: adjustment `dividend` counts dividends in but not splits.
- Calling it each day and showing it on the dashboard. That is the daily-loop skill's text (steps 5 and 8), which also keeps a replaced rule in `candidates.yaml`; a rule dropped from that file leaves the forward file and its changes read `not tracked`.
- A change whose old or new rule was tracked on some earlier day but is not in this forward file. Only the one file given is read.
- Whether a decision's date is a trading day or is before `forward_start`. A date before the first curve day reads `not scored yet`.
- Risk. `helped` compares returns only, not drawdown.

### Tests (`tests/test_loop_scorecard.py`)

Made-up decision lines and forward dicts built in the test; no network, no market data, no dates inside the holdout. One change with its three returns, `helped` and `beat_benchmark`; the return is the ratio of two curve points and the file's `total_return` never appears; a tie is not a help; the benchmark symbol comes from the file. An old rule without a curve and a new rule without one read `not tracked` with `null`, never zero. A change on the last day, after it, before the first day, and a forward file with no days are `not scored yet`. A change on a Saturday scores from Friday's close. Two results with one key are one curve, and are refused when their curves differ. Totals with zero, one and several changes, and that they add up; `too_few_days` at 0, 19, 20 and 21 days. The section order, the schema number and the field order; rounding to 6 decimals; the inputs are not altered. Each kind of bad forward file is refused by field name. The command line: the happy path, exit 0 when nothing helped, byte-identical output on a second run, an absent decisions file, and exit 2 with the old output untouched and no temporary file for a malformed decisions file, an unreadable one, a missing field, mismatched curve dates, and a forward file that is not JSON or not there. One test scores a file that `forward_sim.py` itself wrote, so the field names are the real ones.

Price series (08.4): the note and the series for a benchmark with dividends (`all`, `dividend`), without (`raw`, `split`) and unknown; without dividends or unknown, every `beat_benchmark` is `null` while returns, `helped`, statuses and totals equal the with-dividends run; a forward file without the two fields still scores and reads unknown; a symbol with another adjustment than the benchmark's (unknown included) is refused by `series.<SYMBOL>` and exits 2 from the command line; each malformed series field is refused by name; `benchmark_series` alone is enough; the command prints the note. A5: `test_a_data_file_without_dividends_is_reported_as_such` writes bars and meta with `engine.fetch.write_bars` as adjustment `raw`, runs `forward_sim.py` on them and scores the result: no dividends, the note says so, no beat. `tests/test_forward_sim.py` covers the forward file's side: true for `all` and `dividend`, false for `raw` and `split`, unknown for a missing or unreadable meta file, one entry per symbol loaded, the fields present with no forward days, and every earlier field unchanged.

## Luck panel

Code: `scripts/loop_scorecard.py`, functions `luck`, `rule_in_use`, `critical_value`, `backtest_figure` (chunk 08.5, acceptance A6 and A7). It is the scorecard's top-level `luck` section. It answers, for the one rule in use: how many forward days are there, how many rules were tried to get here, how far is the forward result from the backtest, and could the lead over the benchmark be luck?

Backtest numbers are not evidence. A backtest was chosen after looking at many; only forward days, which nobody could look at beforehand, count. The panel carries that label on every run.

### The rule in use

The rule in use is the entry of the forward file's `results` with `current` `true` (`forward_sim.py` marks the rule in `paper_rules.yaml`). Two entries with the same `rule_key` are one rule. With no entry marked, or entries for two or more different rules marked, the panel says so in `sentence`, and `rule`, `label`, every return and every lead figure are `null`: it does not guess. A forward file with no days has no results, so it reads the same way.

On a day the loop changes the rule, the forward file still marks the rule that was in use when the simulation ran. Since 16.3 the panel is then about the new rule (`rule_in_use`):

- The last decision line's `rule_after` is the rule in use when that line's `date` is on or after the forward file's `last_date` and its `rule_key` differs from the marked rule's. Otherwise the forward file's mark stands: a forward file newer than the last line already read the rules the loop left. A line dated before `last_date`, a `kept` line for the marked rule, and no decision lines at all leave the mark.
- Rules are matched with `rule_key`, never by comparing objects: the same rule written two ways (a default written out, another key order) is not a change. `rule` is then the forward file's own object; for a new rule it is the decision line's `rule_after`.
- `rule_note` says so in one sentence: `"The rule changed on 2026-12-31 from QQQ hold to QQQ weekly 26, and this panel is about the new rule."` The date and the old rule are those of the `changed` line that brought the rule in: the last line itself, or, when the last lines kept the new rule while the forward file still marks the old one, the `changed` line before them. If no `changed` line in the record explains the difference (the record starts with `kept` lines for another rule than the marked one), the note names no change date: `"The decision record's last line (2026-12-31) has QQQ weekly 26 as the rule in use, not QQQ hold as the forward file marks, and this panel is about QQQ weekly 26."` In every other case `rule_note` is `null`.
- The new rule's curve is found in the forward file's `results` by `rule_key` (the loop keeps a replaced rule and may already track the new one as a candidate). Every figure is then that curve's, by the same verdict rules: a curve of under 20 or under 60 forward days reads as any other.
- **No curve.** If the forward file has no curve for the new rule: `rule`, `label` and `rule_note` are the new rule's, `forward_return`, `forward_return_per_year`, `gap_per_year`, every lead figure, the statistic and the days and months figures are `null`, `verdict` is `null`, and the sentence says so: `"The forward file has no curve yet for the rule in use, QQQ momentum 12m, so there is no forward return and no luck test for it today."` `forward_days` and `rules_tried` are given as always. The backtest figure is still looked up for the new rule (it does not come from the forward file).
- With no single marked rule (none, or several) the decision record is not consulted: the panel says so, as above, and `rule_note` is `null`.
- The backtest figure follows the rule the panel is about. A `--backtest` file that holds only the replaced rule reads "the backtest file has no result for this rule" in `backtest_note`.

`changes`, `totals` and `forward` do not depend on any of this: they are byte for byte what they were before 16.3 for the same inputs.

### Fields

Every key is always present, in this order. `null` means "cannot be said"; `sentence` says why.

| Field | Meaning |
|---|---|
| `rule`, `label` | The rule in use (its trading keys) and `paper_rules.label` of it. On a day the rule changes, the new rule (The rule in use). |
| `rule_note` | `null`, or one sentence saying the rule changed on a date and the panel is about the new rule, not the one the forward file marks (The rule in use). Since 16.3. |
| `forward_days` | The forward file's `days`. |
| `rules_tried` | The last decision line's `attempt_count`, as given to the scorecard: the running count of rules ever tried. `null` when the record has no lines. The daily loop runs the scorecard a second time after it logs the day's line, so the panel it shows counts that day. |
| `rules_tried_note` | `null`, or why `rules_tried` is `null`. |
| `forward_return` | The rule's curve, last point over first point, minus 1. Rounded to 6 decimals. The move from the opening $2,000 to the first close is not in it (the scorecard reads curve points only). `null` with 0 or 1 forward days: a return needs two closes, and a single point is not a return of 0.0 (A46). |
| `forward_return_per_year` | The same as a yearly rate, `(last / first) ** (365.25 / calendar days between the two points) - 1`: the definition of `cagr` in `engine/metrics.py`, so it can be set beside a backtest's `cagr`. `null` under 20 forward days: a few days turned into a yearly rate is a wild number. At 20 days it is still very rough. |
| `backtest_return_per_year` | The rule's `cagr` from the `--backtest` file, rounded to 6 decimals, or `null`. |
| `backtest_window` | `"<start> to <end>"` of that backtest, or `null`. |
| `backtest_note` | `null`, or why there is no backtest figure. |
| `backtest_label` | Always `not evidence: only forward days count`. |
| `gap_per_year` | `backtest_return_per_year - forward_return_per_year`. Positive: the forward days are doing worse than the backtest. `null` unless both exist. |
| `lead_days` | The number of daily leads: `forward_days - 1`, because a daily return needs two curve points. |
| `mean_daily_lead`, `daily_lead_stdev` | The mean and the sample standard deviation of the daily leads (below), rounded to 8 decimals. The mean needs 1 lead, the deviation 2. |
| `alpha` | `0.05`, the level before it is divided by the rules tried. |
| `power` | `0.9`, on every run: the chance, built into `days_needed`, that a real lead of the size seen passes the test by then. Since 16.1. |
| `critical_value`, `t_statistic` | `z` and `T` below, rounded to 4 decimals. `null` unless the test was run. |
| `verdict` | One of the four below, or `null` when no verdict is given: Verdict rules, items 1, 2, 5 and 6, and item 7 for a lead that passes the test under 60 forward days. |
| `days_needed` | `N` below: the number of daily leads, in all, at which a real lead with the mean and spread seen so far has a 9 in 10 chance to pass the test. Only with `more months needed`. Until 16.1 (schema 2) this key held what is now `days_needed_floor`. |
| `months_needed` | The months still to go, beyond the days already seen: `ceil((days_needed - lead_days) / 21)`, at least 1. A month is 21 trading days. Only with `more months needed`. This is the figure `sentence` says. |
| `days_needed_floor` | `N_floor` below: the number of daily leads, in all, at which the same mean and spread would just reach the line. No allowance for an unlucky run: a real lead of that size gets there only about half the time. The least it could take, never the wait to plan on. `null` wherever `days_needed` is. Since 16.1. |
| `months_needed_floor` | `ceil((days_needed_floor - lead_days) / 21)`, at least 1. Never above `months_needed`. `null` wherever `months_needed` is. Since 16.1. |
| `sentence` | One plain sentence for a reader who is not a statistician. The command also prints it: `loop_scorecard: luck: <sentence>`. |

### Verdict rules

Tested in this order; the first that applies decides.

1. No single rule in use: `verdict` `null`, nothing else is worked out. The same when the rule in use is a new rule the forward file has no curve for (16.3, The rule in use): `verdict` `null`, no forward figure, and the sentence says there is no curve yet. The backtest figure is the only one looked up.
2. `forward.benchmark_series.dividends` is not `true` (false or unknown): no lead figure at all (`lead_days`, `mean_daily_lead`, `daily_lead_stdev`, `critical_value`, `t_statistic`, `days_needed`, `months_needed` are `null`), `verdict` `null`, and the sentence says no lead over the benchmark is claimed and why, with `benchmark_note`. The rule's own `forward_return` and the gap are still given: they do not involve the benchmark.
3. Under 20 forward days: `too early to tell`. `"Too early to tell: 5 forward days. Under 20 days the numbers are mostly noise."` The mean and spread are shown, the test is not run.
4. The mean daily lead is zero or negative: `no lead`. No number of months makes a lead that is not there significant, so there is no months figure.
5. Every daily lead is the same number (standard deviation zero): `verdict` `null`. The statistic would divide by zero, and "infinitely significant" would be a false thing to say about made-up or broken data.
6. `rules_tried` is `null`: `verdict` `null`. The level cannot be set without the count, and assuming one rule would overstate the evidence.
7. `T > z`. From 60 forward days (`TRUSTED_DAYS`, compared with `forward_days`, not with `lead_days`): `luck is an unlikely explanation`. Under 60 (16.2): `verdict` `null`, because the bar `z` is too low for so few days (The formula, point 5), so the pass is not trusted yet. `"The lead over SPY passes the rough test after 59 forward days, counting the 160 rules tried, but that is not trusted yet: under 60 forward days the test's bar is too low for so few days, and 60 is 1 more day away."` `critical_value` and `t_statistic` are still given, so a reader can tell this `null` from the others (`t_statistic` above `critical_value` and under 60 `forward_days`); the mean, the spread, the returns and the gap are given as for any verdict; the four days and months figures are `null`, as for every verdict but `more months needed`. The sentence never uses the words "luck is an unlikely explanation".
8. Otherwise: `more months needed`, with `days_needed`, `months_needed` and the two floor figures. `"At this lead it would take about 14 more months for a 9 in 10 chance that luck is then an unlikely explanation, counting the 160 rules tried."` The months said are `months_needed`, never the floor. From 24 months up the sentence adds the years.

A mean or a standard deviation at or under `1e-12` is read as zero: curve points are dollars and cents on about $2,000, so a real daily difference is never that small, and a smaller number is rounding noise from the division.

The verdict is information, like the rest of the scorecard (ADR-0030). It gates nothing.

### The formula

Symbols, in plain words:

- `d_i`: the daily lead on forward day `i`: the rule's return that day minus the benchmark's, where a day's return is that day's curve point over the day before's, minus 1. The first curve day has no day before, so `n` forward days give `n - 1` leads.
- `n`: the number of daily leads (`lead_days`).
- `mean`: the average of the `d_i`.
- `s`: their sample standard deviation: the square root of (the sum of squared distances from `mean`, divided by `n - 1`). Python's `statistics.stdev`.
- `m`: the number of rules tried (`rules_tried`; 0 is counted as 1).
- `alpha`: 0.05.
- `z`: the point the standard normal distribution is below with probability `1 - alpha / (2 * m)`. `statistics.NormalDist().inv_cdf(1 - 0.05 / (2 * m))`, computed, never typed in. 1.960 for one rule, 3.090 for 25, 3.605 for 160.
- `power`: 0.9, the constant `POWER`: the chance that a real lead passes the test. `beta` is `1 - power`, 0.10: the chance that it does not.
- `z_power`: the point the standard normal distribution is below with probability `power`. `statistics.NormalDist().inv_cdf(0.9)` (`power_value`), computed, never typed in. 1.282.

What is computed:

```
T             = mean / (s / sqrt(n))                    the test statistic
significant   when T > z                                "luck is an unlikely explanation", from 60 forward days
N             = ceil(((z + z_power) * s / mean) ** 2)   days_needed (never below n)
months        = max(1, ceil((N - n) / 21))              months_needed
N_floor       = ceil((z * s / mean) ** 2)               days_needed_floor (never below n)
months_floor  = max(1, ceil((N_floor - n) / 21))        months_needed_floor
```

`N` and `N_floor` are one function, `days_to_pass(z, sd, mean) = ceil((z * sd / mean) ** 2)`, called with `z + z_power` and with `z`.

Where each piece comes from:

1. **The test.** The one-sample test of a mean against a fixed value, here zero: `T = (Ybar - mu0) / (s / sqrt(N))`, rejected two-sided at level `alpha` when `|T|` is beyond the `1 - alpha/2` point of the t distribution with `N - 1` degrees of freedom; "0.05 the most commonly used value". Source: NIST/SEMATECH e-Handbook of Statistical Methods, section 1.3.5.2, "Confidence Limits for the Mean", https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm. Two-sided is the standard form, and the stricter one; only the upper side is reported as a lead, because a rule that is significantly behind reads `no lead`.
2. **Days needed.** The handbook's sample-size formula for a two-sided test of a mean with the standard deviation taken as known: `N = (z_{1-alpha/2} + z_{1-beta})^2 * (sigma / delta)^2`. Source: the same handbook, section 7.2.2.2, "Sample sizes required", https://www.itl.nist.gov/div898/handbook/prc/section2/prc222.htm (opened again on 2026-12-04 for chunk 16.1). Its symbols, as the page defines them: `alpha` is "the risk of rejecting a true hypothesis"; `beta` is "the risk of accepting a false null hypothesis when a particular value of the alternative hypothesis is true"; `sigma` is the population standard deviation; `delta` is "the difference or shift we want to detect"; the two `z` are "critical values from the normal distribution". As used here: `sigma` is `s`; `delta` is the observed `mean`; `alpha` is 0.05 divided by the rules tried, so `z_{1-alpha/2}` is `z` (point 3); `beta` is 0.10, so `z_{1-beta}` is `z_power`, 1.282. The result is rounded up and is never below `n`.
   - **What it says.** If the true daily lead is exactly the mean seen so far and the true spread is exactly `s`, then after `N` daily leads the test passes 9 times in 10. The sentence words this "for a 9 in 10 chance".
   - **The floor.** `N_floor` is the same formula with `z_{1-beta}` set to zero, which is `beta` 0.50: the test statistic solved for the sample size, `mean / (s / sqrt(N)) = z`. It is the day the same average lead and the same spread would just reach the line; a real lead of that size passes by then only about half the time. Until 16.1 this was `days_needed`. `N` is larger by the factor `((z + z_power) / z) ** 2`: 2.7 for one rule tried, 2.0 for 25, 1.8 for 160.
   - **Checked against the page.** Its worked example (one-sided, `alpha` 0.05, `beta` 0.10, a shift of one standard deviation) is `(1.645 + 1.282)^2 = 8.567`, so 9; its table for two-sided tests gives 43, 11 and 5 at `alpha` 0.05, `beta` 0.10 for shifts of 0.5, 1.0 and 1.5 standard deviations, and 16 at `beta` 0.50 for 0.5. `days_to_pass` gives all five (`test_days_to_pass_is_the_handbooks_sample_size_formula`).
   - **Slightly low for a small `N`, and not corrected.** The formula takes the standard deviation as known. The page says that when it is estimated from the sample the formula uses the t distribution's points in place of the normal's, `N = (t_{1-alpha/2} + t_{1-beta})^2 * (s / delta)^2`, that those depend on `N - 1` degrees of freedom and so on the `N` being looked for, and that "the best procedure is to start with an intial estimate based on a sample standard deviation and iterate": its example's 9 "is low" and becomes 11 with the t points for 8 degrees of freedom, after which "one iteration is usually sufficient". That step is not applied here: Python's standard library has no t quantile, no dependency is added, and a typed-in table is refused (point 5). So `days_needed` and `days_needed_floor` are a little low. By the table in point 5 the t points are within 3% of the normal ones from 100 degrees of freedom, which makes `N` low by about 6% at most there for the `z` term (the t point for the power term was not looked up); `days_needed` is usually over 100. Under about 60 it is low by more, as the page's 9 against 11 shows.
3. **Raised for the rules tried.** Bonferroni: with `m` tests, each is run at level `alpha / m`, so the chance of even one false "significant" among them is at most `alpha`; two-sided, the quantile is at `1 - alpha / (2 * m)`. Source: the same handbook, section 7.4.7.3, "Bonferroni's method" (`t_{1 - alpha/(2g)}` for `g` comparisons; "the Bonferroni inequality insures that the overall confidence coefficient is at least 1 - alpha"), https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm. That it needs no assumption about how the tests depend on each other, and that it is conservative with many or positively correlated tests: https://en.wikipedia.org/wiki/Bonferroni_correction, which cites Dunn, O. J. (1961), "Multiple Comparisons Among Means", Journal of the American Statistical Association 56(293), 52-64 (Wikipedia read, Dunn's paper not opened).
4. **Why the count matters at all.** López de Prado, M. and Bailey, D. H. (2021), "The False Strategy Theorem: A Financial Application of Experimental Mathematics", American Mathematical Monthly 128(9), https://escholarship.org/uc/item/95t7k79q (the manuscript there was read): the best of many tried strategies looks good by luck alone, the bar a result must clear rises with the number of trials, and their example result that is significant after one trial stops being so after 89. Their own remedy (the expected maximum Sharpe ratio, the deflated Sharpe ratio, the minimum track record length) is not what is implemented here: the plan decided on the standard test with the level raised for the rules tried.
5. **Normal instead of t.** `z` is the normal distribution's point, not the t distribution's: Python's standard library has the first and not the second, and no dependency is added. The handbook's sample-size page uses `z` the same way as its first step. The price, from the handbook's t table (section 1.3.6.7.2, https://www.itl.nist.gov/div898/handbook/eda/section3/eda3672.htm): at the 0.975 point the t value is 2.093 with 19 degrees of freedom, 2.000 with 60, 1.984 with 100, against 1.960; at the 0.999 point 3.579, 3.232, 3.174 against 3.090. So with about 20 days the line used here is 7% to 16% too low in that range, and more in the far tail that 160 rules need; from about 100 days it is within 3%. `days_needed` is usually well over 100, where this hardly matters. A `luck is an unlikely explanation` on fewer than about 60 days is the case to distrust, so since 16.2 it is not given: under `TRUSTED_DAYS = 60` forward days a passed test has `verdict` `null` (Verdict rules, item 7). 60 is where the table above puts the 0.975 point about 2% above the normal one (2.000 against 1.960, at 60 degrees of freedom) and the 0.999 point about 5% above (3.232 against 3.090). It is a cut-off, not a correction: from 60 days the bar is still the normal one, still a few percent low, and lower than that in the far tail that many rules tried need. No t quantile is computed: the standard library has none and a typed-in table is refused.

### Not verified

- The formula of Bailey and López de Prado's "minimum track record length" ("The Sharpe Ratio Efficient Frontier", Journal of Risk 15(2), 2012/13) and of their "deflated Sharpe ratio" (2014) was not read: the pages opened name them but do not show them (the R package PerformanceAnalytics' `MinTrackRecord` help page gives the citation and the question it answers, not the formula; the SSRN page refused the request). Neither is implemented, and nothing here is copied from them.
- Dunn (1961) and Bonferroni (1936) were not opened; the Bonferroni rule is taken from the NIST handbook, its properties from Wikipedia.
- The t values for the exact tail 160 rules need (probability 0.99984) are not in the handbook's table, so "more in the far tail" above is a direction, not a number.
- The handbook's sample-size table (section 7.2.2.2) was compared with the formula for the rows used in the test only (`alpha` 0.05 with `beta` 0.10 and 0.50). Two other rows read on the page do not match the formula rounded up: 33 at `beta` 0.20 and 75 at `beta` 0.01 for a shift of 0.5, where the formula gives 31.4 and 73.5, so 32 and 74. Why was not found; neither row is used here.
- How low the normal approximation makes `days_needed` once both terms take t points: only the handbook's one example (9 against 11) and the table in point 5 were read. No t quantile is computed.
- That 21 trading days make a month, and 365.25 days a year, are this repo's conventions (`engine/metrics.py`, the Monte Carlo block), not from a source.

### Weaknesses

- Daily returns are not independent and not normal. Volatility clusters and losses come in runs, so the real spread of the mean is wider than `s / sqrt(n)` says, and the test is too easily passed. The sentence for a passed test says the test is rough.
- The observed lead is itself noisy. `months_needed` asks "if the true average lead and the true spread are exactly the ones seen". With 20 days the average lead can be several times too big or the wrong sign, so the months figure can swing from a few to hundreds between one week and the next. The allowance for power (16.1) does not mend this: it allows for an unlucky run of days around a lead taken as known, not for the lead being wrong. Both figures are an order of magnitude at best.
- `months_needed` is an estimate for a 9 in 10 chance, not a promise: 1 time in 10 a real lead of that size still has not passed by then. 9 in 10 is the builder's setting (`plan/AUDIT.md`); the handbook's table also lists 0.80, which would give a shorter wait.
- `months_needed_floor` is a floor, not a forecast (point 2 above): no allowance for power. It is kept so the old figure can still be read, and must not be shown as the wait.
- Both days figures are slightly low for a small `N`, because the sample-size formula uses the normal distribution's points and the handbook's t iteration is not applied (point 2).
- Bonferroni is conservative. The rules tried are close variants on the same few symbols, far from independent, so dividing by the full count asks for more than is needed. That errs toward "more months", which is the safe side here.
- The count is only as good as the record. `attempt_count` is taken as given; rules tried and never logged, and the ideas borrowed from published research that others data-mined, are not in it. The false-strategy paper's authors make the same point about earlier selection.
- The normal approximation understates the line on few days (point 5). Under 60 forward days a passed test is therefore not called (16.2). From 60 the line is still a few percent low (about 2% at the 0.975 point and 5% at the 0.999 point at 60 days, more in the far tail), and nothing corrects for that. 60 is the builder's setting (`plan/AUDIT.md`), not from a source: a strong real lead also waits until day 60 to be called.
- The level is spent once, but the panel is read every day. Looking daily and stopping at the first pass raises the chance of a false pass above 5%. Nothing corrects for that.
- The lead ignores risk: a rule that leads by taking more risk than the benchmark passes the same test.
- The gap compares a backtest over many years with a forward stretch of weeks, each as a yearly rate. Under about a year of forward days it mostly shows noise.

### The backtest figure

`--backtest <file>` is optional. The file is a grid result as `scripts/run_grid.py` writes it (`docs/specs/grid.md`), the one existing output that records a rule in a form that can be matched: `scripts/run_backtest.py`'s output does not record `months`. These fields are read and nothing else: `results[].combo`, and `results[].metrics.cagr`, `.start` and `.end`. A file with only those is accepted too.

A row is the rule's backtest when its `combo`, without `cost_multiplier`, has the rule's `rule_key`, and `cost_multiplier` is absent or 1. Rows with any other dial (`out`, a limit) or a symbol no paper rule can hold are passed over, as are rows for other rules.

- No file given, no row for the rule, two or more rows for the rule that differ in `cagr`, `start` or `end`: no figure, and `backtest_note` says which. It does not pick one.
- A window ending after 2024-12-02 is never shown (`backtest_note` says so): it reaches the sealed holdout or the forward days.
- A file that cannot be read, is not JSON, or is not that shape is bad input: exit 2, like a bad forward file.

The daily loop passes the newest `results/grid-*.json` on `main` that holds the rule in use on the tuning window. For the starting rule (QQQ hold + vol target 15%) that is `results/grid-0014.json` (2016-01-04 to 2024-12-02). The script loads no market data and runs no backtest.

### Example

21 forward days, 160 rules tried, a benchmark with dividends:

```json
"luck": {"rule": {"symbol": "QQQ", "strategy": "buyhold"}, "label": "QQQ hold", "rule_note": null,
 "forward_days": 21, "rules_tried": 160, "rules_tried_note": null, "forward_return": 0.0201, "forward_return_per_year": 0.2964,
 "backtest_return_per_year": 0.12, "backtest_window": "1999-03-10 to 2015-12-31", "backtest_note": null,
 "backtest_label": "not evidence: only forward days count", "gap_per_year": -0.1764,
 "lead_days": 20, "mean_daily_lead": 0.001, "daily_lead_stdev": 0.00307794, "alpha": 0.05, "power": 0.9,
 "critical_value": 3.6047, "t_statistic": 1.453, "verdict": "more months needed", "days_needed": 227,
 "months_needed": 10, "days_needed_floor": 124, "months_needed_floor": 5,
 "sentence": "At this lead it would take about 10 more months for a 9 in 10 chance that luck is then an unlikely explanation, counting the 160 rules tried."}
```

By hand, for a 9 in 10 chance: `(z + z_power) * s / mean = (3.6047 + 1.2816) * 3.07794 = 15.040`, squared 226.2, so `N` is 227; `227 - 20 = 207` more trading days; `ceil(207 / 21)` is 10 months.

The floor: `z * s / mean = 3.6047 * 3.07794 = 11.095`, squared 123.1, so `N_floor` is 124; `124 - 20 = 104` more trading days; `ceil(104 / 21)` is 5 months. Before 16.1 the same inputs gave `"days_needed": 124, "months_needed": 5` and the sentence "about 5 more months before luck is an unlikely explanation".

### Schema

`schema` is `3` since chunk 16.1. `luck.days_needed` and `luck.months_needed` changed meaning: under schema 2 they held the no-allowance figure, which is now `days_needed_floor` and `months_needed_floor`; from schema 3 they allow for a 9 in 10 chance to pass, and the same inputs give a days figure about 1.8 (160 rules tried) to 2.7 (one rule) times larger. `luck.sentence` changed its wording with them. `power` and the two floor keys are new. No key was renamed or removed, and no other section changed.

Could a schema 2 file be misread? Yes, by a reader that ignores `schema`: the two keys kept their names, so it would take a schema 2 `months_needed`, a floor, for the 9 in 10 figure. The number tells the two apart, and so does `luck.power`, which a file from before 16.1 does not have. Nothing in the repo reads `schema` by number or keeps a scorecard: `scripts/loop_decision.py` does not read the scorecard, and the daily loop writes a new one into a temporary folder on each run and never reads an older one (`.claude/skills/daily-loop/SKILL.md`, step 5). A months figure quoted in an older day's log page or dashboard is the floor.

Chunk 16.3 added `luck.rule_note` and left `schema` at `3`: a new key, no key renamed or removed, and no figure computed another way. On a change day `luck.rule` and the figures are about the new rule where they were about the replaced one; `rule` and `label` name the rule each time, and `rule_note` is not `null` exactly then.

Chunk 08.5 added `luck` as a new section and left `schema` at `2`: no field that existed then changed its name or meaning.

### On the dashboard (A7)

`.claude/skills/daily-loop/SKILL.md`, steps 5, 7 and 8: the scorecard command takes `--backtest`; the loop runs it again after the day's decision line so `rules_tried` counts that day; the day's log page records `luck.sentence`; step 5 says the months are for a 9 in 10 chance and that `luck.months_needed_floor` is never the figure to quote on its own (16.1); the dashboard shows the luck panel beside every result (the sentence, forward days, rules tried, the gap), shows the floor only as "at the very least", labels every backtest number "not evidence: only forward days count", shows `forward.benchmark_note`, and never calls a rule a beat of SPY while `beat_benchmark` is null. Since 16.2, step 5 says a lead that passes the test under 60 forward days has `luck.verdict` null and nothing is claimed from it, and step 8 names that null among the verdicts that are not a beat. Since 16.3, step 7 says that on a day the rule changed the second run's panel is about the new rule (`luck.rule_note`), that its `--backtest` file is the new rule's when one exists, and that with no curve for the new rule the sentence says so.

### Tests (`tests/test_luck_panel.py`, `tests/test_daily_loop_skill.py`)

Made-up curves built in the test from chosen daily returns; made-up decision lines and grid files; no network, no market data, nothing dated in the holdout.

- A6, forward days: `test_a6_forward_days_are_reported`.
- A6, rules tried: `test_a6_rules_tried_is_the_last_decision_lines_count`; no decision lines: `test_no_decision_lines_means_rules_tried_is_unknown_and_no_test_is_run`.
- A6, the gap: `test_a6_gap_is_backtest_minus_forward_each_per_year`; backtest absent, for another rule, matched by `rule_key`, rows with other dials passed over, two that differ, one that reaches the holdout, under 20 days, each malformed file by field name; a grid file the repo already has.
- A6, the sentence: `test_a6_too_early_sentence_under_twenty_days` and the boundary at 1, 19, 20 and 21 days; `test_a6_months_needed_matches_a_hand_computation` (the formula written out in the test: 20 leads of +0.4% and -0.2%, 25 rules; 182 days and 8 months for a 9 in 10 chance, 91 days and 4 months as the floor); the critical value against the handbook's table (1.960, 3.090); more rules tried means more months; a lead already significant with one rule and not with 160; zero and negative lead; zero variance; one day and no days; a benchmark without dividends or unknown gives no lead figure and no months; no rule in use, several, the same rule twice.
- Plan 16, A1 (16.1): the hand computation above; `test_the_floor_is_what_the_panel_gave_before_the_allowance` (seven curve and rule-count pairs whose figures were read off the panel before the chunk); `test_days_to_pass_is_the_handbooks_sample_size_formula` (the handbook's worked example and four of its table's rows); `test_the_allowance_comes_from_the_normal_distribution_never_a_typed_in_number`; the months for a 9 in 10 chance are never under the floor and never fall as the rules tried rise, on six curves and eight counts; `test_the_sentence_says_for_a_9_in_10_chance` (the months it says are `months_needed`, and no other verdict's sentence carries the chance); the four figures are `null` for every other verdict and `power` is 0.9 on every run; `power` sits right after `alpha` and the floor keys right after `months_needed`, in the written file too. In `tests/test_daily_loop_skill.py`: steps 5 and 8 say "for a 9 in 10 chance" and never show the floor as the wait.
- Plan 16, A2 (16.2): `test_a2_a_passing_lead_gets_the_verdict_only_from_sixty_forward_days` (a lead that passes at 20, 59, 60 and 61 forward days, with one rule tried and with 160: `null` under 60, the verdict from 60); `test_a2_under_sixty_days_the_sentence_says_the_test_is_not_trusted_yet` (the sentence word for word, one day and 40 days to go); `test_a2_no_curve_of_under_sixty_days_ever_reads_unlikely` (six curves cut at every length up to 59 days, five rule counts); 60 is counted in forward days, not daily leads; under 60 days a lead that does not pass still reads `more months needed` with its figures against a hand computation, and `too early to tell`, `no lead`, no decision lines, zero variance and no dividends read as before; the statistic, the bar and the gap are still given; the written file is byte for byte the same on a second run and the command prints the sentence. `test_a_lead_already_significant` moved from 21 to 61 forward days, and `test_the_same_pass_on_21_days_is_not_called` keeps the 21-day curve. In `tests/test_daily_loop_skill.py`: steps 5 and 8 say a passed test under 60 forward days is a null verdict and no beat.
- Plan 16, A3 (16.3): `test_a3_change_on_the_last_forward_day_makes_the_panel_about_the_new_rule` (every figure equals the panel of a forward file that marks the new rule; `rule_note` word for word); `test_a3_change_to_a_rule_the_forward_file_does_not_track_says_no_curve` (the forward figures `null`, the sentence word for word), also with a benchmark without dividends and under 20 days; `test_a3_change_dated_before_the_last_forward_day_leaves_the_forward_files_mark`, and one dated after it counts; `test_a3_a_kept_line_leaves_the_forward_files_mark`; `test_a3_no_decision_lines_leave_the_forward_files_mark`; `test_a3_the_same_rule_written_two_ways_is_not_a_change`; a kept line after the change names the day of the change; no single marked rule is still not guessed; a new rule's 21-day curve that passes the test gets no verdict (the 60-day rule); the backtest figure follows the panel's rule; `test_a3_changes_totals_and_forward_are_byte_for_byte_what_they_were` (the SHA-256 of the three sections, taken from the code before the chunk, for five records); `rule_note` sits right after `label` in the written file. In `tests/test_daily_loop_skill.py`: step 7 says the panel is about the new rule on a change day and which `--backtest` file the second run takes.
- Shape: the section order, every key present for every verdict, rounding, inputs untouched, the other sections unchanged by `--backtest`, byte-identical output, the `--backtest` flag, exit 2 for a bad backtest file with the old output untouched.
- A7: `test_a7_dashboard_shows_the_luck_panel_beside_every_result` and `test_a7_dashboard_labels_backtests_not_evidence`; in `tests/test_daily_loop_skill.py`, the scorecard command's `--backtest` and where its file comes from, the second run and the log page, `benchmark_note`, and never claiming a beat while `beat_benchmark` is null. These check the skill's words, not what an agent then does.

## Baselines in the scorecard

Code: `scripts/loop_scorecard.py`, functions `baselines` and `load_baselines` (chunk 15.4, plan 15, acceptance A3). It is the scorecard's `baselines` section, the last until chunk 12.5 added `ai_trader` after it. It answers, for each entry of the forward file's `baselines` list ("Baselines in the forward file", below): over the forward days, is the rule in use ahead of this baseline?

### The rule in use

The same rule the luck panel is about (`rule_in_use`, "Luck panel", The rule in use): the forward file's `current` mark, or on a day the loop changed the rule the last decision line's `rule_after`. `rule`, `label` and `rule_note` here always equal `luck.rule`, `luck.label` and `luck.rule_note`. A baseline is never the rule in use.

### The two returns

Each return is the ratio of two points of one curve: its last point over its first, minus 1, rounded to 6 decimals, exactly as `luck.forward_return`. Every result's curve and every `ran` baseline's curve sit on the benchmark curve's dates, so the two returns cover the same days: `from_date` (the first forward day's close) to `to_date`. A baseline's `total_return` is never read, and no equity level of one curve is compared with a level of another: both start from $2,000 in files `forward_sim.py` writes, but the scorecard does not rely on that.

`ahead` is `true` when the rule's return is greater than the baseline's, and `false` when it is not; equal returns are `false`, as with `helped`. It is given whatever the benchmark's price series is, as `helped` is: it compares two rules, not a rule with the benchmark.

### When `ahead` is `null`

`null`, never `false`, whenever one of the two returns is not known. `note` then says why in one sentence:

- The baseline's `status` is `no bars` or `not built`. The entry's `reason` is copied from the forward file. The rule's return is still given.
- No rule, or more than one, is marked in use in the forward file. Every entry reads `null`; the section's `note` says so. The decision record is not used to guess.
- No forward days, or one: a return needs two closes. `from_date` and `to_date` are `null`.
- The rule in use has no curve in the forward file (a rule the decision record brought in that day and the simulation does not track yet). The baselines' returns are still given.

Under 20 forward days the section's `too_few_days` is `true`, the same value as `totals.too_few_days`. `ahead` is still given then; the flag is the warning that it is mostly noise.

`ahead` is not a beat. No luck test is run against a baseline, so nothing shown to the owner calls the rule a beat of one: "ahead so far" or "behind so far" only.

### Fields

| Field | Meaning |
|---|---|
| `baselines.rule`, `baselines.label`, `baselines.rule_note` | The rule in use, as in `luck`. `null` when none or several are marked. |
| `baselines.forward_days`, `baselines.too_few_days` | The forward file's `days`, and whether that is under 20. |
| `baselines.from_date`, `baselines.to_date` | The first and last forward day. Both `null` with under two forward days. |
| `baselines.note` | `null`, or one sentence on why no entry can say `ahead` (no single rule in use, under two forward days, no curve for the rule). |
| `baselines.entries` | One object for each entry of the forward file's `baselines` list, in its order. Empty when the file has no such key (every file before 15.1) or an empty list. |
| `entries[].id`, `entries[].label`, `entries[].status` | Copied from the forward file. The label does not hold the word "baseline": the section it sits in marks it, and anything shown to the owner adds the word. |
| `entries[].reason` | The forward file's `reason` for `no bars` and `not built`; `null` for `ran`. |
| `entries[].return` | The baseline's return over the forward days, a fraction, or `null`. |
| `entries[].rule_return` | The rule in use's return over the same days, a fraction, or `null`. The same in every entry. |
| `entries[].ahead` | `true`, `false` or `null`, as above. |
| `entries[].note` | `null` when `ahead` is `true` or `false`; otherwise why it is not known. |

Example, five forward days, QQQ hold in use:

```json
"baselines": {
 "rule": {"symbol": "QQQ", "strategy": "buyhold"}, "label": "QQQ hold", "rule_note": null,
 "forward_days": 5, "too_few_days": true, "from_date": "2026-12-03", "to_date": "2026-12-09", "note": null,
 "entries": [
  {"id": "spy-trend", "label": "SPY 10-month trend", "status": "ran", "reason": null,
   "return": 0.1, "rule_return": 0.155, "ahead": true, "note": null},
  {"id": "spy-vol-target", "label": "SPY volatility target 15%", "status": "ran", "reason": null,
   "return": 0.2, "rule_return": 0.155, "ahead": false, "note": null},
  {"id": "btc-trend", "label": "BTC/USD 200-day trend", "status": "not built", "reason": "its strategy has not shipped yet",
   "return": null, "rule_return": 0.155, "ahead": null,
   "note": "This baseline is not built (its strategy has not shipped yet), so it is not known whether the rule in use is ahead of it."}
 ]
}
```

### Schema and the other sections

`schema` stays `3`. The section is new and last; no key that existed was renamed, removed or computed another way. For the same inputs `schema`, `forward`, `totals`, `luck` and `changes` are byte for byte what they were, with or without a `baselines` list in the forward file, and the written file is the old file with the new section before its closing brace.

### On the command line

After the luck line, one line for each entry, marked with the word: `loop_scorecard: baseline SPY 10-month trend: QQQ hold is ahead so far (+15.50% against +10.00%); 5 forward days: too few to judge`, `... is not ahead so far (...)`, or `loop_scorecard: baseline BTC/USD 200-day trend: not known. This baseline is not built (...)`. No line when there are no entries.

### On the log page and the dashboard

`.claude/skills/daily-loop/SKILL.md`: step 5 says what the section holds and that ahead is never a beat; step 7 puts each baseline in the day's forward table beside the candidates, marked "baseline", with ahead, behind or not known; step 8 shows each baseline, marked "baseline", beside the candidates on the dashboard, with "ahead so far", "behind so far" ("level" when the returns are equal) or "not known" and its `note`, never a null as behind or a zero, and never a beat.

### Not covered (baselines in the scorecard)

- A luck test of the lead over a baseline. Only the lead over the benchmark is tested.
- Which price series a baseline's bars came from: the forward file does not say ("Baselines in the forward file").
- A comparison since a change. The section is about the forward days as a whole, for the rule in use now.
- Risk: returns only, not drawdown.

### Tests (`tests/test_loop_scorecard.py`, `tests/test_daily_loop_skill.py`)

Made-up forward dicts and decision lines; no network, no market data, nothing dated in the holdout.

- A3, ahead or not for each: `test_a3_each_baseline_says_whether_the_rule_in_use_is_ahead`, `test_a3_a_tie_is_not_ahead`.
- A3, curve ratios: `test_a3_returns_are_ratios_of_curve_points_never_total_return_or_a_price_level` (a baseline whose curve ends above the rule's in dollars and is still behind in return; neither file's `total_return` appears).
- A3, no `baselines` key: `test_a3_a_forward_file_with_no_baselines_key_gives_an_empty_section`.
- A3, `null` never `false`: `test_a3_ahead_is_null_never_false_when_it_is_not_known` (no bars, not built, no rule marked, two marked, no forward days, one day, no curve for the rule; each note).
- A3, `too_few_days`: `test_a3_under_twenty_days_the_section_says_too_few_days` (2, 19, 20 and 21 days).
- A3, the rule in use: `test_a3_the_rule_in_use_is_the_luck_panels`; `test_a3_the_benchmarks_price_series_does_not_change_the_section`.
- A3, the other sections: `test_a3_every_other_section_is_byte_for_byte_what_it_was` (the SHA-256 of the five sections, taken from the code before the chunk, for five records, each with and without a `baselines` list).
- `test_a3_score_leaves_a_baselines_list_alone`; `test_a_bad_baselines_list_is_refused_by_field_name`; `test_cli_writes_the_baselines_section_and_prints_one_line_for_each`; `test_cli_with_no_baselines_key_prints_no_baseline_line`; `test_reads_a_file_that_forward_sim_wrote` reads the real writer's list.
- In `tests/test_daily_loop_skill.py`: `test_scorecard_step_says_what_the_baselines_section_holds`, `test_log_page_marks_each_baseline_and_says_ahead_behind_or_not_known`, `test_dashboard_marks_each_baseline_beside_the_candidates_and_says_ahead_behind_or_not_known`. These check the skill's words, not what an agent then does.

## The benchmark must be the last completed session (chunk 26.3, D65)

`scripts/forward_sim.py main` checks the benchmark's bar file (`--bars-dir/SPY.csv`) before it scores or writes anything (`check_benchmark`). It refuses, with exit 1, one line on stderr starting `REFUSED:` and no forward file, when:

- **stale:** the benchmark's last completed bar (`known_at` at or before `now`) is not the last completed XNYS session at `now`. A session is complete from its own close, so at 23:43 UTC and at 00:10 UTC the day after it is the same session. The message names both dates.
- **a hole:** a session between `FORWARD_START` and that last session has no bar; the message names the first one it misses.
- **an extra date:** a date in the forward window that is not an XNYS session (a weekend or holiday bar; the loader's own error is carried in the message).

Without `exchange_calendars` the sessions are not known and nothing is checked. A candidate's own bars are not checked here (chunk 26.4). `simulate()` itself is unchanged and still takes any `now`.

Tests: `tests/test_forward_sim.py`, `test_a_benchmark_*`, at 23:43 and at 00:10 UTC; other tests that run `main` with made-up bars pass a `now` just after their last bar.

## Baselines in the forward file

Code: `scripts/forward_sim.py` (`score_baselines`, `bars_file`) and `engine/baselines.py` (chunks 15.1 and 15.3, plan 15, acceptance A2). The forward file has a top-level `baselines` list beside `results`: the published simple rules every rule of the loop's is judged against. What each baseline is, its source and its fixed parameters are in `docs/specs/strategies.md`, "Baselines".

### What does not change

- `results` rows stay paper rules. A baseline is never a row of `results`, so `loop_log.rule_key`, the scorecard and the luck panel read `results` as before. (Since chunk 12.3 one row may be the AI trader's, marked `"kind": "ai_trader"`, and only when `--ai-decisions` is passed: see "AI trader in the forward file".)
- `baselines` is the last key of the file (chunk 14.1 put `opens` just before it, and chunk 14.3 put `costs_used` and `cost_model` just before `opens`; see "Opens in the forward file" and "Cost sweep in the forward file"). For the same inputs, every other field (`forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`) is byte for byte what it was before the chunk, in the same order.
- A baseline's bars are never added to `series`. `series` still lists the benchmark's symbol and each result's symbol and nothing else, so the scorecard's rule that every series matches the benchmark's is not touched by a baseline. A baseline row does not say which price series its bars came from; for the two SPY baselines it is the benchmark's (`benchmark_series`) whenever the benchmark is SPY.
- A forward file from before this chunk has no `baselines` key. It is still a valid forward file.

### The list

One entry for each entry of `engine.baselines.BASELINES`, in that order, always all four: `spy-trend`, `spy-vol-target`, `dual-momentum`, `btc-trend`. The list is the same whatever `--candidates` and `--rules` hold, an empty candidates file included, and `forward_sim.py` has no flag that changes it.

| Field | In | Meaning |
|---|---|---|
| `id` | every entry | The baseline's fixed id. |
| `label` | every entry | Its name for a person. The word "baseline" is not in it: the list it sits in marks it, and anything shown to the owner adds the word. |
| `symbols` | every entry | The symbols it trades, a list. |
| `parameters` | every entry | Its fixed parameters, an object: `{"months": 12}` for `dual-momentum` and `{"days": 200}` for `btc-trend` since chunk 15.3 (both were `{}` before it). |
| `status` | every entry | `ran`, `no bars` or `not built`. |
| `reason` | `no bars`, `not built` | One line saying why, for example `SPY: bars too short, 2 of 10 completed months before 2026-12`. |
| `total_return`, `max_drawdown` | `ran` | Fractions over the forward days, computed as for a candidate. |
| `fills`, `refusals` | `ran` | Counts of the simulated broker's fills and of orders refused, as for a candidate. |
| `curve` | `ran` | `[date, equity]` pairs on exactly the benchmark curve's dates, equity rounded to cents. |

There is no `current`, no `rule`, no `benchmark_return`, no `beats_return` and no `drawdown_ok` in a baseline entry. A baseline is never the rule in use, and whether the rule in use is ahead of it is the scorecard's to say (chunk 15.4), from curve points, never from `total_return`.

Example, one of each status:

```json
"baselines": [
 {"id": "spy-trend", "label": "SPY 10-month trend", "symbols": ["SPY"], "parameters": {"months": 10},
  "status": "ran", "total_return": 0.0123, "max_drawdown": 0.004, "fills": 1, "refusals": 0,
  "curve": [["2026-12-03", 2000.0], ["2026-12-04", 1999.0]]},
 {"id": "spy-vol-target", "label": "SPY volatility target 15%", "symbols": ["SPY"],
  "parameters": {"target": 0.15, "lookback": 21, "step": 0.25, "max_weight": 1.0},
  "status": "no bars", "reason": "SPY: bars too short, 12 of 22 closes in completed weeks before 2026-12-03"},
 {"id": "dual-momentum", "label": "Dual momentum SPY, QQQ, IWM or IEF", "symbols": ["SPY", "QQQ", "IWM", "IEF"],
  "parameters": {"months": 12}, "status": "no bars", "reason": "IWM: no bars file"},
 {"id": "later", "label": "A rule added before its strategy", "symbols": ["SPY"],
  "parameters": {}, "status": "not built", "reason": "its strategy has not shipped yet"}
]
```

The last entry shows the shape of `not built`. No entry of today's list reads it: all four are built since chunk 15.3.

### How a baseline is scored

The same way as a candidate: a fresh virtual $2,000 on `forward_start`, the `--limits` file through the governor, the `--costs` file, a fill at the next session's open, bars before `forward_start` used only to warm the signal up, and a bar not yet complete at run time dropped. A baseline written out as a candidate too gets the candidate's numbers exactly.

Since chunk 15.3:

- **Several symbols (`dual-momentum`).** SPY, QQQ, IWM and IEF are read in that order and run through `engine.backtest.run_multi`, as the AI trader's replay is. SPY's dates are the sessions. Each of the four must have, on or after `forward_start`, exactly the benchmark curve's dates.
- **Crypto (`btc-trend`).** BTC/USD is loaded as crypto: every calendar day is a session, and a daily bar is complete at 00:00 UTC of the next day (`engine/data.py`). The rule is run through `engine.backtest.run` with `asset_class="crypto"` on every calendar day from `forward_start` to the benchmark's last date, so weekend moves and weekend trades are in it, and each fill pays the `crypto` section of the costs file. The curve is then cut to the benchmark curve's dates, as `engine/grid.py` does: a point is the equity at the close of that date's BTC/USD bar (24:00 UTC), not at the US close. `fills` and `refusals` count every day of the run, weekends too. `total_return` and `max_drawdown` are computed from the cut curve, so a low on a weekend is not in `max_drawdown`. The row also carries `max_drawdown_all_days` (chunk 27.9), the same drawdown worked out on the curve before the cut, every calendar day; see "Drawdown over every calendar day" below.
- **The bars file of a symbol with `/`.** `<bars-dir>/<SYMBOL>.csv` with each `/` written as `_`: BTC/USD is `<bars-dir>/BTC_USD.csv` (`forward_sim.bars_file`), and its meta file `BTC_USD.meta.json`. A folder `BTC/` holding `USD.csv` is not read. Every symbol without `/` has the name it had. `scripts/fetch_bars.py` takes the file name from `--out` and has no rule of its own for such a symbol; `data/verified/btc_usd_daily.csv` already writes the pair with an underscore.

### `status`

- `ran`: scored on every forward day.
- `not built`: the id is in the list but its strategy has not shipped. No entry reads it since chunk 15.3; the status is kept for an id added to the list before its strategy, and the scorecard still knows it.
- `no bars`: the baseline could not be scored. `reason` is one of:
  - `<SYMBOL>: no bars file`: `<bars-dir>/<SYMBOL>.csv` is not there (`BTC_USD.csv` for BTC/USD). Before chunk 15.3 this case read `bars file not readable (DataError)`, because the loader reports a missing file as its own error; it now reads as written here.
  - A baseline's symbols are read in its own order, and the first one that cannot be used gives the reason. A symbol after it is not loaded.
  - `<SYMBOL>: bars file not readable (...)`: the file is there but the loader refused it.
  - `<SYMBOL>: bars too short, N of M ...`: the bars do not reach back far enough for the rule to have a signal on the first forward day (`engine.baselines.history_gap`; 10 completed months for `spy-trend`, 22 closes in completed weeks for `spy-vol-target`, 200 daily closes for `btc-trend`). A baseline that would only sit in cash for want of history reads `no bars`, never `ran`.
  - `<SYMBOL>: bars too short, no bar in YYYY-MM (the 12-month look-back needs YYYY-MM and YYYY-MM)`: `dual-momentum` only. SPY, QQQ and IWM each need a bar in the month before `forward_start`'s and in the month 12 months before that; IEF needs one in the first of the two. About 13 months of bars.
  - `BTC/USD: no completed bar on YYYY-MM-DD, a forward day of the benchmark's`: `btc-trend` only. The cut curve must sit on exactly the benchmark's dates, so each of them needs a BTC/USD bar complete at run time. On a run after the US close and before 00:00 UTC, the last session's BTC/USD bar is not complete yet and the entry reads this. A missing weekend day does not matter.
  - `BTC/USD: the costs file has no crypto section`: `btc-trend` only. The simulated broker would refuse every crypto order, and a flat $2,000 line would read as a run.
  - `<SYMBOL>: its forward dates are not the benchmark's`: its bars on or after `forward_start` are not exactly the benchmark curve's dates.
  - `no forward days yet`: the file has `days` 0, so nothing is scored.

A baseline that cannot run never stops the candidates from being scored, and the run still exits 0. An error while a baseline that has its bars is being simulated is not caught: it would be a fault in the engine, and the candidates run through the same code.

### On the command line

After the candidates' lines, one line for each baseline, marked with the word: `baseline SPY 10-month trend: +1.23%, drop 0.40%`, or `baseline BTC/USD 200-day trend: no bars (BTC/USD: no bars file)`.

### What chunk 15.3 changed in the forward file

For the same inputs, `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`, `ai_trader_note`, `costs_used` and `cost_model` are byte for byte what they were, and so are the `spy-trend` and `spy-vol-target` entries of `baselines` when they ran. `baselines` is still the last key, with the same four ids in the same order. What changed:

- The `dual-momentum` and `btc-trend` entries: `parameters` is filled, and `status` is `ran` or `no bars`, never `not built`.
- A `no bars` entry whose file is missing has the reason `<SYMBOL>: no bars file` (see `status`).
- `opens` gains a key for each baseline symbol whose file was loaded and was not loaded already: QQQ, IWM and IEF in that order (each only if every symbol before it in the baseline's list loaded), then BTC/USD. They come after the keys that were there. With none of those files in `--bars-dir`, `opens` is what it was. The BTC/USD list has an entry for every calendar day it has a completed bar on or after `forward_start`, weekends included, and may run past the benchmark's last date. A symbol loaded for a baseline that then read `no bars` (too short, other dates) keeps its key, as SPY's did before.
- Nothing is added to `series` for a baseline.

### The daily simulation's branch reads and the branch update (chunk 26.5)

In `.github/workflows/daily-sim.yml`, the step that reads `paper-config` copies `paper_rules.yaml`, `candidates.yaml` and `generated.yaml` one by one, and only a file the branch holds. A file the branch lacks leaves the checked-out `config/` file as it is (main's rules and candidates are scored, never an empty file) and prints a notice (D68). The two `git ls-remote` checks (the rules fetch and the `daily-sim` branch update) use the paper run's wrapper (D59): exit 2 is "no such branch" and the only fallback; any other non-zero exit prints an error and stops the job, so main's rules are not scored in its place.

The branch update never overwrites a day's file. When `forward/<date>.json` is already on `daily-sim`, the new file is saved beside it as `forward/<date>.rerun-<run id>-<attempt>.json`, the day's file is left as it was, and the step writes one line to the run's summary saying whether the rerun is identical or differs (D69). Readers that take a folder of day files leave the `.rerun-` files out (`scripts/sim_gap.py`; the daily-loop skill's step 5).

### The daily simulation fetches the baselines' bars

Since chunk 12.6 (the owner allowed the one edit to `.github/workflows/daily-sim.yml` on 2026-12-05), the workflow fetches SPY, QQQ, IWM and IEF as US equities and BTC/USD as crypto into `data/forward/BTC_USD.csv`, after the rules' own symbols. A failed fetch of a baseline's bars prints a notice and fails nothing; a failed fetch of a rule's bars still stops the run. Since chunk 20.8 the loop over the rules' symbols also takes a pair (`BTC/USD`): it fetches it as `crypto` into `BTC_USD.csv`, skips a file already there (so the baseline step does not fetch it twice), and stops the run on a symbol that is neither a ticker nor a pair. Since chunk 26.6 (D70, A16) the list the loop reads is `scripts/forward_sim.py --list-symbols --ai-decisions ai_trader --generated config/generated.yaml`, one symbol per line, no bars or `--out` needed: SPY, the rule in force, the candidates, the generated rules, and every symbol a decision file of the AI trader names (a symbol no longer a candidate included). A decision folder that cannot be loaded adds none (`ai_trader_note` says why). The workflow has no inline Python for it.

- `dual-momentum` runs. It still reads `no bars` if IWM or IEF lacks a bar on one of SPY's forward days.
- `btc-trend` still reads `no completed bar on` the last session: the workflow ran at 21:23 UTC on weekdays (until plan/20, chunk 20.2) and the day's BTC/USD bar is complete at 00:00 UTC. Since 20.2 it runs at 00:10 UTC, Tuesday to Saturday, and the entry reads `ran`.
  - What the baseline reports, by the hour of the run (`test_at_2123_utc_the_days_unfinished_btc_bar_is_not_used_and_the_baseline_reads_no_bars`, plan/17 chunk 17.4). At 21:23 UTC on a weekday the fetch has written the day's unfinished BTC/USD bar, dated today. It is dropped like any bar not complete at run time (the file is exactly what it is without that bar), so the entry reads `no bars` with `BTC/USD: no completed bar on <today>, a forward day of the benchmark's`; it has no curve, no return and no fills, and it is never filled in from yesterday's bar. The other three baselines run as normal. A run after 00:00 UTC (a hand-dispatched run on the weekend, or the next morning) finds that bar complete: the entry reads `ran`, and the last date of its curve is the benchmark's last date, the last session. On 2026-12-05 the first run with baselines was a hand-dispatched one at 19:43 UTC, a Saturday after the Friday session, so it read `ran` with 0 fills; 0 fills is a rule that did not cross its line, not a missing bar. The spec and the code agree: a run at 21:23 UTC reads `no bars`; the scheduled hour since chunk 20.2 is 00:10 UTC Tuesday to Saturday, where the first forward file after the move reads `ran` (`test_at_0010_utc_the_day_after_the_session_the_btc_bar_is_complete_and_the_baseline_reads_a_number`).

The real fetches, the crypto one especially, are proven by the first scheduled run, not by a test.

### Not covered (baselines in the forward file)

- The scorecard's `baselines` section and the daily table's ahead, behind or not known: chunk 15.4, "Baselines in the scorecard" above. Chunks 15.1 and 15.3 did not change `scripts/loop_scorecard.py`.
- The daily simulation on GitHub fetching IEF, IWM or BTC/USD (above). No workflow is changed.
- A crypto symbol as a candidate or as the rule in use: `engine.paper_rules` still takes one US equity ticker, and `results` rows are loaded as US equities.
- A baseline at doubled costs, and the price series of a baseline's bars.

### Tests (`tests/test_forward_sim.py`)

Made-up bars written by the test; no network, no broker call, no real data.

- Listed apart from `results` and marked: `test_baselines_are_listed_apart_from_results_and_marked`, `test_no_baseline_scores_a_day_before_the_first_forward_day`.
- The candidates' capital, limits and costs: `test_a_baseline_is_scored_with_the_candidates_capital_limits_and_costs` (each SPY baseline equals the same rule written as a candidate, with costs above zero and a limit that refuses orders).
- Every existing field byte for byte the same: `test_every_existing_field_is_byte_for_byte_the_same_with_and_without_baselines`, `test_series_fields_are_added_and_nothing_else_changes`, `test_a_baselines_bars_never_add_to_series`.
- Refusing a change: `test_the_baselines_are_the_same_whatever_the_candidates_and_rules_files_hold` (an empty list, an empty file, and files holding rules with a baseline's settings), `test_a_candidate_with_a_baseline_key_is_refused`, `test_a_rules_file_with_a_baseline_key_is_refused`, `test_no_flag_changes_the_list`; the parameters are pinned in `tests/test_baselines.py`.
- Cannot run: `test_bars_too_short_for_a_baseline_read_no_bars_and_the_run_still_exits_0`, `test_a_missing_bars_file_reads_no_bars_and_the_candidates_are_still_scored`, `test_no_forward_days_lists_the_baselines_with_nothing_scored`, `test_an_unreadable_file_or_other_forward_dates_read_no_bars`.

Chunk 15.3 (closes A2), the same file:

- All four run: `test_all_four_baselines_run_on_made_up_bars`.
- Several symbols through `run_multi`: `test_dual_momentum_runs_over_its_four_symbols_through_run_multi` (the entry equals the engine called directly; it buys the winner, then goes to IEF after the December month-end).
- The real limits file: `test_dual_momentum_under_the_real_limits_file_has_no_refusal_for_size` (`config/limits.yaml` read only: no refusal; with the exemption taken away in a copy, the same orders are refused).
- Crypto, cut to the benchmark's dates: `test_bitcoin_trend_runs_as_crypto_and_its_curve_is_cut_to_the_benchmarks_dates`, `test_the_bars_file_of_a_symbol_with_a_slash_has_an_underscore_in_its_place`.
- One cannot run, the others do: `test_with_the_crypto_file_missing_bitcoin_trend_reads_no_bars_and_the_others_run`, `test_with_ief_missing_dual_momentum_reads_no_bars_and_the_others_run`, `test_dual_momentum_with_one_symbol_short_of_history_or_of_a_session_reads_no_bars`, `test_bitcoin_trend_with_too_few_days_or_a_missing_day_or_no_crypto_costs_reads_no_bars`, `test_bitcoin_trend_reads_no_bars_while_the_last_sessions_crypto_bar_is_not_complete`.
- The other fields: `test_baseline_symbols_add_to_opens_only_and_every_other_field_is_byte_for_byte_the_same`.
- Refusing a change, all four: `test_the_four_baselines_are_the_same_whatever_the_candidates_and_rules_files_hold`; the third status: `test_an_entry_marked_not_built_still_reads_not_built`.
- The scorecard reads the file as written: `test_the_scorecard_takes_a_file_with_all_four_baselines_and_with_two_that_have_no_bars`.
- In `tests/test_forward_ai_trader.py`, `test_a_symbol_with_other_forward_days_gives_no_entry_and_leaves_no_trace` now uses DIA, a symbol no baseline loads; IWM is one of `dual-momentum`'s.

## Crypto candidates in the forward file

Plan 20, chunk 20.6 (acceptance A9, A10). A candidate whose symbol is a crypto pair (`BTC/USD`, `engine.paper_rules.is_crypto`) runs as crypto, by the path the `btc-trend` baseline has:

- Its bars load with `asset_class="crypto"` (one bar a calendar day, complete at 00:00 UTC the next day) and the run is `partial(run, asset_class="crypto")`. Its orders are stamped `crypto`, so the crypto fee, spread and slippage of `config/costs.yaml` and the crypto position-cap exemption of `config/limits.yaml` apply. The run steps through weekends; a weekend bar does not raise.
- The curve is cut to the benchmark's forward dates, for the base run and for the doubled-cost run alike, so `compare` sees identical dates and the entry's curve is exactly the benchmark's (the scorecard requires that).
- The entry sits in `results` like any rule, with every key an equity entry has.

A candidate that cannot be scored is **not run** and never stops another entry. The shape chosen (D191): a top-level list `not_run` of `{rule, label, current, reason}`, written only when it is not empty, so a file with no such candidate has the keys it had. It is not an entry of `results` because the scorecard requires a `curve` on the benchmark's dates for each of those. `load_forward`, the scorecard and the trial registry ignore `not_run`; a rule not run is not a trial. The reason is one of `<sym>: no bars file`, `<sym>: bars file not readable (<error>)`, `<sym>: the costs file has no crypto section` and `<sym>: no completed bar on <date>, a forward day of the benchmark's`, the last two the baselines' wording. The command line prints `<label>: not run (<reason>)`.

Per entry, any symbol (chunk 26.4, acceptance A9 to A12; D66, D67). The not-run shape above holds for a stock candidate too, and the rule in force and a generated entry are candidates here. A candidate is not run, with the reason, and every other entry is still scored and the file written, when:
- its bars file is missing or the loader refuses it (`<sym>: no bars file`, `<sym>: bars file not readable (<error>)`, the loader's message naming the date it refused, such as an extra non-session date);
- it has no completed bar on a benchmark forward date (`<sym>: no completed bar on <date>, a forward day of the benchmark's`);
- a stock has a bar on a forward date that is not the benchmark's (`<sym>: has a bar on <date>, not a forward day of the benchmark's`; a pair has weekend bars and is not asked);
- its look-back reaches before its first bar (`engine.warmup.gap(rule, dates, FORWARD_START)`: `<sym>: bars too short, ...`). `trend` needs `months` completed calendar months before the month of FORWARD_START, `tsmom` one more, `trend_weekly` `weeks` ISO weeks before its week, `regime` `engine.strategies.RegimeFilter.NEED` closes, a `vol_target` 22 closes in completed weeks before its week; the first bar must be in the earliest month or week read (or the count of closes reached). `buyhold` needs nothing. A rule with enough bars is scored with the numbers it had; one without would have sat in cash and read 0.0 against the benchmark.

`candidates()` matches the rule in force, the candidates and the generated entries by `engine.loop_log.rule_key`: `trend` and `trend` with `months: 10` are one entry, counted once in N.

A forward window of one day writes a file: each candidate is in `not_run` with the reason `too few days: 1 forward day, a return needs at least 2`, `results` is empty, the baselines and the shadow read `no bars` with that reason, and `ai_trader_note` says it when `--ai-decisions` is given. `benchmark_curve` and `benchmark_result` are as for any window. Nothing raises. Tests: `tests/test_warmup.py`, and the `test_26_4_*` tests of `tests/test_forward_sim.py`.

Drawdown over every calendar day (chunk 27.9, acceptance A17, A18; D106). A crypto entry of the forward file, the `btc-trend` row of `baselines` (status `ran`) and an entry of `results` whose rule is a pair, carries `max_drawdown_all_days`: the deepest fall from a running peak (`engine.metrics.max_drawdown`) of the entry's curve before the cut to the benchmark's dates, so a weekend fall that recovers by Monday is in it and is not in `max_drawdown`. It is a fraction, like `max_drawdown`. In a `results` entry it comes after `costs_assumed` (and before `generated`, when there is one); in the `btc-trend` row it comes after `curve`, before `costs_assumed`. An equity entry, a baseline other than `btc-trend`, an idle baseline row and the AI trader's entry have no such key. It is reported only: `max_drawdown`, `benchmark_max_drawdown` and `drawdown_ok` are as they were, the scorecard and `scripts/loop_decision.py`'s evidence bar do not read the new key, and which figure a bar reads for a crypto rule is for stage 3 of spec 20. Tests: `test_27_9_a17_*`, `test_27_9_a18_*` (`tests/test_forward_sim.py`).

Costs assumed and trials (chunk 20.9, acceptance A13, A14). Crypto spread and slippage are guesses (`config/costs.yaml`), so every crypto entry is marked `costs_assumed: true`: an entry of `results` whose rule is a pair, and the `btc-trend` row of `baselines` (last key of the row, any status). An equity entry has no such key. The scorecard copies the mark onto each rule object it describes for a pair (`changes[].new_rule` and `old_rule`, `luck`, `baselines.entries[]`, `after_tax.entries[]`, `overfit.rules[]`) and, only when a rule in the forward file's `results` is a pair, ends with `costs_assumed_note` (`loop_scorecard.COSTS_ASSUMED_NOTE`); the `btc-trend` baseline row is in every forward file and carries its own mark, so it does not add the note, and a card with no crypto rule in `results` is as it was. The daily-loop skill says such an entry is never cited as evidence. A crypto rule is a trial like any other: `trials.from_forward` writes one line per entry of `results` that has a curve, so each evaluated crypto rule is a line of `log/trials.jsonl` and counts in N; the mark is copied into the line's `gate` (`trials.FORWARD_GATE`), which is not part of the line's identity. Tests: `test_20_9_a13_*` (`tests/test_trials.py`), `test_20_9_a14_*` (`tests/test_forward_sim.py`, `tests/test_loop_scorecard.py`, `tests/test_daily_loop_skill.py`).

The series entry (chunk 20.7, acceptance A11): a pair's entry in `series` is `{"symbol", "feed", "adjustment": "unknown", "dividends": null, "asset_class": "crypto"}`, whatever its meta file says (only its `feed` is read). The key `asset_class` is there for a pair only; an equity entry has the four keys it had. `loop_scorecard.benchmark_series` accepts `asset_class` when it is `"crypto"` (any other value is refused), keeps it in its copy, and does not hold such an entry to the benchmark's adjustment: no adjustment applies to crypto. An equity entry, and a pair without the mark, are still held to it.

Not done here: the workflow's fetch of the pair's bars (chunk 20.8); the costs-assumed mark (chunk 20.9).

Tests: `tests/test_forward_sim.py`, the `test_20_6_*` tests.

## Opens in the forward file

Code: `scripts/forward_sim.py` (`forward_opens`), chunk 14.1 of plan 14. The forward file has a top-level `opens`, read by the gap report (`scripts/sim_gap.py`, `docs/specs/sim-gap.md`). The scorecard does not read it.

- Shape: an object, one key for each symbol the simulation loaded, in the order it loaded them: the benchmark, each result's symbol, then any symbol loaded for a baseline only (since chunk 15.3 that can be QQQ, IWM, IEF and BTC/USD; BTC/USD's list has every calendar day, weekends included: see "What chunk 15.3 changed in the forward file"). Each value is a list of `[date, open]`, one entry for each of that symbol's forward days (2026-12-03 and later), oldest first; `date` is `YYYY-MM-DD` and `open` is the bar's open as a number, not rounded. Example: `"opens": {"SPY": [["2026-12-03", 684.12], ["2026-12-04", 686.4]]}`.
- It comes from the bars already loaded. Nothing is fetched, and a bar not yet complete at run time is not in it. No day before the first forward day is in it, so none from the holdout. A symbol whose bars file could not be loaded has no key.
- With no forward days the key is there and each symbol's list is empty.
- Where it sits: just before `baselines`, which is still the last key. Every field before it (`forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`) and `baselines` itself are byte for byte what they were for the same inputs, in the same order. Since chunk 14.3, `costs_used` and `cost_model` sit between `benchmark_curve` and `opens`.
- A forward file from before this chunk has no `opens`. It is still a valid forward file for the scorecard; the gap report refuses it (exit 2).

Tests (`tests/test_forward_sim.py`): `test_opens_lists_date_and_open_for_each_forward_day_of_each_symbol_loaded`, `test_opens_sits_before_baselines_and_every_existing_field_is_byte_for_byte_the_same`, `test_opens_has_no_bar_that_is_not_complete_and_is_there_with_no_forward_days`, `test_opens_takes_in_a_symbol_loaded_for_a_baseline_only`; the pinned key lists in `test_series_fields_are_added_and_nothing_else_changes`, `test_every_existing_field_is_byte_for_byte_the_same_with_and_without_baselines` and `test_no_forward_days_lists_the_baselines_with_nothing_scored` gained the one key.

## Weights in the forward file

Code: `scripts/forward_sim.py` (`decision_weights`). Plan spec 26, chunk 26.13 (A32, finding TW-2, D91). Each rule row of `results` ends with `weights`: `[[date, {symbol: weight}], ...]`, one entry for each date of the row's `curve`, the target weights after that session's decision. They are read from the simulator's own `decision` records, not recomputed: a session with no new decision keeps the targets before it, and one before any decision holds `{}`. A crypto pair's list is cut to the benchmark's dates as its curve is. The AI trader's row and the baselines have no `weights`. The key sits right after the row's tax fields (`end_equity`), before `costs_assumed` and `generated`, which stays last; every other field of the file is byte for byte what it was. A forward file from before this chunk has none. The paper watch (`scripts/paper_watch.py`, `docs/specs/sim-gap.md`) compares it with the paper run's decisions; the scorecard does not read it. Tests: `test_a32_*` in `tests/test_forward_sim.py`.

## Idle cash in a T-bill fund in the forward file

Code: `scripts/forward_sim.py` (`--cash-symbol`, `cash_gap`, `cash_refusal`, `IdleIn`). Plan spec 23, chunk 23.2 (A2, A3, A4); ADR-0043 (idle cash sits in a T-bill fund, in the simulation and in paper).

- **The switch.** `--cash-symbol BIL` (a US equity ticker other than the benchmark; default: off). It is a run flag, never a key of a rule (spec 23, decision 6): `results[].rule`, `label` and `engine.loop_log.rule_key` are the same on both bases, so `--trials` adds no line for a rule it has already counted, and a rule on the cash basis is the same rule. `--list-symbols` names the fund when the flag is given, so the daily simulation fetches it. Its bars are `<bars-dir>/BIL.csv`, like any symbol's (`scripts/fetch_bars.py`, the forward fetch; not `data/verified/`, which stops at the tuning end).
- **Off.** The forward file is byte for byte what it was, and no key is added (`tests/fixtures/forward_cash/expected_off.json`, built by the code before this chunk).
- **On.** Every entry of `results` holds its idle share in BIL: a rule (the rule in force, each candidate, each generated rule) runs as `engine.strategies.Rotate(rule, "BIL")` through `run_multi` on `{rule's symbol, BIL}`, so a rule at weight `w` holds `1 - w` in BIL and a rule at 100% holds none; the never-change `shadow` goes the same way; the AI trader's replay holds the rest of 1 after its targets in BIL (`IdleIn`; `{}` is all BIL). BIL is bought and sold like any symbol, at the file's one spread and slippage (`costs_used`). The benchmark (SPY held) and the fixed `baselines` hold no idle cash and are the same on both bases. A rule's `weights` then name BIL beside its symbol (`{"BIL": 0.25, "QQQ": 0.75}`); BIL is in `series` (so the scorecard holds it to the benchmark's adjustment) and in `opens`, after the benchmark.
- **`cash_basis`.** A top-level key, `"bil"` (the fund's symbol in lower case), just before `costs_used`, only when the run is on the fund. No `cash_basis`: basis none, idle cash earned nothing.
- **One basis for the whole file (decision 7).** The fund must have a completed bar on exactly the benchmark's forward dates, on the benchmark's clock, fetched with the benchmark's adjustment. Otherwise every entry is scored on basis none, there is no `cash_basis`, and a top-level `cash_basis_note`, in the same place, says why: `basis none for every entry: BIL: <reason>`, the reason one of `no bars file`, `bars file not readable (<error>)`, `no completed bar on <date>, a forward day of the benchmark's`, `has a bar on <date>, not a forward day of the benchmark's`, `its bar of <date> is complete at another time than the benchmark's`, `its bars' adjustment is '<a>', the benchmark's is '<b>'`. Such a file is the basis-none file with that one key more (BIL is not in `series` or `opens` unless an entry trades it). The note is there only when the flag was given.
- **Entries that cannot hold the fund.** With the flag on, a crypto pair holds no BIL (another asset class and calendar; the grid refuses such an `out` too) and a rule on the fund itself has no other place for its idle share: each is in `not_run` with that reason, so no entry of a `"bil"` file is on basis none. Without the flag they are scored as before.
- **Readers.** `load_forward`, the scorecard, `trials.from_forward`, `sim_gap` and the paper watch ignore the two keys. The scorecard's showing of the basis is chunk 23.3. The paper watch compares `weights` with the paper run's targets: until the paper run holds BIL too (chunk 23.5), a `"bil"` file shows the BIL share as a gap.
- Tests: `tests/test_forward_cash.py`.

## Cost sweep in the forward file

Code: `scripts/forward_sim.py` (`simulate`, `STRESS_MULTIPLIER`) and `engine/broker.py` (`scale_costs`, `COST_MODEL`; `docs/specs/sim-broker.md`). Chunk 14.3 of plan 14, part of acceptance A2. Each rule is shown at the costs as loaded and again at twice those costs, and a rule that leads SPY only at the first is marked fragile. The scorecard does not read any of these keys.

### In each entry of `results`

Two keys, after `curve`, in this order. Every key before them (`rule`, `label`, `current`, `total_return`, `max_drawdown`, `benchmark_return`, `benchmark_max_drawdown`, `beats_return`, `drawdown_ok`, `fills`, `refusals`, `curve`) is byte for byte what it was for the same inputs.

| Key | Meaning |
|---|---|
| `stressed` | The same rule run a second time, from the same start on the same bars and limits, with the costs scaled by 2 (`engine.broker.scale_costs`). An object, keys in this order: `cost_multiplier` (the integer `2`), `total_return` and `max_drawdown` of that second run, `benchmark_return` (the benchmark's return from its own second run at the doubled costs) and `beats_return` (`total_return` >= `benchmark_return`, both from the doubled runs: the rule `beats_return` uses at the base costs, so a tie counts). Always there, for a rule that is behind as well. |
| `fragile` | `true` when the rule's `beats_return` is true and `stressed.beats_return` is false: it leads the benchmark's return at the base costs and not at the doubled ones. `false` when both are true. `null` when `beats_return` is false: a rule behind at the base costs gets no mark, whatever it does at the doubled ones. |

- The benchmark of the doubled comparison is the benchmark run again at the doubled costs, through the same engine: SPY held, a fresh $2,000 on `forward_start`, a fill at the next open. It is not the base benchmark. Its curve is not written; `benchmark_curve` is still the base run.
- `fragile` is about return only. `drawdown_ok` and the drawdown gate are not part of it.
- With all costs at 0, the doubled run is the base run and nothing is fragile.
- A few forward days are mostly noise, and so is a `fragile` read from them: it says the lead is smaller than a second helping of the assumed costs, not that the rule is good or bad.
- The `baselines` list is not run at doubled costs: its entries have no `stressed` and no `fragile`, and are what they were.

```json
{"rule": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 2}, "label": "QQQ weekly 2", "...": "...",
 "curve": [["2026-12-03", 2000.0]],
 "stressed": {"cost_multiplier": 2, "total_return": -0.0063, "max_drawdown": 0.031, "benchmark_return": -0.0004, "beats_return": false},
 "fragile": true}
```

### At the top

Two keys, just before `opens`, in this order; `baselines` is still the last key. With no forward days they are still written, after `results`.

| Key | Meaning |
|---|---|
| `costs_used` | The costs mapping as loaded from `--costs`, whole and not scaled: the base run's costs. The doubled run's costs are these with `scale_costs(costs_used, 2)`. It holds `short_term_tax_rate` because the costs file does; the forward simulation applies no tax. |
| `cost_model` | `engine.broker.COST_MODEL`, an integer, `2` (1 before chunk 33.3 charged the stock and ETF sell fees): the version of how costs are applied. A forward file written before the change is on cost model 1. |

The full key order with forward days: `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`, `costs_used`, `cost_model`, `opens`, `baselines`. Since chunk 14.5 `benchmark_result` sits between `benchmark_curve` and `costs_used`, and each entry of `results` has three more keys after `fragile` (see "After-tax fields in the forward file").

### Reading a file without these keys

A forward file from before this chunk has no `stressed`, `fragile`, `costs_used` or `cost_model`. It is still a valid forward file. A reader treats the absence as "not known", never as "not fragile" and never as cost model 1. No file in `results/` or on `daily-sim` is rewritten; each file on `daily-sim` gets the keys when the simulation next writes it.

### On the command line

Each rule's line ends with the doubled run, `; at 2x costs +1.23% vs SPY +0.45%`, and the word `FRAGILE` when `fragile` is true.

### Tests (`tests/test_forward_sim.py`)

Made-up bars and made-up costs; no network, and no bar is scored before 2026-12-03.

- The three marks: `test_a_rule_that_trades_often_and_leads_by_less_than_its_doubled_costs_is_fragile`, `test_a_rule_that_leads_at_both_cost_levels_is_not_fragile`, `test_a_rule_behind_at_base_costs_has_no_fragile_mark`, `test_spy_held_ties_the_benchmark_at_both_levels_and_is_not_fragile`, `test_fragile_follows_the_two_beats_and_nothing_else`.
- The doubled run is the rule and the benchmark run again: `test_stressed_is_the_same_rule_and_benchmark_run_at_doubled_costs` (a second file made from a costs file with twice the numbers gives the first file's `stressed` figures as its base figures).
- The costs named: `test_costs_used_and_cost_model_name_the_costs_and_sit_before_opens`, `test_the_costs_passed_in_are_not_altered_by_the_doubled_run`.
- Every earlier field unchanged: `test_the_sweep_adds_keys_and_every_field_that_existed_before_is_unchanged`; the pinned key lists in `test_series_fields_are_added_and_nothing_else_changes`, `test_every_existing_field_is_byte_for_byte_the_same_with_and_without_baselines`, `test_opens_sits_before_baselines_and_every_existing_field_is_byte_for_byte_the_same`, `test_no_forward_days_lists_the_baselines_with_nothing_scored` and `test_opens_takes_in_a_symbol_loaded_for_a_baseline_only` gained the two top-level keys and nothing else.
- The command line: `test_the_command_line_shows_the_doubled_run_and_the_fragile_mark`.
- The scorecard still reads the file: `tests/test_loop_scorecard.py`, `test_reads_a_file_that_forward_sim_wrote`.

## AI trader in the forward file

Code: `scripts/forward_sim.py` (`ai_replay`, `simulate`), `engine/ai_trader.py` (`load_dir`, `Replay`; `docs/specs/ai-trader.md`) and `scripts/loop_scorecard.py` (`is_ai`, `load_forward`). Chunk 12.3 of plan 12, acceptance A2. The AI paper trader's decision log is replayed through the same engine as every rule and scored as one more entry of `results`. Paper simulation only: no order, no broker, no model call, no key.

```
python3 scripts/forward_sim.py --bars-dir data/forward --out results/forward/2026-12-04.json --ai-decisions <folder>
```

`<folder>` is a copy of `ai_trader/` from `paper-config`. The flag is passed by hand: the daily simulation on GitHub does not pass it (chunk 12.6, which waits on the owner).

### Without the flag

The file is byte for byte what it was: no `kind`, no `decisions`, no `ai_trader_note`. `tests/test_forward_sim.py` is unchanged and passes.

### The entry

With the flag, and a log that can be scored, `results` has one more entry, after every rule. Keys in this order:

| Key | Value |
|---|---|
| `kind` | `"ai_trader"`. Only this entry has a `kind`; a rule's entry gains no key. |
| `rule` | `null`. |
| `label` | `"AI trader"`. |
| `current` | `false`, always. The AI trader does not drive the paper account. |
| `total_return`, `max_drawdown`, `benchmark_return`, `benchmark_max_drawdown`, `beats_return`, `drawdown_ok`, `fills`, `refusals`, `curve` | As for a rule, worked out by the same code. |
| `stressed`, `fragile` | As for a rule ("Cost sweep in the forward file"): the log replayed a second time at twice the costs, against the benchmark at twice the costs. |
| `decisions` | The number of decision files replayed (`Replay.used`). A file left out is not counted. |

- Same run as a rule: a fresh `SimBroker(CAPITAL, limits, costs, ledger)` with `CAPITAL` $2,000, from `FORWARD_START` (2026-12-03) to the benchmark's last forward day, the `--limits` file and the `--costs` file. Every order goes through the governor inside the broker; one it refuses counts in `refusals`.
- The runner is `engine.backtest.run_multi` over the benchmark's bars first, then the bars of every other symbol a replayed file names, in alphabetical order. `Replay` is given the benchmark's forward dates as its sessions. So the curve has the benchmark curve's dates exactly, one point for each.
- The earliest possible fill is at the open of the second forward day. The targets for session D are answered at the close of the session before D and fill at D's open, and the first forward day has no close before it in the run. A decision file for the first forward day (2026-12-03) is never used.
- A day with no file holds. A file with `targets` `{}` sells everything. Before the first replayed file the account is cash, so the curve starts flat at 2000.
- `series` and `opens` take in each symbol the replay loads, like a rule's symbol. Most are there already: the writer only allows SPY, the rule in use and the candidates.
- The forward simulation does not apply the writer's allowed-symbols list again (`load_dir` is called without it). The candidates change over time, and a file written last month may name a symbol that is no longer one; refusing it would drop the whole log. A symbol needs bars, nothing more. A symbol in `governor.ALWAYS_BLOCKED` (empty since ADR-0061) is refused by `load_dir` whatever the list.

```json
{"kind": "ai_trader", "rule": null, "label": "AI trader", "current": false, "...": "...",
 "curve": [["2026-12-03", 2000.0], ["2026-12-04", 1998.6]],
 "stressed": {"cost_multiplier": 2, "total_return": -0.0014, "max_drawdown": 0.0014, "benchmark_return": -0.0004, "beats_return": false},
 "fragile": null,
 "decisions": 1}
```

### `ai_trader_note`

With the flag there is always a top-level `ai_trader_note`, just before `costs_used` (after `benchmark_curve`, or after `results` when there are no forward days). `baselines` is still the last key. The full key order with forward days: `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`, `ai_trader_note`, `costs_used`, `cost_model`, `opens`, `baselines`.

It is `null`, or one line of text.

A bad log never costs the rules their results. In each case below there is no AI entry, the note says why, every rule and baseline is scored as without the flag, every other byte of the file is what it is without the flag, and the exit is 0.

| Case | The note |
|---|---|
| The folder is not there | `decision log refused: dir: <folder> is not a folder` |
| The folder is empty | `no decision file in the folder` |
| `load_dir` refuses a file (a bad field, a late `written_at`, a blocked symbol, an entry that is not `YYYY-MM-DD.json`) | `decision log refused: <file>: <field>: <what>`, the `AITraderError`'s own message. One bad file drops the whole log: no file is skipped. |
| No forward days | `no forward days yet` |
| There are files, and none can be replayed (for example only one for the first forward day) | `no decision file can be replayed yet: ` and the list below |
| A symbol of a replayed file has no bars file that can be read | `<SYMBOL>: no bars file that can be read` |
| Its bars are not on exactly the benchmark's forward days | `<SYMBOL>: its forward dates are not the benchmark's` |
| Its bars were fetched with another adjustment than the benchmark's | `<SYMBOL>: its bars' adjustment is '<a>', the benchmark's is '<b>'`. The scorecard would refuse the whole file otherwise ("Price series"). |
| The run itself raises a `ValueError` or a `DataError` | `replay failed (<error>: <message>)` |

Symbols are checked before the run, and only those of replayed files: a file for a session after the last bar may name a symbol with no bars. Bars loaded for a log that is then not scored leave no key in `series` or `opens`.

With an entry, the note is `null` when every file was replayed. When some were left out (`Replay.unused`) the entry is still there and the note names each one: `2 decision files not replayed: 2026-12-03 (the first forward day, which has no close before it); 2026-12-18 (after the last forward day)`. So the note alone does not say whether there is an entry: look for the entry.

### On the command line

The first line still counts rules only (`3 rules scored`). With the flag, the AI trader's row is printed after the rules like a rule's, then `AI trader: scored` or `AI trader: not scored (<note>)`.

### What the scorecard does with it

- `load_forward` accepts the entry. It tells it from a rule by `"kind": "ai_trader"` and by nothing else (`is_ai`); an entry with any other `kind`, or none, is a rule. Its `rule` must be `null` and is not handed to `rule_key`. Its curve must have the benchmark curve's dates, like a rule's. A second AI entry is bad input.
- The answer of `load_forward` holds rules only. The AI trader's curve is not in it.
- It is never the rule in use: `_marked`, and so `rule_in_use`, the luck panel and the `baselines` section, pass it over even if it is marked `current`. No change is scored against it and no luck test is run on it.
- `series` need not list its symbols: the entry does not name them.
- `ai_trader_note` is read by the `ai_trader` section and by nothing else.
- Every other section of the scorecard (`schema`, `forward`, `totals`, `luck`, `changes`, `baselines`) is byte for byte the same with and without the entry, and with and without the note. `schema` stays `3`.
- The scorecard's own `ai_trader` section and the dashboard row came with chunk 12.5: see "AI trader in the scorecard".

### Not covered (AI trader in the forward file)

- Writing the decision file each day (chunk 12.4) and passing the flag in the daily simulation (chunk 12.6). Both wait on the owner.
- Whether `written_at` is true: it is the writer's own statement (`docs/specs/ai-trader.md`).
- A luck test on the AI trader. None is run.

### Tests (`tests/test_forward_ai_trader.py`)

Made-up bars, decision files and forward dicts; no network; nothing scored before 2026-12-03.

- A2, the entry: `test_a2_the_entry_is_the_last_result_with_a_rules_fields_and_a_decisions_count`, `test_a2_the_curve_has_the_benchmarks_dates_exactly`, `test_a2_same_capital_start_and_costs_as_a_rule` (all of the account in QQQ from the second forward day gives the rule "QQQ hold"'s own numbers, doubled-cost run included), `test_a2_the_governor_checks_its_orders_with_the_limits_file_as_for_a_rule`, `test_a2_a_missing_day_holds_and_an_empty_file_is_cash`, `test_a2_a_file_for_the_first_forward_day_is_never_used`, `test_a2_a_file_for_a_session_after_the_last_bar_is_left_out_and_named`, `test_a2_a_symbol_no_rule_holds_is_loaded_and_listed`, `test_a2_the_same_inputs_give_the_same_bytes`.
- Without the flag, and the rest of the file with it: `test_without_the_flag_there_is_no_ai_key_and_with_it_every_other_byte_is_the_same`; `tests/test_forward_sim.py` is unchanged.
- A bad log, one test for each row of the table: `test_a_folder_that_is_not_there_gives_no_entry_and_a_note`, `test_an_empty_folder_gives_no_entry_and_a_note`, `test_a_refused_file_gives_no_entry_and_a_note_naming_it`, `test_a_late_file_gives_no_entry_and_a_note`, `test_a_file_that_is_not_a_decision_gives_no_entry_and_a_note`, `test_the_blocked_symbol_is_refused_before_any_bar_is_read`, `test_a_symbol_with_no_bars_gives_no_entry_and_a_note`, `test_a_symbol_with_other_forward_days_gives_no_entry_and_leaves_no_trace`, `test_a_symbol_fetched_with_another_adjustment_gives_no_entry_and_a_note`, `test_only_a_file_for_the_first_forward_day_gives_no_entry`, `test_no_forward_days_gives_no_entry_and_a_note`. Each checks exit 0 and that the file without the note is the file a run without the flag writes. The last row (`replay failed`) has no test: the checks before the run leave no known way to reach it.
- The command line: `test_the_command_line_says_whether_the_ai_trader_was_scored`.
- Both scripts in a row: `test_forward_sim_then_the_scorecard_exit_0_and_the_scorecard_is_what_it_is_without_the_entry`.
- The scorecard: `test_every_section_is_byte_for_byte_the_same_with_and_without_the_entry` (since 12.5: every section but `ai_trader`), `test_the_rule_in_use_comes_from_rule_entries_only`, `test_load_forward_takes_the_entry_in_and_answers_rules_only`, `test_score_leaves_a_file_with_the_entry_alone`, `test_a_bad_ai_entry_is_refused_by_field_name`, `test_cli_a_bad_ai_entry_exits_two_and_writes_nothing`.

## AI trader in the scorecard

Code: `scripts/loop_scorecard.py`, function `ai_trader` (chunk 12.5 of plan 12, part of acceptance A3). It is the scorecard's last section, `ai_trader`, and it is always there. It answers: over the forward days, how has the AI paper trader done beside the benchmark, and is it in the forward file at all? Paper simulation only. The scorecard calls no model and reads no decision file: it reads the one forward file it is given.

### Tracked or not

The entry is looked for first, with `is_ai` over the forward file's `results` (`load_forward` has already checked it: `rule` null, the benchmark curve's dates, at most one). The note is read after that, because a note does not mean there is no entry ("AI trader in the forward file", `ai_trader_note`).

- **An entry: `tracked` is `true`.** The figures below come from the entry and the benchmark curve. `note` is the forward file's `ai_trader_note` when that is a line of text (it then names the decision files left out), else `null`.
- **No entry: `tracked` is `false`.** Every figure is `null`: `days`, `decisions`, `forward_return`, `benchmark_return`, `ahead`, `fills` and `refusals`. Never a zero and never `false`. `note` is the forward file's `ai_trader_note` when that is a line of text (why the log was not scored), else `not in the forward file`. That second note covers a file written without `--ai-decisions`, which is every file on `daily-sim` until chunk 12.6, and a note that is `null`, empty or not text.

### Fields

Keys in this order, all always present.

| Field | Meaning |
|---|---|
| `tracked` | `true` when the forward file's `results` holds the AI trader's entry, else `false`. |
| `label` | `"AI trader"`, tracked or not. The scorecard's own constant: the entry's `label` is not read. |
| `days` | The forward file's `days`: the forward days the entry's curve covers. |
| `decisions` | The entry's `decisions`: decision files replayed. |
| `forward_return` | The AI trader's return over the whole curve: its last point over its first, minus 1, rounded to 6 decimals, as `luck.forward_return`. The entry's `total_return` is not read. |
| `benchmark_return` | The benchmark's return over the same days, from `benchmark_curve` the same way. The entry's `benchmark_return` is not read. |
| `ahead` | `true` when `forward_return` is greater than `benchmark_return`, `false` when it is not (equal returns are `false`, as with `helped`), and `null` when the benchmark's `benchmark_series.dividends` is not `true` or a return is not known. |
| `fills`, `refusals` | The entry's own counts: orders filled, and orders the governor refused. |
| `note` | `null`, or one line: see above and below. |

- `ahead` follows `beat_benchmark`'s rule ("Price series"): against a benchmark without dividends, or of an unknown series, it is `null` whatever the two returns are, and `forward.benchmark_note` says why. The two returns are still given.
- `ahead` is not a beat. No luck test is run on the AI trader, the `luck` section is never about it, and the section's own text never uses the word. Anything shown to the owner says "ahead of SPY so far" or "behind SPY so far", and that it has had no luck test.
- With under two forward days a return needs two closes: both returns and `ahead` are `null` and `note` says `1 forward day: a return needs two closes`. (`forward_sim.py` writes no entry with no forward days.)
- A count the entry does not give as a whole number of 0 or more reads `null`, and `note` names it: `fills is not given as a count in the forward file`. The scorecard is not refused for it. A file `forward_sim.py` wrote always has all three.
- When more than one of these applies, `note` joins them with `; `, the forward file's note first.
- The section does not depend on the decision record, on the rule in use or on `--backtest`. It has no `too_few_days` of its own: `totals.too_few_days` is the same warning for the same days.

Tracked, five forward days, a benchmark with dividends:

```json
"ai_trader": {"tracked": true, "label": "AI trader", "days": 5, "decisions": 2, "forward_return": 3.5,
 "benchmark_return": 1.1, "ahead": true, "fills": 3, "refusals": 1, "note": null}
```

Not tracked:

```json
"ai_trader": {"tracked": false, "label": "AI trader", "days": null, "decisions": null, "forward_return": null,
 "benchmark_return": null, "ahead": null, "fills": null, "refusals": null, "note": "not in the forward file"}
```

### Schema and the other sections

`schema` stays `3`, by the rule in "Output": a section is added and no field that existed changed meaning. Plan 12 says "after `changes`" and "`schema` stays `2`"; both were written before chunks 15.4 and 16.1. The section sits after `baselines`, so it is the tail of the file and every earlier byte keeps its place. For the same inputs `schema`, `forward`, `totals`, `luck`, `changes` and `baselines` are byte for byte what they were, with or without the entry and the note. The command line prints no line for the section.

### On the dashboard

`.claude/skills/daily-loop/SKILL.md`, step 9: the AI trader is shown beside the rules, marked "AI trader". Tracked: its curve (the forward file's entry) on the forward chart with the rules, and a row in the forward table with the two returns, the decision files replayed, fills, refusals, and "ahead of SPY so far", "behind SPY so far" ("level" when the returns are equal) or "no lead is claimed" for a `null`. Not tracked: the row stays, with "not tracked" and `ai_trader.note` word for word, no curve, never a zero. The luck sentence is not applied to it: the page says it has had no luck test, and never calls it a beat. Steps 5 and 7 are unchanged: the day's log page does not carry the row.

### Not covered (AI trader in the scorecard)

- Writing the decision file each day (chunk 12.4) and passing `--ai-decisions` in the daily simulation (chunk 12.6). Until 12.6 the section reads not tracked on every scheduled day.
- A luck test on the AI trader, and whether it is ahead of the rule in use or of a baseline. Only its return and the benchmark's are compared.
- The entry's `stressed` and `fragile`: not read here.
- Risk: returns only, not drawdown.

### Tests (`tests/test_loop_scorecard.py`, `tests/test_forward_ai_trader.py`, `tests/test_daily_loop_skill.py`)

Made-up forward dicts and decision lines built in the test; no network, no model call, nothing dated in the holdout.

- Always there, and last: `test_a3_ai_section_is_always_there_and_is_the_last`.
- Tracked: `test_a3_ai_tracked_gives_the_figures_from_the_entry` (ahead, behind, and a tie that is not ahead); `test_a3_ai_returns_are_curve_ratios_never_total_return`; `test_a3_ai_the_section_does_not_depend_on_the_decision_record_or_the_rule_in_use`; `test_a3_ai_a_note_does_not_mean_no_entry`.
- Not tracked: `test_a3_ai_not_tracked_is_null_never_zero` (no note key, a note, a note that says nothing, no forward days).
- `ahead`: `test_a3_ai_ahead_is_null_unless_the_benchmark_has_dividends` (`all` and `dividend`; `raw`, `split`, unknown and a file from before the series fields).
- `test_a3_ai_one_forward_day_gives_no_return_and_says_why`; `test_a3_ai_a_count_the_entry_does_not_give_is_null_and_named`; `test_a3_ai_section_never_says_beat`.
- The other sections: `test_a3_ai_every_other_section_is_byte_for_byte_what_it_was` (the SHA-256 of the six sections, taken from the code before the chunk, for five records, each without the entry, with it, with it and a note, and with a note alone; the new section is the file's tail). `test_a3_ai_score_leaves_the_entry_alone_and_the_file_is_the_same_bytes_twice`.
- The section order pinned in `tests/test_loop_scorecard.py`, `tests/test_luck_panel.py` and `tests/test_forward_ai_trader.py` gained `ai_trader` and nothing else. In `tests/test_forward_ai_trader.py`, the two tests that compared whole scorecards now compare every section but `ai_trader`, and `test_forward_sim_then_the_scorecard_exit_0_and_the_scorecard_is_what_it_is_without_the_entry` checks the section against the entry `forward_sim.py` itself wrote.
- In `tests/test_daily_loop_skill.py`: `test_a3_dashboard_shows_the_ai_trader_on_the_forward_chart_and_in_the_forward_table`, `test_a3_dashboard_shows_the_note_when_the_ai_trader_is_not_tracked_never_a_zero`, `test_a3_dashboard_says_the_ai_trader_has_had_no_luck_test_and_never_calls_it_a_beat`, `test_a3_the_ai_traders_sentences_are_appended_and_the_step_writes_no_decision_file`. These check the skill's words, not what an agent then does.

## After-tax fields in the forward file

Code: `scripts/forward_sim.py` (`_run`, `_result`, `simulate`). Chunk 14.5 of plan 14, part of acceptance A3. The forward file says how much of each rule's gain was realised, so that a reader with a tax rate can work out an after-tax return. The simulation itself reads no tax rate and applies none.

### In each entry of `results`

Three keys, after `fragile`, in this order. They are the grid's field names (`docs/specs/grid.md`). Every key before them is byte for byte what it was for the same inputs.

| Key | Meaning |
|---|---|
| `realised_pnl` | Net realised P&L of the entry's base run, in dollars: `SimBroker.realised_pnl`, average cost, net of fees, summed over its sells. Negative for a net realised loss. `0.0` for a rule that never sold. |
| `start_equity` | The first point of the entry's curve, not rounded: its equity at the close of `forward_start`. $2,000 unless a fill is priced that day. |
| `end_equity` | The last point of the entry's curve, not rounded. `end_equity / start_equity - 1` is the entry's `total_return`. |

- They are from the base run only. `stressed` (the doubled run) has none of them, and neither has an entry of `baselines`.
- The AI trader's entry (`--ai-decisions`) has them too, as every key of a rule's entry: after `fragile` and before `decisions`.
- `curve` holds the same two equities rounded to cents; these are the numbers before rounding.

### At the top: `benchmark_result`

One key, just after `benchmark_curve`: an object with `realised_pnl`, `start_equity` and `end_equity`, in that order, of the benchmark's base run (SPY held, through the same engine). SPY held never sells, so its `realised_pnl` is `0.0`. With no forward days there is no benchmark run: `benchmark_result` is absent, as `benchmark_curve` is. `baselines` is still the last key.

The full key order with forward days: `forward_start`, `last_date`, `days`, `benchmark`, `benchmark_series`, `series`, `results`, `benchmark_curve`, `benchmark_result`, (`ai_trader_note` with `--ai-decisions`,) `costs_used`, `cost_model`, `opens`, `baselines`.

```json
{"rule": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 2}, "label": "QQQ weekly 2", "...": "...",
 "fragile": false, "realised_pnl": 41.87, "start_equity": 2000.0, "end_equity": 2063.12}
```

```json
"benchmark_result": {"realised_pnl": 0.0, "start_equity": 2000.0, "end_equity": 2011.4}
```

### Reading a file without these keys

A forward file from before this chunk has none of them. It is still a valid forward file. A reader treats the absence as "not known", never as zero realised gains. No file in `results/` or on `daily-sim` is rewritten; each file on `daily-sim` gets the keys when the simulation next writes it.

### Tests (`tests/test_tax.py`, `tests/test_forward_sim.py`, `tests/test_forward_ai_trader.py`)

Made-up bars; no network, and no bar is scored before 2026-12-03.

- `test_each_result_and_the_benchmark_get_the_three_fields`, `test_spy_held_never_sells_so_it_has_no_realised_gain_and_is_the_benchmark`, `test_a_rule_that_ends_out_of_the_market_has_realised_all_of_its_gain` (with no costs, a rule that holds nothing at the end has realised exactly end minus start), `test_no_forward_days_gives_no_benchmark_result`.
- Every earlier field unchanged: `test_the_three_fields_are_added_and_every_other_byte_is_what_it_was`. The key lists pinned in `tests/test_forward_sim.py` (`test_series_fields_are_added_and_nothing_else_changes` and the tests that use `OLD_KEYS + TAX_KEYS + COST_KEYS`, and the result keys in `test_the_sweep_adds_keys_and_every_field_that_existed_before_is_unchanged`) and in `tests/test_forward_ai_trader.py` (`RULE_KEYS`, `TOP_KEYS`) gained the new keys and nothing else.

## After tax in the scorecard

Code: `scripts/loop_scorecard.py` (`after_tax`, `--tax`), `engine/tax.py` (`load_rate`), `engine/metrics.py` (`after_tax_return`). Chunk 14.5 of plan 14, part of acceptance A3. Which rate is used where: `docs/specs/sim-broker.md`, "Which tax rate is used where". Reports only (ADR-0025): nothing here changes a rule, a trade or the gate, and it is not tax advice.

### With and without `--tax`

- Without `--tax`: no `after_tax` key, no tax file read, no line printed. The scorecard is byte for byte what it was, whether or not the forward file has the new fields.
- With `--tax <file>`: `after_tax` is the last section, after `ai_trader`. The seven sections before it are byte for byte what they are without the flag, and the written file is the old file with the new section before its closing brace.
- The path is always given. No code path reads `config/tax.yaml` by default. Passing `--tax config/tax.yaml` in the daily loop is chunk 14.6.
- `--tax` never makes a run fail: a missing or wrong tax file is a section with a null rate, exit 0. A bad forward file is exit 2 as before.

### The sum

For a rule's entry and for `benchmark_result`, with `rate` from the file:

```
return_before_tax = end_equity / start_equity - 1
return_after_tax  = (end_equity - rate * max(0, realised_pnl)) / start_equity - 1
```

Both by `engine.metrics.after_tax_return` (the first at a rate of 0), rounded to 6 decimals. Tax is charged on net realised gains only. Open positions are untaxed, so SPY held, which never sells, is the same before and after tax. A net realised loss gives no credit: the two returns are then equal. Example with a made-up rate of 0.25: $2,000 grew to $2,300 and $200 of the gain was realised; the tax is $50; before tax +15%, after tax (2,300 - 50) / 2,000 - 1 = +12.5%.

`return_before_tax` comes from the forward file's unrounded equities. The returns in `changes`, `baselines` and `ai_trader` come from curve points rounded to cents, so the same rule's whole-window return there can differ from `return_before_tax` in the last decimals.

### Fields

| Field | Meaning |
|---|---|
| `rate` | The rate read from the file, a fraction from 0 to 1, or `null` when there is no rate. |
| `reason` | `null` with a rate. With no rate, why, word for word from `engine.tax.load_rate`: the file is not there, cannot be read as YAML, is not a mapping, has no `short_term_tax_rate`, or the value is not a number or not from 0 to 1. The reason never repeats what the file holds. |
| `basis` | One fixed sentence saying what the tax is charged on (the rule above) and that it is reports only and not tax advice. |
| `benchmark` | `null` with no rate. Else `symbol` (the forward file's `benchmark`), `return_before_tax`, `return_after_tax` and `note`, from the forward file's `benchmark_result`. |
| `entries` | `[]` with no rate. Else one object for each rule of the forward file's `results`, in the file's order: `rule`, `label` (`paper_rules.label`), `current` (the forward file's mark, `true` or `false`), `return_before_tax`, `return_after_tax`, `note`. The AI trader's entry is no rule and has no line. |
| `note` (in `benchmark` and in an entry) | `null` when both returns are given. Else both are `null` and the note says why: the forward file has no `realised_pnl`, `start_equity` and `end_equity` there (a file from before this chunk); one of the three is not a usable number (not a finite number, `start_equity` not above 0, `end_equity` below 0); or there are under two forward days. Never an error, and never a zero for what is not known. |

With a made-up rate:

```json
"after_tax": {"rate": 0.25, "reason": null,
 "basis": "Tax at the rate on net realised gains only: open positions are untaxed and a net realised loss gives no credit (ADR-0025). Reports only; not tax advice.",
 "benchmark": {"symbol": "SPY", "return_before_tax": 0.05, "return_after_tax": 0.05, "note": null},
 "entries": [{"rule": {"symbol": "QQQ", "strategy": "buyhold"}, "label": "QQQ hold", "current": true,
              "return_before_tax": 0.15, "return_after_tax": 0.125, "note": null}]}
```

With no rate:

```json
"after_tax": {"rate": null, "reason": "there is no tax file",
 "basis": "Tax at the rate on net realised gains only: open positions are untaxed and a net realised loss gives no credit (ADR-0025). Reports only; not tax advice.",
 "benchmark": null, "entries": []}
```

### Where the rate appears

The rate is read from the file and written to the scorecard file, in `after_tax.rate`. The command line does not print it: its one line for the section is `loop_scorecard: after tax: a rate was read; 3 rules and the benchmark`, or `loop_scorecard: after tax: no rate (<reason>)`. No test or log prints a rate from `config/tax.yaml`, and it is never asked for or repeated in chat.

### Schema and the other sections

`schema` stays `3`, by the rule in "Output": a section is added and no field that existed changed meaning. Plan 14 says "`schema` stays 2"; that was written before chunk 16.1 raised it to 3.

### Not covered (after tax in the scorecard)

- Passing `--tax` in the daily loop and showing the line on the log page and the dashboard: chunk 14.6, which waits on the owner's file.
- The AI trader and the baselines after tax. The AI trader's entry of the forward file has the three fields; a baseline's has not.
- The doubled-cost run after tax.
- Tax as it is really owed: no long-term rate, no loss carry-forward, no wash sales, no tax year. One flat rate on the net realised gain of the whole forward window.
- No claim is made from the figures: the section has no "ahead" and no verdict, and it does not look at whether the benchmark's series counts dividends.

### Tests (`tests/test_tax.py`)

Made-up forward dicts, bars and rates; every rate is in the test or in a temporary file. No network, nothing dated in the holdout.

- A3's cases: `test_a3_a_rule_with_a_realised_gain_pays_tax_on_that_gain_only` (the hand sum above), `test_a3_a_rule_with_a_realised_loss_gets_no_credit`, `test_a3_spy_held_is_the_same_before_and_after_tax`, `test_a3_no_rate_gives_a_null_rate_the_reason_and_no_figures`, `test_cli_no_rate_gives_a_null_rate_with_a_reason_and_no_figures` (no file, the example file as it ships, a rate above 1), `test_cli_without_the_flag_is_byte_for_byte_what_it_was`, `test_a3_a_forward_file_from_before_the_fields_gives_null_figures_with_a_reason_not_an_error`.
- Also: `test_a3_a_rate_of_zero_changes_nothing_and_a_higher_rate_takes_more`, `test_a3_figures_come_from_the_three_fields_not_from_the_curve_or_total_return`, `test_a3_a_field_that_is_not_a_usable_number_gives_null_figures_and_says_so`, `test_a3_one_forward_day_gives_no_figures_never_a_zero`, `test_a3_the_ai_trader_is_no_rule_and_gets_no_line`, `test_a3_the_section_is_the_last_and_every_other_section_is_what_it_is_without_the_flag`, `test_a3_score_leaves_its_inputs_alone`.
- The command line: `test_cli_with_a_rate_writes_the_section_and_never_prints_the_rate`, `test_cli_a_bad_forward_file_with_the_flag_still_exits_two_and_writes_nothing`.
- The real writer's fields: `test_forward_sim_then_the_scorecard_with_a_made_up_rate`.

## Paper orders: sent or dry run

Plan 17, chunk 17.7, acceptance A7. The `paper-run` workflow (`.github/workflows/paper-run.yml`) sends orders on a scheduled run only when the repository variable `PAPER_RUN_ACTIVE` is `true`; with it unset, every scheduled run is a dry run and the paper ledger's only line is a `decision` line with `payload.dry_run` `true` and no order or fill. The owner sets the variable (it was set to `true` on 2026-12-06); the daily loop never sets it, never edits the workflow and cannot read the variable, so it reads the ledger.

What the day's page (`log/YYYY-MM-DD.md`) and the dashboard say, from the `paper-ledger` branch's `ledger.jsonl`:

- Each `decision` line from `scripts/daily_paper_run.py` has `payload.dry_run` (`true`: printed, nothing sent; `false` means the run was allowed to send, and the orders sent are the `order` records after it; a run that had no order to send writes `false` with `intended_orders` empty, and a run the repeat guard refused writes no `decision` at all, chunk 25.24), `payload.rules` (the label of the rule it was made under, `null` with no rules file), `payload.strategy` and `payload.symbol`. A line made under a rule other than the rule in use belongs to that rule.
- With no `fill` line, or every `decision` line since the last `fill` a dry run: the words `dry run: no paper orders are being sent`. No paper curve, no return and no equity are drawn from a dry run.
- Otherwise: the fills (date, symbol, side, quantity, price), each with the rule it belongs to.

The daily-loop skill's step 3 holds this reading, step 7 puts the line on the page and step 9 on the dashboard. Tests: `tests/test_daily_loop_skill.py` (`test_a7_*`), on the skill's text; no script changes.

## Trial registry

Code: `engine/trials.py` (plan spec 18, chunk 18.1, acceptance A1; ADR-0036). Every evaluation of a rule is one JSON line in an append-only file, `log/trials.jsonl`, beside `log/decisions.jsonl` on the `paper-config` branch. `engine/trials.py` is the only writer. It is given a file path; it reads no git, no network and no market data.

### The line

| Field | Meaning |
|---|---|
| `recorded` | The day the line was written, `YYYY-MM-DD`: the caller's date. `loop_decision.py` passes its `--date` (the loop's ET date) to every line it adds, so the machine's clock never decides it (25.6); `engine/generator.py` passes its day; a caller that passes none (`run_grid.py`, `forward_sim.py`, `run_backtest.py`) gets the machine's date. |
| `source` | `grid` (`scripts/run_grid.py` or a stored `results/grid-NNNN.json`), `backtest` (a stored `results/NNNN-*.json`), `forward` (an entry of a forward file's `results`) or `loop`. |
| `run` | The experiment number for a grid or a backtest; null for a forward evaluation. |
| `rule` | The rule as evaluated: a grid's whole `combo` (its cost dial and any limit dial included), a forward entry's `rule`, or null for the AI trader. |
| `key` | `distinct_key(rule)`: the rule as it trades, by `engine.loop_log.rule_key` for the paper keys plus `; k=v` for any other key, the cost dial left out. A rule outside the paper table (a crypto symbol, `rotate`) is keyed from its canonical form, so a `reason`, key order and number spelling do not change it (24.22). `AI trader` for null. `check` also accepts the key as written before 24.22 (`_legacy_key`), so an older file reads with the same N, distinct and effective counts; the counts use the stored key and never rewrite it, so an old crypto or rotate line keeps its legacy key and the same rule written later under the new key counts as a distinct 2 (an over-count, which is conservative; the live registry has no such lines). |
| `window` | `{start, end}` of the evaluation. |
| `returns` | The return series as `[date, return]` pairs (weekly for a grid run with `--trials`, daily for a forward entry), or null when none was kept (a stored result file keeps no curve). |
| `returns_sha256` | sha256 of `returns` as stored (compact JSON), or null. |
| `costs` | The costs used, or null. |
| `gate` | The gate numbers of the evaluation (return, the benchmark's, max drawdown, ratio, pass, `fragile`), or null. |

Fields are added, never renamed. A line is never deleted or rewritten, so a candidate dropped from `candidates.yaml` stays counted.

### One evaluation, one line

`identity(line)` is the source, the run, the whole rule in its canonical form (`canonical_rule`: `reason`, `set_on` and `set_by` left out, a whole-number float read as the int, a default spelled out such as trend 10 months, momentum 12 or weekly 40, a paper key the strategy does not read left out) and the window start; so `1` and `1.0`, key order and a default written out are one evaluation (24.22). `append` skips a line whose identity is already in the file, and refuses (whole batch, nothing written) a `grid`, `backtest` or `loop` line that it would write whose window ends after 2024-12-02 (`TrialsError`, field `window`); a `forward` line may end any day, and `read` never applies the check, so a stored file stays readable (24.23). `append` holds one writer at a time: it makes `<file>.lock` by exclusive create, reads and appends, then deletes it. A lock that already exists is never waited on, taken over or removed: `append` refuses with a `TrialsError` that names the lock file, what it holds (pid and time) and says it may be stale, and writes nothing; the owner deletes a stale lock (24.24). `loop_log.append` (the decision log) does not take this lock; that half is an open question. A trend backtest's result file records `months`, so `from_backtest` keys trend 6 and trend 10 apart. A forward test that grows by a day keeps its window start, so a rule is counted once per forward start however many days it is scored. A grid's combinations are counted once per experiment, each cost dial value on its own line.

### The three counts

`counts(lines)`:

- `n`: every line. This is the trial count N that a decision line's `attempt_count` carries (below) and that the evidence bar's Deflated Sharpe uses (ADR-0036).
- `distinct`: the number of `key`s. The cost dial does not make a new rule.
- `effective`: the distinct rules clustered by the correlation of their return series: each key's longest series; Pearson correlation on the dates two series share (under 20 shared dates, or no series, reads as 0); average linkage, merging while the average correlation between two clusters is at least `cut`, 0.7. A rule with no series is a cluster of its own. The stored result files keep no curves, so until grids are re-run with `--trials` their rules count one each. The cut is an engineering default (plan/AUDIT.md, `[needs-user-call]`).

On 2026-12-06 the stored result files give 153 lines and 38 distinct rules, the audit's 38.

### What feeds it

- `scripts/run_grid.py --trials <file>`: one line per combination, with its weekly return series (from the weekly curve, which is then left out of the result file, so the file is the same as without the flag). The registry is read before the run starts and appended before the result file is written (26.9, A23): a registry that cannot be read or appended (a corrupt line, a held lock) is exit 2 with no result file, and a result write that fails after the append leaves the lines, which the rerun skips by identity, so each combination is counted once.
- `scripts/run_backtest.py --trials <file>`: one line (source `backtest`, run the experiment id or null, the rule from `engine.trials.from_backtest`) for the run, appended before the result file is written (26.9, A24). The same append rule as the grid's: a failed append is exit 2 with no result file and no ledger, so the same `--out` works on the rerun. Without the flag no registry is touched and the output file is as before; the file is the same with the flag. The same rule and window start again is the same evaluation and adds 0.
- `scripts/forward_sim.py --trials <file>`: one line per entry of `results` not yet counted, the generated rules of `--generated` included (19.3). The forward file is the same with or without the flag. The daily simulation on GitHub Actions does not pass it; the loop counts the same entries itself (next point).
- `scripts/loop_generate.py --trials <file>`: one line (source `loop`, run `generator`) for every rule the generator scores, kept or not, with its weekly return series and its tuning-window numbers as `gate`. A rule scored again on the same window is the same evaluation and is not counted again ("Generated rules", below).
- `scripts/loop_decision.py --trials <file> [--results-dir results]`: before the decision line is written, every entry of the forward file it read and every stored result file in `--results-dir` (default `results/` of the checkout) is added, skipping those already counted. The decision line's `attempt_count` is then the registry's `n` (`engine.loop_log.trial_counts`), never below the last line's; `--new-rules-tried` and `--first-count` are not read, and the output says so. Exit 2 writes neither file. Without `--trials` the count is worked out as in "Writing a line" and `--new-rules-tried` is required.

### Tests (`tests/test_trials.py`)

Made-up series and bars only. One rule written two ways is one evaluation; a crypto or rotate rule has one key whatever its `reason`, order or spelling; a file with pre-24.22 keys reads with the same counts. A line's fields and hash; each bad field refused by name; the key ignores order, spelling and the cost dial and keeps `out`; append-only, a grown forward test not counted twice, a pruned candidate stays counted (A1), a new candidate adds one; a corrupt line named by number; `n`, `distinct` and `effective` with and without series; correlation needs shared dates; the stored files of `results/` give 41 distinct rules (the audit's 38 plus the three volatility targets of experiments 0026 and 0027); `run_grid.py --trials` adds one line per combination and leaves the result file as it was, and a registry that cannot be appended leaves no result file (26.9); `run_backtest.py --trials` adds one line for the run and none without the flag; `forward_sim.py --trials` adds its entries once; `loop_decision.py --trials` takes the count from the registry, counts the stored result files, never goes below the last line and writes nothing on a refused line.

## Overfitting in the scorecard

Code: `engine/overfit.py`, `scripts/loop_scorecard.py --trials` (plan spec 18, chunk 18.2, acceptance A2).

`engine/overfit.py` holds the Deflated Sharpe Ratio (Bailey and López de Prado 2014), the Probabilistic Sharpe Ratio it rests on, the expected best Sharpe of N trials and CSCV with its PBO (Bailey, Borwein, López de Prado and Zhu 2015). They moved from `scripts/analyze_checkin.py`, which now imports them, with the same formulas: check-in 2's DSR 0.90 at N=143 and 0.96 at N=29 come back from the inputs stored in `results/analysis-checkin2.json`, and a pinned run of the pre-move CSCV gives the same answer. Pure functions on lists of returns: no file, no network. `dsr_of(returns, trial_returns, n)` and `pbo_of(matrix)` give null when there is too little to work with (under 3 returns, under 2 trials, no spread; for PBO under 4 blocks of 5 days; 16 blocks are used when there are 80 days, else 8, else 4).

With `--trials <file>` the scorecard reads the registry (never writes it), counts today's forward entries as if added, and adds an `overfit` section before `after_tax`:

| Field | Meaning |
|---|---|
| `n`, `distinct`, `effective`, `cut` | The registry's counts ("Trial registry"). |
| `forward_days` | The forward file's `days`. |
| `rules` | One entry per rule of the forward file, in its order (the AI trader is no rule): `rule`, `label`, `current` (true for the rule in use as the luck panel and the baselines have it, `rule_in_use`: on a change day the new rule, not the forward file's mark), `sharpe_ann` (daily Sharpe times the square root of 252), `dsr_at_n` and `dsr_at_n_effective`. The spread of Sharpes behind the bar is that of the forward file's rules over the same days. |
| `pbo`, `pbo_le_median`, `pbo_blocks`, `pbo_note` | The PBO of picking the best of the forward file's rules, and the blocks used; null with a note when it cannot be worked out. When every rule ties out of sample in every split (alike rules), `engine.overfit.pbo_of` gives `pbo` null with the note "rules alike: not known", never 0.0; partial ties keep today's numbers. The command-line overfit line names the rule in use.  `pbo` is the share of splits where the best rule's out-of-sample logit is strictly below 0, which is the paper's figure as the code reads it; `pbo_le_median` is the share at or below 0, shown beside it (information only, and `pbo` keeps its value). With an odd number of rules the best rule can land exactly on the middle of the field, so the two differ (3 rules on a seeded null series: 0.67 and 1.00); with an even number they are equal. `pbo_note` then says so in one sentence. Neither is in the evidence bar. |
| `note` | Under 20 forward days: every figure is null and this says why. Otherwise null. |

Each change record gains `overfit`: the new rule's `dsr_at_n` and `dsr_at_n_effective`, `n`, `effective` and `pbo`. The DSR is reported as a range, at N (strict) and at effective N (lenient). It is information; the evidence bar in `scripts/loop_decision.py` is the gate (ADR-0036). Without `--trials` the scorecard is byte for byte what it was.

### Tests (`tests/test_overfit.py`)

Check-in 2's DSR numbers from its stored inputs and its PBO; the pinned pre-move CSCV and DSR; `analyze_checkin.py` uses the engine's functions; `dsr_of` falls with more trials and is null with too little; `pbo_of` picks its blocks by length; the scorecard's section and the change record's figures match the engine's; null under 20 days; without the flag no section; the command line reads the registry and leaves it alone.

## Evidence bar

Code: `scripts/loop_decision.py` (`evidence`), `engine/loop_log.py` (the `evidence` field). Plan spec 18, chunk 18.7, acceptance A7; ADR-0036.

A `changed` line is written only past the bar. The script checks six limbs; the numbers are the ADR's:

| Limb | Passes when |
|---|---|
| `challenger_sessions` | The challenger (`--after`) has a curve of at least 60 forward sessions in the forward file. |
| `dwell` | The rule in force has been in place at least 20 sessions: forward sessions (the benchmark curve's dates) after the day of the last `changed` line, or every forward session when there is none. |
| `change_budget` | At most 1 change in the last 20 sessions, this one included. |
| `deflated_sharpe` | The challenger's Deflated Sharpe (`engine.overfit.dsr_of` on its daily returns, the Sharpes of the forward file's rules spreading the bar) is at least 0.95 at the trial registry's N. The note gives it at effective N too. Needs `--trials`. |
| `beats_shadow` | Its return is above the forward file's `shadow` (the never-change rule, chunk 18.8) over the sessions both have. |
| `not_fragile` | Its `fragile` mark in the forward file is not true. The doubled-cost run uses `engine.broker.scale_costs`, which scales the crypto section too (chunk 14.4). |

A limb that cannot be judged fails: no forward file, no curve for the challenger, no `--trials`, no shadow, no `fragile` key. "Not known" is never a pass.

**A stale forward file cannot carry a change** (D41, P1-D). When the forward file's `last_date` is earlier than the last US session before `--date` (`engine.loop_log.last_session_before`: weekends and market holidays are skipped), or has none, every limb reads `forward file is stale: last_date <d> is before <s>, the last US session before <day>`, fails, and its value is null, so the bar refuses (exit 2, nothing written, as for any refusal). No limb's number moves: what cannot be judged fails, as the bar already says. A `kept` line is still written, and the script's second stdout line is `loop_decision: forward file is stale: ...` naming the date. The same change judged on the day's own file (its `last_date` on or after that session) gives the answer it always did.

Three answers are pinned as they are today (25.7, D54), each by a test that names the owner question that would flip it:

- Limb 1 counts curve dates, not returns: 60 dates (59 returns) pass (P1-K; plan/25 Q-count).
- A rule added to the candidates is scored from the file's `forward_start`, so one first scored today already holds all its sessions and meets limb 1 at once (P1-B; Q-count).
- A `fragile` of null (key present, value null) passes limb 6; only a missing key fails (P1-F; plan/25 question 8). The line above is therefore not yet true of a null.

Limb 1's note names the date the challenger was first scored (the earliest `recorded` of its `forward` lines in the registry, with today's lines counted as written; `first scored: not known` when it has none) and its count of forward returns, so each day's line shows the gap between the curve and the scoring.

- A refused change is exit 2. stderr reads `loop_decision: evidence bar refused the change (ADR-0036); nothing written.` and names each failing limb with its value and bar. Neither the decision line nor the registry is written. The loop then restores the rule in use and logs a kept line.
- `--owner-override` is the owner's flag; the daily-loop skill never passes it. With it a refused change is logged, and the line's `evidence.owner_override` is true.
- Every `changed` line the script writes carries `evidence`: `passed`, `owner_override` and `limbs` (each `ok`, `value`, `bar`, `note`). `loop_log.check` refuses `evidence` on a `kept` line and a line whose bar failed without the override. Lines written before 18.7 have no `evidence` and stay valid.
- A `kept` line is never checked against the bar.

### Tests (`tests/test_evidence_bar.py`)

Made-up forward files. A strong challenger passes every limb; each limb fails on its own (59 sessions, 19 sessions of dwell, a second change in 20 sessions, no edge, a better shadow, no shadow, fragile, no fragile mark, no curve, no forward file, no registry); more trials lower the DSR; the command line refuses with exit 2 and writes neither file, logs a passed change with its evidence and the registry's count, logs a refused change with the override and says so; a kept day carries no evidence; `loop_log.check` refuses evidence on a kept line or a failed bar without the override; the thresholds are the ADR's. Pins of today's answers: a rule first scored on session 59 meets limb 1 at once, 60 curve dates meet it, a null `fragile` passes limb 6; limb 1's note names the first scored date and the returns. A stale forward file refuses a change on every limb and a future `--date` is exit 2 (25.12, `tests/test_evidence_bar.py` and `tests/test_loop_decision.py`).

### The simulation harness (`scripts/bar_sim.py`, `tests/test_bar_sim.py`)

Plan spec 25, chunk 25.4 (D50). It measures the bar as coded and changes nothing: no limb, no threshold, no rule, no ADR-0036 number.

- A seeded generator of synthetic forward curves: Gaussian daily returns at 15% yearly volatility, every pair of rules correlated through one common factor, equity from $2,000 rounded to cents. One stream per cell name from the seed 20261208, drawn 250 paths at a time. Synthetic only: no file under `data/`, no network, nothing from the holdout.
- `vec_pass`, a numpy copy of `evidence` for the first change (no change logged, the never-change shadow is the rule in force, no fragile mark). It gives the pass of every (path, candidate, session) point at once. A session is a curve point: session t means t curve points and t - 1 daily returns. The loop changes on session t when any candidate passes on it. The copy reads the bar's numbers from `loop_decision`, never its own.
- `real_evidence` runs the real function on the same curves. `tests/test_bar_sim.py` shows the copy equal to it at every (path, candidate, session) point of seeded cases (no edge and edge, K of 1 and 5, N of K + 1 and 168), with 0 disagreements and the same first-pass session on each path. An edit to the bar's logic breaks that test, so the copy cannot drift silently. The copy reads the bar's numbers from the real module, so an edit to a number does not break it; the bounds test (A9) and the recorded-run test catch that.
- Chunk 25.5 holds today's rates inside stated bounds (D51 to D53, `tests/test_bar_sim.py`). The cells (Gaussian returns at 15% yearly volatility, seed 20261208): no edge (every rule at Sharpe 0.7; K of 1 at correlation 0.5, K of 5 at 0.9), an edge (1.0 against 0.7), a worse rule (0.5 against 0.7), N of K + 1 and 168, daily looks to 60, 250 and 500 sessions. A bound is the recorded 20,000-path rate plus or minus the 99.9% binomial band at the 1,500 CI paths, at most 4 points each side: descriptive, not a target, since a target for luck or power would decide how hard the bar is, which is the owner's (ADR-0036). The copy with the 0.95 bar read as 0.90 lands outside the bounds at 250 and 500 sessions in every cell. The record is `docs/experiments/analysis-bar-sim-2026-12-09.md` and `results/analysis-bar-sim-2026-12-09/` (a folder, so `engine.trials.from_results_dir` does not count it into N).
- The process mode (plan spec 27, chunk 27.1, D95; finding BD-J) runs the bar as coded session after session over a whole path, past the first change. Its readings of the loop, not rules: each session every rule in the file other than the rule in force is a challenger; at most one change a session, to the passing challenger with the largest limb 4 value (the daily-loop skill names no other way to pick); the replaced rule rejoins as a challenger; limb 5 stays against the day-one shadow, so the day-one rule is never taken back; limbs 2 and 3 count from the last change, dated its session's last curve date; N is K + 1, 168, or the number of rules in the file as a registry grows by one every 20 sessions up to 60, late rules back-filled from the forward start (P1-B). `proc_static` works out limbs 1, 4, 5 and 6 once for every (path, rule, session), since none hangs on the rule in force; `run_process` reads limbs 2 and 3 from the changes so far. `tests/test_bar_sim.py` drives the real `evidence()` the same way, its decision log growing, and shows the copy's six limbs equal to the real ones, ok and value, at every (path, session, challenger) point of seeded cases after a first and a second change, with the same changes on the same sessions; a replaced rule passes again in them. At the CI seed it holds the mean changes per path and the share of paths with two or more changes (any change, in the growing cell) by 500 sessions inside bounds (the recorded rate plus or minus the 99.9% band at 1,500 paths, the share's at most 4 points), cell by cell: no edge, K of 5 at correlation 0.5 and 0.9, N of K + 1 and 168, and the growing registry at 0.9. The copy with the bar read as 0.90 lands outside them in every cell on both measures. `python3 scripts/bar_sim.py --run process` writes `results/analysis-bar-sim-<date>/process/`; the record is `docs/experiments/analysis-bar-sim-process-2026-12-09.md`. It measures and pins; the bar is unchanged, and a change to it is the owner's (Q-bar).
- SIM-F, a redundancy and no code change: `dwell` (20 forward sessions since the last change) and `change_budget` (at most 1 change in the last 20 sessions, this one included) flip on the same session, 20 whole sessions after a change's day, so one of them adds nothing. ADR-0036 lists them as two limbs and both stay. The test pins it.
- Through the real function, two pins that pass on today's bar by design: limb 4 reads the rule in force only as one Sharpe in the spread (its returns scaled, same Sharpe: same value; another Sharpe: another value; no term compares the challenger's return with the rule in force's, SIM-C), and a near-clone (+1e-9 a day) passes on a seeded lucky path while an identical copy never does (SIM-E).

## Never-change shadow

Code: `scripts/forward_sim.py` (`SHADOW_RULE`, `score_shadow`), `scripts/loop_scorecard.py` (`shadow_section`). Plan spec 18, chunk 18.8, acceptance A8; ADR-0036 limb 5.

### In the forward file

A top-level `shadow`, the last key. Its rule is `SHADOW_RULE`, QQQ hold + vol target 15%: the rule in force on the loop's day one (the first line of `log/decisions.jsonl` on `paper-config`, 2026-12-05, and the fallback `config/paper_rules.yaml`), carried forward without change. It is fixed in code; no file, flag or candidate list moves it.

| Field | Meaning |
|---|---|
| `rule`, `label`, `since` | The shadow's rule, its label and `"2026-12-05"`. |
| `status` | `ran`, or `no bars` with `reason` (no forward days yet, or its symbol's bars missing, unreadable or on other forward dates than the benchmark's). |
| `total_return`, `max_drawdown`, `fills`, `refusals`, `curve` | With `ran`: scored from 2026-12-03 like a candidate, at the base costs, on the benchmark's dates. |

Every other field of the forward file is byte for byte what it was. `opens` is computed before the shadow is read, so its bars do not add to it. A shadow that cannot be scored never stops the rules.

### In the scorecard

When the forward file has `shadow`, a `shadow` section after `ai_trader`: `rule`, `label`, `since`, `tracked`, `forward_return` (the shadow over the forward days), `rule_in_use` and `rule_in_use_return` (the luck panel's rule), `ahead` (true when the rule in use's return is the greater, null when either is not known), `note`, and `changes`: for each `changed` line, `new_rule_return` and `shadow_return` from the close of its day and `beat_shadow`. A shadow curve on other dates than the benchmark's is bad input (exit 2). A forward file without `shadow` gives no section.

The evidence bar (above) reads the same `shadow` curve for its `beats_shadow` limb.

### Tests (`tests/test_shadow.py`, and the key lists in `tests/test_forward_sim.py`, `tests/test_forward_ai_trader.py`, `tests/test_tax.py`)

Made-up bars. The shadow rule is the day-one rule; it is written last whatever the candidates, on the benchmark's dates, and equals the same rule's candidate curve; every other field is the same without it; no bars and no forward days say why; the scorecard compares the rule in use and each change with it; a file without it scores as before; a curve on other dates is refused.

## Regime tags and the loss post-mortem

Code: `engine/regime.py`, `scripts/loop_postmortem.py`. Plan spec 18, chunk 18.12, acceptance A12.

```
python3 scripts/loop_postmortem.py --forward <tmp>/forward.json --out <pc>/log/postmortem.json
```

The daily loop runs it at step 5. It reads the last run's file at `--out` first, then overwrites it, so each run reads what the one before wrote. The file lives in `log/` on `paper-config` and is committed with the day's page.

- **Regime tag**, price-only, one per forward day, from the benchmark's curve alone (no news, ADR-0012): trend `up` when the close is at or above the mean of the last 20 closes, else `down`; volatility `volatile` when the annualised spread of the last 20 daily returns is at least 20%, else `calm`. The tag is `<trend>-<volatility>`, or `unknown` before 21 forward days.
- **Worst days**: the 5 lowest daily returns of the rule in use (the forward file's one `current` rule), worst first, each with the benchmark's return that day and the tag of the close before it, the regime the day began in (a day's own fall can change its own tag; chunk 24.14).
- **Episodes**: each drawdown of the rule in use of at least 1%: `peak` (the last day at the high), `trough`, `recovered` (the first day back at the high, or null), `depth`, `sessions_down` and the tag of the close before the trough day (the regime it began in; chunk 24.14).
- **`since_last`**: against the last file: its date, the worst days that are new, how many episodes are new (by peak), the deepest episode now and before, and `deeper`. With no last file every worst day and episode counts as new.
  The last file counts only when its `rule` has the same `rule_key` as the rule in use and its `date` is not after the forward file's `last_date`; otherwise it is read as no last file. A same-day rerun (equal dates) keeps the earlier `since_last` unchanged (chunk 25.13).

Exit 0: written, one line on stdout. Exit 2: the forward file cannot be read, it marks no single rule in use, the rule's curve is not on the benchmark's dates, or the last file is not a JSON object, or the forward file's `last_date` is older than the last file's `date`; a message on stderr and nothing written (the last file is left as it was). Information only: it changes no rule and no cost.

### Tests (`tests/test_postmortem.py`)

Made-up curves. Tags unknown early, then trend and volatility; worst days with the benchmark and the tag; episodes from peak to trough to recovery, none under 1%; the script writes the file and the next run reads it and reports the new, deeper loss; a last file for another rule is not compared; a same-day rerun keeps the earlier `since_last`; an older forward file is exit 2 and the stored file is unchanged; bad input is exit 2 and writes nothing; the skill runs it before deciding, says it reads the last file and commits it.

## Generated rules

Code: `engine/generator.py` (pure: no file, no git, no network), `scripts/loop_generate.py`. Plan spec 19, chunk 19.1, acceptance A3 and A4, part of A1 and A2.

```
python3 scripts/loop_generate.py --rules <pc>/paper_rules.yaml --candidates config/candidates.yaml \
    --generated <pc>/generated.yaml --archive <pc>/generated-archive.yaml --log <pc>/log/generated.jsonl \
    --trials <pc>/log/trials.jsonl --date 2026-12-07
```

The generator proposes parameter neighbours of the rule in force (the leader, `--rules`) and, since chunk 19.2, regime-tag signals on its symbol. It never writes `config/` and never edits the candidates file or the rules file; its files live on `paper-config` beside the loop's other files.

### Neighbours

One dial of the leader is stepped; the strategy type never changes. Every neighbour passes `engine.paper_rules.check`.

| Dial | Steps |
|---|---|
| `months` (trend, tsmom) | -3, -1, +1, +3, within 1-24; a missing `months` steps from the type's default (10, 12) |
| `weeks` (trend_weekly) | -13, -4, +4, +13, within 1-104; default 40 |
| `vol_target` | on: off, and 0.05 down and up (kept above 0, at most 2); off: on at 0.15 |
| `symbol` | the other of SPY and QQQ; any other symbol has no swap |
| `regimes` (regime) | each of the four tags added or taken away, never leaving none or all four |

### Regime-tag signals (19.2)

Beside the neighbours, the generator proposes rules of the `regime` type (`docs/specs/strategies.md`, "Regime filter") on the leader's symbol, without a vol target, one for each set of `engine.generator.REGIME_SETS`: `{up-calm}`, `{up-calm, up-volatile}` (trend up), `{up-calm, down-calm}` (calm) and `{up-calm, up-volatile, down-calm}` (all but down-volatile). The tag is the symbol's own price-only regime (`engine/regime.py`), a day's position from closes up to the day before. Neighbours and regime signals are one pool (`engine.generator.proposals`): deduped, scored and ranked together, so the cap of 3 a day counts both kinds together.

A proposal whose key (`engine.trials.distinct_key`: key order, defaults and number spellings make no difference) is the leader's or is in the candidates file, the generated file or the archive file is dropped. A missing generated or archive file is empty. An archive entry is the rule's keys with the archive's fields beside it ("Archived generated rules", below; `engine.archive.rule_of`): its trading keys are read, and any other shape is bad input.

### Scoring and ranking

Each remaining proposal is run through `engine.backtest.run` and `engine.broker.SimBroker` with `config/limits.yaml` and `config/costs.yaml` (the repo's cost model), $2,000 at the start, cash earning the T-bill rate of `--cash-rate` (default `data/long/rf_daily.csv`). Bars: `--csv SYMBOL=PATH`, defaults SPY = `data/long/sp500_price_daily.csv` and QQQ = `data/long/nasdaq100_daily.csv` (price only), read through `engine.data.load_tuning_bars`. The window is one window for the whole run (27.2, D96): it runs from the later of `--start` (default 1990-01-02) and the latest first bar among the symbols of the proposals, to the earliest last bar of those symbols (and never past 2024-12-02, the bars being clamped). Every kept rule, every log line and every registry line of the run carries that window, and the run prints `common window <first>..<last> for <symbols>`. With one symbol the window is as before: `--start` (or its first bar) to its last bar. With the default files a run holding both symbols is scored on the SPY file's span (to 2015-12-31), so QQQ rules lose the later years; point `--csv` at files that cover the same years to change that. Warm-up is not added: a long look-back rule sits in cash at the start of the window.

A run refuses, with exit 2, a message on stderr and nothing written (27.3): no `--trials` (the registry is required, so N counts every try, D98); a `--generated`, `--log` or `--trials` that is the same file as `--rules`, `--candidates` or `--archive` in any spelling (resolved path, a link, or one inode, D98); and a common window under 252 sessions (`engine.generator.PERIODS`, one year), `--start` on the last tuning bar included (D97), counted on the shortest of the feeds before anything is scored, so no registry line is written.

The ranking metric is the Sharpe ratio of the daily returns of the net-of-cost equity curve, annualised by the square root of 252, no risk-free rate taken off. The Sharpe ratio it ranks by is the one `docs/specs/backtest-metrics.md` defines ("Sharpe ratio"). Highest first; a rule with no spread is last; ties go to the higher total return, then to the key.

### The holdout (A3)

`engine.generator.check_bars` raises `HoldoutError` for any bar dated after 2024-12-02 (in the ADR-0039 holdout, 2024-12-03 to 2026-12-02, or later), and `score` calls it before it runs. The loader clamps first; the check is the second lock. A `--start` after 2024-12-02 is bad input.

### The cap (A4)

At most 3 rules a calendar day (`engine.generator.DAILY_CAP`, the owner's, 2026-12-07), counted from the generator's log by `date`. A second run the same day keeps only the remainder; with none left it scores nothing.

### `generated.yaml`

A YAML list in the shape of `config/candidates.yaml`: one flow mapping a line, trading keys only (`symbol`, `strategy`, `months`, `weeks`, `regimes`, `vol_target`; `regimes` as a sorted flow list, for example `regimes: [up-calm, up-volatile]`). The script appends; an existing entry is never rewritten. A new file starts with a three-line comment.

### `log/generated.jsonl`

One JSON line per kept rule, oldest first, dates in order:

| Field | Meaning |
|---|---|
| `date` | The loop day (`--date`). |
| `rule` | The rule, trading keys only. |
| `key` | `engine.trials.distinct_key(rule)`. |
| `leader` | The key of the rule in force it was stepped from. |
| `window` | `{start, end}` it was scored on; `end` is on or before 2024-12-02. |
| `sharpe`, `total_return`, `max_drawdown` | Its numbers on that window. |

### Exit codes and writing

- **0**: at least one rule kept: an entry in `generated.yaml` and a line in the log for each, one stdout line each.
- **10**: nothing kept and nothing written: the cap is reached, or every proposal is already known.
- **2**: bad input (a bad date, an output path under `config/`, two outputs the same file, a corrupt log, registry, rules, candidates, generated or archive file, a symbol with no bars, a bar after 2024-12-02) or a failed run; a message on stderr, nothing written.

The registry is written first (`engine.trials.append`, the only writer): every rule scored is an evaluation, kept or not. Then `generated.yaml` and the log, both or neither: if the log cannot be written the generated file is put back as it was (or removed if the run made it). A failure there is exit 2 with the registry lines kept.

### Not covered

- The archive is written by chunk 19.4.

### Scored forward and counted (19.3)

`scripts/forward_sim.py --generated <file>` reads `generated.yaml` (a missing or empty file is an empty list). Each entry is checked by `engine.paper_rules.check`, as a candidate is, and scored the same way after the candidates (before the AI trader's entry). An entry that trades as the rule in force or a candidate (`engine.loop_log.rule_key`) is scored once, as that entry. A generated entry of `results` has every key a candidate's has and then `"generated": true`, last; no other entry has the key, so without the flag the forward file is byte for byte what it was. The daily simulation copies `generated.yaml` from `paper-config` to `config/generated.yaml` in the CI checkout (nothing when the branch or the file is missing), fetches its symbols with the candidates', and passes `--generated config/generated.yaml`.

Every scored generated entry is an entry of `results`, so `scripts/loop_decision.py --trials` and `scripts/loop_scorecard.py --trials` add it to the registry as a `forward` line like any other (A2), and the day's N counts it. The loop runs `scripts/loop_generate.py` as the last sub-point of step 5 of `.claude/skills/daily-loop/SKILL.md` and commits `generated.yaml` and `log/generated.jsonl` in step 7. A generated rule becomes the rule in force only as `--after` of `scripts/loop_decision.py`, through the same evidence bar (ADR-0036): the challenger is found by `rule_key` in the forward file's `results`, and the `generated` mark changes no limb.

Tests: `tests/test_forward_generated.py` (scored and marked; missing, empty or comment-only file changes nothing; scored once when it trades as a candidate or the rule in force; a bad entry refused; scored from the forward start only and a holdout-dated point refused; a registry line each, counted once; the decision line's N includes them; the evidence bar the same with or without the mark; A1 end to end: the generator writes a new rule beside untouched owner files and the next simulation scores and counts it), `tests/test_cloud_loop_workflows.py`, `tests/test_daily_loop_skill.py`.

### Tests (`tests/test_generator.py`, `tests/test_loop_generate.py`)

Made-up bars only. Neighbours of each strategy type inside the allowed values; regime signals on the leader's symbol beside them, keyed whatever the order of `regimes`, in one pool under the shared cap (a regime signal is kept when it ranks first, and the day still adds at most 3); dedupe whatever the spelling; the cap and a same-day re-run; ranking; a scored rule is a registry line, a re-score not counted twice; the files written, appended, both or neither; every bad input exit 2 with nothing written; A3: a holdout bar raises (in the engine and through the script with a loader that forgot to clamp), and the window and returns end on or before 2024-12-02; no git or network import.

## Archived generated rules

Code: `engine/archive.py` (pure: no file, no git, no network), `scripts/loop_archive.py`. Plan spec 19, chunk 19.4, acceptance A5.

```
python3 scripts/loop_archive.py --forward <tmp>/forward.json --rules <pc>/paper_rules.yaml     --generated <pc>/generated.yaml --archive <pc>/generated-archive.yaml     --decisions <pc>/log/decisions.jsonl --date 2026-12-07 [--min-sessions 40]
python3 scripts/loop_archive.py --archive <pc>/generated-archive.yaml --floor-only
```

### When a rule is archived

A generated entry is archived when its result in the forward file (found by `engine.loop_log.rule_key`) has at least `--min-sessions` forward sessions (the dates of its curve), its curve is on the same dates as the rule in force's, and its `total_return` is strictly below the rule in force's. Kept, and never archived: fewer sessions; no result; other dates; a null or non-number return on either side (not known is not underperforming); level or ahead; the rule in force (`--rules`); the old or new rule of any `changed` line of `--decisions` (a missing file has none).

`engine.archive.MIN_SESSIONS` = 40 forward sessions (about two months of trading days). The owner confirmed 40 on 2026-12-07 (plan/19 A5: "long enough"). The flag `--min-sessions` overrides it for one run; the daily loop never passes it.

### Move, never delete

The entry leaves `generated.yaml` (its one line is taken out; comments and the other lines stay byte for byte), so the daily simulation stops scoring it from its next run. The archive gains it as new entries after the old ones. Both files are written whole, each through a temporary file and a rename (27.7, D103), never appended: a failed or partial write leaves the archive byte for byte as it was, the message says both files are unchanged, and the next run reads it. Both files are written or neither: the archive first, then `generated.yaml`; if that fails the archive is put back. A generated rule whose key is already in the archive (a run that failed between the two writes) is taken out of `generated.yaml` with no second archive entry, and the output says it was already archived (D104); a generated entry with a key that is not a trading key (such as `set_on`) is exit 2 naming the key. The trial registry is never read or written: the rule's registry lines stay counted (ADR-0036). `scripts/loop_generate.py` reads the archive and never proposes an archived rule again.

### `generated-archive.yaml`

A YAML list, append-only: an entry is never rewritten or removed. A new file starts with a three-line comment. Each entry is one block mapping: the rule's trading keys (`symbol`, `strategy`, `months`, `weeks`, `regimes`, `vol_target`), then:

| Field | Meaning |
|---|---|
| `archived_on` | The loop day (`--date`), a quoted `YYYY-MM-DD` string. |
| `reason` | One line with the numbers: sessions, its return and the rule in force's. |
| `sessions` | Forward sessions judged on. |
| `return` | Its forward `total_return` over them. |
| `rule_in_force_return` | The rule in force's over the same sessions. |

Any other key is bad input, to this script and to `loop_generate.py`.

### The floor

`engine.archive.floor(entries)` is the archive's best `return` with its rule and label (ties to the earlier entry), or null with no entry. The script prints it as its last line on exit 0 and 10, and alone with `--floor-only`: `floor: best archived rule <label> <return>` or `no archived rules yet`, never a zero. The dashboard (step 9 of the daily-loop skill) shows it beside the candidates.

### Exit codes

0: at least one rule archived, both files written, one stdout line each. 10: nothing to archive, nothing written, one line per generated entry saying why it stays. 2: bad input (a flag or file named on stderr) or a failed write; nothing written. The script never writes under `config/`.

### Tests (`tests/test_loop_archive.py`)

Made-up forward files. Archived at 40 sessions when trailing, not at 39, not when level or ahead, not on a null figure, no result or other dates; the rule in force and a changed line's rules never archived; moved with its fields, comments kept, the archive append-only across runs; the forward simulation no longer scores it; both files or neither; every bad input exit 2 with nothing written; the generator never proposes an archived rule and refuses another archive shape; the floor and the empty archive; the skill's wording.

## The bar watch (`log/bar-watch.jsonl`)

Code: `scripts/bar_watch.py`. Plan spec 26, chunk 26.12 (acceptance A29 to A31; finding TW-1; D90). It reports only: it changes no rule, no limit, no threshold and not the evidence bar, and it writes nothing but its own log.

### What it does

Each loop day, after the scorecard and before the decision, `bar_watch.py` takes the newest forward file and the trial registry and runs the bar of `scripts/loop_decision.py` (`evidence`, ADR-0036) for every forward rule as if that rule were the challenger. It appends one line per rule per day to `<pc>/log/bar-watch.jsonl` on `paper-config`. The AI trader's entry is not a rule and gets no line. The flags tell the owner, a day before a change could rest on it, that the bar's numbers for a rule are moving for a reason other than the rule's own forward days. They are not evidence of anything.

`--forward`, `--trials`, `--log` and `--date` are required. `--decisions` (read only) makes limbs 2 and 3 count the logged changes, as `loop_decision.py` does; without it none is counted. `--results-dir` adds the stored result files to N, as `loop_decision.py --results-dir` does. The registry is read, never written: the day's own forward lines are counted as if written (so N and a rule's first scored date are the ones the decision step will see), and the registry file is not touched. A `--date` that is not a date, or is after today's New York date, is exit 2.

### The line

One JSON object per line, UTF-8, LF.

| Field | Meaning |
|---|---|
| `date` | the `--date` (the loop's ET date). |
| `rule` | `engine.loop_log.rule_key` of the rule. |
| `limbs` | each of the bar's six limbs' `value`, under the bar's own names (`challenger_sessions`, `dwell`, `change_budget`, `deflated_sharpe`, `beats_shadow`, `not_fragile`); `null` where the bar has none. |
| `limb4_with` | limb 4, the Deflated Sharpe, with the rule in the spread of Sharpes (the bar's own working; equal to `limbs.deflated_sharpe`). |
| `limb4_without` | the same with the rule left out of the spread. `null` when it cannot be worked out (under 2 other rules, too few returns). |
| `first_scored` | the earliest `recorded` of the rule's `forward` lines in the registry, with the day's lines counted as written; so a rule the registry has not seen is first scored on `--date`. |
| `sessions_from_first_scored` | the dates of the rule's curve on or after `first_scored`. |
| `stale` | the words when the forward file is older than the last US session before `--date` (as `loop_decision.py`), else `null`. A stale file's limbs, limb 4 and sessions are all `null` and no flag is raised. |
| `flags` | a list; empty when none. |

### The flags (D90)

- `limb1_from_before_added`: limb 1's value is 60 or more (the curve meets the 60-session limb) and `sessions_from_first_scored` is under 60. The rule passes limb 1 on sessions from before it was first scored (P1-B; plan/25 Q-count). A rule whose first scored date is not known is not flagged.
- `dsr_moves`: `limb4_with` and `limb4_without` differ by more than 0.2, either way. Neither is `null`.

Seeded cases (`tests/test_bar_watch.py`): a rule first scored on session 20 of 70 flags the first and no other rule is flagged; one strong rule among seven like rules flags the second (N 50); eight like rules flag neither.

### Once a day

A line is keyed by `(date, rule)`. A second run on a day adds none and leaves the file byte for byte as it was; a run on a later day appends. A corrupt line, or a last line with no newline, is exit 2 and nothing is written.

### Exit codes

Exit 0: written, or already there; stdout says how many, and names each flag as "not evidence". Exit 2: bad input; a message on stderr beginning `bar_watch: bad input:`; nothing written.

### The skill

`.claude/skills/daily-loop/SKILL.md`, step 5 ("Bar watch"): the command after the scorecard; the day's page names every flag it prints as "not evidence", or says "no bar-watch flags"; exit 2 is "no bar watch today"; `log/bar-watch.jsonl` is committed to `paper-config` with the other files of `log/`; never written by hand. Pinned in `tests/test_daily_loop_skill.py` (`test_26_12_*`).

### Not covered

- No flag changes what the bar decides, and no flag is read by `loop_decision.py`.
- A rule's own history before the log began is not filled in.

## The kept digest

Code: `scripts/loop_digest.py` (chunk 31.5 of plan 31, acceptance A12 and A13; D148). The loop deletes its scorecard at the end of each run (step 11 of the skill), so nothing of it was kept. It keeps one line a day, in `log/scorecard.jsonl` on `paper-config`, with numbers the scorecard already computed. Reports only: it gates nothing and changes no rule.

```
python3 scripts/loop_digest.py --scorecard <tmp>/scorecard.json --out log/scorecard.jsonl --date 2026-12-09
```

### The line

One JSON object on one line (compact, UTF-8, LF, one final newline), keys in this order. Every value is copied from the section of the scorecard with the same name and nothing is recomputed; a section or a key the scorecard lacks reads `null`, and a `null` stays `null`.

| Field | Copied from |
|---|---|
| `date` | `--date`, the loop day (ET, as in the skill). |
| `schema` | `1`: the digest's own, not the scorecard's. |
| `forward_days`, `too_few_days` | `totals.forward_days`, `totals.too_few_days`. |
| `rule` | `luck.label`: the rule in use. |
| `totals` | `decisions`, `kept`, `changes_made`, `changes_scored`, `changes_helped`. |
| `luck` | `rules_tried`, `forward_return`, `forward_return_per_year`, `backtest_return_per_year`, `gap_per_year`, `verdict`, `t_statistic`, `critical_value`, `months_needed`, `months_needed_floor`. |
| `baselines` | A list, one object per entry of `baselines.entries` in its order: `id`, `return`, `rule_return`, `ahead`. `null` when the scorecard has no `baselines` section; `[]` when it has no entries. |
| `ai_trader` | `tracked`, `ahead`. |

### Never kept

The change list (`changes`, with its reasons), `luck.sentence` and every other note, the rule's trading keys, `forward` (dates, benchmark series), `after_tax`, the AI trader's counts, a baseline's label, status and note. The bar's limb values are not here either (`log/bar-watch.jsonl`, D150). The day's page and the decision record hold the rest.

### Exit codes

- **0**: one line appended (the folder is made if missing); one line on stdout.
- **10**: `--out` already has a line with this `date`. Nothing is written and the line that is there is never replaced.
- **2**: one line on stderr starting `loop_digest: bad input:`; nothing written, no folder made. A scorecard that is not valid JSON, not an object, or has no `schema`; a `--date` that is not `YYYY-MM-DD`; a digest file whose last line is corrupt (not a JSON object with a `date`) or has no final newline. The file is left as it is.

### A day with no scorecard

A day with "no scorecard today" leaves no line, and an older scorecard is never kept as that day's. The weekly readback (31.7) counts the missing days.

### Tests (`tests/test_loop_digest.py`, `tests/test_daily_loop_skill.py`)

- A12: the made-up scorecard gives the hand-written line byte for byte; a second run with the same date exits 10 with the file unchanged; a new date appends; no `schema`, not JSON, not an object, a missing file or a bad date exit 2 with nothing made; a corrupt or newline-less last line exits 2 with the file unchanged; missing sections read `null`; other keys are not copied.
- A13: the skill's step 7 says the command, that it runs once a day after the scorecard's second run (with the first run's file when the second exited 2), that `log/scorecard.jsonl` is committed with `log/`, and that "no scorecard today" leaves no line and an older file is never kept as today's. These check the skill's words, not what an agent then does.

Plan 20, chunk 20.4, acceptance A6. The `paper-run` workflow runs at 01:15 UTC, Tuesday to Saturday (the Monday to Friday session, after the daily simulation at 00:10 UTC and the loop). `scripts/daily_paper_run.py` reads the run's day as the New York date of `now` (`et_date`): the stale-bar checks count from it, so a run at 23:43 UTC and one at 01:15 UTC the next day decide alike. `week_end_flag` and `month_end_flag` read the bar and the calendar only, and `orders_logged_for_bar` is keyed on the signal bar, so none depends on the clock. Tests: `tests/test_daily_paper_run.py` `test_a6_*`; `tests/test_cloud_loop_workflows.py` `test_a6_paper_run_is_scheduled_*`.

## The weekly readback

Code: `scripts/loop_readback.py`. Plan spec 26, chunk 26.26 (acceptance A60, A61; finding TW-6; D93). It reports only: it changes no rule, no limit, no threshold and not the evidence bar, and it writes nothing but its own output file.

Once a week the loop reads its own logs back, so a number that drifted shows before it decides anything. The readback is a script and one weekly step of the daily-loop skill, not a new skill.

```
python3 scripts/loop_readback.py --decisions <pc>/log/decisions.jsonl --trials <pc>/log/trials.jsonl --postmortem <pc>/log/postmortem.json --bar-watch <pc>/log/bar-watch.jsonl --date YYYY-MM-DD [--forward <tmp>/forward.json] [--digest <pc>/log/scorecard.jsonl] --out <tmp>/readback.json
```

The six flags above (without the brackets) are required. `--forward` and `--digest` (chunk 31.7, plan spec 31, acceptance A16 and A17, D151) are optional: without one, its section is `null` and `notes` says no flag was given; a flag whose file is missing gives the same `null` with the note "file missing". The four inputs are read only. A `--date` that is not `YYYY-MM-DD`, or is after today's New York date, is exit 2.

### `readback.json`

| Key | Meaning |
|---|---|
| `schema`, `date` | `1`, and the `--date`. |
| `decisions` | `days`, `kept`, `changed`, `first_date`, `last_date` and `changes` (`date`, `from`, `to` as `rule_key`s) of the decision log. |
| `not_run` | `count` and `days`: the US sessions from the first logged day to the day before `--date` that have no decision line (`engine.data.SessionClock`'s calendar; weekends and market holidays are not days the loop missed), and `from`. |
| `limbs` | Over the bar watch's lines (a rule on a day): `lines`, `stale_lines` (left out: a stale line has no values) and, for each of the bar's six limbs, `failed` (the line's value did not meet the bar) and `only_failure` (it was the only limb that failed on that line, the one standing between that rule and the bar). A value of null fails, as in the bar. The thresholds are `scripts/loop_decision.py`'s, imported. |
| `limb4` | Limb 4 against `bar` 0.95 over the last 20 sessions that have a bar-watch value: each session's best value among the rules and its `gap` below 0.95 (negative: past it), then `last_gap`, `mean_gap` and `smallest_gap`. Null values when there are none. |
| `rules_tried` | `attempt_count` of the decision log's last line, and `registry`: the trial registry's `n`, `distinct`, `effective`, `cut`. |
| `postmortem` | The stored post-mortem's `date`, `label`, `episodes`, `deepest` depth, `new_episodes` and `deeper`; and (31.7) over the rule in use's `worst_days` and `episodes` as the file lists them: `worst_days_by_regime` and `episodes_by_regime` (counts for the four tags, `up-calm`, `up-volatile`, `down-calm`, `down-volatile`, and `unknown` only when one is there; an episode's tag is its `regime_at_trough`), `deepest_episode` (`peak`, `trough`, `depth`, `sessions_down`, `regime_at_trough`; `null` with no episode) and `regime_today` (the tag of the file's last `regimes` entry; `null` when it has none). |
| `expected` | (31.7, A16) Needs `--forward` and a decision log. For each decision with an `expected` (kept or changed), a row of `date`, `claim`, `horizon_sessions`, `confidence`, `verdict`, `from_date`, `to_date`, `new_return`, `other_return` (and `why` when not known), then the counts `checked`, `met`, `missed`, `not_yet`, `not_known`, `missed_list` (`date`, `claim`, `confidence` of each miss), `calibration` and `calibration_note`. The base point and the return are the scorecard's own: `loop_scorecard.base_index` (the last curve day on or before the decision's date) and its return rule and rounding on the curve cut at the horizon; `met` is its strict `>` (`beats_before`: the new rule's return over the old rule's, as `helped`; `beats_benchmark`: the rule in use's over the benchmark's, as `beat_benchmark`). `not yet`: fewer than `horizon_sessions` curve days after the base (a decision before the curve starts too). `not known`: a rule without a curve in the forward file, or `beats_benchmark` when the benchmark is not known to hold dividends (read before `not yet`: waiting does not cure it). `calibration` is `null` under 10 decisions with a verdict (`met` or `missed`); from 10, `verdicts`, `met_rate` and `mean_confidence` (as a fraction). It gates nothing. |
| `digest` | (31.7, A17) Needs `--digest`, the kept digest of the scorecard (chunk 31.5). `lines`, `window` (up to the last 20), `first` and `last` of the window (`date`, `forward_days`, `rules_tried`, `months_needed`, `gap_per_year`) and `missing`: the decision log's dates from the first digest line's date on that have no digest line (`count`, `days`, `from`); `null` with no digest line or no decision log. Dates before the digest began are not counted. An empty file gives `null` first and last and a note. |
| `notes` | One line for each missing input file (`decisions`, `trials`, `postmortem`, `bar-watch`, and `forward` and `digest`, also when the flag was not given), and for an empty bar watch or digest. |

A file that is missing gives null for its sections and a line in `notes`; the others are still read. A file that exists but cannot be read (a corrupt line, a forward file the scorecard refuses, a last line with no newline, a postmortem that is not a JSON object) is exit 2.

Exit 0: written; three lines on stdout (`loop_readback: decisions: ...` (with the predictions checked: counts and each miss), `bar watch: ...`, `post-mortem: ...` (with the regime counts and the digest's first-to-last figures)). Exit 2: bad input, `loop_readback: bad input: <file>: ...` on stderr, nothing written.

### The skill

`.claude/skills/daily-loop/SKILL.md`, step 5 ("Weekly readback"): on a Friday (ET) run the script, put its three lines on the day's page, and file a number that looks wrong as an idea by step 11 (`scripts/loop_idea.py`). Nothing in it changes a rule. Pinned in `tests/test_daily_loop_skill.py` (`test_26_26_*`).

### Tests (`tests/test_loop_readback.py`)

Made-up logs only: kept and changed counts, a missed Wednesday and not a weekend, each limb's failures and sole failures, limb 4's gap over the last 20 sessions (negative past the bar, a stale line left out), the registry's counts and the post-mortem summary, a missing file as a null with a note, the predictions (31.7, `tests/test_loop_readback.py`, `test_a16_*`: the hand case of a decision on 2026-12-04, 3 sessions: new rule +0.03, old -0.02, benchmark +0.01 is `met` for both claims, 4 sessions is `not yet`, no old curve is `not known`; a `met` agrees with the scorecard's `helped` and `beat_benchmark`), the post-mortem by regime and the digest (`test_a17_*`), a corrupt file or a bad or future date as exit 2 with nothing written, inputs byte for byte unchanged, no network or git.
