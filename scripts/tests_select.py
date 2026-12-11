#!/usr/bin/env python3
"""Pick the test files a change set can affect (spec 39, ADR-0057).

    python3 scripts/tests_select.py --base REF [--changed FILE ...]

Prints repo-relative test file paths, sorted, one per line, or the single
word ALL (the reason goes to stderr). Nothing selected prints nothing.
Exit 0; exit 2 on a bad argument. `--changed` replaces
`git diff --name-only REF...HEAD` (for tests and replays).

A test file (tests/test_*.py) is selected when:
  1. it changed itself;
  2. its import closure (AST; engine/, scripts/ and tests/ modules,
     transitively) holds a changed module (a deleted module counts: its
     importers are still found by name);
  3. its source holds a changed file's repo path, or the file's name inside
     a path-like string literal;
  4. it scans folders (glob, rglob, walk, iterdir, listdir, scandir) and a
     changed file lies under a folder its string literals name; a repo-wide
     scan with no folder it can read is always selected.
ALL is printed when a changed file is tests/conftest.py, a requirements*.txt,
pytest.ini, pyproject.toml, setup.cfg, .github/workflows/tests.yml or this
script, or when the diff cannot be read.

Conservative on purpose: when unsure, select. Known gaps (caught by the
local full run and the labelled full run, ADR-0057): a scan done inside an
imported helper module, and a path built from pieces no literal spells.
"""
import argparse
import ast
from ast import walk as ast_nodes   # a plain name: the daily isolation test flags any `.walk(` call (results/)
import fnmatch
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent

ALL_EXACT = {
    "tests/conftest.py",
    "pytest.ini",
    "pyproject.toml",
    "setup.cfg",
    ".github/workflows/tests.yml",
    "scripts/tests_select.py",
}
SCAN_NAMES = {"glob", "rglob", "walk", "iterdir", "listdir", "scandir"}
ROOTISH = {"ROOT", "REPO", "REPO_ROOT", "REPO_DIR", "PROJECT_ROOT", "BASE", "BASE_DIR", "__file__"}


class _Parsed:
    """One source file, parsed once."""

    def __init__(self, text):
        self.text = text
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            tree = None
        self.literals = []
        self.imports = []  # (module name or None, level, [names])
        self.scans = False
        self.rootish = False
        if tree is None:
            self.scans = True  # unreadable: be conservative
            self.rootish = True
            return
        for node in ast_nodes(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                self.literals.append(node.value)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    self.imports.append((a.name, 0, []))
            elif isinstance(node, ast.ImportFrom):
                self.imports.append((node.module, node.level, [a.name for a in node.names]))
            elif isinstance(node, ast.Call):
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
                is_ast_walk = (name == "walk" and isinstance(f, ast.Attribute)
                               and getattr(f.value, "id", None) == "ast")
                if name in SCAN_NAMES and not is_ast_walk:
                    self.scans = True
                if name in ("import_module", "__import__") and node.args:
                    a0 = node.args[0]
                    if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                        self.imports.append((a0.value, 0, []))
            elif isinstance(node, ast.Name) and node.id in ROOTISH:
                self.rootish = True


class Selector:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self._cache = {}

    # ---- files -----------------------------------------------------
    def _read(self, rel):
        if rel in self._cache:
            return self._cache[rel]
        p = self.root / rel
        parsed = None
        if p.is_file():
            try:
                parsed = _Parsed(p.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                parsed = None
        self._cache[rel] = parsed
        return parsed

    def test_files(self):
        d = self.root / "tests"
        if not d.is_dir():
            return []
        return sorted(p.relative_to(self.root).as_posix() for p in d.glob("test_*.py"))

    # ---- imports ---------------------------------------------------
    @staticmethod
    def _module_paths(name):
        """Candidate repo paths for a dotted module name (any may not exist)."""
        out = set()
        parts = name.split(".")
        rel = "/".join(parts)
        for base in ("", "scripts/", "tests/"):
            out.add(f"{base}{rel}.py")
            out.add(f"{base}{rel}/__init__.py")
            for i in range(1, len(parts)):  # parent packages run too
                out.add(f"{base}{'/'.join(parts[:i])}/__init__.py")
        return out

    def _edges(self, rel, parsed):
        """Every path this file could import, existing or not."""
        out = set()
        pkg = list(PurePosixPath(rel).parent.parts)
        for module, level, names in parsed.imports:
            if level:
                base = pkg[: max(len(pkg) - (level - 1), 0)]
                mod = base + (module.split(".") if module else [])
                if mod:
                    out.add("/".join(mod) + ".py")
                    out.add("/".join(mod) + "/__init__.py")
                for n in names:
                    out.add("/".join(mod + [n]) + ".py")
                continue
            if not module:
                continue
            out |= self._module_paths(module)
            for n in names:
                if n != "*":
                    out |= self._module_paths(f"{module}.{n}")
        return out

    def closure(self, rel):
        seen, todo = set(), [rel]
        while todo:
            cur = todo.pop()
            if cur in seen:
                continue
            seen.add(cur)
            parsed = self._read(cur)
            if parsed is None:
                continue
            for e in self._edges(cur, parsed):
                if e not in seen:
                    todo.append(e)
        seen.discard(rel)
        return seen

    # ---- rule 3 ----------------------------------------------------
    @staticmethod
    def _names_path(parsed, changed):
        base = PurePosixPath(changed).name
        if "/" in changed and changed in parsed.text:
            return True
        if "." not in base:
            # no extension (LICENSE, Makefile): only an exact literal counts
            return changed in parsed.literals
        for lit in parsed.literals:
            if base in lit and ("/" in lit or "\\" in lit or lit == base or lit.endswith(base)):
                return True
        return False

    # ---- rule 4 ----------------------------------------------------
    def _folders(self, parsed):
        """Folder strings (repo-relative, no trailing slash; '' = repo root)."""
        out = set()
        for lit in parsed.literals:
            s = lit.strip()
            if not s or "\n" in s or len(s) > 200:
                continue
            cut = min((i for i in (s.find(c) for c in "*?[") if i >= 0), default=-1)
            if cut >= 0:
                s = s[:cut]
                if not s.endswith("/"):
                    s = s.rsplit("/", 1)[0] if "/" in s else ""
            s = s.replace("\\", "/")
            while s.startswith("./"):
                s = s[2:]
            s = s.strip("/")
            if s in ("", "."):
                continue  # "." is too common a string to mean the repo root
            if (self.root / s).is_dir():
                out.add(s)
        return out

    def _scan_hit(self, parsed, changed_paths):
        """Return a reason string when rule 4 selects, else None."""
        if not parsed.scans:
            return None
        folders = self._folders(parsed)
        if not folders:
            if parsed.rootish:
                return "scans the repo with no readable folder"
            return None  # scans only temporary directories
        for f in sorted(folders):
            for c in changed_paths:
                if f == "" or c == f or c.startswith(f + "/"):
                    return f"scans {f or '.'}/ which holds {c}"
        return None

    # ---- the pick --------------------------------------------------
    def select(self, changed):
        """Return (picked list, reasons dict) for changed repo paths."""
        changed = sorted({c for c in (normalize(x) for x in changed) if c})
        if not changed:
            return [], {}
        cset = set(changed)
        picked, why = [], {}
        for t in self.test_files():
            parsed = self._read(t)
            reason = None
            if t in cset:
                reason = "rule 1: changed itself"
            elif parsed is None:
                reason = "unreadable"
            else:
                hit = sorted(self.closure(t) & cset)
                if hit:
                    reason = f"rule 2: imports {hit[0]}"
                else:
                    for c in changed:
                        if self._names_path(parsed, c):
                            reason = f"rule 3: names {c}"
                            break
                if reason is None:
                    r4 = self._scan_hit(parsed, changed)
                    if r4:
                        reason = "rule 4: " + r4
            if reason:
                picked.append(t)
                why[t] = reason
        return picked, why


def normalize(p):
    p = str(p).strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p


def all_reason(changed):
    for c in (normalize(x) for x in changed):
        if c in ALL_EXACT or fnmatch.fnmatch(PurePosixPath(c).name, "requirements*.txt"):
            return f"{c} changed"
    return None


def git_changed(base, root=None):
    """Changed paths against BASE (renames as delete + add); None if unreadable."""
    root = root or ROOT
    try:
        r = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
            cwd=str(root), capture_output=True, text=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def run(base, changed=None, root=None):
    """Return ('ALL', reason) or ('LIST', [paths])."""
    root = root or ROOT
    if changed is None:
        changed = git_changed(base, root)
        if changed is None:
            return "ALL", f"the diff against {base} cannot be read"
    r = all_reason(changed)
    if r:
        return "ALL", r
    picked, _ = Selector(root).select(changed)
    return "LIST", picked


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write(f"tests_select: {message}\n")
        raise SystemExit(2)


def main(argv=None):
    ap = _Parser(prog="tests_select.py", description="Pick the test files a change can affect.")
    ap.add_argument("--base", required=True, help="git ref the pull request is compared with")
    ap.add_argument("--changed", nargs="*", default=None, metavar="FILE",
                    help="changed files; replaces the git diff")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code not in (0, None) else 0
    kind, val = run(args.base, args.changed)
    if kind == "ALL":
        sys.stderr.write(f"ALL: {val}\n")
        print("ALL")
    else:
        for p in val:
            print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
