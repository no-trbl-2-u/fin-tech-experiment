"""scripts/tests_select.py picks the test files a change can affect (spec 39 A1, ADR-0057).

Each rule is shown on a small temporary repo: it picks the file the rule
names and misses an unrelated one. A few cases run the real CLI.
"""
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import tests_select as ts  # noqa: E402

SCRIPT = os.path.join(ROOT, "scripts", "tests_select.py")


def _write(root, rel, text=""):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path):
    r = tmp_path
    _write(r, "engine/__init__.py")
    _write(r, "engine/core.py", "X = 1\n")
    _write(r, "engine/util.py", "from engine import core\n")
    _write(r, "engine/other.py", "Y = 2\n")
    _write(r, "scripts/cli.py", "import util_s\n")
    _write(r, "scripts/util_s.py", "from engine.util import X\n")
    _write(r, "scripts/lone.py", "Z = 3\n")
    _write(r, "tests/helpers.py", "import engine.other\n")
    _write(r, "config/limits.yaml", "a: 1\n")
    _write(r, "config/costs.yaml", "b: 2\n")
    _write(r, "docs/a.md", "x\n")
    _write(r, "plan/n.md", "x\n")
    _write(r, "tests/test_plain.py", "def test_a():\n    assert True\n")
    return r


def pick(repo, *changed):
    picked, _ = ts.Selector(repo).select(list(changed))
    return picked


def test_rule1_changed_test_file_picks_itself_only(repo):
    _write(repo, "tests/test_other.py", "def test_b():\n    pass\n")
    assert pick(repo, "tests/test_other.py") == ["tests/test_other.py"]


def test_rule2_direct_import(repo):
    _write(repo, "tests/test_imp.py", "from engine import other\n")
    assert pick(repo, "engine/other.py") == ["tests/test_imp.py"]
    assert pick(repo, "engine/core.py") == []


def test_rule2_transitive_through_engine_and_scripts(repo):
    _write(repo, "tests/test_deep.py",
           "import sys, os\nsys.path.insert(0, os.path.join('x', 'scripts'))\nimport cli\n")
    # cli -> util_s -> engine.util -> engine.core
    assert pick(repo, "engine/core.py") == ["tests/test_deep.py"]
    assert pick(repo, "scripts/util_s.py") == ["tests/test_deep.py"]
    assert pick(repo, "scripts/lone.py") == []


def test_rule2_scripts_imported_as_top_level_module(repo):
    _write(repo, "tests/test_cli.py", "import lone as cli\n")
    assert pick(repo, "scripts/lone.py") == ["tests/test_cli.py"]
    assert pick(repo, "scripts/cli.py") == []


def test_rule2_test_helper_modules_count(repo):
    _write(repo, "tests/test_h.py", "from helpers import thing\n")
    _write(repo, "tests/test_base.py", "def test_c():\n    pass\n")
    _write(repo, "tests/test_child.py", "from test_base import test_c\n")
    assert pick(repo, "tests/helpers.py") == ["tests/test_h.py"]
    assert pick(repo, "engine/other.py") == ["tests/test_h.py"]  # helpers -> engine.other
    assert pick(repo, "tests/test_base.py") == ["tests/test_base.py", "tests/test_child.py"]


def test_rule2_package_and_import_inside_function(repo):
    _write(repo, "tests/test_late.py", "def test_x():\n    import engine.core\n")
    assert pick(repo, "engine/core.py") == ["tests/test_late.py"]
    assert pick(repo, "engine/__init__.py") == ["tests/test_late.py"]


def test_rule2_deleted_module_selects_its_importers(repo):
    _write(repo, "tests/test_gone.py", "from engine import gone\n")
    # engine/gone.py does not exist (deleted): the import still names it
    assert pick(repo, "engine/gone.py") == ["tests/test_gone.py"]
    assert pick(repo, "engine/core.py") == []


def test_rule2_relative_import(repo):
    _write(repo, "engine/sub/__init__.py")
    _write(repo, "engine/sub/a.py", "from . import b\n")
    _write(repo, "engine/sub/b.py", "")
    _write(repo, "tests/test_rel.py", "import engine.sub.a\n")
    assert pick(repo, "engine/sub/b.py") == ["tests/test_rel.py"]


def test_rule3_repo_path_in_source(repo):
    _write(repo, "tests/test_cfg.py", "P = 'config/limits.yaml'\n")
    assert pick(repo, "config/limits.yaml") == ["tests/test_cfg.py"]
    assert pick(repo, "config/costs.yaml") == []


def test_rule3_file_name_in_path_like_literal(repo):
    _write(repo, "tests/test_name.py", "p = ROOT / 'config' / 'limits.yaml'\n")
    _write(repo, "tests/test_word.py", "msg = 'the limits.yaml file is read'\n")
    got = pick(repo, "config/limits.yaml")
    assert "tests/test_name.py" in got
    assert "tests/test_plain.py" not in got
    assert pick(repo, "config/costs.yaml") == []


def test_rule3_name_only_inside_a_path_not_a_sentence_prefix(repo):
    _write(repo, "tests/test_dir.py", "p = 'somewhere/limits.yaml'\n")
    assert pick(repo, "config/limits.yaml") == ["tests/test_dir.py"]


def test_rule4_scan_selects_on_change_under_the_folder(repo):
    _write(repo, "tests/test_scan.py",
           "from pathlib import Path\nROOT = Path('.')\n"
           "def test_s():\n    list((ROOT / 'docs').glob('*.md'))\n")
    assert pick(repo, "docs/b.md") == ["tests/test_scan.py"]
    assert pick(repo, "plan/n.md") == []
    assert pick(repo, "docs/sub/c.md") == ["tests/test_scan.py"]


def test_rule4_new_file_under_scanned_folder_selects_the_scanner(repo):
    _write(repo, "tests/test_new.py",
           "import os\nD = os.path.join(os.path.dirname(__file__), '..', 'config')\n"
           "def test_n():\n    os.listdir('config')\n")
    assert not (repo / "config" / "brand_new.yaml").exists()
    assert pick(repo, "config/brand_new.yaml") == ["tests/test_new.py"]
    assert pick(repo, "docs/a.md") == []


def test_rule4_walk_and_rglob_and_iterdir_all_count(repo):
    for name, call in (("w", "os.walk('docs')"), ("r", "P.rglob('*.md')"),
                       ("i", "P.iterdir()")):
        _write(repo, f"tests/test_{name}.py",
               f"import os\nfrom pathlib import Path\nP = Path('docs')\ndef test_z():\n    {call}\n")
    got = pick(repo, "docs/z.md")
    assert {"tests/test_w.py", "tests/test_r.py", "tests/test_i.py"} <= set(got)
    assert pick(repo, "config/limits.yaml") == []


def test_rule4_scan_with_unreadable_folder_always_runs(repo):
    _write(repo, "tests/test_blind.py",
           "from pathlib import Path\nROOT = Path(__file__).parent.parent\n"
           "def test_b():\n    list(ROOT.rglob('*.py'))\n")
    assert pick(repo, "plan/n.md") == ["tests/test_blind.py"]
    assert pick(repo, "docs/a.md") == ["tests/test_blind.py"]


def test_rule4_scan_of_a_temp_dir_only_is_not_a_repo_scan(repo):
    _write(repo, "tests/test_tmp.py",
           "import os\ndef test_t(tmp_path):\n    assert os.listdir(tmp_path) == []\n")
    assert pick(repo, "docs/a.md") == []


def test_nothing_selected_for_an_unrelated_change(repo):
    assert pick(repo, "plan/n.md") == []


def test_output_is_sorted_and_only_test_files(repo):
    _write(repo, "tests/test_b.py", "import engine.core\n")
    _write(repo, "tests/test_a.py", "import engine.core\n")
    _write(repo, "tests/notatest.py", "import engine.core\n")
    assert pick(repo, "engine/core.py") == ["tests/test_a.py", "tests/test_b.py"]


# ---- ALL ------------------------------------------------------------

@pytest.mark.parametrize("changed", [
    "tests/conftest.py", "requirements.txt", "requirements-dev.txt",
    "pytest.ini", "pyproject.toml", "setup.cfg",
    ".github/workflows/tests.yml", "scripts/tests_select.py",
])
def test_all_files_print_ALL(changed, capsys):
    assert ts.main(["--base", "main", "--changed", "docs/a.md", changed]) == 0
    out = capsys.readouterr()
    assert out.out == "ALL\n"
    assert changed in out.err


def test_other_workflow_is_not_all(capsys):
    assert ts.main(["--base", "main", "--changed", ".github/workflows/other.yml"]) == 0
    assert capsys.readouterr().out != "ALL\n"


def test_unreadable_diff_prints_ALL(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(ts, "ROOT", tmp_path)  # not a git repo
    monkeypatch.setattr(ts, "git_changed", lambda base, root=None: None)
    assert ts.main(["--base", "no-such-ref"]) == 0
    out = capsys.readouterr()
    assert out.out == "ALL\n"
    assert "cannot be read" in out.err


def test_git_diff_is_used_without_changed(tmp_path):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, env=env,
                       capture_output=True)

    git("init", "-q", "-b", "main")
    _write(tmp_path, "engine/core.py", "X=1\n")
    _write(tmp_path, "tests/test_core.py", "import engine.core\n")
    _write(tmp_path, "tests/test_free.py", "def test_f():\n    pass\n")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    _write(tmp_path, "engine/core.py", "X=2\n")
    git("commit", "-q", "-am", "change")
    assert ts.git_changed("HEAD~1", tmp_path) == ["engine/core.py"]
    assert ts.run("HEAD~1", root=tmp_path) == ("LIST", ["tests/test_core.py"])
    assert ts.run("nope", root=tmp_path)[0] == "ALL"


# ---- CLI --------------------------------------------------------------

def _cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True,
                          text=True, cwd=ROOT)


def test_cli_bad_argument_exits_2():
    assert _cli("--nope").returncode == 2
    assert _cli().returncode == 2  # --base is required


def test_cli_real_repo_changed_file_selects_its_own_test():
    r = _cli("--base", "main", "--changed", "tests/test_tests_select.py")
    assert r.returncode == 0
    assert "tests/test_tests_select.py" in r.stdout.splitlines()  # rule 1 (others may name it)


def test_cli_real_repo_import_and_unrelated():
    r = _cli("--base", "main", "--changed", "engine/metrics.py")
    lines = r.stdout.splitlines()
    assert r.returncode == 0
    assert "tests/test_metrics.py" in lines
    assert lines == sorted(lines)
    assert "tests/test_tests_select.py" in lines  # its source names the path (rule 3)
    assert 0 < len(lines) < len(list((ts.ROOT / "tests").glob("test_*.py")))


def test_nothing_selected_prints_nothing(repo, capsys, monkeypatch):
    monkeypatch.setattr(ts, "ROOT", repo)
    assert ts.main(["--base", "main", "--changed", "plan/n.md"]) == 0
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""


def test_cli_empty_changed_prints_nothing():
    r = _cli("--base", "main", "--changed")
    assert r.returncode == 0 and r.stdout == ""
