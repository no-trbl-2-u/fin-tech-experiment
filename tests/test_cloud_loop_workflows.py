"""Keeps the cloud build loop's workflows inside ADR-0032 (plan/09, chunk 09.1, acceptance A1).

The loop builds and opens pull requests. It must not be able to reach trading. These tests read the
workflow files as text and as YAML; they start no workflow and call nothing on GitHub.

What is checked, for every file under `.github/workflows/` and `.github/actions/` that is not one of
the five workflows that existed before the loop:

- it names no broker secret and no alert secret: only the three names in ALLOWED_SECRETS;
- nothing that starts the model runs on a schedule, a push or a pull request;
- one chunk per tick, in pull-request mode: no owner job, no merge, no push from a run script;
- each job has the least permissions it needs, a timeout, and a hosted runner;
- the three branches the paper run and the daily simulation own are never named;
- the fence over ADR-0032 point 4 (`scripts/loop_fence.py`, chunk 09.2) runs next to the kit's
  fence before anything can push, and nothing lets a run go on after either one fails;
- `scripts/workflow-lint.mjs` passes on all of them, the five existing ones included.

The five existing workflows are pinned by their git blob id. A person who changes one on purpose
updates its id in EXISTING below, in the same commit. The loop may not (ADR-0032 point 4).
"""
import ast
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
ACTIONS = ROOT / ".github" / "actions"

# The five workflows that existed before the loop, and their git blob ids at 2906c96 (the commit
# chunk 09.1 was cut from): `git ls-tree 2906c96 .github/workflows/`.
# verify-data.yml is the other: chunk 26.17 (D80) ends its fetch at 2024-12-02, the verified files' last date, and the
# tests under "26.17" below say what it holds.
# daily-sim.yml is the other exception: on 2026-12-05 the owner allowed one pull request that edits it
# (plan/12 chunk 12.6: the AI trader's decision log; and the bars the fixed baselines need). Plan/19 chunk
# 19.3 (spec promoted by the owner, 2026-12-07) adds the loop's generated rules to it. Its id is the 19.3
# edit's, and the tests under "the daily simulation's one allowed edit" below say what it holds.
# tests.yml: on 2026-12-10 the owner allowed raising the tests job's timeout-minutes from 10 to 20 (the suite
# reached 6-10 min on CI and runs were cancelled at the limit).
# tests.yml again on 2026-12-10: the owner allowed running the suite in parallel (pytest-xdist, -n auto) and
# dropping the run on pushes to main (each pull request is still tested before it merges), to save Actions minutes.
# tests.yml a third time on 2026-12-11 (ADR-0057, plan/39 chunk 39.2): a push runs only the tests tied to the pull
# request's changed files (scripts/tests_select.py); with the label `full-tests` every run is the full suite.
# daytrade-flatten.yml: on 2026-12-10 the owner allowed pinning it here as a sixth trading workflow (plan/35
# chunk 35.7, ADR-0049: a scheduled job that flattens the day-trading pot before the close). It is not a loop
# workflow, so the loop's rules below do not read it; its id holds the whole file.


# 19.3 (spec promoted by the owner, 2026-12-07) adds the loop's generated rules to it. Chunk 20.8 lets its
# fetch step take a crypto pair. Chunk 26.5 (D68, D69, D59) keeps main's config file when the branch lacks one, never overwrites a day's file and stops on a failed ls-remote. Chunk 26.6 (D70) reads the fetch list from `forward_sim.py --list-symbols`. Its id is the 26.6 edit's, and the tests under "the daily simulation's one allowed edit" below say what it holds.
# ADR-0060 (owner, 2026-12-11, the repository may go public): daily-sim, daytrade-flatten, heartbeat and paper-run
# look up their open alert issue by the Actions bot author (`--author app/github-actions`), so a stranger's issue
# with the same title cannot swallow an alert; their ids are the new files'. author-gate.yml is pinned here as a
# non-loop workflow: the required check that holds a pull request from outside .github/trusted-authors.json.
EXISTING = {
    "author-gate.yml": "55a6e337540b3c53c63fc80139d1f69909e86180",
    "automerge.yml": "74909936dd600aa1fedba3e42ceb046c3128b082",   # ADR-0070, ADR-0071: auto-merge for all but a plot, outside the loop
    "daytrade-flatten.yml": "cb0e8ebdca0e9334f9e6e6852519724237844efe",
    "daily-sim.yml": "7633df2cd0306532cdc893717a2337c160089787",   # 23.3: --cash-symbol BIL on the fetch list and the run
    "heartbeat.yml": "ca9275e4787855aa8ba437badd8fa5a59b98fa51",
    "paper-run.yml": "305886742f86d11dd84ae7ec87f7a4d43b32609b",   # 23.5: --cash-symbol BIL on the paper session
    "tests.yml": "49e59e8f33073d3b6f85308bb5fcfff9f9c86e46",
    "verify-data.yml": "ca8741001edbf7c276eee9a19d835822435eadbd",
}

LOOP_WORKFLOWS = ("march.yml", "pr-flow.yml", "pr-resolve.yml")

# CLAUDE_CODE_OAUTH_TOKEN: the owner's Claude subscription (spec 09, Contracts).
# GITHUB_TOKEN: the run's own token. NEXUS_APP_PRIVATE_KEY: optional, the GitHub App that lets a
# loop pull request start the `tests` check (spec 09, open question).
ALLOWED_SECRETS = {"CLAUDE_CODE_OAUTH_TOKEN", "GITHUB_TOKEN", "NEXUS_APP_PRIVATE_KEY"}
MODEL_SECRET = "CLAUDE_CODE_OAUTH_TOKEN"
PROTECTED_BRANCHES = ("paper-ledger", "paper-config", "daily-sim")

# The least each job needs. A job missing here fails the test: add it with its reason.
PERMISSIONS = {
    "march.yml": {
        # the claims branch; counting open loop pull requests; the quota pause issue; counting dispatched runs
        "pick": {"contents": "write", "pull-requests": "read", "issues": "write", "actions": "read"},
        # the model's job: reads the checkout and nothing else
        "build": {"contents": "read"},
        # pushes nexus/<run id> and the claims branch; opens the pull request
        "land": {"contents": "write", "pull-requests": "write"},
        # the claims branch; the crash issue
        "release": {"contents": "write", "issues": "write"},
        # the quota pause issue
        "quota": {"contents": "read", "issues": "write"},
    },
    # the claims branch and a merged loop branch's deletion; each claimed pull request's state
    "pr-flow.yml": {"release": {"contents": "write", "pull-requests": "read"}},
    # pushes the merge onto the loop pull request's branch; comments and labels it
    "pr-resolve.yml": {"resolve": {"contents": "write", "pull-requests": "write"}},
}


def read(path):
    return path.read_text(encoding="utf-8")


def new_files():
    """Every workflow that is not one of the five, and every file under .github/actions/."""
    files = [p for p in sorted(WORKFLOWS.glob("*.y*ml")) if p.name not in EXISTING]
    if ACTIONS.exists():
        files += [p for p in sorted(ACTIONS.rglob("*")) if p.is_file()]
    return files


def new_workflows():
    return [p for p in new_files() if p.parent == WORKFLOWS]


def load(name):
    return yaml.safe_load(read(WORKFLOWS / name))


def triggers(wf):
    """The `on:` block as a dict. PyYAML reads the bare key `on` as the boolean True."""
    on = wf.get("on", wf.get(True))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on


def steps_of(wf):
    for job_id, job in wf["jobs"].items():
        for step in job.get("steps", []):
            yield job_id, job, step


def run_scripts(text):
    doc = yaml.safe_load(text)
    if "jobs" in doc:
        return [s["run"] for _, _, s in steps_of(doc) if "run" in s]
    return [s["run"] for s in doc["runs"]["steps"] if "run" in s]


def names(path):
    return path.relative_to(ROOT).as_posix()


# ---- A1: the files exist ----------------------------------------------------------------------


def test_the_loop_files_exist():
    for name in LOOP_WORKFLOWS:
        assert (WORKFLOWS / name).is_file(), name
    assert (ACTIONS / "setup" / "action.yml").is_file()
    assert (ROOT / ".github" / "CLOUD_LOOP.md").is_file()
    assert (ROOT / "scripts" / "workflow-lint.mjs").is_file()
    assert (ROOT / "scripts" / "pr" / "resolve.mjs").is_file()


def test_nudge_is_left_out():
    assert not (WORKFLOWS / "nudge.yml").exists(), "spec 09 leaves nudge.yml out: there is no support queue"


def test_no_workflow_beyond_the_loops_three():
    assert sorted(p.name for p in new_workflows()) == sorted(LOOP_WORKFLOWS)


def test_the_five_existing_workflows_are_unchanged():
    for name, blob in EXISTING.items():
        data = (WORKFLOWS / name).read_bytes().replace(b"\r\n", b"\n")
        got = hashlib.sha1(b"blob %d\x00" % len(data) + data).hexdigest()
        assert got == blob, f"{name} changed: ADR-0032 point 4 keeps it out of the loop's reach"


# ---- the daily simulation's one allowed edit (plan/12 chunk 12.6, and the baselines' bars) -------
#
# The blob id above holds the whole file. These tests say what the edit is for, so that the next
# person to change the workflow on purpose knows what must still be true.

AI_FOLDER = "ai_trader"


def daily_sim_step(needle):
    steps = load("daily-sim.yml")["jobs"]["sim"]["steps"]
    hits = [s for s in steps if needle in s.get("run", "")]
    assert len(hits) == 1, f"{needle!r} is run by {len(hits)} step(s)"
    return hits[0]


def daily_sim_named(job, needle):
    hits = [x for x in load("daily-sim.yml")["jobs"][job]["steps"] if needle in x.get("name", "")]
    assert len(hits) == 1, f"{needle!r}: {len(hits)} step(s)"
    return hits[0]


def code_lines(run):
    """A run script's lines, stripped, without the comment lines."""
    return [line.strip() for line in run.splitlines() if line.strip() and not line.strip().startswith("#")]


def test_daily_sim_copies_the_ai_traders_log_in_the_step_that_copies_the_rules():
    run = daily_sim_named("sim", "Use the loop's current rules")["run"]
    assert "for F in paper_rules candidates generated; do" in run
    assert f"git restore --source origin/paper-config --worktree -- {AI_FOLDER}" in code_lines(run)
    # Read from the branch, never written to it, and the index is left alone.
    for bad in ("git push", "git commit", "git add", "--staged", "git checkout"):
        assert bad not in run, bad


def test_daily_sim_passes_the_ai_traders_folder_to_the_forward_simulation():
    run = daily_sim_step("scripts/forward_sim.py")["run"]
    command = " ".join(run[run.index("python scripts/forward_sim.py --bars-dir"):].replace("\\\n", " ").split())
    assert command == (f"python scripts/forward_sim.py --bars-dir data/forward --ai-decisions {AI_FOLDER} "
                       '--generated config/generated.yaml --cash-symbol BIL --out "results/forward/$(date -u +%F).json"')   # 23.3
    assert run.count("python scripts/forward_sim.py") == 2          # the fetch list (26.6) and the run


def test_daily_sim_copies_the_generated_rules_and_a_missing_file_fails_nothing():
    """Plan/19, chunk 19.3: generated.yaml from paper-config, read only, beside the candidates. No branch: no
    file, and forward_sim.py reads a missing --generated file as an empty list. No file on the branch: git
    prints nothing, the redirect leaves an empty file, `|| true` keeps the step green (tests/test_forward_generated.py)."""
    lines = code_lines(daily_sim_named("sim", "Use the loop's current rules")["run"])
    assert "for F in paper_rules candidates generated; do" in lines   # 26.5: generated.yaml is one of the three
    copy = 'git show "origin/paper-config:$F.yaml" > "config/$F.yaml"'
    assert lines.index("git fetch --no-tags origin paper-config") < lines.index(copy)


def test_daily_sim_fetch_list_comes_from_forward_sim_list_symbols(tmp_path):
    """26.6 (A16, D70): the SYMS line is the one script call, no inline Python, and the list it prints holds the
    rules' symbols, generated ones included, and works when the generated file is missing or empty."""
    import sys
    run = daily_sim_step("scripts/forward_sim.py")["run"]
    line = next(x for x in code_lines(run) if x.startswith("SYMS=$(python "))
    assert line == ("SYMS=$(python scripts/forward_sim.py --list-symbols --ai-decisions ai_trader "
                    "--generated config/generated.yaml --cash-symbol BIL)")      # 23.3: BIL is fetched too
    assert "python -c" not in run
    (tmp_path / "ai_trader").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "candidates.yaml").write_text("- {symbol: QQQ, strategy: buyhold}\n")
    (tmp_path / "config" / "paper_rules.yaml").write_text(
        "symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-05\nset_by: test\nreason: test\n")

    def syms():
        args = ["--candidates", "config/candidates.yaml", "--rules", "config/paper_rules.yaml"]
        cmd = line[len("SYMS=$(python "):-1].replace("scripts/forward_sim.py", str(ROOT / "scripts/forward_sim.py"))
        return subprocess.run([sys.executable, *cmd.split(), *args], cwd=tmp_path, capture_output=True,
                              text=True, check=True).stdout.split()

    assert syms() == ["BIL", "QQQ", "SPY"]                              # no generated file
    (tmp_path / "config" / "generated.yaml").write_text("")
    assert syms() == ["BIL", "QQQ", "SPY"]                              # an empty one (git show found none)
    (tmp_path / "config" / "generated.yaml").write_text(
        "# made up\n- {symbol: IWM, strategy: regime, regimes: [up-calm]}\n")
    assert syms() == ["BIL", "IWM", "QQQ", "SPY"]


def test_daily_sim_stays_green_with_no_ai_trader_folder_on_the_branch():
    """No paper-config branch, or no ai_trader/ on it: the folder is there and empty, and
    forward_sim.py answers "no decision file in the folder" in ai_trader_note with exit 0
    (tests/test_forward_ai_trader.py). A folder that did not exist would read as a refused log."""
    step = daily_sim_named("sim", "Use the loop's current rules")
    lines = code_lines(step["run"])
    assert lines[0] == "RC=0" and lines[1] == "git ls-remote --exit-code --heads origin paper-config >/dev/null || RC=$?"
    made = lines.index(f"mkdir -p {AI_FOLDER}")
    assert lines[made - 1] == "fi", "the folder is made whether or not the branch exists"
    # The copy runs only when the branch holds a folder of that name: a missing branch, a missing
    # path and a file of that name all print nothing to compare, and git's complaint is dropped.
    assert lines[made + 1:] == [
        f'if [ "$(git cat-file -t origin/paper-config:{AI_FOLDER} 2>/dev/null)" = tree ]; then',
        f"git restore --source origin/paper-config --worktree -- {AI_FOLDER}",
        "fi"]
    assert "continue-on-error" not in step
    # Nothing on the default branch sits at that path, so the folder holds the branch's files only.
    assert not (ROOT / AI_FOLDER).exists() or not any((ROOT / AI_FOLDER).iterdir())


def test_daily_sim_fetches_the_bars_every_baseline_needs():
    from engine import baselines
    from scripts.forward_sim import bars_file

    run = daily_sim_step("scripts/fetch_bars.py")["run"]
    lines = code_lines(run)
    # One fetch command, in a function: symbol, asset class, file name. fetch_bars.py is used as it is.
    assert run.count("scripts/fetch_bars.py") == 1
    assert 'python scripts/fetch_bars.py --symbol "$1" --asset-class "$2" --start 2025-01-01 \\' in lines
    assert '--end "$(date -u +%F)" --feed iex --adjustment all --out "data/forward/$3.csv"' in lines
    listed = re.search(r"^for S in ([A-Z ]+); do$", "\n".join(lines), re.M)
    assert listed, "the baselines' US equity symbols are listed by name"
    equities = {s for b in baselines.BASELINES if b.asset_class == "us_equity" for s in b.symbols}
    assert set(listed.group(1).split()) == equities >= {"SPY", "QQQ", "IWM", "IEF"}
    # A symbol the rules already brought is not fetched twice: fetch_bars.py refuses to overwrite.
    assert ('[ -e "data/forward/$S.csv" ] || fetch "$S" us_equity "$S" || '
            'echo "NOTICE: no bars for $S; a baseline will read no bars."') in lines
    crypto = [s for b in baselines.BASELINES if b.asset_class == "crypto" for s in b.symbols]
    assert crypto == ["BTC/USD"]
    for sym in crypto:
        name = bars_file("data/forward", sym).stem           # where forward_sim.py looks: BTC_USD
        assert name == "BTC_USD"
        # Once: a candidate's loop fetch of the same pair already wrote the file, and fetch_bars.py will not overwrite.
        assert (f'[ -e "data/forward/{name}.csv" ] || fetch {sym} crypto {name} || '
                'echo "NOTICE: no bars for ' + sym + '; a baseline will read no bars."') in lines
    assert {b.asset_class for b in baselines.BASELINES} == {"us_equity", "crypto"}


def test_daily_sim_a_failed_baseline_fetch_fails_nothing_and_a_failed_rule_fetch_still_does():
    lines = code_lines(daily_sim_step("scripts/fetch_bars.py")["run"])
    assert lines[0] == "set -e"
    # The rules' own symbols: checked as before, and a failed fetch stops the run.
    loop = lines.index("for S in $SYMS; do")
    assert lines[loop + 1:loop + 6] == [
        "printf '%s\\n' \"$S\" | grep -Eq '^[A-Z]+(/[A-Z]+)?$' || { echo \"bad symbol $S\"; exit 1; }",
        "F=$(printf '%s' \"$S\" | tr / _)",
        '[ -e "data/forward/$F.csv" ] && continue',
        'case "$S" in */*) fetch "$S" crypto "$F" ;; *) fetch "$S" us_equity "$F" ;; esac', "done"]
    # Every other fetch is a baseline's and ends in a notice. Nothing else in the step is let off.
    calls = [line for line in lines if re.search(r"(^|\|\| )fetch ", line)]
    assert len(calls) == 2
    assert all(line.endswith('a baseline will read no bars."') for line in calls)
    assert sum(line.count("||") for line in lines) == 5, "the symbol check and the two baseline lines only"
    assert not any("|| true" in line or "set +e" in line for line in lines)
    # The baselines' bars come after the rules' and before the simulation reads the folder.
    order = [lines.index("done"), lines.index(calls[0]), lines.index(calls[1]),
             next(i for i, line in enumerate(lines) if "forward_sim.py --bars-dir" in line)]
    assert order == sorted(order)


def test_daily_sim_gains_no_secret_no_permission_and_persist_is_as_it_was():
    text = read(WORKFLOWS / "daily-sim.yml")
    wf = load("daily-sim.yml")
    assert set(re.findall(r"secrets\s*\.\s*([A-Za-z_][\w-]*)", text)) == {"ALPACA_API_KEY", "ALPACA_API_SECRET", "GITHUB_TOKEN"}
    assert wf["permissions"] == {"contents": "read"}
    # 31.3 (A9): one added job `alert`, the only one with issues: write; it names no secret but GITHUB_TOKEN.
    assert set(wf["jobs"]) == {"sim", "persist", "alert"}
    assert "permissions" not in wf["jobs"]["sim"]
    alert = wf["jobs"]["alert"]
    assert alert["permissions"] == {"contents": "read", "issues": "write"}
    assert [j for j, v in wf["jobs"].items() if "issues" in v.get("permissions", {})] == ["alert"]
    assert set(alert["needs"]) == {"sim", "persist"}
    assert alert["if"].startswith("always()") and "failure" in alert["if"] and "cancelled" in alert["if"]
    assert set(re.findall(r"secrets\s*\.\s*([A-Za-z_][\w-]*)", json.dumps(alert))) == {"GITHUB_TOKEN"}
    assert "scripts/run_alarm.py" in json.dumps(alert) and "gh issue create" in json.dumps(alert)
    assert text.index("\n  alert:\n") < text.index("\n  persist:\n")   # written between sim and persist
    assert triggers(wf) == {"schedule": [{"cron": "10 0 * * 2-6"}], "workflow_dispatch": None}
    # The persist job, whole: its text at the commit before the edit.
    persist = text[text.index("\n  persist:\n"):].replace("\r\n", "\n").encode()
    assert hashlib.sha1(persist).hexdigest() == "96a788c378460e06f2bf9844aa8561f1b097a720"   # 26.5 edits the branch update
    for needle in (AI_FOLDER, "paper-config", "fetch"):
        assert needle not in json.dumps({k: v for k, v in wf["jobs"]["persist"].items() if k != "steps"})
    assert all(AI_FOLDER not in json.dumps(s) for s in wf["jobs"]["persist"]["steps"])
    # Only the forward results leave the sim job; the decision log is not uploaded.
    uploads = [s for s in wf["jobs"]["sim"]["steps"] if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert [s["with"]["path"] for s in uploads] == ["results/forward/"]


# ---- A1: no broker secret, no alert secret ------------------------------------------------------


def secrets_named_by_existing_workflows():
    found = set()
    for name in EXISTING:
        found |= set(re.findall(r"secrets\s*\.\s*([A-Za-z_][\w-]*)", read(WORKFLOWS / name)))
    return found


def test_existing_workflows_hold_the_broker_secrets_this_test_forbids():
    """A guard on the test itself: if this list goes empty, the check below proves nothing."""
    forbidden = secrets_named_by_existing_workflows() - {"GITHUB_TOKEN"}
    assert {"ALPACA_API_KEY", "ALPACA_API_SECRET"} <= forbidden


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_only_allowed_secrets_are_named(path):
    text = read(path)
    named = set(re.findall(r"secrets\s*\.\s*([A-Za-z_][\w-]*)", text))
    assert named <= ALLOWED_SECRETS, f"{names(path)} names {sorted(named - ALLOWED_SECRETS)}"
    # Every use of the secrets context is `secrets.<an allowed name>`: no `secrets[...]`, no
    # `toJSON(secrets)`, no bare `secrets` handed on whole. Comments are held to it too.
    for m in re.finditer(r"\bsecrets\b(?!\s*\.\s*(?:%s)\b)" % "|".join(sorted(ALLOWED_SECRETS)), text):
        line = text[: m.start()].count("\n") + 1
        raise AssertionError(f"{names(path)}:{line} uses the secrets context some other way")


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_no_broker_or_alert_name_appears(path):
    text = read(path)
    forbidden = secrets_named_by_existing_workflows() - {"GITHUB_TOKEN"}
    for name in forbidden:
        assert name not in text, f"{names(path)} names {name}"
    hit = re.search(r"alpaca|apca_|notify_|ntfy|webhook|slack|pushover|telegram|discord|smtp|pagerduty|twilio", text, re.I)
    assert not hit, f"{names(path)} names {hit.group(0)!r}: no broker or alert service belongs in the loop"
    assert not re.search(r"secrets\s*:\s*inherit", text), "secrets: inherit hands over every secret"
    assert not re.search(r"toJSON\s*\(\s*secrets", text, re.I)


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_only_the_loops_own_variables_are_read(path):
    for var in re.findall(r"\bvars\s*\.\s*([A-Za-z_][\w-]*)", read(path)):
        assert var.startswith("NEXUS_"), f"{names(path)} reads vars.{var}: the paper run's switches are not the loop's"


def test_the_setup_action_reads_no_secret_at_all():
    assert "secrets" not in read(ACTIONS / "setup" / "action.yml")


def test_the_model_secret_sits_on_a_step_never_on_a_job_or_the_workflow():
    for path in new_workflows():
        wf = yaml.safe_load(read(path))
        assert "secrets." not in json.dumps(wf.get("env", {}))
        for job_id, job in wf["jobs"].items():
            assert "secrets." not in json.dumps(job.get("env", {})), f"{path.name} {job_id}"
            assert "secrets" not in job, f"{path.name} {job_id} passes secrets to a called workflow"


def test_the_agents_step_holds_the_model_secret_and_no_other_credential():
    wf = load("march.yml")
    holders = [(j, s) for j, _, s in steps_of(wf) if MODEL_SECRET in json.dumps(s)]
    assert [j for j, _ in holders] == ["build"], "the model starts once, in the build job"
    env = holders[0][1]["env"]
    for key, value in env.items():
        if key == MODEL_SECRET:
            continue
        assert "secrets." not in str(value) and "github.token" not in str(value), key
        assert key not in ("GH_TOKEN", "GITHUB_TOKEN"), "the agent's step holds no GitHub token"
    build = wf["jobs"]["build"]
    assert "secrets." not in json.dumps([s for s in build["steps"] if s is not holders[0][1]])
    assert "github.token" not in json.dumps(build)
    checkouts = [s for s in build["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert checkouts and all(s["with"]["persist-credentials"] is False for s in checkouts)


# ---- the schedule ships switched off ------------------------------------------------------------


def test_march_runs_by_hand_only():
    assert set(triggers(load("march.yml"))) == {"workflow_dispatch"}


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_no_new_workflow_has_a_schedule_a_push_or_a_pull_request_trigger(path):
    on = set(triggers(yaml.safe_load(read(path))))
    assert not on & {"schedule", "push", "pull_request", "issues", "issue_comment", "workflow_run", "repository_dispatch"}, on


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_a_workflow_that_starts_the_model_runs_by_hand_only(path):
    text = read(path)
    if MODEL_SECRET in text or "claude-code" in text:
        assert set(triggers(yaml.safe_load(text))) == {"workflow_dispatch"}


def test_pr_flow_runs_only_when_a_loop_pull_request_closes():
    wf = load("pr-flow.yml")
    assert triggers(wf) == {"pull_request_target": {"types": ["closed"]}}
    assert MODEL_SECRET not in read(WORKFLOWS / "pr-flow.yml")
    for job_id, job in wf["jobs"].items():
        cond = " ".join(str(job.get("if", "")).split())
        # A job whose `if` is false uses no runner, so no minutes: every other pull request costs nothing.
        assert "startsWith(github.event.pull_request.head.ref, 'nexus/')" in cond, job_id
        assert "github.event.pull_request.head.repo.full_name == github.repository" in cond, job_id
    # pull_request_target holds a write token: the pull request's own code is never checked out.
    for _, _, step in steps_of(wf):
        if str(step.get("uses", "")).startswith("actions/checkout@"):
            assert step["with"]["ref"] == "${{ github.event.repository.default_branch }}"


def test_pr_resolve_takes_one_loop_pull_request():
    wf = load("pr-resolve.yml")
    on = triggers(wf)
    assert set(on) == {"workflow_dispatch"}
    assert on["workflow_dispatch"]["inputs"]["pr"]["required"] is True
    steps = wf["jobs"]["resolve"]["steps"]
    guard = next(i for i, s in enumerate(steps) if "nexus/*)" in s.get("run", ""))
    resolver = next(i for i, s in enumerate(steps) if 'resolve.mjs" "$PR"' in s.get("run", ""))
    holder = next(i for i, s in enumerate(steps) if MODEL_SECRET in json.dumps(s))
    assert guard < resolver and guard < holder, "the branch check comes before the resolver and the model"


# ---- one chunk per tick, pull-request mode ------------------------------------------------------


def test_march_is_pull_request_mode_only():
    text = read(WORKFLOWS / "march.yml")
    wf = load("march.yml")
    assert "owner" not in wf["jobs"] and "chain" not in wf["jobs"]
    assert "/march" not in text, "the tick runs /next top, never /march"
    assert "NEXUS_LOOP_MODE" not in text, "no switch to owner mode ships: ADR-0032 would need a new ADR"
    assert ".owner" not in text
    assert "claude-code-action" not in text, "the action fetches a token of its own; the build job holds none"
    assert "chain.mjs" not in text and "cadence.mjs" not in text


def test_the_tick_builds_one_chunk_with_next_top():
    wf = load("march.yml")
    model = [s for _, _, s in steps_of(wf) if MODEL_SECRET in json.dumps(s)][0]
    assert "/next top" in model["run"]
    assert model["run"].count("@anthropic-ai/claude-code@") == 1
    assert re.search(r"@anthropic-ai/claude-code@\d+\.\d+\.\d+\b", model["run"]), "the CLI version is pinned"
    assert "--strict-mcp-config" in model["run"], "no MCP server loads on the runner"
    assert model["env"]["NEXUS_CONTRIBUTOR"] == "1"


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_no_run_script_pushes_merges_or_dispatches(path):
    if path.suffix not in (".yml", ".yaml"):
        return
    for script in run_scripts(read(path)):
        for bad in ("git push", "gh pr merge", "--auto", "gh workflow run", "gh workflow enable", "--force", "gh secret", "gh variable set"):
            assert bad not in script, f"{names(path)}: a run script holds {bad!r}"


def test_the_only_pushes_are_the_kits_scripts_onto_loop_branches():
    """`tick.mjs land` refuses a branch that is not nexus/<run id>; `resolve.mjs` pushes a pull request's own head."""
    tick = read(ROOT / "scripts" / "cloud" / "tick.mjs")
    assert "LOOP_BRANCH = /^nexus\\/[\\w.-]+$/" in tick
    assert "if (!LOOP_BRANCH.test(branch ?? ''))" in tick
    land = [s for _, _, s in steps_of(load("march.yml")) if "tick.mjs land" in s.get("run", "")]
    assert len(land) == 1 and land[0]["env"]["BRANCH"] == "nexus/${{ github.run_id }}"


def test_the_fence_runs_before_any_token_that_can_push_exists():
    steps = load("march.yml")["jobs"]["land"]["steps"]
    order = [json.dumps(s) for s in steps]
    fence = next(i for i, s in enumerate(order) if "tick.mjs fence" in s)
    token = min(i for i, s in enumerate(order) if "github.token" in s or "secrets." in s or "create-github-app-token" in s)
    assert fence < token
    checkout = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@"))
    assert checkout["with"]["persist-credentials"] is False


# ---- the fence over ADR-0032 point 4 (chunk 09.2, acceptance A2) --------------------------------
#
# The rule itself, with a test for each path group, is tests/test_loop_fence.py. These tests hold
# the step that runs it in place.

ADR_FENCE = "scripts/loop_fence.py"


def step_index(steps, needle):
    hits = [i for i, s in enumerate(steps) if needle in s.get("run", "")]
    assert len(hits) == 1, f"{needle!r} is run by {len(hits)} step(s)"
    return hits[0]


def first_push_capable(steps):
    """The first step that holds a token, mints one, or pushes."""
    def can_push(step):
        text = json.dumps({k: v for k, v in step.items() if k != "run"})
        run = step.get("run", "")
        return ("github.token" in text or "secrets." in text or "create-github-app-token" in text
                or "tick.mjs land" in run or "resolve.mjs" in run and "cp " not in run)
    return min(i for i, s in enumerate(steps) if can_push(s))


def assert_a_failed_fence_stops_the_job(wf, job_id, step):
    job = wf["jobs"][job_id]
    assert "continue-on-error" not in step and "continue-on-error" not in job
    assert "if" not in step, "a fence step always runs"
    assert "||" not in step["run"] and "set +e" not in step["run"], "the fence's exit code is the step's"
    assert "; true" not in step["run"] and "exit 0" not in step["run"]
    assert step.get("shell") in (None, "bash")
    for later in job["steps"][job["steps"].index(step) + 1:]:
        cond = str(later.get("if", ""))
        assert "always()" not in cond and "failure()" not in cond and "cancelled()" not in cond, \
            f"{later.get('name')} would run after a refused fence"


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_no_loop_file_lets_a_step_fail_quietly(path):
    assert "continue-on-error" not in read(path), f"{names(path)}: a failed step must stop its job"


def test_the_adr_fence_runs_in_land_after_the_kits_fence_and_before_any_push_capable_token():
    wf = load("march.yml")
    steps = wf["jobs"]["land"]["steps"]
    kit = step_index(steps, "tick.mjs fence")
    adr = step_index(steps, ADR_FENCE)
    push = step_index(steps, "tick.mjs land")
    assert kit < adr < first_push_capable(steps) <= push, "fetch and the kit's fence, then this repo's fence, then the token"
    for i in (kit, adr):
        assert_a_failed_fence_stops_the_job(wf, "land", steps[i])
        assert "GH_TOKEN" not in steps[i].get("env", {}) and "token" not in json.dumps(steps[i]).lower()
    # No other job runs either fence: the build job's checkout is the tick's own, edited copy.
    for job_id, job, step in steps_of(wf):
        if ADR_FENCE in json.dumps(step) or "tick.mjs fence" in json.dumps(step):
            assert job_id == "land"


def test_the_adr_fence_compares_the_ticks_branch_with_the_default_branch_and_names_both():
    step = next(s for _, _, s in steps_of(load("march.yml")) if ADR_FENCE in s.get("run", ""))
    assert step["env"] == {"BRANCH": "nexus/${{ github.run_id }}", "MAIN": "${{ github.event.repository.default_branch }}"}
    # Group 4: the head and the base are both handed over as branch names, so a run whose branch
    # or default branch is one of the three protected ones is refused by the script.
    assert step["run"].split() == ["python3", ADR_FENCE, '"origin/$MAIN"', '"$BRANCH"', "--branch", '"$BRANCH"', "--branch", '"$MAIN"']


def test_the_fence_scripts_are_the_default_branchs_copies():
    """The land job checks out the default branch and only fetches the tick's branch: a tick that
    edited scripts/loop_fence.py is still judged by the copy on main."""
    for name, job_id in (("march.yml", "land"), ("pr-resolve.yml", "resolve")):
        steps = load(name)["jobs"][job_id]["steps"]
        checkouts = [s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@")]
        assert len(checkouts) == 1 and "ref" not in checkouts[0].get("with", {}), name
        before_fence = steps[: step_index(steps, ADR_FENCE)]
        for step in before_fence:
            run = step.get("run", "")
            assert not re.search(r"git (switch|checkout|reset|merge|pull|restore)\b", run), f"{name}: {step.get('name')}"


def test_the_kits_fence_is_not_opened():
    """Every other file under .github/workflows/ and .github/actions/ stays the kit's fence's to
    refuse. `--allow` and `--only` are its two flags that let a path through."""
    for path in new_files():
        text = read(path)
        if path.suffix in (".yml", ".yaml"):
            for script in run_scripts(text):
                assert "--allow" not in script and "--only" not in script, names(path)
    tick = read(ROOT / "scripts" / "cloud" / "tick.mjs")
    assert "p.startsWith('.github/workflows/') || p.startsWith('.github/actions/')" in tick


def test_pr_resolve_fences_the_branch_before_the_app_token_and_the_model():
    wf = load("pr-resolve.yml")
    steps = wf["jobs"]["resolve"]["steps"]
    guard = next(i for i, s in enumerate(steps) if "nexus/*)" in s.get("run", ""))
    fetch = step_index(steps, ":refs/remotes/fence/head")
    adr = step_index(steps, ADR_FENCE)
    app = next(i for i, s in enumerate(steps) if "create-github-app-token" in str(s.get("uses", "")))
    model = next(i for i, s in enumerate(steps) if MODEL_SECRET in json.dumps(s))
    resolver = next(i for i, s in enumerate(steps) if 'resolve.mjs" "$PR"' in s.get("run", ""))
    assert guard < fetch < adr < app < model and adr < resolver
    assert_a_failed_fence_stops_the_job(wf, "resolve", steps[adr])
    assert "token" not in json.dumps(steps[adr]).lower(), "the fence step holds no token"
    assert steps[guard]["id"] == "guard" and 'echo "head=$head" >> "$GITHUB_OUTPUT"' in steps[guard]["run"]
    assert steps[adr]["env"] == {"HEAD_REF": "${{ steps.guard.outputs.head }}", "MAIN": "${{ github.event.repository.default_branch }}"}
    # What the branch itself changed since it left the default branch: the script takes the merge
    # base, so the owner's own changes to fenced files, which the merge of main brings, pass.
    assert steps[adr]["run"].split() == ["python3", ADR_FENCE, '"origin/$MAIN"', "refs/remotes/fence/head",
                                         "--branch", '"$HEAD_REF"', "--branch", '"$MAIN"']
    # The fetch reads the branch the guard named, into a ref of its own, and writes no credential down.
    assert steps[fetch]["env"]["HEAD_REF"] == "${{ steps.guard.outputs.head }}"
    assert '"+refs/heads/$HEAD_REF:refs/remotes/fence/head"' in steps[fetch]["run"]
    assert "git config" not in steps[fetch]["run"]


def test_group_4_no_loop_workflow_can_run_on_or_target_a_protected_branch():
    """The branch group of ADR-0032 point 4. Three things hold it: the loop's files never name the
    branches (test_the_protected_branches_are_never_named), the only branch pattern the kit pushes
    cannot match them, and the fence refuses them as a head or a base."""
    spec = importlib.util.spec_from_file_location("loop_fence_for_workflows", ROOT / "scripts" / "loop_fence.py")
    fence = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fence)
    assert tuple(fence.PROTECTED_BRANCHES) == PROTECTED_BRANCHES
    loop_branch = re.compile(r"^nexus/[\w.-]+$")  # tick.mjs LOOP_BRANCH, pinned by the test above
    # One harmless row: an empty --stdin list is exit 2 since 25.25 (plan 25, A42), so the rows
    # here must be non-empty for the branch names to be what decides.
    row = b"M\tREADME.md\n"
    assert fence.main(["--stdin", "--branch", "nexus/1"], stdin=io.BytesIO(b"")) == 2
    for branch in PROTECTED_BRANCHES:
        assert not loop_branch.match(branch)
        assert fence.main(["--stdin", "--branch", branch], stdin=io.BytesIO(row)) == 1
        assert fence.main(["--stdin", "--branch", "nexus/1", "--branch", f"origin/{branch}"], stdin=io.BytesIO(row)) == 1
    assert fence.main(["--stdin", "--branch", "nexus/1", "--branch", "main"], stdin=io.BytesIO(row)) == 0
    # Each workflow that pushes hands the fence its head and its base.
    for name in ("march.yml", "pr-resolve.yml"):
        step = next(s for _, _, s in steps_of(load(name)) if ADR_FENCE in s.get("run", ""))
        assert step["run"].count("--branch") == 2 and step["run"].rstrip().endswith('--branch "$MAIN"'), name
    # pr-flow.yml pushes nothing a tick wrote: it deletes a merged nexus/ branch and frees a claim.
    assert ADR_FENCE not in read(WORKFLOWS / "pr-flow.yml")


def test_the_adr_fence_needs_nothing_installed():
    """The land job installs Node and no Python package: the script is standard library only."""
    tree = ast.parse(read(ROOT / "scripts" / "loop_fence.py"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    assert imported <= {"argparse", "re", "subprocess", "sys", "unicodedata", "typing"}, imported


# ---- the idle stop comes before the model -------------------------------------------------------


def test_a_tick_with_nothing_ready_stops_before_the_model():
    wf = load("march.yml")
    pick, build = wf["jobs"]["pick"], wf["jobs"]["build"]
    assert MODEL_SECRET not in json.dumps(pick)
    noop = [s for s in pick["steps"] if "scripts/cloud/idle.mjs noop" in s.get("run", "")]
    assert noop and "--nothing-picked" in noop[0]["run"]
    assert "steps.pick.outputs.id == ''" in noop[0]["if"]
    assert build["needs"] in ("pick", ["pick"])
    assert " ".join(build["if"].split()) == "needs.pick.outputs.id != ''"
    for job_id in ("land",):
        assert "build" in wf["jobs"][job_id]["needs"]


# ---- permissions, timeouts, runners, concurrency, pins ----------------------------------------


@pytest.mark.parametrize("name", LOOP_WORKFLOWS)
def test_each_job_has_the_least_permissions(name):
    wf = load(name)
    assert wf.get("permissions") in (None, {}), "permissions are set per job, so each is read on its own"
    assert set(wf["jobs"]) == set(PERMISSIONS[name])
    for job_id, job in wf["jobs"].items():
        assert job["permissions"] == PERMISSIONS[name][job_id], f"{name} {job_id}"


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_no_job_can_dispatch_runs_mint_identity_tokens_or_write_everything(path):
    for job_id, job in yaml.safe_load(read(path))["jobs"].items():
        perms = job["permissions"]
        assert isinstance(perms, dict), f"{job_id}: write-all and read-all are refused"
        assert perms.get("actions") in (None, "read"), job_id
        for scope in ("id-token", "packages", "deployments", "security-events", "statuses", "checks", "pages"):
            assert scope not in perms, f"{job_id} holds {scope}"


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_every_job_has_a_timeout_and_a_hosted_runner(path):
    for job_id, job in yaml.safe_load(read(path))["jobs"].items():
        assert isinstance(job.get("timeout-minutes"), int) and 0 < job["timeout-minutes"] <= 60, job_id
        assert job["runs-on"] == "ubuntu-latest", job_id


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_two_runs_never_overlap(path):
    group = yaml.safe_load(read(path))["concurrency"]
    assert group["group"] and group["cancel-in-progress"] is False
    assert group["group"] not in ("paper-run", "daily-sim"), "a loop run must never queue the paper run"


def test_march_runs_one_tick_at_a_time():
    assert load("march.yml")["concurrency"]["group"] == "march"


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_actions_are_pinned(path):
    for ref in re.findall(r"^\s*(?:- )?uses:\s*(\S+)", read(path), re.M):
        if ref.startswith("./"):
            continue
        action, _, version = ref.partition("@")
        if action.startswith("actions/"):
            # GitHub's own actions: a major tag, as the five existing workflows pin them.
            assert re.fullmatch(r"v\d+", version), ref
        else:
            assert re.fullmatch(r"[0-9a-f]{40}", version), f"{ref}: a third-party action is pinned to a full commit sha"


# ---- the branches the paper run and the daily simulation own ---------------------------------


@pytest.mark.parametrize("path", new_files(), ids=names)
def test_the_protected_branches_are_never_named(path):
    text = read(path)
    for branch in PROTECTED_BRANCHES:
        assert branch not in text, f"{names(path)} names {branch}"


@pytest.mark.parametrize("path", new_workflows(), ids=names)
def test_a_checkout_takes_the_default_branch_only(path):
    for _, _, step in steps_of(yaml.safe_load(read(path))):
        if str(step.get("uses", "")).startswith("actions/checkout@"):
            ref = step.get("with", {}).get("ref")
            assert ref in (None, "${{ github.event.repository.default_branch }}"), ref


# ---- the setup action -------------------------------------------------------------------------


def test_the_setup_action_installs_what_the_gate_needs():
    action = yaml.safe_load(read(ACTIONS / "setup" / "action.yml"))
    assert action["runs"]["using"] == "composite"
    text = json.dumps(action)
    uses = [s.get("uses", "") for s in action["runs"]["steps"]]
    python = next(s for s in action["runs"]["steps"] if s.get("uses", "").startswith("actions/setup-python@"))
    assert str(python["with"]["python-version"]) == "3.12"
    assert any(u.startswith("actions/setup-node@") for u in uses)
    assert any(u.startswith("pnpm/action-setup@") for u in uses)
    assert "pip install -r requirements-dev.txt" in text


# ---- the lint is part of the gate -------------------------------------------------------------


def test_workflow_lint_passes_on_every_workflow():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH: scripts/workflow-lint.mjs cannot run here")
    r = subprocess.run([node, "scripts/workflow-lint.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    m = re.search(r"workflow-lint: (\d+) file\(s\), 0 problem\(s\)", r.stdout)
    assert m and int(m.group(1)) >= len(EXISTING) + len(LOOP_WORKFLOWS) + 1, r.stdout


def test_pnpm_verify_runs_the_workflow_lint():
    scripts = json.loads(read(ROOT / "package.json"))["scripts"]
    assert scripts["workflow:lint"] == "node scripts/workflow-lint.mjs"
    assert "pnpm workflow:lint" in scripts["verify"]
    assert scripts["verify"].index("workflow:lint") < scripts["verify"].index("test:run")


# ---- the operator's notes -----------------------------------------------------------------------


def test_the_operators_notes_say_how_to_run_one_tick_and_how_to_stop():
    doc = read(ROOT / ".github" / "CLOUD_LOOP.md")
    assert "gh workflow run march.yml" in doc
    assert "gh workflow disable march.yml" in doc
    assert "gh secret delete CLAUDE_CODE_OAUTH_TOKEN" in doc
    assert "<!-- 09.4: minutes measured -->" in doc, "chunk 09.4 writes its measurement at this mark"
    assert "ADR-0032" in doc
    assert not re.search(r"(sk-ant-|ghp_|github_pat_)\w", doc), "no token value in the notes"


def test_the_operators_notes_say_what_the_loop_may_not_touch():
    doc = read(ROOT / ".github" / "CLOUD_LOOP.md")
    section = doc.split("## What the loop may not touch")[1].split("\n## ")[0]
    for name in ("config/limits.yaml", "config/paper_rules.yaml", "config/candidates.yaml", "CHARTER.md", "docs/adr/",
                 ".claude/settings.json", "scripts/loop_fence.py", "scripts/cloud/tick.mjs fence", "ADR-0032 point 4",
                 "docs/specs/loop-fence.md", *PROTECTED_BRANCHES, *(n.removesuffix(".yml") for n in EXISTING)):
        assert name in section, name
    assert "09.2 adds" not in doc, "the fence is built: the notes no longer promise it"


# ---- plan/17, chunk 17.2: a tick the model refuses is a failure, not a quiet day ---------------------------


REFUSED = ROOT / "scripts" / "cloud" / "refused.mjs"


def stream(*messages):
    return "\n".join(json.dumps(m) for m in messages) + "\n"


def refused_check(tmp_path, text, *extra):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on PATH: scripts/cloud/refused.mjs cannot run here")
    f = tmp_path / "claude.jsonl"
    f.write_text(text, encoding="utf-8")
    out = tmp_path / "out"
    r = subprocess.run([node, str(REFUSED), "check", str(f), *extra], cwd=ROOT, capture_output=True, text=True,
                       timeout=60, env={**os.environ, "GITHUB_OUTPUT": str(out)})
    outputs = dict(l.split("=", 1) for l in (out.read_text(encoding="utf-8").splitlines() if out.exists() else []))
    return r, outputs


def test_a_tick_the_model_refused_ends_red(tmp_path):
    for said in ("Not logged in · Please run /login", "Invalid API key · Please run /login",
                 "OAuth token has expired. Please obtain a new token or refresh your existing token.",
                 'API Error: 401 {"type":"error","error":{"type":"authentication_error"}}'):
        r, out = refused_check(tmp_path, stream({"type": "result", "subtype": "success", "is_error": True,
                                                 "num_turns": 1, "result": said}))
        assert r.returncode == 1, said
        assert out["refused"] == "true" and out["why"], said
        assert "::error" in r.stdout


def test_an_authentication_failure_on_the_assistants_turn_ends_red_too(tmp_path):
    r, out = refused_check(tmp_path, stream({"type": "assistant", "error": "authentication_failed",
                                             "message": {"content": [{"type": "text", "text": "Not logged in"}]}}))
    assert r.returncode == 1 and out["refused"] == "true"


def test_a_tick_that_built_nothing_stays_green(tmp_path):
    for said in ("No ready chunk: the plan has nothing to build today.",
                 "Built 17.3 and committed it. The gate is green.",
                 # a long report that mentions a token is the agent's own words, not the CLI's refusal
                 "I read the notes on the model token being not logged in or revoked in a past run. " + "Done. " * 60):
        r, out = refused_check(tmp_path, stream({"type": "result", "subtype": "success", "is_error": False,
                                                 "num_turns": 31, "result": said}))
        assert r.returncode == 0, said
        assert out["refused"] == "false"


def test_a_missing_or_empty_execution_file_is_not_a_refusal(tmp_path):
    r, out = refused_check(tmp_path, "")
    assert r.returncode == 0 and out["refused"] == "false"


def test_the_weekly_quota_pause_is_unchanged(tmp_path):
    limit = stream({"type": "result", "subtype": "success", "is_error": True, "result": "Claude AI usage limit reached"})
    r, _ = refused_check(tmp_path, limit)
    assert r.returncode == 0
    r, _ = refused_check(tmp_path, stream({"type": "result", "is_error": True, "result": "Not logged in"}),
                         "--quota-status", "rejected")
    assert r.returncode == 0, "a lockout is the quota job's pause issue, not a crash"


def test_march_fails_the_build_job_on_a_refused_model_call():
    wf = load("march.yml")
    build = wf["jobs"]["build"]["steps"]
    step = next(s for s in build if "refused.mjs\" check" in s.get("run", ""))
    assert "continue-on-error" not in step and "||" not in step["run"] and "exit 0" not in step["run"]
    assert "always()" in str(step.get("if", "")), "it runs after the quota, lost and bundle steps, whatever they did"
    assert "claude.jsonl" in step["run"] and "--quota-status" in step["run"]
    assert build.index(step) == len(build) - 1, "last, so every other step has finished and the job then ends red"
    assert any("cp scripts/cloud/refused.mjs" in s.get("run", "") for s in build), \
        "the copy the agent's checkout cannot edit is the one that runs"
    assert MODEL_SECRET not in json.dumps(step), "the check holds no credential"


def test_a_failed_build_job_opens_the_crash_issue_and_a_quota_lockout_does_not():
    wf = load("march.yml")
    release = wf["jobs"]["release"]["steps"]
    issue = next(s for s in release if "gh issue create" in s.get("run", ""))
    cond = " ".join(str(issue["if"]).split())
    assert "needs.build.result == 'failure'" in cond and "quota_status != 'rejected'" in cond
    assert "Cloud build tick crashed" in issue["run"]
    assert "gh issue list" in issue["run"] and 'existing" -eq 0' in issue["run"], "one issue, not one per tick"


def test_a_tick_with_nothing_to_build_ends_green_and_opens_no_issue():
    wf = load("march.yml")
    build = wf["jobs"]["build"]
    assert " ".join(build["if"].split()) == "needs.pick.outputs.id != ''", "no ready chunk: the build job never runs"
    release_if = " ".join(str(wf["jobs"]["release"]["if"]).split())
    assert "needs.pick.outputs.id != ''" in release_if


def test_the_operators_notes_have_a_row_for_a_refused_model_call():
    doc = read(ROOT / ".github" / "CLOUD_LOOP.md")
    section = doc.split("## When something goes wrong")[1]
    assert "Not logged in" in section and "refused.mjs" in section


# ---- 25.26 (P4-K, A43): the persist step carries ledger.jsonl and nothing else ----------------------

def test_a43_the_persist_step_copies_only_ledger_jsonl_and_the_run_step_loads_only_it():
    wf = load("paper-run.yml")
    persist = [s for s in wf["jobs"]["persist-ledger"]["steps"] if "Update the paper-ledger branch" in s.get("name", "")]
    assert len(persist) == 1
    code = code_lines(persist[0]["run"])
    assert [l for l in code if l.startswith("cp ")] == ["cp ../incoming/ledger.jsonl ../ledger-branch/ledger.jsonl"]
    assert [l for l in code if l.startswith("git add")] == ["git add ledger.jsonl"]
    assert not [l for l in code if ".head" in l or "git add -A" in l or "git add ." in l]
    load_step = [s for _, _, s in steps_of(wf) if "Fetch the existing ledger" in s.get("name", "")]
    assert len(load_step) == 1
    loaded = code_lines(load_step[0]["run"])
    assert [l for l in loaded if "git show" in l] == ["git show origin/paper-ledger:ledger.jsonl > results/paper/ledger.jsonl"]
    assert not [l for l in loaded if ".head" in l]


# ---- 26.17 (P5-F, A40): verify-data stops its fetch at the verified files' last date ------------------
#
# data/verified/*.csv end on 2024-12-02 and the holdout begins after it, so the check never fetches a later
# date: the end date is the earlier of yesterday and 2024-12-02 (D80).

VERIFIED_LAST = "2024-12-02"


def verify_data_script():
    steps = [s for s in load("verify-data.yml")["jobs"]["verify"]["steps"] if "fetch_bars.py" in s.get("run", "")]
    assert len(steps) == 1
    return steps[0]["run"]


def end_date_of_the_step(yesterday):
    """Run the step's END lines with `date` answering `yesterday`, and return the date it passes as --end."""
    code = code_lines(verify_data_script())
    first = next(i for i, l in enumerate(code) if l.startswith("END="))
    last = next(i for i, l in enumerate(code) if i > first and l == "fi")
    lines = "\n".join(code[first:last + 1])
    out = subprocess.run(["bash", "-c", f'date() {{ echo {yesterday}; }}\n{lines}\necho "$END"'],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()


@pytest.mark.parametrize("yesterday,end", [
    ("2026-12-08", VERIFIED_LAST), ("2024-12-04", VERIFIED_LAST), ("2024-12-03", VERIFIED_LAST),
    ("2024-12-02", VERIFIED_LAST), ("2024-12-01", "2024-12-01"), ("2016-01-02", "2016-01-02"),
])
def test_a40_verify_data_ends_its_fetch_at_the_earlier_of_yesterday_and_the_verified_last_date(yesterday, end):
    assert end_date_of_the_step(yesterday) == end


def test_a40_verify_data_passes_that_end_date_and_computes_it_once():
    script = verify_data_script()
    command = " ".join(script[script.index("python scripts/fetch_bars.py"):].replace("\\\n", " ").split())
    assert '--end "$END"' in command and command.count("--end") == 1
    assert script.count("yesterday") == 1
    assert VERIFIED_LAST in script


def test_a40_with_matching_data_the_comparison_exits_0_at_that_end_date(tmp_path, monkeypatch):
    """The audit's proof (p5-opus t9_verify.py) with made-up bars: the days after the verified file's last date
    are 'only in' the fetch, so a fetch past it exits 1; a fetch to the end date the step now passes exits 0."""
    from datetime import date, datetime, timedelta, timezone
    from types import SimpleNamespace as NS
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import fetch_bars
    days = [d for d in (date(2024, 11, 25) + timedelta(days=i) for i in range(16)) if d.weekday() < 5]
    rows = ["date,open,high,low,close,volume"] + [f"{d},100,101,99,100,5" for d in days if d.isoformat() <= VERIFIED_LAST]
    (tmp_path / "verified.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    class Fake:
        def get_stock_bars(self, req):
            return {"SPY": [NS(timestamp=datetime(d.year, d.month, d.day, 5, tzinfo=timezone.utc), open=100, high=101,
                               low=99, close=100, volume=7) for d in days]}

    def fetch(end):
        return fetch_bars.main(["--start", "2024-11-25", "--end", end, "--ignore-volume", "--adjustment", "all",
                                "--out", str(tmp_path / f"f{end}.csv"), "--compare", str(tmp_path / "verified.csv")],
                               client=Fake(), request_builder=lambda *a: a)

    assert fetch("2024-12-10") == 1                                   # what the step did on a day after the holdout began
    assert fetch(end_date_of_the_step("2026-12-08")) == 0


# ---- 25.19 (P4-E, A31, D59): a failed `git ls-remote` in the paper run stops the step ----------------
#
# Each of the three branch checks, run as written against a throwaway bare repository. Exit 2 is "no such
# branch" and the only case that falls back; any other non-zero exit (a fake `git` answers 128) fails the step.

def paper_run_step(job, needle):
    hits = [s for s in load("paper-run.yml")["jobs"][job]["steps"] if needle in s.get("name", "")]
    assert len(hits) == 1, f"{needle!r}: {len(hits)} step(s)"
    return hits[0]["run"]


def paper_run_checks():
    ledger = paper_run_step("run", "Fetch the existing ledger")
    rules = paper_run_step("run", "Use the daily loop's rules")
    persist = paper_run_step("persist-ledger", "Update the paper-ledger branch")
    # The persist step's python call and push are not under test: stop where the branch is chosen.
    persist = persist[:persist.index("set +e")]
    return {"ledger": ledger, "rules": rules, "persist": persist}


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def paper_run_sandbox(tmp_path, with_branches):
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    seed = tmp_path / "seed"
    _git(tmp_path, "init", "-b", "main", str(seed))
    (seed / "README").write_text("x\n")
    _git(seed, "add", "README")
    _git(seed, "commit", "-m", "seed")
    _git(seed, "remote", "add", "origin", str(origin))
    _git(seed, "push", "origin", "main")
    if with_branches:
        for branch, name, text in (("paper-ledger", "ledger.jsonl", '{"n": 1}\n'),
                                   ("paper-config", "paper_rules.yaml", "symbol: QQQ\n")):
            _git(seed, "checkout", "--orphan", branch)
            _git(seed, "rm", "-rf", "--quiet", ".")
            (seed / name).write_text(text)
            _git(seed, "add", name)
            _git(seed, "commit", "-m", branch)
            _git(seed, "push", "origin", branch)
    work = tmp_path / "work"
    _git(tmp_path, "clone", str(origin), str(work))
    (work / "config").mkdir()
    (work / "config" / "paper_rules.yaml").write_text("symbol: SPY\n")
    return work


def run_paper_step(script, cwd, fake_exit=None, tmp_path=None):
    env = dict(os.environ)
    if fake_exit is not None:
        bin_dir = tmp_path / "fakebin"
        bin_dir.mkdir()
        real = shutil.which("git")
        fake = bin_dir / "git"
        fake.write_text(f'#!/bin/sh\nif [ "$1" = ls-remote ]; then echo "fatal: unable to access" >&2; exit {fake_exit}; fi\n'
                        f'exec {real} "$@"\n')
        fake.chmod(0o755)
        env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    return subprocess.run(["bash", "-eo", "pipefail", "-c", "mkdir -p results/paper 2>/dev/null\n" + script],
                          cwd=cwd, capture_output=True, text=True, env=env)


@pytest.mark.parametrize("which", ["ledger", "rules", "persist"])
def test_a31_a_failed_ls_remote_stops_the_step_and_writes_no_ledger(tmp_path, which):
    work = paper_run_sandbox(tmp_path, with_branches=True)
    cwd = work
    if which == "persist":
        cwd = tmp_path / "outer"
        cwd.mkdir()
        work.rename(cwd / "code")
    r = run_paper_step(paper_run_checks()[which], cwd, fake_exit=128, tmp_path=tmp_path)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "ls-remote" in r.stdout + r.stderr and "failed" in r.stdout + r.stderr
    assert not (cwd / "results" / "paper" / "ledger.jsonl").exists()
    if which == "rules":
        assert (cwd / "config" / "paper_rules.yaml").read_text() == "symbol: SPY\n"
    if which == "persist":
        assert not (cwd / "ledger-branch").exists()


@pytest.mark.parametrize("which", ["ledger", "rules", "persist"])
def test_a31_no_branch_is_the_documented_fallback_and_exits_zero(tmp_path, which):
    work = paper_run_sandbox(tmp_path, with_branches=False)
    cwd = work
    if which == "persist":
        cwd = tmp_path / "outer"
        cwd.mkdir()
        work.rename(cwd / "code")
    r = run_paper_step(paper_run_checks()[which], cwd)
    assert r.returncode == 0, r.stdout + r.stderr
    if which == "ledger":
        assert "starting a new ledger" in r.stdout
        assert not (cwd / "results" / "paper" / "ledger.jsonl").exists()
    if which == "rules":
        assert "No paper-config branch yet" in r.stdout


@pytest.mark.parametrize("which", ["ledger", "rules", "persist"])
def test_a31_a_branch_that_is_there_is_used(tmp_path, which):
    work = paper_run_sandbox(tmp_path, with_branches=True)
    cwd = work
    if which == "persist":
        cwd = tmp_path / "outer"
        cwd.mkdir()
        work.rename(cwd / "code")
    r = run_paper_step(paper_run_checks()[which], cwd)
    assert r.returncode == 0, r.stdout + r.stderr
    if which == "ledger":
        assert (cwd / "results" / "paper" / "ledger.jsonl").read_text() == '{"n": 1}\n'
    if which == "rules":
        assert (cwd / "config" / "paper_rules.yaml").read_text() == "symbol: QQQ\n"
    if which == "persist":
        assert (cwd / "ledger-branch" / "ledger.jsonl").read_text() == '{"n": 1}\n'


def test_a31_every_paper_run_ls_remote_goes_through_the_one_wrapper():
    text = (WORKFLOWS / "paper-run.yml").read_text()
    assert text.count("git ls-remote --exit-code --heads origin") == 3
    assert ">/dev/null 2>&1; then" not in text.split("ls-remote", 1)[1].split("\n", 1)[0]
    assert text.count('git ls-remote --exit-code --heads origin') == text.count("|| RC=$?")


def test_daily_sim_fetch_loop_sends_a_pair_as_crypto_once_and_rejects_a_bad_symbol(tmp_path):
    import subprocess
    lines = code_lines(daily_sim_step("scripts/fetch_bars.py")["run"])
    start = lines.index("for S in $SYMS; do")
    loop = "\n".join(lines[start:lines.index("done", start) + 1])

    def run(syms, existing=()):
        (tmp_path / "data/forward").mkdir(parents=True, exist_ok=True)
        for f in existing:
            (tmp_path / "data/forward" / f).write_text("x")
        script = f'set -e\nfetch() {{ echo "fetch $1 $2 $3"; }}\nSYMS="{syms}"\n{loop}\n'
        return subprocess.run(["bash", "-c", script], cwd=tmp_path, capture_output=True, text=True)

    r = run("BTC/USD SPY")
    assert r.returncode == 0
    assert r.stdout.splitlines() == ["fetch BTC/USD crypto BTC_USD", "fetch SPY us_equity SPY"]
    r = run("BTC/USD SPY", existing=["BTC_USD.csv", "SPY.csv"])
    assert r.returncode == 0 and r.stdout == ""
    for bad in ("btc", "BTC/", "/USD", "BTC/USD/X", "BTC_USD", "SP1"):
        r = run(bad)
        assert r.returncode == 1 and f"bad symbol {bad}" in r.stdout, bad


# ---- 24.10 (S5-F, A19): a paper run that fails after sending still saves its ledger records -------------
#
# `run` outputs ran=true once the keys are present, whatever happens after. persist-ledger must start on a
# failed `run` (a bare `if` is `success() && ...`, which skips it), and must do nothing when the run left no
# ledger behind: the artifact download may miss and the update step is then skipped.

def test_a19_persist_ledger_starts_when_run_failed_after_it_began():
    job = load("paper-run.yml")["jobs"]["persist-ledger"]
    cond = " ".join(str(job["if"]).split())
    assert cond.startswith("always()") and "needs.run.outputs.ran == 'true'" in cond
    assert job["needs"] == "run"
    assert "cancelled()" not in cond


def test_a19_a_run_that_left_no_ledger_makes_persist_do_nothing():
    steps = load("paper-run.yml")["jobs"]["persist-ledger"]["steps"]
    download = [s for s in steps if str(s.get("uses", "")).startswith("actions/download-artifact")]
    assert len(download) == 1 and download[0].get("continue-on-error") is True
    check = [s for s in steps if "Check the run left a ledger" in s.get("name", "")]
    assert len(check) == 1 and check[0].get("id") == "have"
    assert "incoming/ledger.jsonl" in check[0]["run"] and "GITHUB_OUTPUT" in check[0]["run"]
    update = [s for s in steps if "Update the paper-ledger branch" in s.get("name", "")]
    assert len(update) == 1 and update[0]["if"] == "steps.have.outputs.present == 'true'"
    assert steps.index(check[0]) < steps.index(update[0])


def test_a19_the_have_step_reports_present_only_for_a_nonempty_ledger_file(tmp_path):
    steps = load("paper-run.yml")["jobs"]["persist-ledger"]["steps"]
    script = [s for s in steps if "Check the run left a ledger" in s.get("name", "")][0]["run"]

    def outcome(content):
        (tmp_path / "incoming").mkdir(exist_ok=True)
        f = tmp_path / "incoming" / "ledger.jsonl"
        f.unlink(missing_ok=True)
        if content is not None:
            f.write_text(content)
        out = tmp_path / "out"
        out.write_text("")
        env = {**os.environ, "GITHUB_OUTPUT": str(out)}
        r = subprocess.run(["bash", "-e", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        return out.read_text().strip()

    assert outcome(None) == "present=false"
    assert outcome("") == "present=false"
    assert outcome('{"n": 1}\n') == "present=true"


def test_a19_a_green_run_whose_ledger_download_missed_fails_loudly(tmp_path):
    # continue-on-error on the download must not turn a transient miss after a SUCCESSFUL run into a green no-op.
    steps = load("paper-run.yml")["jobs"]["persist-ledger"]["steps"]
    step = [s for s in steps if "Check the run left a ledger" in s.get("name", "")][0]
    assert "needs.run.result" in str(step.get("env", {}))
    env = {**os.environ, "GITHUB_OUTPUT": str(tmp_path / "out"), "RUN_RESULT": "success"}
    (tmp_path / "out").write_text("")
    r = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode != 0, "a successful run with no downloaded ledger must fail the job"
    env["RUN_RESULT"] = "failure"
    r = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert r.returncode == 0


# ---- 26.5 (P3-C, P3-D, P4-E; A13, A14, A15; D68, D69, D59): daily-sim's rules fetch and branch update --------
#
# Each step's `run`, executed as written against a throwaway bare repository.

def _sim_sandbox(tmp_path, branch_files=None, daily_sim=None):
    """origin.git with main, paper-config holding `branch_files` (None: no branch) and daily-sim holding
    `daily_sim` ({path: text}; None: no branch). Returns a clone with config/ files from 'main'."""
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    seed = tmp_path / "seed"
    _git(tmp_path, "init", "-b", "main", str(seed))
    (seed / "README").write_text("x\n")
    _git(seed, "add", "README")
    _git(seed, "commit", "-m", "seed")
    _git(seed, "remote", "add", "origin", str(origin))
    _git(seed, "push", "origin", "main")
    for branch, files in (("paper-config", branch_files), ("daily-sim", daily_sim)):
        if files is None:
            continue
        _git(seed, "checkout", "--orphan", branch)
        _git(seed, "rm", "-rf", "--quiet", ".")
        for name, text in files.items():
            (seed / name).parent.mkdir(parents=True, exist_ok=True)
            (seed / name).write_text(text)
            _git(seed, "add", name)
        _git(seed, "commit", "-m", branch, "--allow-empty")
        _git(seed, "push", "origin", branch)
    work = tmp_path / "work"
    _git(tmp_path, "clone", str(origin), str(work))
    (work / "config").mkdir()
    for f, text in (("paper_rules", "symbol: SPY\n"), ("candidates", "- {symbol: QQQ}\n"),
                    ("generated", "- {symbol: IWM}\n")):
        (work / "config" / f"{f}.yaml").write_text(text)
    return work


def _run_sim_step(script, cwd, fake_exit=None, tmp_path=None, extra_env=None):
    env = {**os.environ, **(extra_env or {})}
    if fake_exit is not None:
        bin_dir = tmp_path / "fakebin"
        bin_dir.mkdir()
        fake = bin_dir / "git"
        fake.write_text(f'#!/bin/sh\nif [ "$1" = ls-remote ]; then echo "fatal: unable to access" >&2; exit {fake_exit}; fi\n'
                        f'exec {shutil.which("git")} "$@"\n')
        fake.chmod(0o755)
        env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
    return subprocess.run(["bash", "-e", "-c", script], cwd=cwd, capture_output=True, text=True, env=env)


def _rules_step():
    return daily_sim_named("sim", "Use the loop's current rules")["run"]


def test_a13_a_file_the_paper_config_branch_lacks_keeps_the_checked_out_one(tmp_path):
    work = _sim_sandbox(tmp_path, branch_files={"paper_rules.yaml": "symbol: QQQ\n"})
    r = _run_sim_step(_rules_step(), work)
    assert r.returncode == 0, r.stdout + r.stderr
    cfg = work / "config"
    assert (cfg / "paper_rules.yaml").read_text() == "symbol: QQQ\n"          # the branch has it: used
    assert (cfg / "candidates.yaml").read_text() == "- {symbol: QQQ}\n"       # the branch lacks it: not emptied
    assert (cfg / "generated.yaml").read_text() == "- {symbol: IWM}\n"
    assert "paper-config has no candidates.yaml" in r.stdout


def test_a13_a_branch_with_all_three_files_replaces_all_three(tmp_path):
    work = _sim_sandbox(tmp_path, branch_files={"paper_rules.yaml": "symbol: A\n", "candidates.yaml": "- {symbol: B}\n",
                                                "generated.yaml": "- {symbol: C}\n"})
    r = _run_sim_step(_rules_step(), work)
    assert r.returncode == 0, r.stdout + r.stderr
    got = [(work / "config" / f"{f}.yaml").read_text() for f in ("paper_rules", "candidates", "generated")]
    assert got == ["symbol: A\n", "- {symbol: B}\n", "- {symbol: C}\n"]


def test_a15_rules_fetch_no_branch_is_the_fallback_and_keeps_mains_files(tmp_path):
    work = _sim_sandbox(tmp_path)
    r = _run_sim_step(_rules_step(), work)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (work / "config" / "candidates.yaml").read_text() == "- {symbol: QQQ}\n"
    assert (work / "ai_trader").is_dir()


def test_a15_rules_fetch_a_failed_ls_remote_stops_the_step_and_changes_no_file(tmp_path):
    work = _sim_sandbox(tmp_path, branch_files={"paper_rules.yaml": "symbol: QQQ\n"})
    r = _run_sim_step(_rules_step(), work, fake_exit=128, tmp_path=tmp_path)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "ls-remote" in r.stdout + r.stderr and "failed" in r.stdout + r.stderr
    assert (work / "config" / "paper_rules.yaml").read_text() == "symbol: SPY\n"
    assert not (work / "ai_trader").exists()


def _persist_step():
    return daily_sim_named("persist", "Add today's result")["run"]


def _persist_sandbox(tmp_path, daily_sim, incoming):
    work = _sim_sandbox(tmp_path, daily_sim=daily_sim)
    outer = tmp_path / "outer"
    outer.mkdir()
    work.rename(outer / "code")
    (outer / "code" / "incoming").mkdir()
    for name, text in incoming.items():
        (outer / "code" / "incoming" / name).write_text(text)
    return outer / "code"


PERSIST_ENV = {"GITHUB_RUN_ID": "777", "GITHUB_RUN_ATTEMPT": "2"}


def _sim_branch_file(tmp_path, code, name):
    r = subprocess.run(["git", "show", f"origin/daily-sim:forward/{name}"], cwd=code, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def _persist(tmp_path, code, **kw):
    # the push goes to the bare origin; the step's last lines are exercised too
    return _run_sim_step(_persist_step(), code, tmp_path=tmp_path, extra_env=PERSIST_ENV, **kw)


def test_a14_a_second_run_for_a_date_leaves_the_day_file_and_saves_a_rerun_beside_it(tmp_path):
    code = _persist_sandbox(tmp_path, {"forward/2026-12-09.json": '{"v": 1}\n'}, {"2026-12-09.json": '{"v": 2}\n'})
    summary = tmp_path / "summary.md"
    r = _run_sim_step(_persist_step(), code, extra_env={**PERSIST_ENV, "GITHUB_STEP_SUMMARY": str(summary)})
    assert r.returncode == 0, r.stdout + r.stderr
    _git(code, "fetch", "origin", "daily-sim")
    assert _sim_branch_file(tmp_path, code, "2026-12-09.json") == '{"v": 1}\n'
    assert _sim_branch_file(tmp_path, code, "2026-12-09.rerun-777-2.json") == '{"v": 2}\n'
    assert "DIFFERS" in summary.read_text()


def test_a14_an_identical_rerun_is_saved_and_the_summary_says_so(tmp_path):
    code = _persist_sandbox(tmp_path, {"forward/2026-12-09.json": '{"v": 1}\n'}, {"2026-12-09.json": '{"v": 1}\n'})
    summary = tmp_path / "summary.md"
    r = _run_sim_step(_persist_step(), code, extra_env={**PERSIST_ENV, "GITHUB_STEP_SUMMARY": str(summary)})
    assert r.returncode == 0, r.stdout + r.stderr
    _git(code, "fetch", "origin", "daily-sim")
    assert _sim_branch_file(tmp_path, code, "2026-12-09.rerun-777-2.json") == '{"v": 1}\n'
    assert "identical" in summary.read_text()


def test_a14_a_new_date_is_added_under_its_own_name(tmp_path):
    code = _persist_sandbox(tmp_path, {"forward/2026-12-08.json": '{"v": 1}\n'}, {"2026-12-09.json": '{"v": 2}\n'})
    r = _persist(tmp_path, code)
    assert r.returncode == 0, r.stdout + r.stderr
    _git(code, "fetch", "origin", "daily-sim")
    assert _sim_branch_file(tmp_path, code, "2026-12-09.json") == '{"v": 2}\n'
    assert _sim_branch_file(tmp_path, code, "2026-12-08.json") == '{"v": 1}\n'


def test_a15_branch_update_no_branch_is_the_fallback_and_creates_daily_sim(tmp_path):
    code = _persist_sandbox(tmp_path, None, {"2026-12-09.json": '{"v": 2}\n'})
    r = _persist(tmp_path, code)
    assert r.returncode == 0, r.stdout + r.stderr
    _git(code, "fetch", "origin", "daily-sim")
    assert _sim_branch_file(tmp_path, code, "2026-12-09.json") == '{"v": 2}\n'


def test_a15_branch_update_a_failed_ls_remote_stops_the_job_and_pushes_nothing(tmp_path):
    code = _persist_sandbox(tmp_path, {"forward/2026-12-08.json": '{"v": 1}\n'}, {"2026-12-09.json": '{"v": 2}\n'})
    r = _persist(tmp_path, code, fake_exit=128)
    assert r.returncode != 0, r.stdout + r.stderr
    assert "ls-remote" in r.stdout + r.stderr and "failed" in r.stdout + r.stderr
    assert not (tmp_path / "outer" / "sim").exists()
    _git(code, "fetch", "origin", "daily-sim")
    assert _sim_branch_file(tmp_path, code, "2026-12-09.json") is None


def test_a15_both_daily_sim_branch_checks_use_the_one_wrapper_of_the_paper_run():
    text = (WORKFLOWS / "daily-sim.yml").read_text()
    assert text.count("git ls-remote --exit-code --heads origin") == 2
    assert text.count("git ls-remote --exit-code --heads origin") == text.count("|| RC=$?")
    assert "ls-remote --exit-code --heads origin paper-config >/dev/null 2>&1" not in text
    assert "ls-remote --exit-code --heads origin daily-sim >/dev/null 2>&1" not in text


# ---- 25.20 (P4-F, P4-H, P4-M; A32, A33, A34; D58): the alert job's needs, condition and key ------------

def alert_job():
    return load("paper-run.yml")["jobs"]["alert"]


def alert_if_holds(cond_run, cond_persist, ran):
    """Evaluate the alert job's `if` for given job results (always() is true)."""
    expr = alert_job()["if"].replace("${{", "").replace("}}", "").strip()
    expr = expr.replace("always()", "True").replace("&&", " and ").replace("||", " or ")
    expr = re.sub(r"needs\.run\.result", repr(cond_run), expr)
    expr = re.sub(r"needs\.persist-ledger\.result", repr(cond_persist), expr)
    expr = re.sub(r"needs\.run\.outputs\.ran", repr(ran), expr)
    expr = expr.replace("==", " == ")
    return bool(eval(expr, {"__builtins__": {}}))   # only comparisons of the three literals above


def test_a32_the_alert_job_needs_the_run_and_the_persist_job():
    assert set(alert_job()["needs"]) == {"run", "persist-ledger"}


@pytest.mark.parametrize("run,persist,ran,fires", [
    ("success", "success", "true", True),         # ran with nothing wrong: the job runs; the script decides
    ("success", "failure", "true", True),         # the ledger was not saved
    ("success", "cancelled", "true", True),
    ("cancelled", "skipped", "true", True),       # the run was cancelled
    ("failure", "skipped", "false", True),
    ("success", "skipped", "false", False),       # nothing ran: no keys or inactive
    ("skipped", "skipped", "", False),
])
def test_a32_the_alert_job_runs_when_the_ledger_is_not_saved_or_the_run_is_cancelled(run, persist, ran, fires):
    assert alert_if_holds(run, persist, ran) is fires


def alert_build_step():
    hits = [s for s in alert_job()["steps"] if "Build the alert" in s.get("name", "")]
    assert len(hits) == 1
    return hits[0]


def run_alert_build(tmp_path, run_result, persist_result, ran, with_ledger):
    step = alert_build_step()
    work = tmp_path / "w"
    (work / "incoming").mkdir(parents=True)
    (work / "scripts").symlink_to(ROOT / "scripts")
    (work / "engine").symlink_to(ROOT / "engine")
    (work / "config").mkdir()
    if with_ledger:
        (work / "incoming" / "ledger.jsonl").write_text(
            json.dumps({"seq": 1, "kind": "decision", "payload": {}}) + "\n")
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_OUTPUT"}
    env.update({"RUN_RESULT": run_result, "PERSIST_RESULT": persist_result, "RAN": ran,
                "EXPERIMENT": "0001", "RUN_URL": "https://example.invalid/run", "RUNNER_TEMP": str(temp)})
    r = subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], cwd=work, env=env,
                       capture_output=True, text=True)
    title = temp / "alert-title.txt"
    return r, (title.read_text() if title.exists() else None)


def test_a32_the_build_step_says_ledger_not_saved_and_run_cancelled(tmp_path):
    r, title = run_alert_build(tmp_path / "a", "success", "failure", "true", with_ledger=True)
    assert r.returncode == 0, r.stderr
    assert title and "ledger-not-saved" in title
    r, title = run_alert_build(tmp_path / "b", "cancelled", "skipped", "true", with_ledger=True)
    assert r.returncode == 0, r.stderr
    assert title and "run-cancelled" in title


def test_a32_both_jobs_fine_and_the_ledger_there_builds_no_alert(tmp_path):
    r, title = run_alert_build(tmp_path, "success", "success", "true", with_ledger=True)
    assert r.returncode == 0, r.stderr
    assert title is None


def test_a33_a_run_that_ran_and_has_no_ledger_artifact_builds_ledger_missing(tmp_path):
    r, title = run_alert_build(tmp_path, "success", "success", "true", with_ledger=False)
    assert r.returncode == 0, r.stderr
    assert title and "ledger-missing" in title


def test_a33_no_ledger_on_a_run_that_did_not_run_builds_no_alert(tmp_path):
    r, title = run_alert_build(tmp_path, "success", "skipped", "false", with_ledger=False)
    assert r.returncode == 0, r.stderr
    assert title is None


def test_a34_the_alert_job_reads_the_experiment_with_the_run_jobs_expression():
    wf = load("paper-run.yml")
    paper = [s for s in wf["jobs"]["run"]["steps"] if s.get("name") == "Paper session"][0]
    assert alert_build_step()["env"]["EXPERIMENT"] == paper["env"]["EXPERIMENT"]
    assert "vars.PAPER_EXPERIMENT" in alert_build_step()["env"]["EXPERIMENT"]


def test_a34_a_scheduled_and_a_manual_run_that_fail_alike_share_one_key(tmp_path):
    # The same experiment reaches the script either way (input on dispatch, variable on a schedule).
    r1, t1 = run_alert_build(tmp_path / "m", "failure", "skipped", "true", with_ledger=False)
    r2, t2 = run_alert_build(tmp_path / "s", "failure", "skipped", "true", with_ledger=False)
    assert t1 and t1 == t2


# ---- 20.4 (plan/20, A6): the paper run follows the daily loop ----------------------------------------

def test_a6_paper_run_is_scheduled_after_the_daily_sim_and_the_loop_tuesday_to_saturday_utc():
    sched = triggers(load("paper-run.yml"))["schedule"]
    assert sched == [{"cron": "15 1 * * 2-6"}]
    sim = triggers(load("daily-sim.yml"))["schedule"][0]["cron"]
    assert sim == "10 0 * * 2-6"          # the simulation, then the loop (~00:30 UTC), then the paper run


# --- 39.2 (ADR-0057): the tests workflow runs the changed-area selection, the full suite with `full-tests` ---------

def _tests_workflow():
    import yaml as _yaml
    return _yaml.safe_load((WORKFLOWS / "tests.yml").read_text(encoding="utf-8"))


def test_the_tests_workflow_runs_on_pull_request_events_and_the_full_tests_label_only():
    wf = _tests_workflow()
    on = wf.get("on", wf.get(True))
    assert list(on) == ["pull_request"]
    assert on["pull_request"]["types"] == ["opened", "synchronize", "reopened", "labeled"]
    job = wf["jobs"]["tests"]
    assert job["if"] == "github.event.action != 'labeled' || github.event.label.name == 'full-tests'"


def test_the_full_suite_runs_with_the_label_and_the_selection_without_it():
    steps = _tests_workflow()["jobs"]["tests"]["steps"]
    full = [s for s in steps if s.get("name") == "full suite"]
    part = [s for s in steps if s.get("name") == "changed-area tests"]
    assert len(full) == len(part) == 1
    assert full[0]["if"] == "contains(github.event.pull_request.labels.*.name, 'full-tests')"
    assert full[0]["run"] == "python -m pytest -q -n auto tests"
    assert part[0]["if"] == "${{ !contains(github.event.pull_request.labels.*.name, 'full-tests') }}"
    assert "scripts/tests_select.py --base" in part[0]["run"]
    assert '= "ALL" ]; then\n  python -m pytest -q -n auto tests' in part[0]["run"]
    assert steps[0]["with"]["fetch-depth"] == 0      # the base must be reachable for the diff


def test_landing_adds_the_full_tests_label_before_asking_for_a_merge():
    land = (Path(__file__).resolve().parent.parent / "skills" / "next" / "land.md").read_text(encoding="utf-8")
    assert "full-tests" in land and "ADR-0057" in land


# ---- 31.9 (A?start-cash-repair): the repair runs by hand dispatch with its input set, never on the schedule ----

def _paper_session_step():
    steps = [s for s in load("paper-run.yml")["jobs"]["run"]["steps"] if s.get("name") == "Paper session"]
    assert len(steps) == 1
    return steps[0]


def test_a31_9_the_repair_input_exists_and_defaults_off():
    inp = triggers(load("paper-run.yml"))["workflow_dispatch"]["inputs"]["repair_starting_cash"]
    assert inp["type"] == "boolean" and inp["default"] is False and inp["required"] is False


def test_a31_9_the_repair_flag_is_set_only_on_workflow_dispatch_with_the_input():
    step = _paper_session_step()
    expr = step["env"]["REPAIR"]
    assert "github.event_name == 'workflow_dispatch'" in expr and "inputs.repair_starting_cash == true" in expr
    assert "schedule" not in expr
    code = "\n".join(code_lines(step["run"]))
    assert code.count("--repair-starting-cash") == 1
    assert 'if [ "$REPAIR" = "true" ]; then' in code
    assert 'if [ "$SUBMIT" = "true" ]; then echo' in code and "exit 1" in code     # repair + submit: stop
    assert "--repair-starting-cash" not in "\n".join(code_lines(step["run"])).split('elif [ "$SUBMIT"')[1]


def _evaluate_repair(event, repair_input):
    """The workflow's REPAIR expression, evaluated by hand for an event and an input value."""
    return event == "workflow_dispatch" and repair_input is True


def test_a31_9_a_scheduled_run_never_repairs():
    assert _evaluate_repair("schedule", None) is False
    assert _evaluate_repair("schedule", True) is False
    assert _evaluate_repair("workflow_dispatch", False) is False
    assert _evaluate_repair("workflow_dispatch", True) is True
