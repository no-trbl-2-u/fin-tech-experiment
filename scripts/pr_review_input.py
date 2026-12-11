"""Feed one pull request to the hold rule and print its answer, `hold` or `auto`.

  python scripts/pr_review_input.py N [--expect-head SHA] [--print-input]

The review skill (.claude/skills/pr-review/SKILL.md) runs this for pull request number N, from a
checkout of `main`. It only reads GitHub, through `gh api`: it writes nothing, checks nothing out
and runs none of the pull request's code. Spec: docs/specs/pr-review.md.

What it reads (plan/10-review-and-auto-merge.md, "Calling the hold rule"):
  1. gh api repos/{owner}/{repo}/pulls/N            the head commit, the base branch, the file count
  2. gh api --paginate --slurp repos/{owner}/{repo}/pulls/N/files?per_page=100
                                                     every page of changed files
  3. only when a `plan/NN-*.md` is modified:
     gh api repos/{owner}/{repo}/compare/BASE_BRANCH...HEAD   its `merge_base_commit`
     gh api repos/{owner}/{repo}/contents/PATH?ref=SHA -H "Accept: application/vnd.github.raw"
                                                     for each modified spec, its full text at the
                                                     merge base and at the head commit
  4. gh api repos/{owner}/{repo}/pulls/N again      the head must be the one read first
Then it joins the pages into the one flat list `scripts/pr_hold.py` reads and asks `pr_hold.decide`.

The contract. Stdout is always exactly one word and a newline.
  exit 0, `auto`   the hold rule said auto.
  exit 0, `hold`   the hold rule said hold.
  exit 1, `hold`   no answer could be had; the reason is one line on stderr.
A caller reads it as: `auto` only when the exit code is 0 and the output is `auto`; anything else
is `hold`. So a caller that ignores the exit code, or one that ignores the output, still never
reads a failure as `auto`.

It fails toward `hold`. Every one of these is `hold`: `gh` missing, slow or failing on any call; a
reply that is not JSON, not UTF-8 or not the expected shape; fewer or more files than the pull
request says it changed (a page went missing; GitHub lists 3000 files at most); a file listed
twice; a spec's text that cannot be fetched or is not UTF-8; a compare reply with no merge base;
`--expect-head` naming a commit that is no longer the newest (someone pushed after the review); a
head that moved between the first read of the pull request and the last (the reason names both); bad input to the hold rule; any error
nobody foresaw.

`--print-input` prints the hold rule's input as JSON in place of the word, to look at or to pipe:
  python scripts/pr_review_input.py N --print-input | python scripts/pr_hold.py     (Git Bash)
On a failure it prints nothing on stdout and exits 1. Never pipe it in PowerShell 5.1: the pipe
re-encodes the text and the hold rule refuses it.

Pages. `gh api --paginate` on gh 2.106 already joins the pages of a list into one list, and
`--slurp` wraps them as a list of pages. `--slurp` is asked for because its shape cannot be
mistaken; `build_items` takes both.

The old text of a spec is read at the merge base, not at `base.sha`. `base.sha` can be older than
the merge base of the branch and the head, and the file list is a diff from the merge base: a pull
request that reverts a design change made on `main` since `base.sha` would look unchanged against
`base.sha`. `auto` is given only when the spec's text outside `## Chunks` is the same on the merge
base and the head.
"""
import argparse
import json
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pr_hold  # noqa: E402

HOLD = pr_hold.HOLD
AUTO = pr_hold.AUTO
REPO = "repos/{owner}/{repo}"  # gh fills the placeholders in from the checkout or GH_REPO
TRUST_FILE = Path(__file__).resolve().parent.parent / ".github" / "trusted-authors.json"
GH_TIMEOUT_SECONDS = 120


NAME_CUT = 60  # a file name in an error line is cut to this many characters


def _name(path):
    """A file name as one safe piece of an error line: printable ASCII only (anything else, a newline or an
    escape included, becomes `?`), cut to NAME_CUT characters."""
    text = str(path)
    safe = "".join(c if " " <= c <= "~" else "?" for c in text[:NAME_CUT])
    return safe + ("..." if len(text) > NAME_CUT else "")


class GhError(Exception):
    """A `gh` call that gave no usable reply."""


def run_gh(args):
    """Run `gh` with `args` (a list; no shell) and return its stdout as bytes. GhError on failure."""
    try:
        done = subprocess.run(["gh", *args], capture_output=True, timeout=GH_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GhError(f"gh failed: {e}") from e
    if done.returncode != 0:
        err = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GhError(f"gh failed (exit {done.returncode}): {err[-1] if err else 'no message'}")
    return done.stdout


def build_items(pages, texts=None):
    """The JSON list `scripts/pr_hold.py` reads, from the "list pull request files" reply.

    pages  the parsed reply: a list of pages, each a list of file objects (`gh api --paginate
           --slurp`), or one flat list of file objects (`gh api --paginate`, or a single page).
    texts  {path: (old_text, new_text)}: a modified spec's full text on the base and head commits,
           keyed by the path as GitHub gave it. Used for modified specs only.

    Each item keeps `path` (GitHub's `filename`), `status`, `previous_filename` when given, and
    `old`/`new` for a modified spec with texts. A modified spec without texts gets neither: the hold
    rule then answers `hold`. ValueError when the reply is not that shape.
    """
    texts = texts or {}
    if not isinstance(pages, list):
        raise ValueError("the files reply is not a list")
    if all(isinstance(p, list) for p in pages):
        files = [f for page in pages for f in page]
    elif all(isinstance(p, dict) for p in pages):
        files = pages
    else:
        raise ValueError("the files reply mixes pages and files")
    items = []
    for f in files:
        if not isinstance(f, dict):
            raise ValueError("a changed file is not an object")
        path, status = f.get("filename"), f.get("status")
        if not isinstance(path, str) or not path or not isinstance(status, str):
            raise ValueError("a changed file has no filename or no status")
        item = {"path": path, "status": status}
        if "previous_filename" in f:
            item["previous_filename"] = f["previous_filename"]
        if _needs_text(item) and path in texts:
            item["old"], item["new"] = texts[path]
        items.append(item)
    return items


def _needs_text(item):
    return item["status"] == "modified" and pr_hold.is_spec(pr_hold.normalise_path(item["path"]))


def specs_needing_text(items):
    """The paths, as GitHub gave them, of the modified specs: the files whose old and new text the
    hold rule needs."""
    return [i["path"] for i in items if _needs_text(i)]


def _json(raw, what):
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError as e:  # also bad UTF-8
        raise ValueError(f"{what} is not JSON: {e}") from e


def _pull_head(number, run):
    """(head sha, parsed reply) from one read of the pull request."""
    pull = _json(run(["api", f"{REPO}/pulls/{number}"]), "the pull request")
    try:
        head = pull["head"]["sha"]
    except (KeyError, TypeError) as e:
        raise ValueError("the pull request reply has no head, base or file count") from e
    return head, pull


def _merge_base(pull, head, run):
    """The commit the file list is a diff from: `merge_base_commit` of the compare call for the base
    branch and the head (D100). Never `base.sha`, which can be older than the merge base."""
    try:
        ref = pull["base"]["ref"]
    except (KeyError, TypeError) as e:
        raise ValueError("the pull request reply has no base branch") from e
    if not (isinstance(ref, str) and ref):
        raise ValueError("the pull request reply has no base branch")
    url = f"{REPO}/compare/{urllib.parse.quote(ref, safe='/')}...{head}"
    reply = _json(run(["api", url]), "the compare reply")
    try:
        sha = reply["merge_base_commit"]["sha"]
    except (KeyError, TypeError) as e:
        raise ValueError("the compare reply has no merge base") from e
    if not (isinstance(sha, str) and sha):
        raise ValueError("the compare reply has no merge base")
    return sha


def normalise_login(login):
    """`app/github-actions` (gh CLI) and `github-actions[bot]` (REST) are one account."""
    s = str(login or "").strip().lower()
    return f"{s[4:]}[bot]" if s.startswith("app/") else s


def load_trusted(path=TRUST_FILE):
    """The logins in .github/trusted-authors.json, normalised. ValueError when it has none."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    logins = data.get("logins") if isinstance(data, dict) else None
    if not isinstance(logins, list) or not logins:
        raise ValueError(f"{path} lists no logins")
    return {normalise_login(x) for x in logins}


def _author(pull):
    user = pull.get("user") if isinstance(pull, dict) else None
    login = user.get("login") if isinstance(user, dict) else None
    return login if isinstance(login, str) else ""


def hold_input(number, run=run_gh, expect_head=None):
    """Make the gh calls for pull request `number` and return the hold rule's input.
    GhError or ValueError when anything is missing or wrong."""
    return _read(number, run, expect_head)[0]


def _read(number, run=run_gh, expect_head=None):
    """(the hold rule's input, the pull request's author login).

    Every file is read at one head: the pull request is read first, the file list and the texts
    after it, and the pull request again at the end. A head that moved is an error naming both."""
    head, pull = _pull_head(number, run)
    try:
        base, count = pull["base"]["sha"], pull["changed_files"]
    except (KeyError, TypeError) as e:
        raise ValueError("the pull request reply has no head, base or file count") from e
    if not (isinstance(head, str) and head and isinstance(base, str) and base and type(count) is int):
        raise ValueError("the pull request reply has no head, base or file count")
    if expect_head is not None and expect_head.lower() != head.lower():
        raise ValueError(f"the newest commit is {head}, not the reviewed {expect_head}")

    pages = _json(run(["api", "--paginate", "--slurp", f"{REPO}/pulls/{number}/files?per_page=100"]),
                  "the files reply")
    items = build_items(pages)
    if len(items) != count:
        raise ValueError(f"the pull request changes {count} files but {len(items)} were listed")
    seen = set()
    for i in items:
        key = pr_hold.normalise_path(i["path"]).lower()
        if key in seen:
            raise ValueError(f"{_name(i['path'])} is listed twice")
        seen.add(key)

    texts = {}
    specs = specs_needing_text(items)
    if specs:
        merge_base = _merge_base(pull, head, run)  # only a modified spec needs the compare
    for path in specs:
        both = []
        for sha in (merge_base, head):
            url = f"{REPO}/contents/{urllib.parse.quote(path, safe='/')}?ref={sha}"
            raw = run(["api", url, "-H", "Accept: application/vnd.github.raw"])
            try:
                both.append(raw.decode("utf-8"))
            except UnicodeDecodeError as e:
                raise ValueError(f"{_name(path)} at {sha} is not UTF-8") from e
        texts[path] = tuple(both)
    again, _ = _pull_head(number, run)
    if again != head:
        raise ValueError(f"the head moved while the pull request was read: {head}, then {again}")
    return build_items(pages, texts), _author(pull)


def answer(number, run=run_gh, expect_head=None):
    """(`hold` or `auto`, reason). The reason is empty when the hold rule gave the answer, and says
    what went wrong when it could not: then the word is `hold`. Never raises."""
    return _answer(number, run, expect_head)[:2]


def _answer(number, run=run_gh, expect_head=None, trusted=None):
    """(word, reason, note). The note is set when the word is `hold` because the author is not in
    .github/trusted-authors.json: the repository may be public, and a stranger's pull request waits
    for the owner whatever it changes. A missing author is a stranger."""
    try:
        items, author = _read(number, run, expect_head)
        word = pr_hold.decide(items)
        if not author or normalise_login(author) not in (trusted if trusted is not None else load_trusted()):
            who = _name(author) if author else "unknown"
            return HOLD, "", f"the author {who} is not in .github/trusted-authors.json: the owner reviews it"
        return word, "", ""
    except Exception as e:  # anything at all is a hold
        return HOLD, f"{type(e).__name__}: {e}" if not isinstance(e, (GhError, ValueError)) else str(e), ""


def main(argv=None, run=run_gh):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("number", type=int, help="the pull request's number")
    ap.add_argument("--expect-head", metavar="SHA",
                    help="the commit that was reviewed; hold if it is no longer the newest")
    ap.add_argument("--print-input", action="store_true",
                    help="print the hold rule's input as JSON, not the word")
    args = ap.parse_args(argv)
    if args.print_input:
        try:
            items = hold_input(args.number, run, args.expect_head)
        except Exception as e:
            print(f"pr_review_input: {e}", file=sys.stderr)
            return 1
        sys.stdout.buffer.write(json.dumps(items, ensure_ascii=True, indent=1).encode("utf-8") + b"\n")
        sys.stdout.buffer.flush()
        return 0
    word, why, note = _answer(args.number, run, args.expect_head)
    print(word)
    if note:
        print(f"pr_review_input: hold, {note}", file=sys.stderr)
    if why:
        print(f"pr_review_input: hold, no answer from the hold rule: {why}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
