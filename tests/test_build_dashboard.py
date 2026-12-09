import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_dashboard as bd  # noqa: E402


def row(sym="QQQ", s="w26", ret=2.8, bret=2.45, ddr=0.68, ee=7600.0, rp=5000.0, out="cash", cm=1):
    return {"sym": sym, "s": s, "out": out, "cm": cm, "ret": ret, "bret": bret, "ddr": ddr,
            "se": 2000.0, "ee": ee, "rp": rp}


def test_template_has_each_slot_once_and_no_hardcoded_data():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    for k in bd.SLOTS:
        assert t.count(k) == 1, k
    assert '"rows":[' not in t and "ck2" not in t


def test_headline_rules():
    h, sel = bd.headline([row(), row(sym="SPY", s="bh", ret=2.44, ddr=1.0)], 0.24)
    assert h.startswith("One setting beat SPY before tax: QQQ with the weekly 26 rule.") and sel["sym"] == "QQQ"
    h, _ = bd.headline([row(rp=0.0)], 0.24)                                    # no tax due -> wins after tax
    assert h.startswith("1 setting beat SPY after tax")
    h, sel = bd.headline([row(ret=1.7, ddr=0.6), row(sym="SPY", s="bh", ret=2.44, ddr=1.0)], 0.24)
    assert h.startswith("No setting beat SPY yet. Closest: QQQ") and "(-75 points)" in h
    h, _ = bd.headline([row(cm=4), row(ret=1.0, ddr=0.5)], 0.24)               # only cost 1x rows count
    assert h.startswith("No setting")


def test_label_names_out_symbol():
    assert bd.label(row(s="m6", out="IEF")) == "QQQ with the monthly 6 rule, IEF when out"
    assert bd.label(row(sym="BTC", s="bh")) == "BTC with buy and hold"


# ---------- build() and main(): made-up results, experiments and curves in tmp_path (plan/07, chunk 07.1) ----------
import json  # noqa: E402
import re  # noqa: E402
from html.parser import HTMLParser  # noqa: E402

import pytest  # noqa: E402

CURVES = [
    {"exp": "9001", "combo": {"symbol": "SPY", "strategy": "buyhold", "cost_multiplier": 1.0},
     "curve": [["2016-01-08", 2000.0, 2000.0, "SPY"], ["2016-01-15", 2010.5, 2011.0, "SPY"]]},
    {"exp": "9002", "combo": {"symbol": "QQQ", "strategy": "trend_weekly", "weeks": 26, "cost_multiplier": 1.0},
     "curve": [["2016-01-08", 2000.0, 2000.0, "cash"], ["2016-01-15", 2020.25, 2021.0, "QQQ"]]},
]


def result(symbol, strategy, ret, cm=1.0, **combo):
    return {"combo": {"symbol": symbol, "strategy": strategy, "cost_multiplier": cm, **combo},
            "metrics": {"total_return": ret, "cagr": 0.1, "max_drawdown": -0.2, "dd_ratio": 0.6,
                        "start_equity": 2000.0, "end_equity": 2000.0 * (1 + ret), "realised_pnl": 100.0,
                        "trades": 4, "refusals": 0, "benchmark_total_return": 0.5,
                        "benchmark_max_drawdown": -0.3, "start": "2016-01-04", "end": "2020-12-31"}}


def setup(tmp_path, curves=CURVES, results=None):
    """A made-up check-in: two runs, one curves file. Returns the argument list for main()."""
    res, exps, out = tmp_path / "results", tmp_path / "experiments", tmp_path / "out"
    for d in (res, exps, out):
        d.mkdir()
    results = results or {"9001": [result("SPY", "buyhold", 0.5), result("SPY", "buyhold", 0.4, cm=2.0)],
                          "9002": [result("QQQ", "trend_weekly", 0.8, weeks=26)]}
    for exp, rows in results.items():
        (res / f"grid-{exp}.json").write_text(json.dumps({"results": rows}), encoding="utf-8")
        (exps / f"{exp}-made-up.md").write_text("# made up\n\n- status: counts\n", encoding="utf-8")
    stored = tmp_path / "stored-curves.json"
    stored.write_bytes(json.dumps(curves, separators=(",", ":")).encode("utf-8"))
    return ["--checkin", "7", "--date", "2020-01-02", "--results-dir", str(res), "--experiments-dir", str(exps),
            "--out-dir", str(out), "--static-out", str(tmp_path / "site" / "dashboard" / "index.html")]


def paths(tmp_path):
    out = tmp_path / "out"
    return (out / "2020-01-02-checkin7-dashboard.html", out / "2020-01-02-checkin7-curves.json",
            tmp_path / "site" / "dashboard" / "index.html", tmp_path / "stored-curves.json")


def data_of(html):
    """The page's data object, read the way the browser does: the one `const D=...;` line of the script."""
    lines = [ln for ln in html.split("\n") if ln.startswith("const D=")]
    assert len(lines) == 1 and lines[0].endswith(";")
    return json.loads(lines[0][len("const D="):-1])


class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.scripts, self.script_text, self._in = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        self.refs += [(tag, k, v) for k, v in attrs if k in ("src", "href", "data", "action", "poster", "srcset")]
        if tag == "script":
            self.scripts, self._in = self.scripts + 1, True

    def handle_endtag(self, tag):
        if tag == "script":
            self._in = False

    def handle_data(self, data):
        if self._in:
            self.script_text += data


def parsed(html):
    p = Refs()
    p.feed(html)
    p.close()
    return p


@pytest.fixture
def no_grid(monkeypatch):
    """Any grid re-run or bar read fails the test: export() and the grid runner both refuse to be called."""
    def boom(*a, **k):
        raise AssertionError("a grid was re-run")
    monkeypatch.setattr(bd, "export", boom)
    import engine.grid
    monkeypatch.setattr(engine.grid, "run_grid", boom)
    monkeypatch.setattr(engine.grid, "load_spec", boom)


def test_static_out_defaults_to_the_page_in_the_repo():
    a = bd.parser().parse_args(["--checkin", "7", "--date", "2020-01-02", "9001:spec.yaml"])
    assert Path(a.static_out) == bd.ROOT / "docs" / "dashboard" / "index.html"
    assert a.no_static is False and a.curves_from is None


def test_curves_from_writes_the_three_files_and_runs_no_grid(tmp_path, capsys, no_grid):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    assert bd.main(args + ["--curves-from", str(stored), "9001", "9002:any/spec.yaml"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:3] == [f"wrote {page}", f"wrote {curves}", f"wrote {static}"] and out[3].startswith("headline: ")
    assert page.is_file() and static.is_file()
    assert curves.read_bytes() == stored.read_bytes()                      # the curves file, as before
    assert [p.name for p in static.parent.iterdir()] == ["index.html"]     # one file, nothing beside it


def test_static_page_carries_the_curves_and_nothing_else_differs(tmp_path, no_grid):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    assert bd.main(args + ["--curves-from", str(stored), "9001", "9002"]) == 0
    p, s = page.read_text(encoding="utf-8"), static.read_text(encoding="utf-8")
    dp, ds = data_of(p), data_of(s)
    assert ds["curvesData"] == json.loads(stored.read_text(encoding="utf-8")) == CURVES
    assert "curvesData" not in dp and dp["curves"] == curves.name          # the artifact page still fetches
    assert {k: v for k, v in ds.items() if k != "curvesData"} == dp
    assert [r["exp"] for r in dp["rows"]] == ["9001", "9001", "9002"]
    strip = lambda h: [ln for ln in h.split("\n") if not ln.startswith("const D=")]  # noqa: E731
    assert strip(p) == strip(s)                                            # same template, same fill
    assert "<title>Check-in 7 Simulator</title>" in s and "Tuning years 2016–2020 only." in s


def test_static_page_opens_from_disk_it_loads_no_other_local_file(tmp_path, no_grid):
    args = setup(tmp_path)
    _, _, static, stored = paths(tmp_path)
    assert bd.main(args + ["--curves-from", str(stored), "9001", "9002"]) == 0
    p = parsed(static.read_text(encoding="utf-8"))
    assert p.scripts == 1 and not [r for r in p.refs if r[0] == "script"]  # one inline script, no src
    # the only outside references are the font links the template already had; none is a local path
    assert p.refs and all(v.startswith("https://fonts.googleapis.com") for _, _, v in p.refs)
    # the one fetch is the fallback branch: it runs only when the data has no curvesData, and here it has
    assert p.script_text.count("fetch(") == 1 and "XMLHttpRequest" not in p.script_text
    assert "if(D.curvesData)CURVES=D.curvesData;else fetch(D.curves)" in p.script_text
    assert "import(" not in p.script_text and "importScripts" not in p.script_text
    assert data_of(static.read_text(encoding="utf-8"))["curvesData"]       # there, and not empty


def test_template_fetches_only_when_the_curves_are_not_in_the_data():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    assert t.count("fetch(") == 1 and t.count("D.curvesData") == 2
    assert "let CURVES=null,curveErr=null,G=null;\nif(D.curvesData)CURVES=D.curvesData;else fetch(D.curves).then(" in t
    assert "curvesData" not in t.split("const D=__DATA__;")[0]


def test_no_static_writes_no_static_page(tmp_path, capsys, no_grid):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    assert bd.main(args + ["--no-static", "--curves-from", str(stored), "9001", "9002"]) == 0
    out = capsys.readouterr().out
    assert out.count("wrote ") == 2 and str(static) not in out
    assert page.is_file() and curves.is_file() and not static.exists() and not static.parent.exists()


def test_without_curves_from_the_grid_export_supplies_the_curves(tmp_path, monkeypatch):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    calls = []
    monkeypatch.setattr(bd, "export", lambda runs: (calls.append(runs), CURVES)[1])
    assert bd.main(args + ["9001:a.yaml", "9002:b.yaml"]) == 0
    assert calls == [[("9001", "a.yaml"), ("9002", "b.yaml")]]
    assert curves.read_bytes() == stored.read_bytes()
    assert data_of(static.read_text(encoding="utf-8"))["curvesData"] == CURVES
    assert "curvesData" not in data_of(page.read_text(encoding="utf-8"))


def test_a_run_without_a_spec_is_refused_unless_curves_are_given(tmp_path, capsys, no_grid):
    args = setup(tmp_path)
    page, curves, static, _ = paths(tmp_path)
    assert bd.main(args + ["9001", "9002:b.yaml"]) == 1
    assert capsys.readouterr().err.startswith("REFUSED: ")
    assert not page.exists() and not curves.exists() and not static.exists()


def test_a_bad_curves_file_is_refused_and_nothing_is_written(tmp_path, capsys, no_grid):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    bad = tmp_path / "bad.json"
    cases = [("[{", "9001 9002"), ('{"exp":"9001"}', "9001 9002"), ('[{"exp":"9001","combo":{}}]', "9001 9002"),
             (stored.read_text(encoding="utf-8"), "9001")]                 # a curve of a run that was not named
    for text, runs in cases:
        bad.write_text(text, encoding="utf-8")
        assert bd.main(args + ["--curves-from", str(bad)] + runs.split()) == 1, text
        assert capsys.readouterr().err.startswith("REFUSED: ")
    assert bd.main(args + ["--curves-from", str(tmp_path / "missing.json"), "9001", "9002"]) == 1
    assert capsys.readouterr().err.startswith("REFUSED: ")
    assert not page.exists() and not curves.exists() and not static.exists()


LS = chr(0x2028)   # a line separator: legal in JSON, a line end in older JavaScript


def test_text_in_the_data_cannot_break_out_of_the_script(tmp_path, no_grid):
    nasty = "X</script><script>alert(1)</script><!--&amp;]]>" + LS
    cv = [{"exp": "9001", "combo": {"symbol": nasty, "strategy": "buyhold", "cost_multiplier": 1.0},
           "curve": [["2016-01-08", 2000.0, 2000.0, nasty]]}]
    args = setup(tmp_path, curves=cv, results={"9001": [result(nasty, "buyhold", 0.5)]})
    page, curves, static, stored = paths(tmp_path)
    assert bd.main(args + ["--curves-from", str(stored), "--headline", "<b>&</b>", "9001"]) == 0
    clean = bd.TEMPLATE.read_text(encoding="utf-8")
    for f in (page, static):
        html = f.read_text(encoding="utf-8")
        line = [ln for ln in html.split("\n") if ln.startswith("const D=")][0]
        assert "<" not in line and ">" not in line and "&" not in line and LS not in line
        assert html.lower().count("</script") == clean.lower().count("</script") == 1
        assert html.count("<!--") == clean.count("<!--") and parsed(html).scripts == 1
        assert "<h1>&lt;b&gt;&amp;&lt;/b&gt;</h1>" in html
        assert data_of(html)["rows"][0]["sym"] == nasty
    assert data_of(static.read_text(encoding="utf-8"))["curvesData"] == cv
    assert json.loads(curves.read_text(encoding="utf-8")) == cv


def test_same_inputs_give_the_same_bytes_as_utf8_with_unix_line_ends(tmp_path, no_grid):
    built = []
    for name in ("a", "b"):
        d = tmp_path / name
        d.mkdir()
        args = setup(d)
        assert bd.main(args + ["--curves-from", str(d / "stored-curves.json"), "9001", "9002"]) == 0
        built.append([f.read_bytes() for f in paths(d)[:3]])
    assert built[0] == built[1]
    again = paths(tmp_path / "a")
    assert bd.main(setup_args(tmp_path / "a") + ["--curves-from", str(again[3]), "9001", "9002"]) == 0
    assert [f.read_bytes() for f in again[:3]] == built[0]                 # building over old files changes nothing
    for b in built[0]:
        assert b"\r" not in b
        b.decode("utf-8")
    assert "–".encode("utf-8") in built[0][0] and "–".encode("utf-8") in built[0][2]


def setup_args(d):
    return ["--checkin", "7", "--date", "2020-01-02", "--results-dir", str(d / "results"),
            "--experiments-dir", str(d / "experiments"), "--out-dir", str(d / "out"),
            "--static-out", str(d / "site" / "dashboard" / "index.html")]


def test_build_writes_no_static_page_unless_asked(tmp_path, no_grid):
    setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    got = bd.build(7, "2020-01-02", [("9001",), ("9002",)], tmp_path / "out", tmp_path / "results",
                   tmp_path / "experiments", curves_from=stored)
    assert got[:2] == (page, curves) and len(got) == 3 and not static.exists()
    bd.build(7, "2020-01-02", [("9001",), ("9002",)], str(tmp_path / "out"), str(tmp_path / "results"),
             str(tmp_path / "experiments"), curves_from=str(stored), static_out=str(static))
    assert data_of(static.read_text(encoding="utf-8"))["curvesData"] == CURVES


# ---------- the page in the repo shows what the check-in's artifact page shows (plan/07, chunk 07.2, A2) ----------
import shutil  # noqa: E402

STATIC = ROOT / "docs" / "dashboard" / "index.html"
CHECKINS = ROOT / "docs" / "checkins"
# The template's one change in chunk 07.1. A check-in page built before it lacks this prefix on one script line.
PREFIX = "if(D.curvesData)CURVES=D.curvesData;else "
TEXTS = {"title": r"<title>(.*?)</title>", "headline": r"<h1>(.*?)</h1>", "lead": r'<p class="lead">(.*?)</p>',
         "footer": r'<p class="src">(.*?)</p>'}
TAX_INPUTS = ("se", "ee", "rp", "ret", "bret")   # what the page's return and after-tax numbers are computed from


def texts_of(html):
    """The four filled text slots, as they stand in the markup."""
    out = {}
    for k, pat in TEXTS.items():
        found = re.findall(pat, html)
        assert len(found) == 1, k
        out[k] = found[0]
    return out


def code_of(html):
    """Every line but the data line (markup, style and script), with the one known template line made alike."""
    return [ln[len(PREFIX):] if ln.startswith(PREFIX) else ln
            for ln in html.split("\n") if not ln.startswith("const D=")]


def differences(page_html, static_html, curves_text):
    """Every way the static page fails to show what the check-in page shows. An empty list means they match:
    the same data apart from `curvesData`, `curvesData` equal to the curves file, the same four texts, and the
    same markup and script apart from the one known template line. Reads nothing but its three arguments."""
    dp, ds, out = data_of(page_html), data_of(static_html), []
    for k in sorted((set(dp) | set(ds)) - {"curvesData", "rows"}):
        if dp.get(k) != ds.get(k):
            out.append(f"data key {k}: {dp.get(k)!r} on the check-in page, {ds.get(k)!r} on the static page")
    if "curvesData" in dp:
        out.append("the check-in page has curvesData")
    if len(dp["rows"]) != len(ds["rows"]):
        out.append(f"rows: {len(dp['rows'])} on the check-in page, {len(ds['rows'])} on the static page")
    for i, (a, b) in enumerate(zip(dp["rows"], ds["rows"])):
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                out.append(f"row {i} ({a.get('exp')} {a.get('sym')} {a.get('s')}) {k}: {a.get(k)!r} on the "
                           f"check-in page, {b.get(k)!r} on the static page")
    if ds.get("curvesData") != json.loads(curves_text):
        out.append("curvesData on the static page is not the curves file's content")
    tp, ts = texts_of(page_html), texts_of(static_html)
    out += [f"{k}: {tp[k]!r} on the check-in page, {ts[k]!r} on the static page" for k in TEXTS if tp[k] != ts[k]]
    cp, cs = code_of(page_html), code_of(static_html)
    if len(cp) != len(cs):
        out.append(f"markup and script: {len(cp)} lines on the check-in page, {len(cs)} on the static page")
    out += [f"markup or script line {i + 1} differs" for i, (a, b) in enumerate(zip(cp, cs)) if a != b]
    return out


def committed():
    """The tracked static page and the tracked check-in pair it was built for, found from its own data."""
    static = STATIC.read_text(encoding="utf-8")
    name = data_of(static)["curves"]
    assert name.endswith("-curves.json") and "/" not in name and "\\" not in name
    return CHECKINS / (name[:-len("-curves.json")] + "-dashboard.html"), STATIC, CHECKINS / name


def test_both_pages_of_one_build_show_the_same_before_and_after_tax(tmp_path, no_grid):
    args = setup(tmp_path)
    page, curves, static, stored = paths(tmp_path)
    assert bd.main(args + ["--curves-from", str(stored), "9001", "9002"]) == 0
    p, s = page.read_text(encoding="utf-8"), static.read_text(encoding="utf-8")
    dp, ds = data_of(p), data_of(s)
    assert dp["rows"] == ds["rows"] and len(dp["rows"]) == 3
    assert dp["tax"] == ds["tax"] == 0.24 and dp["sel"] == ds["sel"] == {"sym": "QQQ", "s": "w26", "out": "cash"}
    assert texts_of(p) == texts_of(s)
    assert texts_of(s)["title"] == "Check-in 7 Simulator" and texts_of(s)["headline"].startswith("1 setting beat")
    assert texts_of(s)["lead"].startswith("Tuning years 2016") and texts_of(s)["footer"].startswith("Counts runs")
    assert ds["curvesData"] == json.loads(curves.read_text(encoding="utf-8")) == CURVES
    assert differences(p, s, curves.read_text(encoding="utf-8")) == []


def test_template_still_has_its_after_tax_figure_and_number():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    assert '<h3>After tax</h3><svg id="e2"' in t                               # the figure
    assert 'mk("Return",pct1(r.ret),' in t and 'mk("After tax",pct1(at),' in t  # the two numbers, side by side
    # the after-tax number is worked out in the page, from the row and the dial, by the builder's own formula
    assert "const atax=(r,t)=>(r.ee-t*Math.max(0,r.rp))/r.se-1;" in t and "at=atax(r,st.tax)" in t
    assert "tax:D.tax}" in t and "kT.value=Math.round(st.tax*100);" in t       # the dial starts at the data's rate
    assert '<input type="range" id="kTax" min="0" max="50" step="1" value="24">' in t


def test_committed_static_page_shows_what_the_committed_checkin_page_shows():
    page, static, curves = committed()
    assert page.is_file() and curves.is_file(), "the static page names a check-in whose files are not tracked"
    p, s, c = (f.read_text(encoding="utf-8") for f in (page, static, curves))
    assert differences(p, s, c) == []
    dp, ds = data_of(p), data_of(s)
    assert {k: v for k, v in ds.items() if k != "curvesData"} == dp and ds["rows"]
    assert ds["curvesData"] == json.loads(c) and ds["curvesData"]
    # before and after tax: the same dial default and the same inputs on every row, so the same numbers
    assert dp["tax"] == ds["tax"]
    dial = [re.findall(r'<input type="range" id="kTax"[^>]*>', h) for h in (p, s)]
    assert dial[0] == dial[1] and len(dial[0]) == 1
    assert [[r[k] for k in TAX_INPUTS] for r in dp["rows"]] == [[r[k] for k in TAX_INPUTS] for r in ds["rows"]]
    assert ([(r["ret"], bd.after_tax(r, dp["tax"])) for r in dp["rows"]]
            == [(r["ret"], bd.after_tax(r, ds["tax"])) for r in ds["rows"]])
    # the same code works those numbers out: one script each, the same apart from the one known line
    sp, ss = parsed(p).script_text, parsed(s).script_text
    assert parsed(p).scripts == parsed(s).scripts == 1
    assert code_of(sp) == code_of(ss) and code_of(p) == code_of(s)
    raw = [(a, b) for a, b in zip(p.split("\n"), s.split("\n")) if a != b and not a.startswith("const D=")]
    assert raw in ([], [(raw[0][1][len(PREFIX):], raw[0][1])] if raw else [])  # at most the one known line
    for h in (p, s):
        assert "const atax=(r,t)=>(r.ee-t*Math.max(0,r.rp))/r.se-1;" in h and 'mk("After tax",pct1(at),' in h
        assert '<h3>After tax</h3><svg id="e2"' in h and 'mk("Return",pct1(r.ret),' in h
    assert "__" not in "".join(texts_of(s).values())                           # every slot was filled


def reline(html, change):
    """The page with its data object changed by `change(data)`."""
    d = data_of(html)
    change(d)
    return "\n".join("const D=" + bd.script_json(d) + ";" if ln.startswith("const D=") else ln
                     for ln in html.split("\n"))


def test_a_page_rebuilt_without_the_other_is_caught(tmp_path):
    src = committed()
    work = [tmp_path / f.name for f in src]                                    # copies; the tracked files stay
    for a, b in zip(src, work):
        shutil.copyfile(a, b)
    before = [f.read_bytes() for f in src]
    p, s, c = (f.read_text(encoding="utf-8") for f in work)
    assert differences(p, s, c) == []
    assert differences(reline(p, lambda d: None), reline(s, lambda d: None), c) == []   # reline() changes nothing

    def one(found, word):
        assert len(found) == 1 and word in found[0], found

    def bump(key):
        def f(d):
            d["rows"][0][key] += 1
        return f
    for key in TAX_INPUTS:                                                     # one input of one row, either page
        one(differences(p, reline(s, bump(key)), c), f" {key}: ")
        one(differences(reline(p, bump(key)), s, c), f" {key}: ")
    one(differences(p, reline(s, lambda d: d.update(tax=0.3)), c), "data key tax")
    one(differences(p, reline(s, lambda d: d["sel"].update(s="bh")), c), "data key sel")
    one(differences(p, reline(s, lambda d: d["rows"].pop()), c), "rows: ")
    one(differences(reline(p, lambda d: d["rows"].append(dict(d["rows"][0]))), s, c), "rows: ")
    one(differences(p, reline(s, lambda d: d["curvesData"][0]["curve"][0].__setitem__(1, -1.0)), c), "curvesData")
    one(differences(p, reline(s, lambda d: d.pop("curvesData")), c), "curvesData")
    cj = json.loads(c)
    cj[-1]["curve"].append(list(cj[-1]["curve"][-1]))
    one(differences(p, s, json.dumps(cj)), "curvesData")                       # the curves file moved on alone
    # a changed text is named, and its line is reported as well
    assert differences(p, s.replace("<h1>", "<h1>New: ", 1), c)[0].startswith("headline: ")
    assert differences(p, s.replace("Check-in ", "Check-in 1", 1), c)[0].startswith("title: ")
    one(differences(p, s.replace("max(0,r.rp)", "max(0,r.rp*2)", 1), c), "markup or script line")
    one(differences(p.replace('value="24"', 'value="30"', 1), s, c), "markup or script line")
    more = differences(p, s.replace("</script>", "</script>\n<p>more</p>", 1), c)
    assert more and more[0].startswith("markup and script: ")
    # a check-in page built again from today's template still matches: the one known line is allowed either way
    assert PREFIX in s and differences(p.replace("\nfetch(D.curves)", "\n" + PREFIX + "fetch(D.curves)", 1), s, c) == []
    assert [f.read_bytes() for f in src] == before


# ---------- 26.1: a row is keyed and labelled by its whole setting; its pass mark is the grid's (A1, A2, A3) ----------
import shutil as _sh  # noqa: E402
import subprocess  # noqa: E402


def stored(combo, ret=0.6, ddr=0.7, gate=True, cvr=0.5):
    m = result(combo["symbol"], combo["strategy"], ret)["metrics"]
    m.update(dd_ratio=ddr, cvar_ratio=cvr, cvar_ok=cvr <= 0.75, gate_pass=gate)
    return {"combo": {**combo, "cost_multiplier": 1}, "metrics": m}


def made(tmp_path, combos, exp="9100"):
    (tmp_path / f"grid-{exp}.json").write_text(json.dumps({"results": combos}), encoding="utf-8")
    return bd.rows_for(exp, tmp_path)


SETTINGS = [
    {"symbol": "QQQ", "strategy": "buyhold"},
    {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15},
    {"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.2},
    {"symbol": "QQQ", "strategy": "tsmom", "months": 12},
    {"symbol": "QQQ", "strategy": "trend", "months": 12},
    {"symbol": "QQQ", "strategy": "regime", "regimes": ["bull", "calm"]},
    {"symbol": "QQQ", "strategy": "regime", "regimes": ["bull"]},
    {"symbol": "SPY", "strategy": "trend", "months": 10, "max_position_pct": 25},
    {"symbol": "SPY", "strategy": "trend", "months": 10, "max_position_pct": 50},
    {"symbol": "SPY", "strategy": "trend", "months": 10},
]


def test_rows_that_differ_in_one_dial_are_separate_rows_with_own_key_and_label(tmp_path):
    rows = made(tmp_path, [stored(c, ret=0.5 + i / 100) for i, c in enumerate(SETTINGS)])
    assert len({r["k"] for r in rows}) == len(rows)                                     # A1: two keys
    assert len({bd.label(r) for r in rows}) == len(rows)                                # A1: two labels
    assert len({(r["sym"], r["s"], r["out"], r["cm"]) for r in rows}) == len(rows)      # the page's knobs tell them apart
    assert "cost_multiplier" not in rows[0]["k"] and json.loads(rows[0]["k"])["symbol"] == "QQQ"


def test_labels_name_the_whole_setting(tmp_path):
    rows = {(r["sym"], r["k"]): bd.label(r) for r in made(tmp_path, [stored(c) for c in SETTINGS])}
    lab = [bd.label(r) for r in made(tmp_path, [stored(c) for c in SETTINGS])]
    assert lab[0] == "QQQ with buy and hold"
    assert lab[1] != "QQQ with buy and hold" and "15%" in lab[1] and "vol target" in lab[1]       # A2
    assert "tsmom" in lab[3] and "monthly 12 rule" not in lab[3] and lab[3] != lab[4]
    assert lab[4] == "QQQ with the monthly 12 rule"
    assert "bull" in lab[6] and "calm" in lab[5] and "regime" in lab[5]                          # A2: tags
    assert "25" in lab[7] and "50" in lab[8] and lab[9] == "SPY with the monthly 10 rule"
    assert rows


def test_the_pass_mark_is_the_stored_gate_pass_even_at_a_rounded_ratio(tmp_path):
    c = {"symbol": "SPY", "strategy": "trend", "months": 6}
    rows = made(tmp_path, [stored(c, ddr=0.750033, gate=False), stored({**c, "months": 7}, ddr=0.75, gate=True),
                           stored({**c, "months": 8}, ret=0.2, ddr=0.5, gate=True)])
    assert [r["gp"] for r in rows] == [False, True, True]
    assert [bd.passes(r) for r in rows] == [False, True, True]                           # A3, though ret 0.2 < bret 0.5
    # a result with no stored gate_pass is read under the gate formula as before
    old = stored(c)
    del old["metrics"]["gate_pass"]
    r = made(tmp_path, [old], exp="9101")[0]
    assert r["gp"] is None and bd.passes(r) is True


def test_the_headline_names_a_row_the_page_shows(tmp_path):
    a = stored({"symbol": "QQQ", "strategy": "buyhold", "vol_target": 0.15}, ret=0.9)
    b = stored({"symbol": "QQQ", "strategy": "buyhold"}, ret=0.7)
    rows = made(tmp_path, [a, b])
    head, sel = bd.headline(rows, 0.24)
    assert bd.label(sel) in head and "vol target" in head and sel["k"] in {r["k"] for r in rows}


def js_canon():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    m = re.search(r"^const canon=.*$", t, re.M)
    assert m, "the template has one canon() for the curve key"
    return m.group(0)


@pytest.mark.skipif(_sh.which("node") is None, reason="node is not installed")
def test_the_page_finds_each_rows_own_curve_by_the_same_key(tmp_path):
    combos = [{**c, "cost_multiplier": 1.0} for c in SETTINGS]
    rows = made(tmp_path, [stored(c) for c in SETTINGS])
    prog = js_canon() + "\nconst cs=JSON.parse(process.argv[1]);console.log(JSON.stringify(cs.map(c=>canon(c))))"
    out = subprocess.run(["node", "-e", prog, json.dumps(combos)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [r["k"] for r in rows]


def test_the_template_keys_rows_and_curves_by_k_and_trusts_the_stored_pass_mark():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    assert "r.k" in t and "canon(c.combo)===r.k" in t and "r.gp" in t
    assert "M.set([r.sym,r.s,r.out,r.cm].join" not in t


def test_two_runs_holding_the_same_setting_give_one_row(tmp_path, no_grid):
    spy = {"symbol": "SPY", "strategy": "buyhold"}
    res = {"9001": [result("SPY", "buyhold", 0.5), result("SPY", "buyhold", 0.4, cm=2.0)],
           "9002": [result("SPY", "buyhold", 0.7), result("QQQ", "trend_weekly", 0.8, weeks=26)]}
    args = setup(tmp_path, results=res)
    assert bd.main(args + ["--curves-from", str(tmp_path / "stored-curves.json"), "9001", "9002"]) == 0
    page, _, static, _ = paths(tmp_path)
    for f in (page, static):
        rows = data_of(f.read_text(encoding="utf-8"))["rows"]
        spy1 = [r for r in rows if r["k"] == bd.canon(spy) and r["cm"] == 1]
        assert len(spy1) == 1 and spy1[0]["exp"] == "9002" and spy1[0]["ret"] == 0.7      # the last run wins
        assert len({(r["k"], r["cm"]) for r in rows}) == len(rows) == 3                   # one per setting and cost


def test_the_template_keys_the_row_map_by_setting_and_cost_alone():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    assert 'M.set([r.k,r.cm].join("|"),r)' in t and "r.exp,r.k,r.cm" not in t


# ---------- 26.8: the page's after-tax figure is the grid's; a null, a bold status and a holdout row (A19 to A22) ----------
from engine.metrics import after_tax_return  # noqa: E402


def with_interest(combo, se=2000.0, ee=2600.0, rp=100.0, interest=80.0, rate=0.24):
    """A stored result as engine.grid writes it: the grid's own after_tax_total_return taxes profit and interest."""
    r = stored(combo)
    r["metrics"].update(start_equity=se, end_equity=ee, realised_pnl=rp, cash_interest=interest,
                        after_tax_total_return=after_tax_return(se, ee, rp + interest, rate))
    return r


def js_atax(r, rate):
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    line = re.search(r"^const atax=.*$", t, re.M).group(0)
    prog = line + "\nconsole.log(JSON.stringify(atax(JSON.parse(process.argv[1]),Number(process.argv[2]))))"
    return float(subprocess.run(["node", "-e", prog, json.dumps(r), str(rate)], capture_output=True, text=True,
                                check=True).stdout)


def test_a19_the_after_tax_return_equals_the_grids_with_cash_interest_included(tmp_path):
    r = made(tmp_path, [with_interest({"symbol": "SPY", "strategy": "buyhold"})])[0]
    grid = json.loads((tmp_path / "grid-9100.json").read_text())["results"][0]["metrics"]["after_tax_total_return"]
    assert bd.after_tax(r, 0.24) == pytest.approx(grid, abs=1e-5)
    assert bd.after_tax(r, 0.24) == pytest.approx(0.2784) != pytest.approx(0.288)    # not the figure that leaves the interest untaxed
    assert r["rp"] == 180.0                                       # the profit that is taxed: realised plus interest


@pytest.mark.skipif(_sh.which("node") is None, reason="node is not installed")
def test_a19_the_pages_own_script_gives_the_same_figure_from_the_row(tmp_path):
    r = made(tmp_path, [with_interest({"symbol": "SPY", "strategy": "buyhold"})])[0]
    grid = json.loads((tmp_path / "grid-9100.json").read_text())["results"][0]["metrics"]["after_tax_total_return"]
    assert js_atax(r, 0.24) == pytest.approx(grid, abs=1e-5) and js_atax(r, 0.24) == pytest.approx(bd.after_tax(r, 0.24))


def test_a19_a_result_with_no_cash_interest_is_taxed_as_before(tmp_path):
    r = made(tmp_path, [stored({"symbol": "SPY", "strategy": "buyhold"})])[0]
    assert r["rp"] == 100.0
    assert bd.after_tax(r, 0.24) == pytest.approx((r["ee"] - 0.24 * 100.0) / r["se"] - 1)


def test_a19_a_loss_is_not_credited_and_interest_alone_is_taxed(tmp_path):
    r = made(tmp_path, [with_interest({"symbol": "SPY", "strategy": "buyhold"}, rp=-50.0, interest=30.0, ee=2100.0)])[0]
    grid = json.loads((tmp_path / "grid-9100.json").read_text())["results"][0]["metrics"]["after_tax_total_return"]
    assert bd.after_tax(r, 0.24) == pytest.approx(grid, abs=1e-5)       # -50 + 30 is a loss: no tax, no credit


def null_ratio():
    c = stored({"symbol": "QQQ", "strategy": "buyhold"}, gate=False)
    c["metrics"]["dd_ratio"] = None
    return c


def test_a20_a_row_with_a_null_dd_ratio_builds_and_does_not_pass(tmp_path):
    (r,) = made(tmp_path, [null_ratio()])
    assert r["ddr"] is None and r["gp"] is False and bd.passes(r) is False
    old = null_ratio()
    del old["metrics"]["gate_pass"]
    (r,) = made(tmp_path, [old], exp="9101")
    assert r["ddr"] is None and r["gp"] is None and bd.passes(r) is False       # no stored mark: no figure, no pass


def test_a20_the_headline_and_the_build_take_a_null_ratio_and_the_page_says_no_figure(tmp_path, no_grid):
    rows = made(tmp_path, [null_ratio(), stored({"symbol": "SPY", "strategy": "trend", "months": 6}, gate=False)])
    head, sel = bd.headline(rows, 0.24)
    assert head.startswith("No setting beat SPY yet.")                                  # nothing raised
    res = {"9001": [null_ratio()], "9002": [result("QQQ", "trend_weekly", 0.8, weeks=26)]}
    (tmp_path / "b").mkdir()
    args = setup(tmp_path / "b", results=res)
    assert bd.main(args + ["--curves-from", str(tmp_path / "b" / "stored-curves.json"), "9001", "9002"]) == 0
    page, _, static, _ = paths(tmp_path / "b")
    for f in (page, static):
        html = f.read_text(encoding="utf-8")
        assert [r["ddr"] for r in data_of(html)["rows"] if r["exp"] == "9001"] == [None]
        assert "no figure" in html and "r.ddr!=null" in html


@pytest.mark.skipif(_sh.which("node") is None, reason="node is not installed")
def test_a20_the_pages_pass_mark_of_a_row_with_no_ratio_and_no_stored_mark_is_not_a_pass():
    t = bd.TEMPLATE.read_text(encoding="utf-8")
    line = re.search(r"^const passOf=.*$", t, re.M).group(0)
    prog = line + "\nconsole.log(JSON.stringify(passOf(JSON.parse(process.argv[1]))))"
    out = subprocess.run(["node", "-e", prog, json.dumps({"ret": 1, "bret": 0.5, "ddr": None})],
                         capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "false"


@pytest.mark.parametrize("line,want", [
    ("- status: counts (note)", "counts"),
    ("- Status: counts", "counts"),
    ("- STATUS: Counts", "counts"),
    ("- **status:** counts", "counts"),
    ("- **Status**: counts", "counts"),
    ("- **status: shakedown**", "shakedown"),
    ("- status: `shakedown`", "shakedown"),
    ("* status:   superseded", "superseded"),
])
def test_a21_the_status_is_read_in_any_letter_case_and_with_bold_marks(tmp_path, line, want):
    (tmp_path / "0001-a.md").write_text(f"# e\n\n- id: 0001\n{line}\n", encoding="utf-8")
    assert bd.statuses(["0001"], tmp_path) == {"0001": want}


@pytest.mark.parametrize("body", ["# e\n\nno status line here\n", "# e\n\n- statuses: counts\n", "# e\n\n- status:\n",
                                  "# e\n\nstatus: counts\n"])
def test_a21_a_missing_status_reads_unknown(tmp_path, body):
    (tmp_path / "0001-a.md").write_text(body, encoding="utf-8")
    assert bd.statuses(["0001", "0002"], tmp_path) == {"0001": "unknown", "0002": "unknown"}


def test_a22_a_row_that_ends_after_the_tuning_window_is_refused_naming_the_experiment(tmp_path, capsys, no_grid):
    late = result("QQQ", "trend_weekly", 0.8, weeks=26)
    late["metrics"]["end"] = "2024-12-03"
    args = setup(tmp_path, results={"9001": [result("SPY", "buyhold", 0.5)], "9002": [late]})
    assert bd.main(args + ["--curves-from", str(tmp_path / "stored-curves.json"), "9001", "9002"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("REFUSED:") and "9002" in err and "2024-12-03" in err and "9001" not in err, err
    assert not any(p.exists() for p in paths(tmp_path)[:3])                        # no file written


def test_a22_a_row_that_ends_on_the_last_tuning_day_is_not_refused(tmp_path, no_grid):
    on = result("SPY", "buyhold", 0.5)
    on["metrics"]["end"] = "2024-12-02"
    args = setup(tmp_path, results={"9001": [on], "9002": [result("QQQ", "trend_weekly", 0.8, weeks=26)]})
    assert bd.main(args + ["--curves-from", str(tmp_path / "stored-curves.json"), "9001", "9002"]) == 0
