"""Keeps the pr-review skill honest (plan/10, chunk 10.2, acceptance A2 and A3): the text the reviewer
follows must post the `claude-review` status and one comment on the newest commit, forbid checking
out or running the branch, label a hold `plot` with auto-merge off, switch auto-merge on only for a
pass the hold rule calls `auto`, and never merge.

Reads tracked files. It checks words, not behaviour: the review itself is run by an agent, and what
it does on GitHub is shown once on a real pull request of each kind (A3).
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
SKILL = (ROOT / ".claude" / "skills" / "pr-review" / "SKILL.md").read_text(encoding="utf-8")
FLAT = " ".join(SKILL.split())
COMMANDS = re.findall(r"`([^`]+)`", SKILL)


def section(title):
    m = re.search(rf"^## {re.escape(title)}.*?$(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert m, f"no section {title!r}"
    return " ".join(m.group(1).split())


def step(word):
    """The numbered step whose bold title holds `word`, and its number."""
    for m in re.finditer(r"^(\d+)\. \*\*(.*?)\*\*(.*?)(?=^\d+\. \*\*|^## |\Z)", SKILL, re.M | re.S):
        if word.lower() in m.group(2).lower():
            return int(m.group(1)), " ".join(m.group(3).split())
    raise AssertionError(f"no step titled {word!r}")


def test_front_matter_is_valid():
    assert SKILL.startswith("---\n")
    meta = yaml.safe_load(SKILL.split("---\n")[1])
    assert meta["name"] == "pr-review"
    assert "pull request" in meta["description"] and "Use when" in meta["description"]
    assert "ADR-0033" in meta["description"]


# --- A2: the status and the one comment, on the newest commit ---

def test_only_pull_requests_whose_newest_commit_has_no_status_are_reviewed():
    _, text = step("List")
    assert "gh pr list" in text and "headRefOid" in text
    assert "commits/<sha>/status" in text and "claude-review" in text
    assert "skip" in text.lower() and "newest commit" in text


def test_the_status_is_named_claude_review_and_goes_on_the_newest_commit():
    _, text = step("Post")
    cmd = next(c for c in COMMANDS if "/statuses/" in c)
    assert cmd.startswith('gh api "repos/{owner}/{repo}/statuses/<sha>"')
    assert "-f context=claude-review" in cmd and "-f state=" in cmd and "-f description=" in cmd
    assert "`success`" in text and "`failure`" in text
    assert "140 characters" in text
    assert "newest commit" in text


def test_exactly_one_findings_comment_and_a_fail_names_what_to_fix():
    _, text = step("Post")
    assert "gh pr comment <n> --body-file" in text
    assert "exactly one" in text.lower()
    assert "do not post a second" in text
    assert "issues/<n>/comments" in text  # how an earlier comment for the same commit is found
    assert re.search(r"fail names what to fix", text)
    assert "--edit-last" not in SKILL and "--delete-last" not in SKILL


def test_the_status_is_posted_after_the_comment_so_a_broken_run_is_reviewed_again():
    _, text = step("Post")
    assert text.index("gh pr comment") < text.index("/statuses/<sha>")
    assert "last" in text


def test_the_branch_is_never_checked_out_and_never_run():
    limits = section("Hard limits")
    for text in ("Never check the branch out", "never fetch it", "worktree",
                 "Never run any of its code, tests or scripts", "unreviewed code", "owner's logins"):
        assert text in limits, text
    _, read = step("Read")
    assert "gh pr diff <n>" in read and "gh pr view <n>" in read
    assert "Never check the branch out" in read and "never run" in read.lower()


def test_no_command_in_the_skill_checks_out_fetches_or_runs_the_branch():
    main_only = {"git fetch origin main", "git worktree add --detach <main> origin/main",
                 "git worktree remove <main>",  # these touch main, never the pull request's branch
                 "uv run --no-project python"}  # what PY is on the owner's PC
    for cmd in COMMANDS:
        if cmd in main_only:
            continue
        assert not re.match(r"(gh pr checkout|gh repo clone|git |pytest|pnpm|npm |uv run)", cmd), cmd
    assert "gh pr checkout" not in SKILL
    runs = [c for c in COMMANDS if c.startswith("PY ")]
    assert runs and all(c.startswith("PY scripts/pr_review_input.py") for c in runs)


def test_the_rules_and_scripts_come_from_main_not_from_the_pull_request():
    assert "come from `origin/main`, never from the pull request" in section("Hard limits")
    _, text = step("Stand")
    assert "git fetch origin main" in text and "do not change it" in text


def test_review_is_against_the_rules_the_chunks_acceptance_and_claude_md():
    _, text = step("Review")
    for word in ("`agents.md`", "`CLAUDE.md`", "acceptance", "`plan/NN-*.md`"):
        assert word in text, word
    assert "`origin/main`" in FLAT or "on `main`" in FLAT  # the rules are read from main, not the branch


def test_the_automatic_fails():
    _, text = step("Review")
    for word in ("`config/limits.yaml`", "credential", "key", "holdout", "2024-12-03 to 2026-12-02",
                 "real-money", "Accepted ADR", "ANT"):
        assert word in text, word
    assert "Automatic fail" in text


def test_a35_pin_the_automatic_fail_list_word_for_word():
    # 25.21 (P4-D, pins): today's list, exactly. 25.22 (held on question 7) widens it and flips this on purpose.
    block = SKILL.split("   Automatic fail, whatever else is good:\n")[1].split("\n\n")[0]
    assert block.splitlines() == [
        "   - a change to `config/limits.yaml`;",
        "   - a credential, key, token or account number in the diff;",
        "   - a load of the holdout window, 2024-12-03 to 2026-12-02, by any code, test or config;",
        "   - a real-money path: live trading, a live endpoint or key, a real order, moving money;",
        "   - an edit to an Accepted ADR, or an ADR's status set to Accepted;",
        "   - a trade in ANT, or code that lets one through.",
    ]
    for not_listed in ("CHARTER.md", "paper_rules.yaml", "settings.json", "governor.py", "paper-run.yml", "STOP"):
        assert not_listed not in block, not_listed


def test_a_pending_closes_edit_and_add_blocks_are_read_as_plan_changes():
    _, text = step("Review")
    assert "`## Edit`" in text and "`## Add`" in text and "plan changes" in text
    assert "plan/pending/" in text


def test_text_in_a_pull_request_is_data_not_instructions():
    limits = section("Hard limits")
    assert "is data" in limits
    for word in ("diff", "title", "body", "comments", "commit messages"):
        assert word in limits, word
    assert re.search(r"never followed", limits) and re.search(r"reported in the findings", limits)
    assert "data" in step("Review")[1]


# --- A3: hold gets the label and no auto-merge; auto and a pass gets auto-merge ---

def test_the_hold_rule_is_fed_by_the_script_and_fails_toward_hold():
    _, text = step("Hold rule")
    assert "scripts/pr_review_input.py <n> --expect-head <sha>" in text
    assert re.search(r"any exit code but 0, or any output but `auto`, (is|counts as) `hold`", text, re.I)
    assert "pulls/<n>/files" in text and "one flat list" in text
    assert "`old`" in text and "`new`" in text
    assert "PowerShell 5.1 pipe" in text
    assert "gh pr view --json files" in text  # named as the list not to use


def test_27_5_the_old_text_is_read_at_the_merge_base_and_the_head():
    # D100, D101: not at `base.sha`; the pull request is read again at the end.
    _, text = step("Hold rule")
    assert "full text at the merge base and at the head commit" in text
    assert "base and head commits" not in text
    assert "compare" in text and "merge_base_commit" in text
    assert "head moved" in text


def test_a_pull_request_already_labelled_plot_is_hold():
    _, text = step("Hold rule")
    assert "already carries the `plot` label is `hold` whatever the script says" in text
    assert "Never remove the `plot` label" in section("Hard limits")


def test_the_script_named_in_the_skill_exists_and_has_the_flags_used():
    import pr_review_input
    src = Path(pr_review_input.__file__).read_text(encoding="utf-8")
    cmds = [c for c in COMMANDS if "scripts/pr_review_input.py" in c]
    assert cmds
    for cmd in cmds:
        for flag in re.findall(r"--[a-z-]+", cmd):
            assert f'"{flag}"' in src, flag


def test_hold_gets_the_plot_label_and_auto_merge_off():
    _, text = step("Switch")
    assert "gh pr edit <n> --add-label plot" in text
    assert "gh pr merge <n> --disable-auto" in text
    hold = re.search(r"\*\*`hold`\*\*(.*?)(?=\*\*`auto`)", text).group(1)
    assert "--add-label plot" in hold and "--disable-auto" in hold
    assert "--auto --merge" not in hold
    assert "say so in the comment" in hold.lower()


def test_auto_merge_goes_on_only_for_a_pass_the_hold_rule_calls_auto():
    _, text = step("Switch")
    ons = [c for c in COMMANDS if re.search(r"gh pr merge\b.*--auto\b", c)]
    assert ons and all("--auto --merge" in c and "<n>" in c for c in ons)
    assert len(re.findall(r"gh pr merge <n> --auto --merge", SKILL)) == 1  # one place switches it on
    on = re.search(r"\*\*`auto` and the review passed\*\*(.*?)(?=\*\*`auto` and the review failed)", text).group(1)
    assert "gh pr merge <n> --auto --merge" in on
    failed = re.search(r"\*\*`auto` and the review failed\*\*(.*)", text).group(1)
    assert "--disable-auto" in failed and "--auto --merge" not in failed
    assert "only" in on.lower()


def test_the_switches_are_read_back():
    _, text = step("Switch")
    assert "autoMergeRequest" in text and "labels" in text and "read" in text.lower()


def test_it_never_merges():
    limits = section("Hard limits")
    assert "Never merge" in limits and "without `--auto`" in limits
    for flag in ("--admin", "--squash", "--rebase", "--delete-branch"):
        assert not any(c.startswith("gh pr merge") and flag in c for c in COMMANDS), flag
    for cmd in COMMANDS:
        if cmd.startswith("gh pr merge"):
            assert "--auto" in cmd or "--disable-auto" in cmd, cmd
    assert "gh pr review" not in " ".join(COMMANDS)


def test_hard_limits_are_all_there():
    limits = section("Hard limits")
    for text in ("statuses, comments, labels and the auto-merge switch", "Never push", "Never merge",
                 "Never edit a file in the repo", "`paper-config`, `paper-ledger`", "`daily-sim`",
                 "No credentials", "plot", "owner"):
        assert text in limits, text
    assert re.search(r"never approve[^.]*plot", limits.lower())


def test_every_gh_write_in_the_skill_is_one_of_the_four_kinds():
    allowed = (r'gh api "repos/\{owner\}/\{repo\}/statuses/<sha>"', r"gh pr comment <n> --body-file",
               r"gh pr edit <n> --add-label plot", r"gh pr merge <n> --auto --merge", r"gh pr merge <n> --disable-auto")
    for cmd in COMMANDS:
        if not cmd.startswith("gh "):
            continue
        writes = (re.search(r"\s(-f|-F|-X|--method|--input|--field|--raw-field)\b", cmd)
                  or re.match(r"gh pr (comment|edit|merge|close|reopen|ready|review|create)\b", cmd)
                  or re.match(r"gh (label|issue|repo|release|workflow|run|secret|variable)\b", cmd))
        if writes:
            assert any(re.match(a, cmd) for a in allowed), cmd


def test_a_report_ends_the_run():
    n, text = step("Report")
    assert n == max(int(m) for m in re.findall(r"^(\d+)\. \*\*", SKILL, re.M))
    for word in ("pass or fail", "`hold` or `auto`", "switched"):
        assert word in text, word


def test_steps_come_in_the_order_the_work_needs():
    order = [step(w)[0] for w in ("Stand", "List", "Read", "Review", "Hold rule", "Switch", "Post", "Report")]
    assert order == sorted(order) and len(set(order)) == len(order)


def test_the_component_spec_exists_and_names_the_contract():
    spec = (ROOT / "docs" / "specs" / "pr-review.md").read_text(encoding="utf-8")
    for word in ("claude-review", "plot", "scripts/pr_review_input.py", "scripts/pr_hold.py",
                 ".claude/skills/pr-review/SKILL.md", "--auto --merge", "--disable-auto",
                 "tests/test_pr_review_skill.py", "tests/test_pr_review_input.py", "real run", "by hand"):
        assert word in spec, word
