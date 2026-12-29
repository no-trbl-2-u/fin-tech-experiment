"""Spec 41, A16 and the file half of plot-reason-sheet A?step: cockpit/public/architecture.json is what
scripts/cockpit_architecture.py writes from cockpit/architecture.src.json, and every file it names exists.

Each rule is shown red on a planted bad structure (a deep copy in memory or a temp folder), never on the real files.
"""
import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cockpit_architecture as gen  # noqa: E402

COMMITTED = ROOT / "cockpit" / "public" / "architecture.json"
TRACK_KEYS = ["etf", "stock", "crypto", "options"]
STEP_KEYS = ["when", "reads", "decides", "governor", "order", "broker", "ledger", "cockpit"]
SHARED = {"governor", "broker", "cockpit"}
PATH_IN_TEXT = re.compile(r"[\w.\-]+(?:/[\w.\-]+)+\.(?:py|mjs|js|yml|yaml|json|jsonc|md)\b")
# a key-shaped string (a long unbroken run of letters and digits, or a known key prefix) or an account number
SECRETISH = re.compile(r"\b(?:[A-Za-z0-9]{32,}|PK[A-Z0-9]{16,}|AK[A-Z0-9]{16,}|sk-[A-Za-z0-9]{16,}|\d{8,})\b")


def load():
    return json.loads(COMMITTED.read_text(encoding="utf-8"))


def cells_of(step):
    """[(track or None, cell)] of one step."""
    return [(None, step["cell"])] if step["shared"] else list(step["cells"].items())


def strings_of(cell):
    """Every text of a cell that a person reads: title, text, facts and picture data."""
    out = [cell["title"], cell["text"]]
    out += [f["label"] + " " + f["value"] for f in cell["facts"]]
    out.append(json.dumps(cell["picture_data"]))
    return out


def problems(data, root=ROOT):
    """What is wrong with an architecture.json-shaped dict (the rules of A16 and A?step, file half)."""
    bad = []
    if [t.get("key") for t in data.get("tracks", [])] != TRACK_KEYS:
        bad.append(f"tracks must be {TRACK_KEYS} in this order")
    steps = data.get("steps", [])
    if [s.get("key") for s in steps] != STEP_KEYS:
        bad.append(f"steps must be {STEP_KEYS} in this order")
    for s in steps:
        k = s.get("key")
        if s.get("shared") is True:
            if "cell" not in s or "cells" in s:
                bad.append(f"{k}: a shared step has one cell and no per-track cells")
                continue
        elif s.get("shared") is False:
            if "cells" not in s or "cell" in s or list(s["cells"]) != TRACK_KEYS:
                bad.append(f"{k}: a step that differs has one cell for each of {TRACK_KEYS}")
                continue
            lists = [sorted(c["files"]) for c in s["cells"].values()]
            if all(l == lists[0] for l in lists):
                bad.append(f"{k}: every track names the same files, so the step must be marked shared")
        else:
            bad.append(f"{k}: shared must be true or false")
            continue
        for t, c in cells_of(s):
            w = f"{k}.{t}" if t else k
            if not str(c.get("text", "")).strip():
                bad.append(f"{w}: no text")
            if len(c.get("facts", [])) > 3:
                bad.append(f"{w}: more than three facts")
            if c.get("picture") not in gen.PICTURES:
                bad.append(f"{w}: picture {c.get('picture')!r} is not allowed")
            if not c.get("files"):
                bad.append(f"{w}: names no file")
            named = set(c.get("files", []))
            for text in strings_of(c) if "picture_data" in c and "facts" in c and "title" in c else []:
                named |= set(PATH_IN_TEXT.findall(text))
                if SECRETISH.search(text):
                    bad.append(f"{w}: a key-shaped or account-number-shaped string in {text[:40]!r}")
            for f in sorted(named):
                if not (Path(root) / f).is_file():
                    bad.append(f"{w}: file {f} does not exist")
    return bad


# ---- green on the real file ---------------------------------------------------------------------------------------

def test_committed_file_equals_a_fresh_run():
    assert COMMITTED.exists(), "run: python scripts/cockpit_architecture.py"
    assert COMMITTED.read_text(encoding="utf-8") == gen.render(gen.build())


def test_check_flag_passes_on_the_committed_file():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "cockpit_architecture.py"), "--check"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_committed_file_breaks_no_rule():
    assert problems(load()) == []


def test_four_tracks_in_order_and_eight_steps_in_order():
    d = load()
    assert [t["key"] for t in d["tracks"]] == TRACK_KEYS
    assert [t["label"] for t in d["tracks"]] == ["ETF", "Stock", "Crypto", "Options"]
    assert [s["key"] for s in d["steps"]] == STEP_KEYS
    assert {s["key"] for s in d["steps"] if s["shared"]} == SHARED


def test_every_cell_has_text_up_to_three_facts_and_an_allowed_picture():
    for s in load()["steps"]:
        for t, c in cells_of(s):
            assert c["title"].strip() and c["text"].strip()
            assert len(gen.sentences(c["text"])) <= 2
            assert len(c["facts"]) <= 3 and all(f["label"] and f["value"] for f in c["facts"])
            assert c["picture"] in gen.PICTURES


def test_every_file_a_cell_or_its_card_names_exists():
    for s in load()["steps"]:
        for t, c in cells_of(s):
            named = set(c["files"])
            for text in strings_of(c):
                named |= set(PATH_IN_TEXT.findall(text))
            assert named, s["key"]
            for f in named:
                assert (ROOT / f).is_file(), f"{s['key']}.{t}: {f}"


def test_a_shared_step_has_one_cell_and_a_differing_step_differs_in_files():
    for s in load()["steps"]:
        if s["shared"]:
            assert "cell" in s and "cells" not in s
        else:
            assert list(s["cells"]) == TRACK_KEYS and "cell" not in s
            assert len({tuple(sorted(c["files"])) for c in s["cells"].values()}) > 1, s["key"]


def test_no_key_or_account_number_shaped_string_in_the_file():
    assert SECRETISH.search(COMMITTED.read_text(encoding="utf-8")) is None


def test_the_file_states_no_limit_value():
    # the limits live in limits.json: a dollar sign or a percent sign in a text would be one
    for s in load()["steps"]:
        for t, c in cells_of(s):
            for text in strings_of(c):
                assert "$" not in text and "%" not in text, (s["key"], t)


# ---- red on a planted bad structure -------------------------------------------------------------------------------

def planted(fn):
    d = copy.deepcopy(load())
    fn(d)
    return problems(d)


def step(d, key):
    return next(s for s in d["steps"] if s["key"] == key)


def test_red_a_file_that_does_not_exist():
    def f(d):
        step(d, "when")["cells"]["etf"]["files"].append("scripts/no_such_file.py")
    assert any("no_such_file.py does not exist" in p for p in planted(f))


def test_red_a_card_text_naming_a_file_that_does_not_exist():
    def f(d):
        step(d, "governor")["cell"]["text"] += " See engine/not_there.py."
    assert any("engine/not_there.py does not exist" in p for p in planted(f))


def test_red_a_shared_step_with_per_track_cells():
    def f(d):
        s = step(d, "governor")
        c = s.pop("cell")
        s["cells"] = {t: copy.deepcopy(c) for t in TRACK_KEYS}
    assert any("governor: a shared step has one cell" in p for p in planted(f))


def test_red_a_step_marked_shared_that_has_no_cell():
    def f(d):
        del step(d, "broker")["cell"]
    assert any("broker: a shared step has one cell" in p for p in planted(f))


def test_red_a_differing_step_whose_tracks_name_the_same_files():
    def f(d):
        c = step(d, "ledger")["cells"]
        c["stock"]["files"] = list(c["etf"]["files"])
        c["crypto"]["files"] = list(c["etf"]["files"])
        c["options"]["files"] = list(c["etf"]["files"])
    assert any("ledger: every track names the same files" in p for p in planted(f))


def test_red_a_differing_step_missing_a_track():
    def f(d):
        del step(d, "order")["cells"]["crypto"]
    assert any("order: a step that differs has one cell" in p for p in planted(f))


def test_red_empty_text():
    def f(d):
        step(d, "reads")["cells"]["stock"]["text"] = " "
    assert any("reads.stock: no text" in p for p in planted(f))


def test_red_four_facts():
    def f(d):
        c = step(d, "when")["cells"]["crypto"]
        c["facts"].append({"label": "x", "value": "y"})
    assert any("when.crypto: more than three facts" in p for p in planted(f))


def test_red_a_picture_outside_the_set():
    def f(d):
        step(d, "cockpit")["cell"]["picture"] = "pie"
    assert any("cockpit: picture 'pie' is not allowed" in p for p in planted(f))


def test_red_tracks_out_of_order_or_steps_swapped():
    assert planted(lambda d: d["tracks"].reverse())
    assert planted(lambda d: d["steps"].reverse())


def test_red_a_key_shaped_string():
    def f(d):
        step(d, "broker")["cell"]["facts"][0]["value"] = "A" * 20 + "b" * 20
    assert any("key-shaped" in p for p in planted(f))


def test_red_an_account_number_shaped_string():
    def f(d):
        step(d, "broker")["cell"]["facts"][0]["value"] = "12345678901"
    assert any("key-shaped or account-number-shaped" in p for p in planted(f))


def test_red_the_committed_file_not_equal_to_a_fresh_run(tmp_path):
    bad = tmp_path / "architecture.json"
    d = load()
    d["steps"][0]["cells"]["etf"]["text"] = "Changed by hand."
    bad.write_text(gen.render(d), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "cockpit_architecture.py"), "--check", "--out", str(bad)],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 1 and "differs" in r.stdout


# ---- the generator's own source rules, on a temp copy of the source ----------------------------------------------

def src():
    return json.loads(gen.SRC.read_text(encoding="utf-8"))


def test_generator_refuses_a_cell_naming_a_missing_file():
    s = src()
    s["cells"]["order"]["stock"]["files"].append("scripts/gone.py")
    with pytest.raises(ValueError, match="gone.py does not exist"):
        gen.build(src=s)


def test_generator_refuses_a_check_that_no_longer_holds(tmp_path):
    s = src()
    s["cells"]["when"]["etf"]["checks"].append({"file": "config/paper_rules.yaml", "contains": "no such line"})
    with pytest.raises(ValueError, match="does not contain"):
        gen.build(src=s)


def test_generator_refuses_an_absent_check_that_is_present():
    s = src()
    s["cells"]["order"]["etf"]["checks"].append({"file": "scripts/daily_paper_run.py", "absent": "governor"})
    with pytest.raises(ValueError, match="contains"):
        gen.build(src=s)


def test_generator_refuses_three_sentences_and_a_bad_picture():
    s = src()
    s["cells"]["governor"]["text"] = "One. Two. Three."
    s["cells"]["cockpit"]["picture"] = "pie"
    with pytest.raises(ValueError) as e:
        gen.build(src=s)
    assert "one or two sentences" in str(e.value) and "pie" in str(e.value)


def test_generator_refuses_a_missing_track_cell_and_an_unknown_step():
    s = src()
    del s["cells"]["ledger"]["crypto"]
    s["cells"]["extra"] = s["cells"]["governor"]
    with pytest.raises(ValueError) as e:
        gen.build(src=s)
    assert "ledger: needs exactly one cell" in str(e.value) and "unknown step" in str(e.value)


def test_generator_does_not_copy_the_checks():
    for s in load()["steps"]:
        for t, c in cells_of(s):
            assert set(c) == set(gen.CELL_KEYS), (s["key"], t)


def test_the_etf_order_run_schedule_is_the_workflows_one_cron_line():
    """The cockpit's ledgers check waits for the daily ETF run's next run, so the file carries that run's schedule."""
    cron = load()["schedules"]["etf_order_run"]
    body = (ROOT / ".github" / "workflows" / "paper-run.yml").read_text(encoding="utf-8")
    assert re.findall(r'^\s*-\s*cron:\s*"([^"]+)"', body, flags=re.M) == [cron]
    assert len(cron.split()) == 5
    assert set(load()["schedules"]) == set(gen.SCHEDULES)


def test_generator_refuses_a_schedule_that_is_not_the_workflows(tmp_path):
    s = src()
    s["schedules"]["etf_order_run"]["cron"] = "45 2 * * 2-6"
    with pytest.raises(ValueError, match="cron line"):
        gen.build(src=s)
    s = src()
    s["schedules"]["etf_order_run"]["file"] = ".github/workflows/no-such.yml"
    with pytest.raises(ValueError, match="missing file"):
        gen.build(src=s)
    s = src()
    del s["schedules"]
    with pytest.raises(ValueError, match="schedules"):
        gen.build(src=s)
    s = src()
    s["schedules"]["another"] = {"file": ".github/workflows/paper-run.yml", "cron": "15 1 * * 2-6"}
    with pytest.raises(ValueError, match="schedules"):
        gen.build(src=s)
    # a workflow with two cron lines names no single next run
    wf = tmp_path / ".github" / "workflows"
    wf.mkdir(parents=True)
    (wf / "two.yml").write_text('on:\n  schedule:\n    - cron: "15 1 * * 2-6"\n    - cron: "15 2 * * 2-6"\n', encoding="utf-8")
    assert gen.problems_in_schedules({"etf_order_run": {"file": ".github/workflows/two.yml", "cron": "15 1 * * 2-6"}}, tmp_path)

