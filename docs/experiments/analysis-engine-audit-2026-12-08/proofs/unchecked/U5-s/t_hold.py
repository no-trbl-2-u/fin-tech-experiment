import sys
sys.path.insert(0,"/home/user/fin-tech-experiment/scripts")
import pr_hold as h
def mod(old,new,path="plan/10-x.md"): return [{"path":path,"status":"modified","old":old,"new":new}]
base="# T\n\nintro\n\n## Chunks\n- c1\n- c2\n\n"
print("1 chunk-only edit:", h.decide(mod(base+"## Design\nD\n", base.replace("c2","c2 done")+"## Design\nD\n")))
print("2 design edit under ATX heading:", h.decide(mod(base+"## Design\nD\n", base+"## Design\nD changed\n")))
print("3 setext heading section edit:", h.decide(mod(base+"Design\n------\nD\n", base+"Design\n------\nD changed\n")), "(setext H2 is a heading)")
print("4 indented ATX ' ## Design' edit:", h.decide(mod(base+" ## Design\nD\n", base+" ## Design\nD changed\n")))
print("5 H1 setext '=====':", h.decide(mod(base+"Design\n=====\nD\n", base+"Design\n=====\nD changed\n")))
print("6 ### under chunks:", h.decide(mod(base+"### Design\nD\n", base+"### Design\nD changed\n")), "(by spec)")
print("7 closing: '## Design ##'", h.decide(mod(base+"## Design ##\nD\n", base+"## Design ##\nD2\n")))
print("8 empty heading '##':", h.decide(mod(base+"##\nD\n", base+"##\nD2\n")))
for p in ["CHARTER.md","CLAUDE.md","agents.md","docs/adr/0033-x.md","docs/specs/pr-hold.md","scripts/pr_hold.py","scripts/pr_review_input.py",".github/workflows/paper-run.yml",".claude/skills/pr-review/SKILL.md","config/limits.yaml","plan/CURRENT-STATE.md"]:
    print("9",p,[h.decide([{"path":p,"status":s}]) for s in ("modified","removed")])
print("10 spec removed:",h.decide([{"path":"plan/10-x.md","status":"removed"}]))
print("11 plan/10-x.md case:",h.decide([{"path":"Plan/10-X.MD","status":"added"}]))
print("12 added spec in docs/specs:",h.decide([{"path":"docs/specs/new.md","status":"added"}]))
