"""Plan spec 40, chunk 40.1 (A1, A2): the record shapes, the reason codes and the stamp."""
import copy
import hashlib
import subprocess
from pathlib import Path

import pytest

from engine import analytics_shapes as sh
from engine import runstamp

ROOT = Path(__file__).resolve().parent.parent


def test_every_shape_has_a_fixture_that_passes():
    assert set(sh.FIXTURES) == set(sh.SHAPES) == set(sh.kinds())
    for kind, rec in sh.FIXTURES.items():
        assert sh.validate(kind, rec) == rec


@pytest.mark.parametrize("kind", sorted(sh.SHAPES))
def test_a_field_outside_the_shape_is_refused(kind):
    rec = copy.deepcopy(sh.FIXTURES[kind])
    rec["message_text"] = "anything"
    with pytest.raises(sh.ShapeError, match="outside the shape"):
        sh.validate(kind, rec)


@pytest.mark.parametrize("kind", sorted(sh.SHAPES))
def test_a_missing_field_is_refused(kind):
    for name in sh.SHAPES[kind]:
        rec = copy.deepcopy(sh.FIXTURES[kind])
        del rec[name]
        with pytest.raises(sh.ShapeError, match="missing"):
            sh.validate(kind, rec)


def test_nested_extra_field_is_refused():
    rec = copy.deepcopy(sh.FIXTURES["trace"])
    rec["tool_times"]["Bash"]["input"] = "x"
    with pytest.raises(sh.ShapeError):
        sh.validate("trace", rec)
    rec = copy.deepcopy(sh.FIXTURES["trace"])
    rec["helpers"][0]["text"] = "x"
    with pytest.raises(sh.ShapeError):
        sh.validate("trace", rec)


def test_unknown_kind_and_non_object_are_refused():
    with pytest.raises(sh.ShapeError):
        sh.validate("nope", {})
    with pytest.raises(sh.ShapeError):
        sh.validate("stamp", [])


def test_types_are_checked_and_a_bool_is_not_a_number():
    rec = copy.deepcopy(sh.FIXTURES["call"])
    rec["ms"] = True
    with pytest.raises(sh.ShapeError):
        sh.validate("call", rec)
    rec = copy.deepcopy(sh.FIXTURES["call"])
    rec["start_utc"] = "yesterday"
    with pytest.raises(sh.ShapeError):
        sh.validate("call", rec)
    rec = copy.deepcopy(sh.FIXTURES["trade"])
    rec["mfe_r"] = "big"
    with pytest.raises(sh.ShapeError):
        sh.validate("trade", rec)


def test_optional_fields_take_none():
    rec = copy.deepcopy(sh.FIXTURES["call"])
    rec["outcome"] = None
    rec["fetched_at"] = None
    sh.validate("call", rec)


def test_every_skip_reason_is_accepted_and_an_unknown_one_is_refused():
    assert set(sh.SKIP_REASONS) == {"halt", "offering", "deal", "legal", "earnings_to_come", "spread", "no_setup",
                                    "helper_unreadable", "cap", "time"}
    for code in sh.SKIP_REASONS:
        rec = dict(sh.FIXTURES["candidate"], reason=code)
        sh.validate("candidate", rec)
    for bad in ("because", None, "Spread", ""):
        with pytest.raises(sh.ShapeError):
            sh.validate("candidate", dict(sh.FIXTURES["candidate"], reason=bad))


def test_candidate_outcome_rules():
    base = sh.FIXTURES["candidate"]
    sh.validate("candidate", dict(base, outcome="taken", reason=None))
    with pytest.raises(sh.ShapeError):
        sh.validate("candidate", dict(base, outcome="taken"))            # a taken one with a reason
    sh.validate("candidate", dict(base, outcome="refused", reason=None, refusal_code="cap_reached"))
    with pytest.raises(sh.ShapeError):
        sh.validate("candidate", dict(base, outcome="refused", reason=None))   # no code
    with pytest.raises(sh.ShapeError):
        sh.validate("candidate", dict(base, outcome="skipped", refusal_code="x"))
    with pytest.raises(sh.ShapeError):
        sh.validate("candidate", dict(base, outcome="maybe"))


def test_call_args_are_names_only():
    for ok in (["--symbol"], ["-n"], ["dry", "candidates", "add"], []):
        sh.validate("call", dict(sh.FIXTURES["call"], args=ok))
    for bad in (["--symbol=ABC"], ["key=abc123"], ["two words"], ["'quoted'"], [""], ["a", 5]):
        with pytest.raises(sh.ShapeError):
            sh.validate("call", dict(sh.FIXTURES["call"], args=bad))
    with pytest.raises(sh.ShapeError):
        sh.validate("call", dict(sh.FIXTURES["call"], end_utc="2026-12-11T14:00:00Z"))


def test_a_passed_over_record_must_say_hypothetical():
    with pytest.raises(sh.ShapeError):
        sh.validate("passed_over", dict(sh.FIXTURES["passed_over"], hypothetical=False))


def test_a_no_record_trace_says_why():
    rec = dict(sh.FIXTURES["trace"], status="no_record", reason=None)
    with pytest.raises(sh.ShapeError):
        sh.validate("trace", rec)
    sh.validate("trace", dict(rec, reason="transcript not found"))


def test_validate_does_not_alias_its_input():
    rec = copy.deepcopy(sh.FIXTURES["trace"])
    out = sh.validate("trace", rec)
    out["tool_calls"]["Bash"] = 99
    assert rec["tool_calls"]["Bash"] == 12


def test_the_shapes_module_does_no_io():
    src = (ROOT / "engine" / "analytics_shapes.py").read_text(encoding="utf-8")
    for needle in ("open(", "subprocess", "socket", "requests", "write_text", "urllib"):
        assert needle not in src


# ---- the stamp (A2) -------------------------------------------------------------------------------------------------

def _files(tmp_path):
    (tmp_path / "skill.md").write_text("skill text", encoding="utf-8")
    (tmp_path / "cfg.yaml").write_text("a: 1\n", encoding="utf-8")


def test_the_stamp_has_the_hashes_and_passes_through_the_rest(tmp_path):
    _files(tmp_path)
    s = runstamp.stamp("skill.md", "cfg.yaml", "model-x", "task-1", "2026-12-11T14:00:00Z", "2026-12-11T15:00:00Z",
                       root=tmp_path)
    assert list(s) == list(sh.STAMP)
    assert s["skill_sha256"] == hashlib.sha256(b"skill text").hexdigest()
    assert s["config_sha256"] == hashlib.sha256(b"a: 1\n").hexdigest()
    assert (s["model"], s["task"]) == ("model-x", "task-1")
    assert (s["started_utc"], s["ended_utc"]) == ("2026-12-11T14:00:00Z", "2026-12-11T15:00:00Z")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    assert s["commit"] == (head or "unknown")


def test_the_same_checkout_gives_the_same_stamp(tmp_path):
    _files(tmp_path)
    a = runstamp.stamp("skill.md", "cfg.yaml", "m", "t", root=tmp_path)
    b = runstamp.stamp("skill.md", "cfg.yaml", "m", "t", root=tmp_path)
    assert a == b


def test_the_stamp_writes_nothing(tmp_path):
    _files(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    runstamp.stamp("skill.md", "cfg.yaml", "m", "t", root=tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    status = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    again = runstamp.stamp("skill.md", "cfg.yaml", "m", "t", root=tmp_path)
    assert subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout == status
    assert again["commit"]


def test_a_missing_file_gives_unknown_not_an_error(tmp_path):
    s = runstamp.stamp("nope.md", "nope.yaml", None, None, root=tmp_path)
    assert s["skill_sha256"] == s["config_sha256"] == "unknown"
    assert s["model"] == s["task"] == "unknown"
    assert s["started_utc"] is None


def test_the_real_skill_and_config_hash_by_absolute_or_relative_path():
    rel = runstamp.stamp(".claude/skills/day-trader/SKILL.md", "config/daytrade.yaml", "m", "t")
    absolute = runstamp.stamp(str(ROOT / ".claude/skills/day-trader/SKILL.md"), str(ROOT / "config/daytrade.yaml"),
                              "m", "t")
    assert rel == absolute
    assert len(rel["skill_sha256"]) == 64 and len(rel["config_sha256"]) == 64


# ---- skip-fields: a passed-over record may say what its candidate line said ----------------------------------------------------

SKIPFIELDS_SAID = {"outcome": "skipped", "reason": "spread", "refusal_code": None, "seen_utc": "2026-12-11T14:45:00Z"}


def test_skipfields_a_passed_over_record_with_the_four_fields_validates():
    rec = dict(sh.FIXTURES["passed_over"], **SKIPFIELDS_SAID)
    assert sh.validate("passed_over", rec) == rec
    refused = dict(sh.FIXTURES["passed_over"], outcome="refused", reason=None, refusal_code="over_cap",
                   seen_utc="2026-12-11T14:50:00Z")
    assert sh.validate("passed_over", refused) == refused


def test_skipfields_a_passed_over_record_without_them_still_validates():
    assert sh.validate("passed_over", sh.FIXTURES["passed_over"]) == sh.FIXTURES["passed_over"]


def test_skipfields_the_four_fields_are_not_in_the_required_shape():
    assert not set(sh.PASSED_OVER_OPTIONAL) & set(sh.SHAPES["passed_over"])
    assert set(sh.PASSED_OVER_OPTIONAL) == set(SKIPFIELDS_SAID)


@pytest.mark.parametrize("bad", [{"outcome": "taken"}, {"outcome": "other"}, {"reason": "not_a_reason"},
                                 {"seen_utc": "yesterday"}, {"refusal_code": 5}])
def test_skipfields_a_wrong_value_is_refused(bad):
    with pytest.raises(sh.ShapeError):
        sh.validate("passed_over", dict(sh.FIXTURES["passed_over"], **{**SKIPFIELDS_SAID, **bad}))


def test_skipfields_an_optional_key_does_not_open_the_shape_to_other_fields():
    with pytest.raises(sh.ShapeError, match="outside the shape"):
        sh.validate("passed_over", dict(sh.FIXTURES["passed_over"], **SKIPFIELDS_SAID, message_text="x"))
