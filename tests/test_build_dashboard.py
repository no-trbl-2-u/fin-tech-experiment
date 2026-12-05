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
