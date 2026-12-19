"""Spec 43, chunk 43.16: the two scheduled tasks of the options pot are written and consistent with the pot's clock.

Reads config/options_schedule.yaml and config/options_spread.yaml, and the XNYS calendar of exchange_calendars (offline)
for the next 30 market days from a fixed start of 2026-12-19, plus the next 30 from today when today is later. Nothing
here creates a task, reads a key or touches the network. The timing table and the assumptions are in
docs/specs/options-schedule.md.

FINDING (early close): the guard acts only when the market is open and the New York time is at least `guard_from`
(15:15). On an early-close day (13:00) the market is shut by then, so the guard answers `not_in_window` and a unit due
by date is not closed by it. The test marks that with xfail(strict=True); the session task's prompt closes due units
itself on such a day (asserted below). Recommended fix: docs/specs/options-schedule.md, "Finding".
"""
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
NY = ZoneInfo("America/New_York")
START = date(2026, 12, 19)
HORIZON = 30
START_LATENCY = timedelta(minutes=10)     # assumption A5 of the spec: a scheduled session starts at most this late

xc = pytest.importorskip("exchange_calendars")
CAL = xc.get_calendar("XNYS")
SCHED = yaml.safe_load((ROOT / "config" / "options_schedule.yaml").read_text())["tasks"]
SPREAD = yaml.safe_load((ROOT / "config" / "options_spread.yaml").read_text())
SKILL = (ROOT / ".claude" / "skills" / "options-trader" / "SKILL.md").read_text()
CRON = re.compile(r"^CRON_TZ=(?P<tz>\S+) (?P<m>\d+) (?P<h>\d+) \* \* 1-5$")


def hhmm(s):
    h, m = str(s).split(":")
    return time(int(h), int(m))


SESSION_OPEN, SESSION_CLOSE, GUARD_FROM = (hhmm(SPREAD[k]) for k in ("session_open", "session_close", "guard_from"))


def task(word):
    return next(t for t in SCHED if word in t["name"].lower())


def prompt(t):
    return (ROOT / t["prompt_file"]).read_text()


def fire_time(t, day):
    m = CRON.match(t["cron_expression"])
    assert m, f"{t['name']}: cron is not 'CRON_TZ=<zone> M H * * 1-5'"
    return datetime.combine(day, time(int(m["h"]), int(m["m"])), tzinfo=ZoneInfo(m["tz"]))


def sessions_from(first, n=HORIZON):
    out = CAL.sessions_in_range(first.isoformat(), (first + timedelta(days=90)).isoformat())
    return [d.date() for d in out][:n]


def horizon_days():
    days = sessions_from(START)
    today = date.today()
    if today > START:
        days = sorted(set(days) | set(sessions_from(today)))
    return days


def close_ny(day):
    return CAL.session_close(day.isoformat()).tz_convert(NY).to_pydatetime()


def open_ny(day):
    return CAL.session_open(day.isoformat()).tz_convert(NY).to_pydatetime()


def is_early(day):
    return close_ny(day).time() < time(16, 0)


def guard_acts(fire, day):
    """spread_guard._guard's own window rule: a market day, the market open, and the New York time at least guard_from.
    `fire` is when the task's session starts doing work (the cron time plus the start latency)."""
    return (CAL.is_session(day.isoformat()) and open_ny(day) <= fire < close_ny(day)
            and fire.time() >= GUARD_FROM)


DAYS = horizon_days()
NORMAL = [d for d in DAYS if not is_early(d)]
EARLY = [d for d in DAYS if is_early(d)]


def test_config_shape():
    assert [t["name"] for t in SCHED] == ["Options trader: Session (Paper)", "Options trader: Guard (Paper)"]
    for t in SCHED:
        assert t["create_new_session_on_fire"] is True
        assert t["enabled_at_creation"] is False
        assert t["model"] and (ROOT / t["prompt_file"]).is_file()
        m = CRON.match(t["cron_expression"])
        assert m and m["tz"] == "America/New_York"
        assert int(m["m"]) not in (0, 30), "off the hour and half hour, like the other trading tasks"
    assert SCHED[0]["model"] == "claude-fable-5-2" and SCHED[1]["model"] == "claude-opus-5-5"   # the stock tasks' choices


def test_horizon_is_30_market_days_from_the_fixed_start():
    first = sessions_from(START)
    assert len(first) == 30 and first[0] == date(2026, 12, 21) and date(2026, 12, 24) in first
    assert is_early(date(2026, 12, 24)) and close_ny(date(2026, 12, 24)).time() == time(13, 0)


@pytest.mark.parametrize("which", ["session", "guard"])
def test_each_fire_is_a_market_days_minute(which):
    t = task(which)
    for d in DAYS:
        f = fire_time(t, d)
        assert f.weekday() < 5 and CAL.is_session(d.isoformat())
        if which == "session":
            assert CAL.is_open_on_minute(f.astimezone(ZoneInfo("UTC")).replace(second=0).isoformat())
        elif d in NORMAL:
            assert CAL.is_open_on_minute(f.astimezone(ZoneInfo("UTC")).isoformat())


@pytest.mark.parametrize("which", ["session", "guard"])
def test_a_holiday_weekday_fires_and_the_prompt_stops(which):
    """Mon-Fri cron fires on a weekday holiday too (like the stock tasks): the prompt's calendar check must stop it."""
    p = prompt(task(which))
    assert "get_calendar" in p and re.search(r"no row for <DATE>|has no row for <DATE>", p)
    assert "market closed today" in p


def test_session_fires_before_its_start_and_the_prompt_waits_for_it():
    t = task("session")
    p = prompt(t)
    m = re.search(r"wait until (\d\d:\d\d):(\d\d) New York time", p)
    assert m, "the session prompt must say when it waits until"
    start = hhmm(m[1])
    assert SESSION_OPEN <= start < GUARD_FROM, "the start is inside the order window and before the guard's hour"
    assert start == time(10, 15), "the skill and spec 43 say the scheduled start is 10:15"
    for d in DAYS:
        f = fire_time(t, d)
        assert f.time() < start and timedelta(minutes=1) <= datetime.combine(d, start, tzinfo=NY) - f <= timedelta(minutes=10)
    # no order can leave outside the window: the prompt bars an earlier `open` and the script refuses it (outside_session)
    assert "before 10:15" in p and "10:00 to 15:30" in p
    assert "outside_session" in (ROOT / "scripts" / "spread_order.py").read_text()
    # the last entry and the last ledger write sit inside the window and before the guard's hour
    assert re.search(r"last new entry 15:00", p) and re.search(r"runs by 15:10", p)
    assert time(15, 0) < GUARD_FROM and time(15, 10) < GUARD_FROM < SESSION_CLOSE


@pytest.mark.parametrize("day", NORMAL)
def test_guard_acts_inside_its_window_on_every_normal_day(day):
    f = fire_time(task("guard"), day)
    assert guard_acts(f, day), f"the cron minute is not inside the guard window on {day}"
    assert guard_acts(f + START_LATENCY, day), f"a late start ({START_LATENCY}) misses the window on {day}"
    assert f.time() >= GUARD_FROM and f + START_LATENCY < close_ny(day)


FINDING = ("FINDING early-close guard gap: guard_from 15:15 is after a 13:00 close, so the guard answers not_in_window "
           "and a unit due by exit_by stays open overnight (docs/specs/options-schedule.md, Finding)")


@pytest.mark.parametrize("day", [pytest.param(d, marks=pytest.mark.xfail(strict=True, reason=FINDING)) for d in EARLY]
                         or [pytest.param(None, marks=pytest.mark.skip(reason="no early-close day in the horizon"))])
def test_guard_acts_before_the_close_on_every_early_close_day(day):
    assert guard_acts(fire_time(task("guard"), day), day)


def test_the_gap_is_real_and_the_session_prompt_covers_it():
    """The script's own rule and the prompts: the guard cannot act on an early close; the session task closes due units."""
    src = (ROOT / "scripts" / "spread_guard.py").read_text()
    assert 'bool(market.get("is_open")) and t >= cfg.guard_from' in src
    p = prompt(task("session"))
    assert "EARLY-CLOSE DAY" in p and "exit_by" in p and "CLOSE minus 15 minutes" in p
    assert "UNIT LEFT OPEN PAST ITS EXIT_BY" in p and "UNIT LEFT OPEN PAST ITS EXIT_BY" in prompt(task("guard"))
    assert "a unit due by date is closed by the session first" in SKILL    # the skill already allows it


def test_the_two_tasks_never_write_the_ledger_branch_together():
    s, g = prompt(task("session")), prompt(task("guard"))
    assert "NO command that writes the ledger" in s and "from 15:15" in s
    assert "scripts/spread_ledger.py push" in g
    assert fire_time(task("session"), DAYS[0]).time() < GUARD_FROM <= fire_time(task("guard"), DAYS[0]).time()


# ---- the prompts name only real scripts and the skill's own record paths ---------------------------------------------

ALLOWED_SCRIPTS = {"spread_order", "spread_guard", "spread_ledger", "spread_report", "spread_analytics",
                   "session_stamp", "session_trace"}


@pytest.mark.parametrize("which", ["session", "guard"])
def test_prompts_name_only_existing_pot_scripts(which):
    named = set(re.findall(r"scripts/([a-z_]+)\.py", prompt(task(which))))
    assert named, "the prompt names its scripts"
    for n in named:
        assert (ROOT / "scripts" / f"{n}.py").is_file(), n
    assert named <= ALLOWED_SCRIPTS, named - ALLOWED_SCRIPTS
    assert not re.search(r"scripts/(daytrade|crypto)_", prompt(task(which)).replace("scripts/daytrade_*", ""))


def skill_folders():
    f = set(re.findall(r"results/spreadtrade/([a-z]+)/", SKILL))
    f |= set(re.findall(r"\b(analytics|calls|candidates|departures|stamps|traces)/(?:<)?NYdate", SKILL))
    if "calls/guard/" in SKILL:
        f.add("calls/guard")
    return f


@pytest.mark.parametrize("which", ["session", "guard"])
def test_prompt_record_paths_are_the_skills_and_the_ledger_is_never_added(which):
    p = prompt(task(which))
    named = set(re.findall(r"results/spreadtrade/((?:calls/guard)|[a-z]+)/", p))
    assert named <= skill_folders(), named - skill_folders()
    for line in re.findall(r"[^.]*git add -f[^.]*\.", p):
        assert "ledger.jsonl" not in line
    assert "never the ledger" in p or "never add" in p.lower()
    if which == "session":
        assert {"analytics", "calls", "candidates", "departures", "stamps", "traces"} <= named
        assert "calls/guard" in p and "Never add" in p     # named only to say it is not this task's file
    else:
        assert "calls/guard" in named and named <= {"calls/guard", "calls"}


def test_prompts_carry_the_stock_tasks_shape_and_hard_limits():
    for t in SCHED:
        p = prompt(t)
        assert p.startswith(("Run today's options spread PAPER session", "Run today's close guard"))
        assert "TZ=America/New_York date +%F" in p and "Never use a date written in this prompt" in p
        assert "Hard limits: paper only." in p and "sealed holdout" in p and "Never put keys" in p
        assert "Never create, change, enable or delete a scheduled task" in p
        assert "No Co-Authored-By line and no emoji" in p
        assert "config/options_spread.yaml (its times included)" in p
    s = prompt(task("session"))
    assert re.search(r"OWNER GO FOR PAPER ORDERS: (NOT GIVEN|GIVEN \d{4}-\d{2}-\d{2})\.", s) and "DRY session" in s and "ADR-0069 reads Accepted" in s
    assert "Options trader: Session (Paper)" in s and task("session")["name"] == "Options trader: Session (Paper)"
