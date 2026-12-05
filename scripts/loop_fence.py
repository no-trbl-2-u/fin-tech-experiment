"""Refuse a loop branch that touches a path ADR-0032 point 4 protects.

  python3 scripts/loop_fence.py <base> <head> [--branch <name>]...
  python3 scripts/loop_fence.py --stdin [--branch <name>]...  < name-status.txt

The cloud build loop (spec 09, complete; plan/bearings.md) builds one chunk on a branch and opens a pull
request. ADR-0032 point 4 lists what that pull request may not touch. This script is the check:
`.github/workflows/march.yml` runs it in the land job, after the kit's own fence
(`scripts/cloud/tick.mjs fence`) and before any token that can push exists.

The fenced list, by ADR-0032 point 4's four groups:

  1  config/limits.yaml, config/paper_rules.yaml, config/candidates.yaml
  2  CHARTER.md, and everything under docs/adr/ (a new ADR file too: a new law is the owner's)
  3  the five workflows that existed before the loop (tests, paper-run, daily-sim, heartbeat,
     verify-data, each `.github/workflows/<name>.yml`) and .claude/settings.json
  4  the branches paper-ledger, paper-config and daily-sim: never a head, never a base

Every other file under .github/workflows/ and .github/actions/ is the kit's fence's to refuse, and
it does. This script does not repeat that rule and has no flag that opens either fence.

Exit codes. 0: nothing fenced is touched. 1: refused; one line on stdout for each refused path or
branch, with its group and the ADR point. 2: the fence could not tell (bad arguments, input it
cannot read, a path outside the repository, any git failure); the reason is on stderr and no
verdict is printed. A caller treats every exit code but 0 as refused.

What is compared. With <base> <head>, the changes from the merge base of the two commits to
<head>: what the branch itself would change on <base>. A change the owner made on <base> after the
branch was cut is not the branch's, also after <base> was merged into the branch. A fenced change
that the branch made and then undid leaves no difference and passes. Renames and copies are
detected (`git diff --name-status -z -M -C --find-copies-harder`), so a fenced file that was moved
away, moved in or copied is seen on both sides. With --stdin, the same rows are read as text:
`git diff --name-status` output, one row a line, tab-separated. <base> and <head> are also checked
as branch names (group 4), and so is each --branch.

Matching. A path is compared after these steps, in this order:
  - backslashes become `/`; empty parts and `.` parts are dropped; a `..` part removes the part
    before it (a path that leaves the repository, or an absolute one, is exit 2);
  - in each part, characters a file system ignores are removed (Unicode format characters such as
    the zero-width space; trailing dots and spaces, which Windows drops);
  - letter case is folded, because a Windows or macOS checkout writes `Config/Limits.yaml` and
    `charter.md` onto the fenced files.
A path is refused when it then equals a fenced path, lies under one (docs/adr/ at any depth; a
fenced file turned into a directory), or is a directory above one turned into a file or a link
(`config`, `docs`, `.github`). Any status counts: added, changed, deleted, a type change (a
symbolic link put in a fenced file's place), unmerged. For a rename or a copy, both the old and
the new path are checked. A path that only contains a fenced name is not fenced:
`docs/adr-notes.md`, `config/limits.yaml.example`, `tests/config/limits.yaml`.

A symbolic link elsewhere that points at a fenced file is not refused: git stores the link's
target as text, and committing the link changes nothing in the fenced file.

A branch name is refused when its last part, case folded, is one of the three in group 4
(`paper-ledger`, `origin/paper-ledger`, `refs/heads/paper-ledger`). An empty branch name is exit
2: an unset variable must not read as "nothing to check".

Standard library only, so it runs on a bare runner with no install step.
"""
import argparse
import re
import subprocess
import sys
import unicodedata
from typing import NamedTuple

ADR = "ADR-0032 point 4"
NAME = "loop-fence"
GIT = "git"

GROUPS = {
    1: "the limits, paper rules and candidates files",
    2: "the charter and the ADRs",
    3: "the five existing workflows and .claude/settings.json",
    4: "the paper run's and the daily simulation's branches",
}

# (path, group). A path here fences itself, everything under it, and each directory above it.
FENCED = (
    ("config/limits.yaml", 1),
    ("config/paper_rules.yaml", 1),
    ("config/candidates.yaml", 1),
    ("CHARTER.md", 2),
    ("docs/adr", 2),
    (".github/workflows/tests.yml", 3),
    (".github/workflows/paper-run.yml", 3),
    (".github/workflows/daily-sim.yml", 3),
    (".github/workflows/heartbeat.yml", 3),
    (".github/workflows/verify-data.yml", 3),
    (".claude/settings.json", 3),
)

PROTECTED_BRANCHES = ("paper-ledger", "paper-config", "daily-sim")

STATUS_WORDS = {"A": "added", "M": "changed", "D": "deleted", "T": "type changed", "U": "unmerged",
                "R": "renamed", "C": "copied"}
_ONE_PATH = re.compile(r"[AMDTU]")
_TWO_PATHS = re.compile(r"[RC][0-9]{0,3}")
_DRIVE = re.compile(r"[A-Za-z]:")


class BadInput(ValueError):
    """The fence cannot tell. The command exits 2 and the caller refuses."""


class Change(NamedTuple):
    status: str     # git's status column: A, M, D, T, U, or R/C with an optional score (R100)
    paths: tuple    # one path, or (old, new) for a rename or a copy


class Refusal(NamedTuple):
    group: int
    fenced: str     # the fenced path or branch that matched
    path: str       # the path or branch name as it was given
    what: str       # "deleted", "renamed to x", "branch", ...


def fold(path):
    """The path as a case-folding file system would resolve it, with `/` between its parts."""
    if not isinstance(path, str) or not path:
        raise BadInput("a row has no path")
    p = path.replace("\\", "/")
    if p.startswith("/") or _DRIVE.match(p):
        raise BadInput(f"{path!r} is an absolute path")
    parts = []
    for raw in p.split("/"):
        if raw in ("", "."):
            continue
        if raw == "..":
            if not parts:
                raise BadInput(f"{path!r} leaves the repository")
            parts.pop()
            continue
        part = "".join(ch for ch in raw if unicodedata.category(ch) != "Cf")
        part = unicodedata.normalize("NFC", part).rstrip(" .").casefold()
        if part in ("", ".", ".."):
            raise BadInput(f"{path!r} has a part with no name")
        parts.append(part)
    if not parts:
        raise BadInput(f"{path!r} names no file")
    return "/".join(parts)


_FOLDED = tuple((fold(path), path, group) for path, group in FENCED)


def fenced_by(path):
    """(group, fenced path) when `path` is fenced, else None. Raises BadInput for a path it cannot place."""
    key = fold(path)
    for folded, fenced, group in _FOLDED:
        if key == folded or key.startswith(folded + "/") or folded.startswith(key + "/"):
            return group, fenced
    return None


def protected_branch(name):
    """The protected branch `name` is, or None. Raises BadInput for an empty name."""
    if not isinstance(name, str) or not name.strip():
        raise BadInput("a branch name is empty")
    last = name.strip().replace("\\", "/").rstrip("/").split("/")[-1].casefold()
    for branch in PROTECTED_BRANCHES:
        if last == branch:
            return branch
    return None


def _check(change):
    status, paths = change
    if not isinstance(status, str) or not isinstance(paths, tuple):
        raise BadInput(f"a row is not (status, paths): {change!r}")
    if _ONE_PATH.fullmatch(status):
        want = 1
    elif _TWO_PATHS.fullmatch(status):
        want = 2
    else:
        raise BadInput(f"unknown status {status!r}")
    if len(paths) != want:
        raise BadInput(f"status {status} needs {want} path(s), got {len(paths)}")
    return STATUS_WORDS[status[0]]


def problems(changes, branches=()):
    """Every refusal for a list of Change rows and branch names, branches first. Every row is
    checked before anything is returned, so bad input is never hidden behind a refusal."""
    out = []
    for name in branches:
        branch = protected_branch(name)
        if branch:
            out.append(Refusal(4, branch, name, "branch"))
    for change in changes:
        word = _check(change)
        paths = change.paths
        for i, path in enumerate(paths):
            hit = fenced_by(path)
            if not hit:
                continue
            if len(paths) == 2:
                what = f"{word} to {paths[1]}" if i == 0 else f"{word} from {paths[0]}"
            else:
                what = word
            out.append(Refusal(hit[0], hit[1], path, what))
    return out


def describe(refusal):
    group = f"group {refusal.group} of {ADR} ({GROUPS[refusal.group]})"
    if refusal.group == 4:
        return f"{NAME}: refused: branch {refusal.path} is {refusal.fenced}, {group}"
    return f"{NAME}: refused: {refusal.path} ({refusal.what}) touches {refusal.fenced}, {group}"


def parse_lines(text):
    """Rows of `git diff --name-status` (tab-separated, one a line) as Change rows."""
    changes = []
    for line in text.splitlines():
        if not line.strip():
            continue
        status, *paths = line.split("\t")
        for path in paths:
            if path.startswith('"'):
                raise BadInput(f"git quoted the path {path}: pass two commits instead of --stdin")
        change = Change(status, tuple(paths))
        _check(change)
        changes.append(change)
    return changes


def parse_z(text):
    """The output of `git diff --name-status -z` as Change rows."""
    tokens = text.split("\0")
    if tokens and tokens[-1] == "":
        tokens.pop()
    changes = []
    i = 0
    while i < len(tokens):
        status = tokens[i]
        if _ONE_PATH.fullmatch(status):
            n = 1
        elif _TWO_PATHS.fullmatch(status):
            n = 2
        else:
            raise BadInput(f"unknown status {status!r} in git's output")
        paths = tuple(tokens[i + 1:i + 1 + n])
        if len(paths) != n or not all(paths):
            raise BadInput("git's output ends in the middle of a row")
        changes.append(Change(status, paths))
        i += 1 + n
    return changes


def _git(args, cwd=None):
    try:
        r = subprocess.run([GIT, *args], cwd=cwd, capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        raise BadInput(f"git {args[0]} did not run: {e}") from e
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise BadInput(f"git {args[0]} failed ({r.returncode}): {err[-1] if err else 'no message'}")
    try:
        return r.stdout.decode("utf-8")
    except UnicodeDecodeError as e:
        raise BadInput(f"git {args[0]} printed a path that is not UTF-8") from e


def branch_changes(base, head, cwd=None):
    """What <head> changes since its merge base with <base>, as Change rows."""
    commits = []
    for rev in (base, head):
        if not rev or rev.startswith("-"):
            raise BadInput(f"{rev!r} is not a commit")
        commits.append(_git(["rev-parse", "--verify", "--quiet", "--end-of-options", rev + "^{commit}"], cwd).strip())
    merge_base = _git(["merge-base", commits[0], commits[1]], cwd).strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", merge_base):
        raise BadInput("git merge-base named no commit")
    out = _git(["diff", "--name-status", "-z", "-M", "-C", "--find-copies-harder", "--no-ext-diff",
                merge_base, commits[1], "--"], cwd)
    return parse_z(out)


def _rev_name(rev):
    """The branch-name part of a commit expression: `origin/x~2` and `x^{commit}` name `x`."""
    return re.split(r"[~^@:]", rev, maxsplit=1)[0] or rev


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise BadInput(message)


def main(argv=None, stdin=None, cwd=None):
    try:
        parser = _Parser(prog=NAME, add_help=False, allow_abbrev=False)
        parser.add_argument("revs", nargs="*")
        parser.add_argument("--stdin", action="store_true")
        parser.add_argument("--branch", action="append", default=[])
        args = parser.parse_args(sys.argv[1:] if argv is None else argv)
        branches = list(args.branch)
        if args.stdin:
            if args.revs:
                raise BadInput("give --stdin or two commits, not both")
            raw = (sys.stdin.buffer if stdin is None else stdin).read()
            if isinstance(raw, bytes):
                try:
                    raw = raw.decode("utf-8-sig")
                except UnicodeDecodeError as e:
                    raise BadInput("stdin is not UTF-8") from e
            changes = parse_lines(raw)
        else:
            if len(args.revs) != 2:
                raise BadInput("usage: loop_fence.py <base> <head> [--branch <name>]... | --stdin [--branch <name>]...")
            base, head = args.revs
            for rev in (base, head):
                if not rev or rev.startswith("-"):
                    raise BadInput(f"{rev!r} is not a commit")
            branches = [_rev_name(base), _rev_name(head), *branches]
            # A protected branch is refused before git reads anything from it.
            if any(protected_branch(b) for b in branches):
                changes = []
            else:
                changes = branch_changes(base, head, cwd)
        refusals = problems(changes, branches)
    except BadInput as e:
        print(f"{NAME}: cannot tell, so refused: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # anything unforeseen is "cannot tell", never a pass
        print(f"{NAME}: cannot tell, so refused: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    for refusal in refusals:
        print(describe(refusal))
    print(f"{NAME}: {len(changes)} changed path(s), {len(refusals)} refused ({ADR})")
    return 1 if refusals else 0


if __name__ == "__main__":
    sys.exit(main())
