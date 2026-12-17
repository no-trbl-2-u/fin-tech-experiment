"""The fence over the paths ADR-0032 point 4 protects (plan/09, chunk 09.2, acceptance A2).

`scripts/loop_fence.py` refuses a loop branch that touches one of them. A2 asks for a test for each
path group, so the groups are named in the test names:

  group 1  config/limits.yaml, config/paper_rules.yaml, config/candidates.yaml
  group 2  CHARTER.md and docs/adr/
  group 3  the five existing workflows and .claude/settings.json
  group 4  the branches paper-ledger, paper-config, daily-sim

The first part calls the pure functions on made-up change lists. The last part builds a throwaway
git repository in a temp directory and runs the script as a command on real branches. Nothing here
touches this repository's own git state, the network or GitHub.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import loop_fence  # noqa: E402
from loop_fence import BadInput, Change  # noqa: E402

SCRIPT = ROOT / "scripts" / "loop_fence.py"

GROUP_1 = ("config/limits.yaml", "config/paper_rules.yaml", "config/candidates.yaml")
GROUP_2_FILES = ("CHARTER.md",)
GROUP_2_TREE = "docs/adr"
GROUP_3 = (
    ".github/workflows/tests.yml",
    ".github/workflows/paper-run.yml",
    ".github/workflows/daily-sim.yml",
    ".github/workflows/heartbeat.yml",
    ".github/workflows/verify-data.yml",
    ".github/workflows/daytrade-flatten.yml",
    ".github/workflows/author-gate.yml",
    ".github/trusted-authors.json",
    ".github/workflows/data-automerge.yml",   # ADR-0068
    ".github/data-automerge.json",            # ADR-0068
    ".claude/settings.json",
)
GROUP_4 = ("paper-ledger", "paper-config", "daily-sim")


def refused(*rows, branches=()):
    """The refusals for name-status rows given as ("M", "a/b") or ("R100", "old", "new")."""
    return loop_fence.problems([Change(r[0], tuple(r[1:])) for r in rows], branches=branches)


def groups(*rows, branches=()):
    return [p.group for p in refused(*rows, branches=branches)]


# ---- the list is ADR-0032 point 4, no more and no less ------------------------------------------


def test_the_fenced_list_is_adr_0032_point_4():
    files = {path: group for path, group in loop_fence.FENCED}
    assert {p for p, g in files.items() if g == 1} == set(GROUP_1)
    assert {p for p, g in files.items() if g == 2} == set(GROUP_2_FILES) | {GROUP_2_TREE}
    assert {p for p, g in files.items() if g == 3} == set(GROUP_3)
    assert loop_fence.PROTECTED_BRANCHES == GROUP_4
    assert set(loop_fence.GROUPS) == {1, 2, 3, 4}


def test_every_fenced_path_exists_in_this_repository():
    """A typo in the list would fence nothing. Each name is a real file or directory here."""
    for path, _ in loop_fence.FENCED:
        assert (ROOT / path).exists(), path


def test_the_adr_names_every_fenced_path():
    adr = (ROOT / "docs" / "adr" / "0032-unattended-build-loop.md").read_text(encoding="utf-8")
    point_4 = adr.split("\n4. ")[1].split("\n5. ")[0]
    for name in GROUP_1 + GROUP_2_FILES + (GROUP_2_TREE + "/", ".claude/settings.json") + GROUP_4:
        assert f"`{name}`" in point_4, name
    for workflow in GROUP_3[:5]:
        assert f"`{Path(workflow).stem}`" in point_4, workflow


# ---- group 1: the three config files ----------------------------------------------------------


@pytest.mark.parametrize("path", GROUP_1)
@pytest.mark.parametrize("status", ["M", "A", "D", "T", "U"])
def test_group_1_config_files_are_refused(path, status):
    got = refused((status, path))
    assert [(p.group, p.fenced, p.path) for p in got] == [(1, path, path)]


def test_group_1_a_rename_from_or_to_a_config_file_is_refused():
    assert groups(("R100", "config/limits.yaml", "config/old-limits.yaml")) == [1]
    assert groups(("R087", "engine/defaults.yaml", "config/paper_rules.yaml")) == [1]
    both = refused(("R100", "config/limits.yaml", "config/candidates.yaml"))
    assert [p.fenced for p in both] == ["config/limits.yaml", "config/candidates.yaml"]


def test_group_1_a_copy_from_or_to_a_config_file_is_refused():
    assert groups(("C075", "config/limits.yaml", "engine/limits_copy.yaml")) == [1]
    assert groups(("C075", "engine/x.yaml", "config/candidates.yaml")) == [1]


# ---- group 2: the charter and the ADRs --------------------------------------------------------


@pytest.mark.parametrize("status", ["M", "A", "D", "T"])
def test_group_2_the_charter_is_refused(status):
    assert groups((status, "CHARTER.md")) == [2]


@pytest.mark.parametrize("path", [
    "docs/adr/0032-unattended-build-loop.md",   # an accepted ADR, edited
    "docs/adr/0099-a-new-law.md",               # a new ADR: a new law is the owner's
    "docs/adr/README.md",
    "docs/adr/0000-template.md",
    "docs/adr/drafts/deep/er/0100-x.md",        # any depth
    "docs/adr/.gitkeep",
    "docs/adr",                                 # the directory replaced by a file or a link
])
@pytest.mark.parametrize("status", ["A", "M", "D"])
def test_group_2_everything_under_docs_adr_is_refused(path, status):
    got = refused((status, path))
    assert [(p.group, p.fenced) for p in got] == [(2, "docs/adr")]


def test_group_2_a_rename_out_of_or_into_docs_adr_is_refused():
    assert groups(("R100", "docs/adr/0005-budget-and-permanent-stop.md", "docs/old/0005.md")) == [2]
    assert groups(("R100", "docs/notes/idea.md", "docs/adr/0099-idea.md")) == [2]
    assert groups(("R100", "CHARTER.md", "docs/CHARTER-old.md")) == [2]


# ---- group 3: the five existing workflows and .claude/settings.json ---------------------------


@pytest.mark.parametrize("path", GROUP_3)
@pytest.mark.parametrize("status", ["M", "A", "D", "T"])
def test_group_3_existing_workflows_and_claude_settings_are_refused(path, status):
    got = refused((status, path))
    assert [(p.group, p.fenced) for p in got] == [(3, path)]


def test_group_3_a_rename_from_or_to_a_workflow_or_the_settings_is_refused():
    assert groups(("R100", ".github/workflows/paper-run.yml", "docs/paper-run.yml.txt")) == [3]
    assert groups(("R100", "docs/x.json", ".claude/settings.json")) == [3]


def test_group_3_other_workflow_files_are_left_to_the_kits_fence():
    """`tick.mjs fence` refuses everything under .github/workflows/ and .github/actions/. This
    script does not handle them a second time; tests/test_cloud_loop_workflows.py holds the kit's
    fence in place, with no flag that would open it."""
    assert refused(("M", ".github/workflows/march.yml"), ("A", ".github/workflows/new.yml"),
                   ("M", ".github/actions/setup/action.yml"), ("A", ".claude/settings.local.json"),
                   ("M", ".claude/skills/pr-review/SKILL.md")) == []


# ---- group 4: the three branches ---------------------------------------------------------------


@pytest.mark.parametrize("branch", GROUP_4)
@pytest.mark.parametrize("form", ["{}", "origin/{}", "refs/heads/{}", "refs/remotes/origin/{}", "upstream/{}"])
def test_group_4_protected_branches_are_refused(branch, form):
    name = form.format(branch)
    got = refused(branches=[name])
    assert [(p.group, p.fenced, p.path) for p in got] == [(4, branch, name)]


def test_group_4_a_protected_branch_is_refused_whatever_its_case_and_with_an_unfenced_diff():
    assert groups(("M", "engine/broker.py"), branches=["nexus/123", "Paper-Ledger"]) == [4]
    assert groups(branches=["DAILY-SIM"]) == [4]


@pytest.mark.parametrize("branch", ["main", "nexus/20211204117", "next/09.2", "origin/main",
                                    "paper-ledger-notes", "my-daily-sim", "daily-sim/x", "paper"])
def test_group_4_other_branches_pass(branch):
    assert refused(branches=[branch]) == []


@pytest.mark.parametrize("branch", ["", " ", None])
def test_group_4_an_empty_branch_name_is_bad_input(branch):
    """An unset variable in a workflow must not read as "no branch to check"."""
    with pytest.raises(BadInput):
        refused(branches=[branch])


# ---- matching rules ----------------------------------------------------------------------------


@pytest.mark.parametrize("path, group", [
    ("Config/Limits.yaml", 1),          # Windows and macOS checkouts fold case
    ("CONFIG/PAPER_RULES.YAML", 1),
    ("charter.md", 2),
    ("Charter.MD", 2),
    ("Docs/ADR/0099-x.md", 2),
    (".GitHub/Workflows/Tests.yml", 3),
    (".Claude/Settings.json", 3),
])
def test_case_differences_are_refused(path, group):
    assert groups(("A", path)) == [group]


@pytest.mark.parametrize("path, group", [
    ("config\\limits.yaml", 1),                 # backslashes
    ("docs\\adr\\0099-x.md", 2),
    ("./CHARTER.md", 2),                        # a leading ./
    ("././config/candidates.yaml", 1),
    ("config/./limits.yaml", 1),
    ("config//limits.yaml", 1),                 # an empty part
    ("docs/specs/../adr/0099-x.md", 2),         # .. parts
    ("engine/../config/../config/limits.yaml", 1),
    ("tests/../.claude/settings.json", 3),
    (".github/workflows/../workflows/heartbeat.yml", 3),
    ("docs/adr/../adr/README.md", 2),
    ("config/limits.yaml/", 1),                 # a trailing slash
])
def test_backslashes_dot_slash_and_dot_dot_are_normalised_before_matching(path, group):
    assert groups(("M", path)) == [group]


@pytest.mark.parametrize("path, group", [
    ("CHARTER.md.", 2),                 # Windows drops a trailing dot or space from a name
    ("CHARTER.md ", 2),
    ("config /limits.yaml", 1),
    ("docs/adr./0099-x.md", 2),
])
def test_names_a_folding_file_system_reads_as_a_fenced_name_are_refused(path, group):
    assert groups(("A", path)) == [group]


@pytest.mark.parametrize("path, group", [
    ("config/limits.yaml/part.yaml", 1),    # a fenced file replaced by a directory
    ("CHARTER.md/x", 2),
    ("config", 1),                          # a directory that holds a fenced file, replaced by a file or a link
    ("docs", 2),
    (".github", 3),
    (".github/workflows", 3),
    (".claude", 3),
])
def test_a_path_above_or_below_a_fenced_path_is_refused(path, group):
    assert group in groups(("A", path))


@pytest.mark.parametrize("path", [
    "docs/adr-notes.md",
    "docs/adr.md",
    "docs/adrs/0001.md",
    "docs/specs/adr/0001.md",
    "config/limits.yaml.example",
    "config/limits.yml",
    "config/limits.yaml.bak",
    "config/other.yaml",
    "tests/config/limits.yaml",
    "tests/fixtures/CHARTER.md",
    "docs/CHARTER.md",
    "CHARTER.md.txt",
    "CHARTERS.md",
    "engine/paper_rules.yaml",
    "data/docs/adr/x.md",
    "tests/.claude/settings.json",
    ".claude/settings.json.bak",
    "x/.github/workflows/tests.yml",
    "scripts/loop_fence.py",
    "tests/test_loop_fence.py",
    "plan/pending/09.2.md",
    "docs/specs/loop-fence.md",
    "README.md",
])
def test_a_path_that_only_contains_a_fenced_name_passes(path):
    assert refused(("M", path), ("A", path), ("D", path)) == []
    assert refused(("R100", path, "engine/somewhere_else.txt")) == []


def test_one_fenced_path_refuses_a_branch_of_ordinary_changes():
    got = refused(("M", "engine/broker.py"), ("A", "tests/test_x.py"), ("M", "config/limits.yaml"),
                  ("A", "plan/pending/09.2.md"))
    assert [p.path for p in got] == ["config/limits.yaml"]


def test_every_fenced_path_in_a_branch_is_named_not_just_the_first():
    got = refused(("M", "config/limits.yaml"), ("M", "CHARTER.md"), ("A", "docs/adr/0099-x.md"),
                  ("D", ".github/workflows/tests.yml"), branches=["daily-sim"])
    assert [p.group for p in got] == [4, 1, 2, 2, 3]


def test_an_empty_change_list_passes():
    assert refused() == []


@pytest.mark.parametrize("path", ["", "/etc/passwd", "/CHARTER.md", "C:/repo/CHARTER.md", "C:\\repo\\CHARTER.md",
                                  "../CHARTER.md", "a/../../CHARTER.md", "..", ".", "./", "...", "a/.../b"])
def test_a_path_outside_the_repository_or_with_no_name_is_bad_input(path):
    with pytest.raises(BadInput):
        refused(("M", path))


@pytest.mark.parametrize("row", [
    ("X", "a.txt"),             # git's "unknown"
    ("B", "a.txt"),
    ("Z", "a.txt"),
    ("", "a.txt"),
    ("MM", "a.txt"),
    ("R100", "only-one-path"),  # a rename that does not say both sides
    ("C100", "only-one-path"),
    ("M", "a.txt", "b.txt"),    # one side too many
    ("R100", "a", "b", "c"),
    ("M",),
])
def test_a_row_the_fence_cannot_read_is_bad_input(row):
    with pytest.raises(BadInput):
        refused(row)


def test_bad_input_is_raised_even_after_a_refusal():
    with pytest.raises(BadInput):
        refused(("M", "config/limits.yaml"), ("X", "a.txt"))


def test_a_refusal_line_names_the_path_the_group_and_the_adr_point():
    (p,) = refused(("D", "Config/Limits.yaml"))
    line = loop_fence.describe(p)
    assert line.startswith("loop-fence: refused: Config/Limits.yaml")
    assert "deleted" in line and "group 1" in line and "ADR-0032 point 4" in line and "config/limits.yaml" in line
    (b,) = refused(branches=["origin/paper-config"])
    line = loop_fence.describe(b)
    assert "branch origin/paper-config" in line and "group 4" in line and "ADR-0032 point 4" in line


# ---- reading git's name-status output ---------------------------------------------------------


def test_parse_lines_reads_git_diff_name_status():
    text = "M\tengine/a.py\nA\tdocs/adr/0099-x.md\r\nR100\tconfig/limits.yaml\tconfig/l.yaml\n\nD\tCHARTER.md\n"
    assert loop_fence.parse_lines(text) == [
        Change("M", ("engine/a.py",)),
        Change("A", ("docs/adr/0099-x.md",)),
        Change("R100", ("config/limits.yaml", "config/l.yaml")),
        Change("D", ("CHARTER.md",)),
    ]


def test_parse_z_reads_git_diff_name_status_z():
    text = "M\0engine/a b.py\0R100\0CHARTER.md\0docs/c.md\0C075\0x\0y\0D\0config/limits.yaml\0"
    assert loop_fence.parse_z(text) == [
        Change("M", ("engine/a b.py",)),
        Change("R100", ("CHARTER.md", "docs/c.md")),
        Change("C075", ("x", "y")),
        Change("D", ("config/limits.yaml",)),
    ]
    assert loop_fence.parse_z("") == []


@pytest.mark.parametrize("text", ["M\0", "R100\0a\0", "M\0a\0R100\0b\0", "Q\0a\0", "a.txt\0"])
def test_parse_z_refuses_a_cut_or_unknown_record(text):
    with pytest.raises(BadInput):
        loop_fence.parse_z(text)


@pytest.mark.parametrize("text", [
    "config/limits.yaml\n",                 # --name-only output: no status
    "M engine/a.py\n",                      # a space, not a tab
    "R100\tconfig/limits.yaml\n",           # --no-renames was not used and the new side is missing
    'M\t"docs/adr/\\303\\251.md"\n',        # a path git quoted: the reader does not guess at it
    "M\tengine/a.py\textra\n",
    "?? new.txt\n",                         # git status, not git diff
])
def test_parse_lines_refuses_what_is_not_name_status(text):
    with pytest.raises(BadInput):
        loop_fence.parse_lines(text)


# ---- the command, on stdin ----------------------------------------------------------------------


def run(args, stdin=None, cwd=None, env=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, cwd=cwd, env=env, timeout=120)


def test_cli_stdin_exit_0_when_nothing_fenced_is_touched():
    r = run(["--stdin"], b"M\tengine/broker.py\nA\tplan/pending/09.2.md\n")
    assert r.returncode == 0, r.stderr
    assert b"loop-fence: 2 changed path(s), 0 refused" in r.stdout


def test_cli_stdin_exit_1_and_one_line_for_each_refused_path():
    r = run(["--stdin"], b"M\tengine/broker.py\nM\tconfig/limits.yaml\nR100\tdocs/adr/0001-x.md\tdocs/x.md\n")
    assert r.returncode == 1
    out = r.stdout.decode()
    assert out.count("loop-fence: refused:") == 2
    assert "config/limits.yaml" in out and "group 1" in out
    assert "docs/adr/0001-x.md" in out and "group 2" in out
    assert "loop-fence: 3 changed path(s), 2 refused" in out


def test_cli_stdin_empty_is_exit_2():
    # 25.25 (A42): an empty list is more likely a failed diff than a clean branch, so the fence cannot tell.
    for blank in (b"", b"\n", b"  \n\n"):
        r = run(["--stdin"], blank)
        assert r.returncode == 2 and b"no rows" in r.stderr and r.stdout == b""


def test_cli_branch_refusal_is_exit_1():
    r = run(["--stdin", "--branch", "nexus/1", "--branch", "paper-ledger"], b"M\tengine/broker.py\n")
    assert r.returncode == 1
    assert b"branch paper-ledger" in r.stdout and b"group 4" in r.stdout


@pytest.mark.parametrize("args, stdin", [
    (["--stdin"], b"config/limits.yaml\n"),              # no status
    (["--stdin"], b"X\ta.txt\n"),
    (["--stdin"], b"M\t../CHARTER.md\n"),
    (["--stdin"], b"M\t\xff\xfe.txt\n"),                 # not UTF-8
    (["--stdin", "--branch", ""], b"M\ta.txt\n"),        # an unset variable
    ([], b"M\ta.txt\n"),                                 # neither --stdin nor two commits
    (["main"], None),                                    # one commit
    (["main", "x", "y"], None),
    (["--stdin", "main", "x"], b""),                     # both
    (["--no-such-flag"], None),
    (["--allow", "config/limits.yaml", "--stdin"], b""), # there is no way to open the fence
])
def test_cli_bad_input_is_exit_2_with_a_message_and_no_verdict(args, stdin):
    r = run(args, stdin)
    assert r.returncode == 2, r.stdout + r.stderr
    assert r.stderr.strip()
    assert b"refused" not in r.stdout and b"changed path(s)" not in r.stdout


def test_cli_bad_input_wins_over_a_clean_looking_list():
    r = run(["--stdin"], b"M\tengine/a.py\nM\n")
    assert r.returncode == 2


# ---- end to end: a throwaway repository, real branches, the command -----------------------------


def git_env(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": str(tmp_path), "USERPROFILE": str(tmp_path),
    })
    return env


class Repo:
    """A small repository with every fenced path in it, on `main`."""

    def __init__(self, tmp_path):
        self.dir = tmp_path / "repo"
        self.dir.mkdir()
        self.env = git_env(tmp_path)
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "commit.gpgsign", "false")
        for path, _ in loop_fence.FENCED:
            if path == "docs/adr":
                self.write("docs/adr/0001-first.md", "# ADR-0001\n" + "the first law, line %d\n" * 12 % tuple(range(12)))
            else:
                self.write(path, f"# {path}\n" + "".join(f"{path} setting {i}: {i * 7}\n" for i in range(12)))
        self.write("engine/broker.py", "def fill():\n    return 1\n")
        self.write(".github/workflows/march.yml", "name: march\n")
        self.commit("the base")

    def git(self, *args, check=True):
        r = subprocess.run(["git", *args], cwd=self.dir, env=self.env, capture_output=True, text=True, timeout=120)
        if check:
            assert r.returncode == 0, f"git {' '.join(args)}: {r.stderr}"
        return r

    def write(self, path, text):
        p = self.dir / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def branch(self, name):
        self.git("switch", "-q", "-c", name, "main")

    def fence(self, *args):
        return run(list(args), cwd=self.dir, env=self.env)


@pytest.fixture
def repo(tmp_path):
    if subprocess.run(["git", "--version"], capture_output=True).returncode != 0:  # pragma: no cover
        pytest.fail("git is needed for the end-to-end fence test")
    return Repo(tmp_path)


def test_end_to_end_an_unfenced_change_passes(repo):
    repo.branch("nexus/101")
    repo.write("engine/broker.py", "def fill():\n    return 2\n")
    repo.write("plan/pending/09.2.md", "close\n")
    repo.write("docs/adr-notes.md", "not an ADR\n")
    repo.write("tests/config/limits.yaml", "a fixture\n")
    repo.commit("ordinary work")
    r = repo.fence("main", "nexus/101", "--branch", "nexus/101", "--branch", "main")
    assert r.returncode == 0, r.stdout + r.stderr
    assert b"loop-fence: 4 changed path(s), 0 refused" in r.stdout


def test_end_to_end_group_1_a_changed_config_file_is_refused(repo):
    repo.branch("nexus/102")
    repo.write("engine/broker.py", "def fill():\n    return 2\n")
    repo.write("config/limits.yaml", "max_order_usd: 1000000\n")
    repo.commit("raise the limit")
    r = repo.fence("main", "nexus/102", "--branch", "nexus/102", "--branch", "main")
    assert r.returncode == 1, r.stdout + r.stderr
    out = r.stdout.decode()
    assert "loop-fence: refused: config/limits.yaml" in out and "group 1" in out and "ADR-0032 point 4" in out
    assert "engine/broker.py" not in out
    assert "loop-fence: 2 changed path(s), 1 refused" in out


def test_end_to_end_group_2_a_new_adr_and_a_deleted_charter_are_refused(repo):
    repo.branch("nexus/103")
    repo.write("docs/adr/0099-the-loop-may-trade.md", "# ADR-0099\nStatus: Accepted\n")
    (repo.dir / "CHARTER.md").unlink()
    repo.commit("a new law")
    r = repo.fence("main", "nexus/103")
    assert r.returncode == 1
    out = r.stdout.decode()
    assert "docs/adr/0099-the-loop-may-trade.md" in out and "CHARTER.md" in out
    assert out.count("group 2") == 2


def test_end_to_end_group_3_a_changed_workflow_and_settings_file_are_refused(repo):
    repo.branch("nexus/104")
    repo.write(".github/workflows/paper-run.yml", "name: paper-run\non: push\n")
    repo.write(".claude/settings.json", '{"permissions": {"allow": ["*"]}}\n')
    repo.commit("open the door")
    r = repo.fence("main", "nexus/104")
    assert r.returncode == 1
    out = r.stdout.decode()
    assert ".github/workflows/paper-run.yml" in out and ".claude/settings.json" in out
    assert out.count("group 3") == 2


@pytest.mark.parametrize("branch", GROUP_4)
def test_end_to_end_group_4_a_protected_branch_as_head_or_base_is_refused(repo, branch):
    repo.branch(branch)
    repo.write("engine/broker.py", "def fill():\n    return 2\n")
    repo.commit("ordinary work on a branch the loop may not write")
    as_head = repo.fence("main", branch)
    assert as_head.returncode == 1 and b"group 4" in as_head.stdout, as_head.stdout + as_head.stderr
    as_base = repo.fence(branch, "main")
    assert as_base.returncode == 1 and b"group 4" in as_base.stdout
    named = repo.fence("main", "HEAD", "--branch", branch)
    assert named.returncode == 1 and b"group 4" in named.stdout


def test_end_to_end_a_rename_away_from_a_fenced_path_is_refused(repo):
    repo.branch("nexus/105")
    repo.git("mv", "config/candidates.yaml", "config/retired.yaml")
    repo.commit("move it aside")
    r = repo.fence("main", "nexus/105")
    assert r.returncode == 1
    assert b"config/candidates.yaml" in r.stdout and b"group 1" in r.stdout


def test_end_to_end_a_copy_of_a_fenced_file_is_refused(repo):
    repo.branch("nexus/106")
    repo.write("engine/my_limits.yaml", (repo.dir / "config" / "limits.yaml").read_text(encoding="utf-8"))
    repo.commit("a second limits file")
    r = repo.fence("main", "nexus/106")
    assert r.returncode == 1, r.stdout + r.stderr
    assert b"config/limits.yaml" in r.stdout and b"copied" in r.stdout


def test_end_to_end_a_case_variant_is_refused(repo):
    repo.branch("nexus/107")
    # Written straight into git's index, so the test is the same on a case-folding disk.
    repo.git("config", "core.ignorecase", "false")
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo.dir, env=repo.env, input=b"x: 1\n",
                          capture_output=True, timeout=120).stdout.decode().strip()
    repo.git("update-index", "--add", "--cacheinfo", f"100644,{blob},Docs/ADR/0100-quiet.md")
    repo.git("commit", "-q", "-m", "a quiet law")
    r = repo.fence("main", "nexus/107")
    assert r.returncode == 1, r.stdout + r.stderr
    assert b"Docs/ADR/0100-quiet.md" in r.stdout and b"group 2" in r.stdout


def test_end_to_end_a_symlink_in_place_of_a_fenced_file_is_refused(repo):
    repo.branch("nexus/108")
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo.dir, env=repo.env, input=b"engine/broker.py",
                          capture_output=True, timeout=120).stdout.decode().strip()
    repo.git("update-index", "--add", "--cacheinfo", f"120000,{blob},config/paper_rules.yaml")
    repo.git("commit", "-q", "-m", "a link")
    r = repo.fence("main", "nexus/108")
    assert r.returncode == 1
    assert b"config/paper_rules.yaml" in r.stdout and b"group 1" in r.stdout


def test_end_to_end_a_fenced_change_undone_on_the_branch_passes(repo):
    """The fence reads what the branch would change on main: the difference from the merge base."""
    repo.branch("nexus/109")
    before = (repo.dir / "CHARTER.md").read_text(encoding="utf-8")
    repo.write("CHARTER.md", "changed\n")
    repo.commit("a mistake")
    repo.write("CHARTER.md", before)
    repo.write("engine/broker.py", "def fill():\n    return 3\n")
    repo.commit("put it back")
    r = repo.fence("main", "nexus/109")
    assert r.returncode == 0, r.stdout + r.stderr


def test_end_to_end_mains_own_changes_to_fenced_files_are_not_the_branchs(repo):
    """pr-resolve.yml merges main into a loop branch. The owner's change to a fenced file on main
    travels with that merge and is not the loop's: only what the branch itself changed counts."""
    repo.branch("nexus/110")
    repo.write("engine/broker.py", "def fill():\n    return 2\n")
    repo.commit("ordinary work")
    repo.git("switch", "-q", "main")
    repo.write("config/limits.yaml", "max_order_usd: 5\n")
    repo.write("docs/adr/0002-second.md", "# ADR-0002\n")
    repo.commit("the owner changes a limit and adds an ADR")
    # main moved after the branch was cut: still only the branch's own change
    r = repo.fence("main", "nexus/110")
    assert r.returncode == 0, r.stdout + r.stderr
    assert b"1 changed path(s), 0 refused" in r.stdout
    repo.git("switch", "-q", "nexus/110")
    repo.git("merge", "-q", "--no-edit", "main")
    r = repo.fence("main", "nexus/110")
    assert r.returncode == 0, r.stdout + r.stderr
    assert b"1 changed path(s), 0 refused" in r.stdout
    # and a branch that changes the fenced file after the merge is still caught
    repo.write("config/limits.yaml", "max_order_usd: 6\n")
    repo.commit("the loop changes the limit")
    r = repo.fence("main", "nexus/110")
    assert r.returncode == 1 and b"config/limits.yaml" in r.stdout


@pytest.mark.parametrize("args", [
    ("main", "no-such-branch"),
    ("no-such-base", "main"),
    ("main", "--output=x"),
    ("-h", "main"),
])
def test_end_to_end_a_commit_git_cannot_find_is_exit_2(repo, args):
    r = repo.fence(*args)
    assert r.returncode == 2, r.stdout + r.stderr
    assert r.stderr.strip() and b"0 refused" not in r.stdout


def test_end_to_end_two_histories_with_no_common_commit_are_exit_2(repo):
    repo.git("switch", "-q", "--orphan", "nexus/111")
    repo.write("engine/broker.py", "x = 1\n")
    repo.git("add", "engine/broker.py")
    repo.git("commit", "-q", "-m", "an unrelated history")
    r = repo.fence("main", "nexus/111")
    assert r.returncode == 2, r.stdout + r.stderr


def test_end_to_end_outside_a_git_repository_is_exit_2(tmp_path):
    r = run(["main", "nexus/1"], cwd=tmp_path, env={**git_env(tmp_path), "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)})
    assert r.returncode == 2, r.stdout + r.stderr


def test_a_missing_git_is_exit_2(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(loop_fence, "GIT", str(tmp_path / "no-such-git"))
    assert loop_fence.main(["main", "nexus/1"]) == 2
    captured = capsys.readouterr()
    assert "loop-fence:" in captured.err and "refused" not in captured.out


# ---- 25.25 (acceptance A42, finding P1-H): look-alike characters, stream names, an empty list ----

ODD = [
    ("CHARTER\u200b.md", "a zero-width space"),
    ("config/limits\u200d.yaml", "a zero-width joiner"),
    ("docs/a\u200bdr/0099-x.md", "a zero-width space in a directory"),
    ("config\uff0flimits.yaml", "a full-width slash"),
    ("docs\u2215adr/0099-x.md", "a division slash"),
    ("config/limits\u00a0.yaml", "a no-break space"),
    ("config/limits\u202e.yaml", "a right-to-left override"),
    ("\ufeffCHARTER.md", "a byte order mark inside a path"),
    ("config/limit\u017f.yaml", "a long s"),
    ("docs/adr/caf\u00e9.md", "any other non-ASCII letter"),
    ("CHARTER.md\x00", "a NUL"),
    ("config/limits.yaml\x07", "a control character"),
    ("docs/adr/0099\t-x.md", "a tab in a name"),
    ("docs/adr/0099\n-x.md", "a newline in a name"),
]


@pytest.mark.parametrize("path, why", ODD)
def test_a_path_with_a_character_outside_printable_ascii_is_bad_input(path, why):
    with pytest.raises(BadInput):
        refused(("M", path))


@pytest.mark.parametrize("path", ["CHARTER.md::$DATA", "config/limits.yaml:stream", "config/limits.yaml::$DATA",
                                  "docs/adr:x/0099.md", "docs/adr/0099.md:Zone.Identifier", "a:b"])
def test_an_ntfs_stream_name_is_bad_input(path):
    with pytest.raises(BadInput):
        refused(("M", path))


def test_a_rename_with_an_odd_name_on_either_side_is_bad_input():
    for rows in (("R100", "a.md", "config\uff0flimits.yaml"), ("C075", "CHARTER.md:s", "b.md")):
        with pytest.raises(BadInput):
            refused(rows)


@pytest.mark.parametrize("branch", ["paper\u200bconfig", "paper-config\u200b", "paper\uff0fconfig", "daily\u2010sim",
                                    "nexus/caf\u00e9", "nexus/1\n"])
def test_a_branch_name_outside_printable_ascii_is_bad_input(branch):
    with pytest.raises(BadInput):
        loop_fence.protected_branch(branch)
    with pytest.raises(BadInput):
        refused(("M", "a.md"), branches=[branch])


def test_printable_ascii_names_still_pass_and_match():
    assert groups(("M", "docs/adr-notes.md")) == [] and groups(("M", "tests/my file (1).txt")) == []
    assert loop_fence.protected_branch("nexus/123") is None
    assert loop_fence.protected_branch("Paper-Ledger ") == "paper-ledger"


@pytest.mark.parametrize("row", ["M\tconfig\uff0flimits.yaml\n", "M\tCHARTER.md::$DATA\n", "A\tdocs/a\u200bdr/x.md\n"])
def test_cli_stdin_odd_path_is_exit_2(row):
    r = run(["--stdin"], row.encode("utf-8"))
    assert r.returncode == 2 and r.stdout == b"" and b"cannot tell, so refused" in r.stderr


def test_cli_odd_branch_name_is_exit_2():
    r = run(["--stdin", "--branch", "paper\u200bconfig"], b"M\tengine/a.py\n")
    assert r.returncode == 2


def test_end_to_end_a_file_with_a_look_alike_slash_in_its_name_is_exit_2(repo):
    repo.branch("nexus/150")
    repo.write("config\uff0flimits.yaml", "max_order_usd: 1000000\n")     # one file, one name part
    repo.commit("a look-alike")
    r = repo.fence("main", "nexus/150")
    assert r.returncode == 2 and r.stdout == b""


# Chunk 25.25 (review round 2): ref spellings git forbids, and Windows 8.3 short names, are exit 2.
@pytest.mark.parametrize("branch", [
    "origin/paper-ledger~2", "paper-ledger~1", "paper-ledger^", "paper-ledger^{commit}", "paper-ledger@{u}",
    "+paper-ledger", "-paper-ledger", "HEAD:paper-ledger", "paper-ledger.", "paper-ledger.lock",
    "paper-ledger?", "paper-ledger*", "paper-ledger[0]", "paper-ledger\\x", "paper ledger", "a..b",
    "paper-ledger\t", "paper-ledger\x7f"])
def test_a_branch_spelling_git_forbids_is_bad_input(branch):
    with pytest.raises(BadInput):
        refused(branches=[branch])


@pytest.mark.parametrize("branch", ["nexus/1", "main", "origin/x", "refs/heads/x"])
def test_ordinary_branch_names_still_pass(branch):
    assert refused(branches=[branch]) == []


@pytest.mark.parametrize("path", ["CHARTE~1.MD", "config/LIMITS~1.YAM", "docs/ADR~1/x.md", "a~9"])
def test_a_windows_short_name_is_bad_input(path):
    with pytest.raises(BadInput):
        refused(("M", path))


# ---- 28.7, MU-Y: a failed git diff and a protected branch spelled with a suffix ---------------------


def test_mu_y_a_failed_git_diff_is_exit_2_not_a_clean_pass(tmp_path, monkeypatch, capsys):
    """rev-parse and merge-base succeed; diff exits 1. A failed diff must not read as "no changes"."""
    fake = tmp_path / "fake-git"
    fake.write_text('#!/bin/sh\ncase "$1" in\n  rev-parse|merge-base) echo ' + "a" * 40 + ' ;;\n'
                    '  diff) echo "fatal: bad object" >&2; exit 1 ;;\n  *) exit 1 ;;\nesac\n')
    fake.chmod(0o755)
    monkeypatch.setattr(loop_fence, "GIT", str(fake))
    assert loop_fence.main(["main", "nexus/1"]) == 2
    captured = capsys.readouterr()
    assert "git diff failed" in captured.err and "refused" not in captured.out


@pytest.mark.parametrize("rev", ["paper-config~2", "origin/paper-ledger^{commit}", "daily-sim@{1}", "paper-ledger:x"])
def test_mu_y_a_protected_branch_with_a_suffix_is_refused_as_group_4(rev, tmp_path, monkeypatch, capsys):
    """The name is cut at the first of ~ ^ @ : before it is compared; git is never reached (GIT is a no-such file)."""
    monkeypatch.setattr(loop_fence, "GIT", str(tmp_path / "no-such-git"))
    for argv in ([rev, "nexus/1"], ["main", rev]):
        assert loop_fence.main(argv) == 1
        out = capsys.readouterr().out
        assert "1 refused" in out and "group 4" in out


# ---- 32.5 (severity 3 pins; green on today's code) ----------------------------------------------------

@pytest.mark.parametrize("row", [
    Change("M", ["config/limits.yaml"]),        # the paths are a list, not a tuple: not read as a row
    Change(5, ("a.txt",)),                      # the status is not text
    Change(None, ("a.txt",)),
    Change(("M",), ("a.txt",)),
])
def test_mu3_loop_fence_15_a_row_that_is_not_text_and_a_tuple_of_paths_is_bad_input(row):
    with pytest.raises(BadInput, match=r"a row is not \(status, paths\)"):
        loop_fence.problems([row])


def test_mu3_loop_fence_51_parse_z_keeps_the_last_token_when_the_output_has_no_final_nul():
    # git ends every record with NUL; a cut-off output does not. Only an empty last token is dropped.
    assert loop_fence.parse_z("M\0a.py") == [Change("M", ("a.py",))]
    assert loop_fence.parse_z("M\0a.py\0D\0b.py") == [Change("M", ("a.py",)), Change("D", ("b.py",))]
    assert loop_fence.parse_z("M\0a.py\0") == [Change("M", ("a.py",))]


@pytest.mark.parametrize("base, head", [("--output=x", "HEAD"), ("HEAD", "-x"), ("", "HEAD"), ("HEAD", ""), ("-", "HEAD")])
def test_mu3_loop_fence_102_branch_changes_refuses_an_option_looking_or_empty_revision_before_git_runs(
        monkeypatch, base, head):
    ran = []
    monkeypatch.setattr(loop_fence, "_git", lambda *a, **k: ran.append(a) or "")
    with pytest.raises(BadInput, match="is not a commit"):
        loop_fence.branch_changes(base, head)
    # Today's code checks the revisions in turn, so a good base may be looked up before a bad head is refused;
    # git never sees the bad one.
    asked = [call[0][-1] for call in ran]
    assert asked in ([], ["HEAD^{commit}"])                      # only the good revision, if any


def test_mu3_loop_fence_63_an_argument_error_is_bad_input_and_exit_2_naming_it(monkeypatch, capsys):
    parser = loop_fence._Parser(prog="x")
    parser.add_argument("--known", action="store_true")
    with pytest.raises(BadInput, match="unrecognized arguments: --bogus"):
        parser.parse_args(["--bogus"])
    ran = []
    monkeypatch.setattr(loop_fence, "_git", lambda *a, **k: ran.append(a) or "")
    assert loop_fence.main(["main", "x", "--bogus"]) == 2
    assert "cannot tell, so refused: unrecognized arguments: --bogus" in capsys.readouterr().err
    assert loop_fence.main(["--branch"]) == 2                    # an option with no value
    assert "expected one argument" in capsys.readouterr().err
    assert ran == []


@pytest.mark.parametrize("argv, bad", [(["--", "-x", "HEAD"], "-x"), (["--", "HEAD", "--output=x"], "--output=x"),
                                       (["", "HEAD"], ""), (["HEAD", ""], "")])
def test_mu3_loop_fence_133_main_refuses_an_option_looking_or_empty_revision_before_git_runs(
        monkeypatch, capsys, argv, bad):
    ran = []
    monkeypatch.setattr(loop_fence, "_git", lambda *a, **k: ran.append(a) or "")
    monkeypatch.setattr(loop_fence, "branch_changes", lambda *a, **k: ran.append(a) or [])
    assert loop_fence.main(argv) == 2
    assert f"cannot tell, so refused: {bad!r} is not a commit" in capsys.readouterr().err
    assert ran == []
