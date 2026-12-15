"""Spec 41, chunk 41.9, acceptance A19 (and the schema half of A18): the daily real-money copy skill names read tools
only, writes with one parameterised INSERT and one SELECT, and the table has the contract's columns and no other.

Words, not behaviour: the session itself is run by an agent. Each rule is also shown red on a planted bad text.
"""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SKILL_PATH = ROOT / ".claude" / "skills" / "cockpit-real-money" / "SKILL.md"
SCHEMA_PATH = ROOT / "cockpit" / "schema.sql"

# The columns of plan/41-cockpit.md, Contracts.
COLUMNS = ["as_of_utc", "account_label", "last4", "total_value", "cash", "equity_value", "crypto_value", "positions_json"]

READ_TOOLS = {
    "mcp__Robinhood__get_accounts", "mcp__Robinhood__get_portfolio", "mcp__Robinhood__get_equity_positions",
    "mcp__Robinhood__get_crypto_positions", "mcp__Robinhood__get_equity_quotes", "mcp__Robinhood__get_crypto_quotes",
}
D1_QUERY = "mcp__Cloudflare_Developer_Platform__d1_database_query"
ALLOWED = READ_TOOLS | {D1_QUERY}
WRITE_WORDS = re.compile(r"place_|cancel_|replace_|review_|preview_|exercise|create_|update_|delete_|add_|remove_|follow_|run_")
TOOL = re.compile(r"mcp__[A-Za-z0-9]+(?:_[A-Za-z0-9]+)*?__[A-Za-z0-9_]+")

INSERT_RE = re.compile(
    r"^INSERT INTO real_money \(" + r", ".join(COLUMNS) + r"\) VALUES \(" + r", ".join([r"\?"] * len(COLUMNS)) + r"\)$")
SELECT_RE = re.compile(r"^SELECT [a-z0-9_, ]+ FROM real_money( WHERE [a-z_]+ = \?)?( ORDER BY [a-z0-9_, ]+)?$")


def load(text):
    assert text.startswith("---\n"), "no front matter"
    head, body = text.split("---\n", 2)[1:]
    return yaml.safe_load(head), body


def tools_named(text):
    return sorted(set(TOOL.findall(text)))


def front_tools(meta):
    raw = meta.get("allowed-tools")
    if isinstance(raw, str):
        return [t.strip() for t in re.split(r"[,\s]+", raw) if t.strip()]
    return list(raw or [])


def problems_tools(text):
    """What is wrong with the tools a skill text names and allows."""
    meta, _ = load(text)
    bad = []
    named = tools_named(text)
    for t in named:
        if t not in ALLOWED:
            bad.append(f"tool not on the allow-list: {t}")
        server = t.split("__")[1] if t.count("__") >= 2 else ""
        name = t.split("__", 2)[2] if t.count("__") >= 2 else t
        if server == "Robinhood" and WRITE_WORDS.search(name):
            bad.append(f"Robinhood tool that writes: {t}")
        if "Cloudflare" in server and t != D1_QUERY:
            bad.append(f"Cloudflare tool other than the query tool: {t}")
    fm = front_tools(meta)
    for t in fm:
        if t not in ALLOWED:
            bad.append(f"front matter allows a tool off the list: {t}")
    if set(fm) != ALLOWED:
        bad.append("front matter must allow exactly the read tools and the one D1 query tool")
    # a write-looking verb as a tool-style word anywhere in the text (a tool named without its mcp__ prefix)
    for w in re.findall(r"\b(?:place|cancel|replace|review|preview)_[a-z_]+\b", text):
        bad.append(f"names a write-style tool: {w}")
    return bad


def sql_blocks(text):
    return [" ".join(b.split()) for b in re.findall(r"```sql\n(.*?)```", text, re.S)]


def problems_sql(text):
    bad = []
    blocks = sql_blocks(text)
    if len(blocks) != 2:
        return [f"expected exactly one INSERT and one SELECT, found {len(blocks)} sql blocks"]
    ins, sel = blocks
    if not INSERT_RE.match(ins):
        bad.append(f"the INSERT is not the one parameterised INSERT into the eight columns: {ins}")
    if not SELECT_RE.match(sel) or ";" in sel:
        bad.append(f"the SELECT is not one plain SELECT from real_money: {sel}")
    # SQL verbs outside the two blocks, written as SQL (upper case)
    prose = re.sub(r"```sql\n.*?```", "", text, flags=re.S)
    stmt = r"\b(INSERT INTO|UPDATE \w+ SET|DELETE FROM|DROP \w+|CREATE (?:TABLE|INDEX)|ALTER TABLE|REPLACE INTO|PRAGMA|TRUNCATE)"
    for m in re.findall(stmt, prose):
        bad.append(f"SQL statement outside the two blocks: {m}")
    return bad


def problems_secrets(text):
    bad = []
    if re.search(r"\d{8,}", text):
        bad.append("a run of 8 or more digits (could be an account number)")
    if not re.search(r"last four", text):
        bad.append("the skill never says it stores the last four digits only")
    if not re.search(r"never written anywhere", text):
        bad.append("the skill never says the full number is never written")
    return bad


def schema_columns(sql):
    m = re.search(r"CREATE TABLE IF NOT EXISTS real_money \((.*?)\n\);", sql, re.S)
    assert m, "no CREATE TABLE IF NOT EXISTS real_money"
    cols = []
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("--") or re.match(r"(PRIMARY KEY|UNIQUE|CHECK|FOREIGN KEY)\b", line):
            continue
        cols.append(line.split()[0])
    return cols


SKILL = SKILL_PATH.read_text(encoding="utf-8")
GOOD = SKILL


# ---- the real skill ----

def test_front_matter():
    meta, body = load(SKILL)
    assert meta["name"] == "cockpit-real-money"
    assert "41.9" in meta["description"] and "ADR-0066" in meta["description"]
    assert set(front_tools(meta)) == ALLOWED


def test_the_skill_names_read_tools_only():
    assert problems_tools(SKILL) == []
    assert set(tools_named(SKILL)) == ALLOWED


def test_the_skill_runs_one_insert_and_one_select():
    assert problems_sql(SKILL) == []
    ins, sel = sql_blocks(SKILL)
    assert ins.count("?") == 8 and "'" not in ins


def test_the_skill_keeps_the_account_number_out():
    assert problems_secrets(SKILL) == []


def test_the_skill_says_what_it_never_does():
    flat = " ".join(SKILL.split())
    for phrase in ["never places, cancels, modifies, reviews or previews an order", "never moves money",
                   "creates, alters and drops no table", "the one INSERT and the one SELECT",
                   "(spec 41, open question 3): stop", "adds no web route"]:
        assert phrase in flat, phrase


def test_the_schema_has_the_contracts_columns_and_no_other():
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    assert schema_columns(sql) == COLUMNS
    assert re.search(r"last4 TEXT NOT NULL CHECK \(length\(last4\) = 4 AND last4 NOT GLOB '\*\[\^0-9\]\*'\)", sql)
    assert "PRIMARY KEY (as_of_utc, last4)" in sql
    assert re.search(r"CREATE INDEX IF NOT EXISTS \w+ ON real_money \(last4, as_of_utc DESC\)", sql)


# ---- each rule red on a planted bad text ----

def bad(old, new):
    assert old in GOOD, old
    return GOOD.replace(old, new, 1)


def test_planted_a_write_tool_is_red():
    text = bad("`mcp__Robinhood__get_crypto_quotes`: parameter", "`mcp__Robinhood__place_equity_order`: parameter")
    assert any("place_equity_order" in p for p in problems_tools(text))
    for name in ["cancel_equity_order", "review_equity_order", "preview_crypto_order", "exercise_option", "create_alert",
                 "update_watchlist", "delete_alert", "add_to_watchlist", "remove_from_watchlist", "follow_watchlist", "run_scan",
                 "replace_order"]:
        t = bad("mcp__Robinhood__get_crypto_quotes`: parameter", f"mcp__Robinhood__{name}`: parameter")
        assert any(name in p and "writes" in p for p in problems_tools(t)), name


def test_planted_an_unlisted_read_tool_is_red():
    text = bad("`mcp__Robinhood__get_crypto_quotes`: parameter", "`mcp__Robinhood__get_bank_accounts`: parameter")
    assert any("not on the allow-list" in p for p in problems_tools(text))


def test_planted_another_cloudflare_tool_is_red():
    text = bad("`mcp__Cloudflare_Developer_Platform__d1_database_query`: parameters",
               "`mcp__Cloudflare_Developer_Platform__d1_database_delete`: parameters")
    assert any("Cloudflare tool other than" in p for p in problems_tools(text))


def test_planted_a_widened_front_matter_is_red():
    text = bad("mcp__Robinhood__get_crypto_quotes, mcp__Cloudflare", "mcp__Robinhood__get_crypto_quotes, mcp__Robinhood__get_bank_accounts, mcp__Cloudflare")
    assert any("front matter allows a tool off the list" in p for p in problems_tools(text))
    text = bad("allowed-tools: mcp__Robinhood__get_accounts, ", "allowed-tools: ")
    assert any("exactly" in p for p in problems_tools(text))


def test_planted_a_bare_write_tool_name_is_red():
    text = bad("## Tools", "## Tools\n\nCall place_equity_order to test.")
    assert any("write-style tool" in p for p in problems_tools(text))


def test_planted_bad_sql_is_red():
    ins = "INSERT INTO real_money (" + ", ".join(COLUMNS) + ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    assert ins in GOOD
    assert problems_sql(bad(ins, ins.replace("(?, ?, ?, ?, ?, ?, ?, ?)", "(?, ?, ?, ?, ?, ?, ?, 5)"))), "a literal value"
    assert problems_sql(bad(ins, ins.replace("(" + ", ".join(COLUMNS) + ")", "(" + ", ".join(COLUMNS + ["account_number"]) + ")"))), "a ninth column"
    assert problems_sql(bad(ins, "INSERT INTO real_money_x (" + ", ".join(COLUMNS) + ") VALUES (?, ?, ?, ?, ?, ?, ?, ?)")), "another table"
    assert problems_sql(bad(ins, "UPDATE real_money SET cash = ?")), "an UPDATE"
    assert problems_sql(bad("ORDER BY last4\n```", "ORDER BY last4; DROP TABLE real_money\n```")), "a second statement"
    assert problems_sql(bad("## Steps", "```sql\nSELECT 1\n```\n\n## Steps")), "a third block"
    assert problems_sql(bad("## Steps", "Run DROP TABLE real_money first.\n\n## Steps")), "a verb in prose"


def test_planted_an_account_number_is_red():
    assert problems_secrets(bad("## Steps", "The number 123456789012 is it.\n\n## Steps"))
    assert problems_secrets(GOOD.replace("last four", "final").replace("Last four", "final"))
    assert problems_secrets(GOOD.replace("never written anywhere", "kept"))


def test_planted_schema_extra_column_is_red():
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    assert schema_columns(sql.replace("  positions_json TEXT NOT NULL,", "  positions_json TEXT NOT NULL,\n  account_number TEXT,")) != COLUMNS
    assert schema_columns(sql.replace("  cash REAL NOT NULL,\n", "")) != COLUMNS
