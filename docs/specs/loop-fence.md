# Spec: the fence over the paths ADR-0032 protects

Code: `scripts/loop_fence.py`. Status: draft. Plan: spec 09 (complete; `plan/bearings.md`), chunk 09.2, acceptance A2. ADR-0032 point 4 is the list. The script's list and the ADR's are the same list; a change to one without the other is a bug.

## What it does

Given a branch of the cloud build loop, it says whether the branch touches anything ADR-0032 point 4 protects. If it does, the branch is refused: nothing is pushed and no pull request opens. It reads git and nothing else: no network, no file contents.

It runs next to the kit's own fence (`scripts/cloud/tick.mjs fence`), which refuses shared plan files and everything under `.github/workflows/` and `.github/actions/`. Both must pass.

## Why its own script

The kit's fence takes two flags, `--allow` and `--only`. `--allow` lets extra paths through. `--only` limits a tick to an exact list of files. Neither adds a path to refuse, and the kit's fenced list is written in the code, not read from a config file. `scripts/cloud/tick.mjs` is kept identical to the kit's template, so an edit there would be lost at the next kit update. So the ADR's list is this repo's own script.

## Contract

```
python3 scripts/loop_fence.py <base> <head> [--branch <name>]...
python3 scripts/loop_fence.py --stdin [--branch <name>]...  < name-status.txt
```

- `<base> <head>`: two commits. The script compares the merge base of the two with `<head>`. Both are also checked as branch names.
- `--stdin`: the changes as text, in the format of `git diff --name-status`: one row a line, a status, a tab, a path, and for a rename or a copy a tab and the new path. UTF-8.
- `--branch <name>`: a branch to check against group 4. Give it once for the branch to be pushed and once for the branch it targets.
- There is no flag that lets a fenced path through.

| Exit | Meaning | Output |
|---|---|---|
| 0 | nothing fenced is touched | stdout: `loop-fence: N changed path(s), 0 refused (ADR-0032 point 4)` |
| 1 | refused | stdout: one `loop-fence: refused: ...` line for each path or branch, with its group and the ADR point, then the count line |
| 2 | the fence cannot tell | stderr: `loop-fence: cannot tell, so refused: <reason>`. No count line. |

A caller treats every exit code but 0 as refused. Exit 2 covers: bad arguments, a status it does not know, a row with the wrong number of paths, a path git quoted (`--stdin` only), a path or branch name with a character outside printable ASCII or a path part holding `:`, a path part holding `~` and a digit (a Windows 8.3 short name such as `CHARTE~1.MD`; the fence cannot say what file that is), an empty `--stdin` list (no rows), input that is not UTF-8, an absolute path, a path that leaves the repository, an empty branch name, a commit git cannot find, two commits with no common history, git missing, any other git failure, and any error the script did not foresee.

## The fenced list

| Group | Fenced | Rule |
|---|---|---|
| 1 | `config/limits.yaml`, `config/paper_rules.yaml`, `config/candidates.yaml` | each exact file |
| 2 | `CHARTER.md` and `docs/adr/` | the exact file; everything under the directory at any depth |
| 3 | `.github/workflows/tests.yml`, `paper-run.yml`, `daily-sim.yml`, `heartbeat.yml`, `verify-data.yml`, `daytrade-flatten.yml` (plan/35 chunk 35.7, allowed by the owner 2026-12-10), `author-gate.yml` and `.github/trusted-authors.json` (ADR-0060, the owner 2026-12-11), `data-automerge.yml` and `.github/data-automerge.json` (ADR-0068, the owner 2026-12-17), and `.claude/settings.json` | each exact file |
| 4 | the branches `paper-ledger`, `paper-config`, `daily-sim` | a branch name, not a path |

A new file under `docs/adr/` is refused like an edit to an old one. ADR-0032: "a new law is the owner's". The loop may open a `[needs-user-call]` row instead.

## Matching

Any status counts: added, changed, deleted, type changed (a symbolic link put in a fenced file's place), unmerged. For a rename or a copy, the old path and the new path are both checked, so moving a fenced file away, moving a file onto a fenced path, and copying a fenced file are all refused.

A path is compared after these steps:

1. Backslashes become `/`. Empty parts and `.` parts are dropped. A `..` part removes the part before it.
2. A character outside printable ASCII anywhere in the path (a full-width slash, the zero-width space and its kin, any look-alike) or a `:` in any part (an NTFS stream name such as `CHARTER.md::$DATA`) is exit 2: the fence cannot place the name, so it refuses to guess (chunk 25.25, D44). In each part, trailing dots and spaces are removed, as Windows drops them. The fenced list itself is not touched.
3. Letter case is folded. The owner's PC writes `Config/Limits.yaml` and `charter.md` onto the fenced files.

The path is then refused when it:

- equals a fenced path;
- lies under one (`docs/adr/` at any depth; a fenced file turned into a directory);
- is a directory above one, turned into a file or a link (`config`, `docs`, `.github`, `.claude`).

A path that only contains a fenced name is not fenced: `docs/adr-notes.md`, `docs/adrs/x.md`, `config/limits.yaml.example`, `tests/config/limits.yaml`, `docs/CHARTER.md`.

A branch name with a character outside printable ASCII is exit 2, as is an empty one, and as is any spelling git forbids in a ref name: `~ ^ : ? * [ \`, a space inside the name, `@{`, `..`, `//`, a leading `+` or `-`, a trailing `.`, `/` or `.lock`. Without that, `paper-ledger~2` or `HEAD:paper-ledger` would pass as other branches. Outer spaces are still trimmed. A branch name is refused when its last part, case folded, is one of the three: `paper-ledger`, `origin/paper-ledger`, `refs/heads/paper-ledger`. `nexus/123` and `paper-ledger-notes` pass.

## What is compared

With two commits the script runs `git merge-base <base> <head>`, then `git diff --name-status -z -M -C --find-copies-harder` from that merge base to `<head>`. That is what the branch itself would change on `<base>`.

- A change the owner made on `main` after the branch was cut is not the branch's. It stays so after `main` is merged into the branch.
- A fenced change that the branch made and then undid leaves no difference, and passes. The commits stay in the branch's history; the files on `main` do not change.
- Copy detection is git's guess from how alike two files are. A new file that is half or more the same as a fenced file reads as a copy of it and is refused. That errs toward refusing.

## Symbolic links

A link put where a fenced file was is refused, by its path. A link somewhere else that points at a fenced file is not: git stores the link's target as text, and committing the link changes nothing in the fenced file.

## Where it runs

- `.github/workflows/march.yml`, job `land`: after the tick's branch is fetched from the build job's bundle and the kit's fence has passed, and before the app token is minted or any step holds a token. The checkout is the default branch's, so the script is `main`'s copy, not the tick's.
- `.github/workflows/pr-resolve.yml`: after the pull request's branch is fetched, and before the app token and the model. It compares the branch with `main`, so the owner's changes that the merge brings in are not refused. A branch that touched no fenced file cannot conflict in one, and the model may edit conflicted files only, so it cannot reach a fenced file.
- `.github/workflows/pr-flow.yml` does not run it: it pushes nothing a tick wrote.

The runner's own `python3` runs it. The script uses the standard library only.

## Not covered

- A pull request a person opens. The fence is for loop branches; the review (ADR-0033) reads the rest.
- What a file says. A new file elsewhere that code reads in place of a fenced one is the review's to catch.
- The fence's own files: `scripts/loop_fence.py`, its tests and this spec are not in ADR-0032 point 4, so a loop pull request may change them. The `tests` check and the review see that change before it merges. `march.yml` and `pr-resolve.yml` are under the kit's fence.
- Other workflow and action files: the kit's fence.
- A push to a nexus/ branch by someone else after the land job ran. `pr-resolve.yml` checks the branch again; nothing else does.

## Tests

`tests/test_loop_fence.py`. Since chunk 25.25: look-alike and invisible characters, stream names, odd branch names and an empty `--stdin` are exit 2, also through the command and on a real branch. One block for each group, named `test_group_1_...` to `test_group_4_...`: every fenced file with every status, renames and copies from and to, `docs/adr/` at any depth and a new ADR file, each branch in five spellings. Then the matching rules: case, backslashes, `./`, `..`, trailing dots and spaces, zero-width characters, paths above and below a fenced path, and the near misses that pass. Bad input raises, also after a refusal. The command on stdin: exit 0, 1 and 2. End to end, in a throwaway git repository in a temp directory: an unfenced change passes; a change in each of groups 1, 2 and 3 is refused; each protected branch is refused as head and as base; a rename, a copy, a case variant and a symbolic link are refused; a fenced change undone on the branch passes; `main`'s own fenced changes pass before and after a merge into the branch; a missing commit, unrelated histories, no repository and no git are exit 2. The list is also checked against ADR-0032's text and against the files that exist.

`tests/test_cloud_loop_workflows.py` holds the steps in place: the fence runs in `land` after the kit's fence and before any token, in `pr-resolve` before the app token and the model, no loop file has `continue-on-error`, the kit's fence is called with no flag, and both workflows hand the fence the head and the base branch.
