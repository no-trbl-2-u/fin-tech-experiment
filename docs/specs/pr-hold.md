# Spec: the hold rule for pull requests

Code: `scripts/pr_hold.py`. Status: draft. Plan: `plan/10-review-and-auto-merge.md` (chunk 10.1, acceptance A1). ADR-0033 (Proposed) point 3 defines a plot: a pull request that adds a spec to `plan/` or changes a spec's design.

## What it does

Given a pull request's changed files, it answers `hold` (the pull request waits for the owner) or `auto` (it may merge when green). It reads no git and no network. The review skill (chunk 10.2) fetches the file list, calls it, and acts on the answer.

## Contract

`python3 scripts/pr_hold.py < files.json`

- Stdin: a JSON list, UTF-8 (a byte order mark is accepted), one object per changed file.
- Stdout: one word, `hold` or `auto`. Exit 0 for both.
- Bad input: exit 2, a message starting `pr_hold: bad input` on stderr, nothing on stdout. A caller treats any exit code but 0 as `hold`.
- It takes no arguments. An argument is exit 2.

## Input shape

| Key | Type | Meaning |
|---|---|---|
| `path` | string, required | The file's path from the repo root. `filename`, GitHub's name for it, is accepted in its place. |
| `status` | string, required | `added`, `modified`, `removed`, `renamed`, `copied`, `changed` or `unchanged`: the values of GitHub's "list pull request files". |
| `previous_filename` | string | The old path of a renamed or copied file. |
| `old`, `new` | string | A modified spec's full text on the base commit and on the head commit. |

Other keys (`sha`, `patch`, `additions`, ...) are ignored, so an item from `gh api repos/OWNER/REPO/pulls/N/files` is valid as it is. That reply is paged: the caller joins the pages into one list. Two lists one after the other, or a list of pages, is bad input.

Bad input is: not JSON, not UTF-8, not a list, an item that is not an object, a missing or empty path, `path` and `filename` that disagree, a path that is absolute or has an empty, `.` or `..` part, a missing or unknown status, and an `old`, `new` or `previous_filename` that is not a string. Every item is checked before any answer.

## The rule

Hold when the list:

1. adds a spec, a `plan/NN-*.md` file where NN is two digits;
2. adds or changes a `plan/pending/plot-*.md` file;
3. changes a spec's text outside its `## Chunks` section.

Everything else is `auto`: code, tests, `docs/`, a pending close (`plan/pending/<chunk id>.md`), and the files in `plan/` that are not specs (`README.md`, `bearings.md`, `AUDIT.md`, `ARCHIVE.md`, `CURRENT-STATE.md`, `CANDIDATES.md`, `pending/README.md`). An empty list is `auto`: an empty diff has nothing to hold.

Paths: backslashes become `/`, a leading `./` is dropped, and letter case is ignored, because `PLAN/Pending/Plot-x.md` is the same file on the owner's PC. The patterns are otherwise strict and match the whole path: `plan/1-x.md`, `plan/100-x.md`, `plan/sub/10-x.md`, `plan/10-x.txt`, `plan/pending/plotter.md` and `plan/pending/sub/plot-x.md` are not plots.

## Rule 3 uses full text, not the patch

A unified diff does not say which section a changed line is in. A hunk carries three lines of context, and the text after `@@` is git's guess at a function name, which for markdown is not the section heading. So a patch cannot prove that a change stayed inside `## Chunks`, and the script does not read it.

With `old` and `new` the answer is exact. `spec_changed_outside_chunks(old_text, new_text)` splits each text at its `## Chunks` section and compares everything else, line by line:

- The section is the run of lines after the one line that is exactly `## Chunks` that are blank, the `Measure:` line, a chunk line (`- [ ] **` or `- [x] **`), or indented by at least two spaces and not a heading. The first other line ends it, so text after the chunks is outside the section and compared. Any heading ends it, whatever its level or spelling: ATX (`#` to `######` after up to three spaces, a bare `##` included), setext (a text line over an underline of `=` or `-`) and HTML (`<h1>` to `<h6>`). A line before the first chunk line that is not a heading and not indented is a preamble and stays inside. This fails toward `hold`, as ADR-0033 point 3 asks: a real chunk list that holds a line this reads as outside gives `hold`, never `auto` (D99).
- The heading line is outside the section, so renaming it is a change outside.
- A text with no such line, or with two, counts as changed outside.
- CRLF and LF are the same. Any other difference outside the section counts, a trailing space included.
- Code fences are not parsed. A heading-shaped line inside a fence ends the section, which can only add a hold.

The caller fetches the two texts without a checkout: `gh api "repos/OWNER/REPO/contents/PATH?ref=SHA" -H "Accept: application/vnd.github.raw"`, once with the base commit and once with the head commit. Only a modified spec needs them. That is rare: a chunk's close goes to `plan/pending/`, and settle edits the spec on `main`.

## Fails toward hold

- A modified spec with no `old` or no `new` is `hold`. A `patch` or a caller's own flag (`only_chunks`) is ignored.
- Any other status on a spec is `hold`: removed, renamed, copied, changed, unchanged. Removing a spec is a design change.
- A rename or copy from or to a spec path or a plot path is `hold`, whatever the other path is.
- A rename or copy with no `previous_filename` is `hold`: the old path could be a spec.
- Any status on a `plan/pending/plot-*.md` file is `hold`, removal included.
- One held file holds the whole pull request.

## Not covered

- Posting the status, the `plot` label and the auto-merge switch: the review skill, chunk 10.2.
- Design text written inside a `## Chunks` section. The rule reads the section as the chunk list.
- A pending close whose `## Edit plan/NN-*.md` block changes a spec's design text at settle. The close is `auto`; the review reads its content.
- Changes the review fails by itself and no label holds: `config/limits.yaml`, a credential, a holdout load, a real-money path.
- A file list the caller cut short. The script cannot see a file it was not given.

## Tests (`tests/test_pr_hold.py`)

Made-up file lists; no network, no git. Hold for an added spec, an added or changed plot pending file, and a spec changed outside `## Chunks`; one plot file holds a code pull request. Auto for code, tests, `docs/`, a pending close, a whole chunk's pull request, a spec changed only inside `## Chunks`, the other `plan/` files and an empty list. Fail toward hold: a modified spec without both texts, with only a patch or a flag; other statuses on a spec; renames from, to and from nowhere; a removed plot pending file. Paths: backslashes, `./` and case still hold; near misses are auto; `filename` is accepted. `spec_changed_outside_chunks`: chunk-only edits, line endings, each part outside, a changed or missing or doubled heading, a section after the chunks, a `###` line that ends the section, each way a heading can start after the chunks (indented, setext, bare, HTML) and plain text there, and every chunk line of every `plan/NN-*.md` deleted or ticked giving `auto`. Bad input raises in `decide`, also after an earlier hold. The CLI: `hold` and `auto` with exit 0, UTF-8 with and without a byte order mark, exit 2 with stderr and empty stdout for each kind of bad input and for an argument.
