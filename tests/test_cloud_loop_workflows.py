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
- `scripts/workflow-lint.mjs` passes on all of them, the five existing ones included.

The five existing workflows are pinned by their git blob id. A person who changes one on purpose
updates its id in EXISTING below, in the same commit. The loop may not (ADR-0032 point 4).
"""
import hashlib
import json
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
EXISTING = {
    "daily-sim.yml": "fc78e7dffbd0d5c1f4bf10d2668b8e175ab89ce4",
    "heartbeat.yml": "c5239fd8e924cdbf622e555671554ef8bfeb3cba",
    "paper-run.yml": "59e0c989e6b83638510fed11b48140f3a2810d8a",
    "tests.yml": "6fd4aa40e8e4600aac552ba912bff8f3dec85ace",
    "verify-data.yml": "e2b289e978d533529af6ead45c4bde6fa68ce777",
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
