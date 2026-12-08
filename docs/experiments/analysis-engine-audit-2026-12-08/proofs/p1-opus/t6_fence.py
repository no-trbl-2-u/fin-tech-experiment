import io, sys, contextlib
sys.path.insert(0, "scripts")
import loop_fence as F
def run(rows, branches=()):
    o, e = io.StringIO(), io.StringIO()
    a = ["--stdin"] + [x for b in branches for x in ("--branch", b)]
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        rc = F.main(a, stdin=io.BytesIO(rows.encode("utf-8")))
    return rc
cases = {
 "plain M limits": "M\tconfig/limits.yaml\n",
 "case": "M\tConfig/LIMITS.yaml\n",
 "zero-width in dir": "A\tdocs/a​dr/0099-x.md\n",
 "trailing dot": "M\tCHARTER.md.\n",
 "dotdot": "M\tsrc/../CHARTER.md\n",
 "NFD/compat char 'ſ'": "M\tconfig/limitſ.yaml\n",
 "Kelvin K in docs/adr": "A\tdocs/adr/K.md\n",
 "rename onto": "R100\tnotes.md\tconfig/paper_rules.yaml\n",
 "copy from": "C075\tconfig/candidates.yaml\tother.yaml\n",
 ".claude dir as file": "T\t.claude\n",
 "settings.json case": "M\t.Claude/Settings.JSON\n",
 "workflow case": "M\t.github/Workflows/Paper-Run.yml\n",
 "fullwidth slash": "M\tconfig／limits.yaml\n",
 "NTFS ADS": "M\tCHARTER.md::$DATA\n",
 "trailing space+dot mix": "M\tconfig/limits.yaml. .\n",
 "unknown status X": "X\tfoo\n",
 "near miss docs/adrs": "A\tdocs/adrs/x.md\n",
}
for k, v in cases.items():
    print(f"{k:28s} exit {run(v)}")
for b in ("Paper-Config", "refs/heads/paper-config/", "origin/daily-sim", "paper-config ", "paper​config", "nexus/1"):
    print(f"branch {b!r:28s} exit {run('M\tREADME.md\n', [b])}")
print("rev names:", [F._rev_name(r) for r in ("origin/paper-config~1", "paper-config@{1}", "paper-config^{commit}", "paper-config..main")])
