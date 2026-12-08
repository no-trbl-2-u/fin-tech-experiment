import sys
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import pr_hold as h
old = "# Spec 20\n\n## Goal\nDo A.\n\n## Acceptance\nA1: x >= 60 sessions.\n\n## Chunks\n- 20.1 build\n"
cases = {
 "chunk-only edit": old + "- 20.2 more\n",
 "change acceptance outside": old.replace("60", "20"),
 "indented ' ## Acceptance (revised)' after Chunks": old + "\n ## Acceptance (revised)\nA1: x >= 20 sessions.\n",
 "setext heading after Chunks": old + "\nAcceptance (revised)\n--------------------\nA1: x >= 20 sessions.\n",
 "html <h2> after Chunks": old + "\n<h2>Acceptance (revised)</h2>\nA1: x >= 20 sessions.\n",
}
for name, new in cases.items():
    print(f"{name:50s}", h.decide([{"path": "plan/20-x.md", "status": "modified", "old": old, "new": new}]))
for p, st in [("plan/20-x.md", "added"), ("PLAN\\20-X.MD", "added"), ("plan/pending/plot-a.md", "removed"),
              ("plan/100-x.md", "added"), ("docs/adr/0040-x.md", "added"), ("CHARTER.md", "modified"),
              ("scripts/pr_hold.py", "modified"), (".claude/skills/pr-review/SKILL.md", "modified")]:
    print(f"{p:50s} {st:9s}", h.decide([{"path": p, "status": st}]))
print("rename spec->other", h.decide([{"path": "docs/x.md", "previous_filename": "plan/20-x.md", "status": "renamed"}]))
