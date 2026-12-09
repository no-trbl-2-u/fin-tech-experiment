"""Say whether a pull request waits for the owner (`hold`) or may merge when green (`auto`).

  python3 scripts/pr_hold.py < files.json

Reads a JSON list on stdin (UTF-8), one object per changed file, and prints one word, `hold` or
`auto`. Exit 0 for both. Exit 2: bad input, with a message on stderr and nothing on stdout, so a
caller can never read garbage as `auto`. A caller treats any exit code but 0 as `hold`.

The list is what `gh api repos/OWNER/REPO/pulls/N/files` returns, as one list holding every
changed file. That reply is paged (30 files a page by default): a caller must join the pages into
one list, because a file left out is a file this script cannot hold on. Two lists one after the
other, or a list of pages, is bad input.

The rule (plan/10-review-and-auto-merge.md; ADR-0033 point 3 defines a plot). Hold when the list
  (a) adds a spec, a `plan/NN-*.md` file (NN is two digits);
  (b) adds or changes a `plan/pending/plot-*.md` file;
  (c) changes a spec's text outside its `## Chunks` section.
Everything else is `auto`: code, tests, `docs/`, a pending close (`plan/pending/<chunk id>.md`),
the other files in `plan/` (README.md, bearings.md, AUDIT.md, ...). An empty list is `auto`: an
empty diff has nothing to hold.

Each item:
  path               str, required. `filename` is accepted in its place (GitHub's name for it).
  status             required: added | modified | removed | renamed | copied | changed | unchanged
                     (the values GitHub's "list pull request files" gives).
  previous_filename  str, the old path of a renamed or copied file.
  old, new           str, a modified spec's full text on the base commit and on the head commit.
Other keys (sha, patch, additions, ...) are ignored.

Why full text and not the patch. Rule (c) needs to know which section every changed line is in.
A unified diff does not say: a hunk carries three lines of context, and the text after `@@` is
git's guess at a function name, which for markdown is not the section heading. With `old` and
`new` the answer is exact: split each at its `## Chunks` section and compare everything else.
Only a modified spec needs them, and that is rare, since a chunk's close goes to `plan/pending/`.
A caller fetches them without a checkout:
  gh api repos/OWNER/REPO/contents/PATH?ref=SHA -H "Accept: application/vnd.github.raw"

It fails toward `hold`. A modified spec is `auto` only with both texts and proof; a patch or a
caller's own flag proves nothing. Any other status on a spec (removed, renamed, copied, changed,
unchanged) is `hold`, and so is a rename from or to a spec or plot path, a rename that does not
say where it came from, and any status on a `plan/pending/plot-*.md` file. Backslashes become `/`,
a leading `./` is dropped, and letter case is ignored (`PLAN/Pending/Plot-x.md` is the same file
on the owner's PC). The patterns themselves are strict: `plan/1-x.md`, `plan/sub/10-x.md` and
`plan/pending/plotter.md` are not plots.

The `## Chunks` section runs from the one line that is exactly `## Chunks` down the run of lines
that are blank, the `Measure:` line, a chunk line (`- [ ] **` or `- [x] **`), or indented by two
spaces or more and not a heading. The first other line ends it, and so does any heading: ATX
(`#` to `######` after up to three spaces, a bare `##` too), setext (an underline of `=` or `-`)
or HTML (`<h1>` to `<h6>`). Text after the chunks is outside the section and compared. A line
before the first chunk line that is not a heading and not indented is a preamble and stays inside.
Code fences are not parsed: a heading-shaped line inside a fence ends the section, which can only
add a hold. No `## Chunks` line, or two of them: `hold`.
"""
import argparse
import json
import re
import sys

HOLD = "hold"
AUTO = "auto"
STATUSES = frozenset({"added", "modified", "removed", "renamed", "copied", "changed", "unchanged"})
CHUNKS_HEADING = "## Chunks"

_SPEC = re.compile(r"plan/[0-9]{2}-[^/]+\.md", re.IGNORECASE)
_PLOT = re.compile(r"plan/pending/plot-[^/]+\.md", re.IGNORECASE)
_HEADING = re.compile(r" {0,3}#{1,6}(\s|$)|\s*<h[1-6][\s>/]", re.IGNORECASE)  # Markdown ATX or HTML heading
_SETEXT_UNDERLINE = re.compile(r" {0,3}(=+|-+)[ \t]*$")
_CHUNK_LINE = re.compile(r"- \[[ x]\] \*\*")
_INDENTED = re.compile(r"  ")


def normalise_path(path):
    """Forward slashes, no leading `./`. ValueError if it is not a plain relative path."""
    if not isinstance(path, str) or not path:
        raise ValueError("a path must be a non-empty string")
    p = path.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    if any(seg in ("", ".", "..") for seg in p.split("/")):
        raise ValueError("a path must be relative to the repo root, with no empty, . or .. part")
    return p


def is_spec(path):
    return _SPEC.fullmatch(path) is not None


def is_plot_pending(path):
    return _PLOT.fullmatch(path) is not None


def _outside_chunks(text):
    """The lines not in the `## Chunks` section body, as (up to and with the heading, after the
    section). None unless exactly one line is the heading. See `_section_end` for where it ends."""
    lines = text.replace("\r\n", "\n").split("\n")
    at = [i for i, line in enumerate(lines) if line == CHUNKS_HEADING]
    if len(at) != 1:
        return None
    start = at[0] + 1
    return lines[:start], lines[_section_end(lines, start):]


def _section_end(lines, start):
    """The index of the first line after the section body that begins at `start` (D99). The body
    is the run of lines that are blank, the Measure line, a chunk line (`- [ ] **` or `- [x] **`),
    or indented by two spaces or more and not a heading. A line that is none of these, and any
    heading (ATX `#` to `######` after up to three spaces, setext, HTML `<h1>` to `<h6>`), ends it.
    Before the first chunk line, a line that is not a heading is a preamble and stays inside."""
    seen_chunk = False
    for j in range(start, len(lines)):
        line = lines[j]
        if _HEADING.match(line) or _SETEXT_UNDERLINE.match(line):
            return j
        if line.strip() == "" or line.startswith("Measure:"):
            continue
        if _CHUNK_LINE.match(line):
            seen_chunk = True
            continue
        if _INDENTED.match(line):
            continue
        if seen_chunk:
            return j
        if j + 1 < len(lines) and _SETEXT_UNDERLINE.match(lines[j + 1]):
            return j  # the text line of a setext heading
    return len(lines)


def spec_changed_outside_chunks(old_text, new_text):
    """True unless both texts have one `## Chunks` section and are equal everywhere outside it.
    Line endings (CRLF or LF) are not a difference."""
    old, new = _outside_chunks(old_text), _outside_chunks(new_text)
    return old is None or new is None or old != new


def _check(item):
    """Validate one item. Return (path, status, previous path or None, old, new)."""
    if not isinstance(item, dict):
        raise ValueError("each item must be an object")
    if "path" in item and "filename" in item and item["path"] != item["filename"]:
        raise ValueError("path and filename disagree")
    path = normalise_path(item["path"] if "path" in item else item.get("filename"))
    status = item.get("status")
    if not isinstance(status, str) or status not in STATUSES:
        raise ValueError("status must be one of " + ", ".join(sorted(STATUSES)))
    prev = None
    if "previous_filename" in item:
        prev = normalise_path(item["previous_filename"])
    texts = []
    for key in ("old", "new"):
        if key in item and not isinstance(item[key], str):
            raise ValueError(f"{key} must be a string")
        texts.append(item.get(key))
    return path, status, prev, texts[0], texts[1]


def _holds(path, status, prev, old, new):
    if status in ("renamed", "copied") and prev is None:
        return True  # the old path is unknown; it could be a spec
    paths = [path] if prev is None else [path, prev]
    if any(is_plot_pending(p) for p in paths):
        return True
    if any(is_spec(p) for p in paths):
        proved = (status == "modified" and prev is None and old is not None and new is not None
                  and not spec_changed_outside_chunks(old, new))
        return not proved
    return False


def decide(items):
    """`hold` or `auto` for a list of changed-file items. ValueError on bad input: every item is
    checked before any answer, so one bad item is never hidden by an earlier hold."""
    if not isinstance(items, list):
        raise ValueError("input must be a JSON list")
    checked = [_check(item) for item in items]
    return HOLD if any(_holds(*c) for c in checked) else AUTO


def main(argv=None):
    argparse.ArgumentParser(description=__doc__.split("\n")[0]).parse_args(argv)
    try:
        answer = decide(json.loads(sys.stdin.buffer.read().decode("utf-8-sig")))
    except ValueError as e:  # also bad JSON and bad UTF-8
        print(f"pr_hold: bad input: {e}", file=sys.stderr)
        return 2
    print(answer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
