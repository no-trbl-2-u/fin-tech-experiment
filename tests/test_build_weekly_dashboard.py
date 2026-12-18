"""Plan 38, chunk 38.6 (A9): scripts/build_weekly_dashboard.py builds the weekly page and refuses a retro with its own numbers."""
import copy
import io
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_weekly_dashboard as bwd  # noqa: E402
import weekly_review as wr  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "weekly"
WEEK = "2026-W50"
TEMPLATE = ROOT / "docs" / "dashboard" / "weekly-template.html"


@pytest.fixture
def weekly_file(tmp_path):
    out = io.StringIO()
    code = wr.main(["--week", WEEK, "--out-dir", str(tmp_path / "w"), "--paper-ledger", str(FX / "paper_ledger.jsonl"),
                    "--decisions", str(FX / "decisions.jsonl"), "--forward-dir", str(FX / "forward"),
                    "--stock-ledger", str(FX / "stock_ledger.jsonl"), "--actions-json", str(FX / "actions.json")], out=out)
    assert code == 0, out.getvalue()
    return tmp_path / "w" / f"{WEEK}.json"


def good_retro():
    return {"week": WEEK,
            "went_well": ["The day trader opened 4 trades."],
            "did_not": ["Sessions missed: 4 of 5."],
            "suggestions": [{"kind": "organisation", "what": "Fix the schedule so all 5 sessions run.",
                             "source": "tracks.stock_daytrader.sessions", "confidence": 70, "needs": "A /plot chunk"},
                            {"kind": "cost", "what": "Trim the slowest workflow.", "source": "costs",
                             "confidence": 55, "needs": "An owner decision"}]}


def build(tmp_path, weekly_file, retro, name="out"):
    rp = tmp_path / "retro.json"
    rp.write_text(json.dumps(retro), encoding="utf-8")
    out = io.StringIO()
    code = bwd.main(["--weekly", str(weekly_file), "--retro", str(rp), "--out-dir", str(tmp_path / name)], out=out)
    return code, out.getvalue(), tmp_path / name


def test_builds_a_page_with_a_view_for_each_of_the_four_tracks_the_combined_note_and_suggestions(tmp_path, weekly_file):
    retro = good_retro()
    code, text, out_dir = build(tmp_path, weekly_file, retro)
    assert code == 0, text
    page = out_dir / f"weekly-{WEEK}.html"
    assert text.strip() == str(page)
    html = page.read_text(encoding="utf-8")
    for v in ("view-buy_hold", "view-stock_daytrader", "view-crypto_trader", "view-options_trader", "view-combined"):
        assert f'id="{v}"' in html
    weekly = json.loads(weekly_file.read_text(encoding="utf-8"))
    assert weekly["combined"]["note"] in html
    for s in retro["suggestions"]:
        assert s["what"] in html and s["needs"] in html
    assert "__WEEKLY_JSON__" not in html and "__RETRO_JSON__" not in html


def test_same_inputs_same_bytes(tmp_path, weekly_file):
    build(tmp_path, weekly_file, good_retro(), "a")
    build(tmp_path, weekly_file, good_retro(), "b")
    f = f"weekly-{WEEK}.html"
    assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()


def test_a_number_the_weekly_file_does_not_hold_is_refused(tmp_path, weekly_file):
    r = good_retro()
    r["did_not"] = ["Lost 7777 dollars."]
    code, text, out_dir = build(tmp_path, weekly_file, r)
    assert code == 2 and "7777" in text and "did_not[0]" in text
    assert not out_dir.exists()


def test_the_same_sentence_passes_when_the_file_holds_the_number_including_percent(tmp_path, weekly_file):
    weekly = json.loads(weekly_file.read_text(encoding="utf-8"))
    spy = weekly["combined"]["spy_return"]
    assert spy is not None
    r = good_retro()
    r["went_well"] = [f"SPY moved {spy * 100:.2f}% and the pot ended at ${weekly['combined']['end_usd']:,.2f}."]
    code, text, _ = build(tmp_path, weekly_file, r)
    assert code == 0, text
    r["went_well"] = ["SPY moved 91234.56%."]
    assert build(tmp_path, weekly_file, r, "x")[0] == 2


def test_own_confidence_week_and_counts_are_allowed_but_not_small_integers_wholesale(tmp_path, weekly_file):
    r = good_retro()
    r["suggestions"][0]["what"] = "Raise it to 70 in 2026-W50 (ADR-0037, plan 38, chunk 38.6); 2 suggestions."
    assert build(tmp_path, weekly_file, r)[0] == 0
    r["suggestions"][1]["what"] = "Confidence 70 is not mine here."
    assert build(tmp_path, weekly_file, r, "y")[0] == 2
    r = good_retro()
    r["did_not"] = ["Missed 9 runs."]
    assert build(tmp_path, weekly_file, r, "z")[0] == 2


def test_week_label_other_week_and_foreign_date_refused(tmp_path, weekly_file):
    r = good_retro()
    r["did_not"] = ["See 2026-W51."]
    assert build(tmp_path, weekly_file, r)[0] == 2
    r["did_not"] = ["On 2025-01-03 nothing ran."]
    assert build(tmp_path, weekly_file, r, "d")[0] == 2


def test_more_than_five_suggestions_refused(tmp_path, weekly_file):
    r = good_retro()
    r["suggestions"] = [copy.deepcopy(r["suggestions"][0]) for _ in range(6)]
    code, text, _ = build(tmp_path, weekly_file, r)
    assert code == 2 and "6 suggestions" in text


def test_bad_kind_week_mismatch_missing_field_empty_string_refused(tmp_path, weekly_file):
    r = good_retro(); r["suggestions"][0]["kind"] = "luck"
    assert build(tmp_path, weekly_file, r)[0] == 2
    r = good_retro(); r["week"] = "2026-W49"
    assert build(tmp_path, weekly_file, r)[0] == 2
    r = good_retro(); del r["suggestions"][0]["needs"]
    assert build(tmp_path, weekly_file, r)[0] == 2
    r = good_retro(); r["suggestions"][0]["source"] = " "
    assert build(tmp_path, weekly_file, r)[0] == 2
    r = good_retro(); r["suggestions"][0]["confidence"] = 101
    assert build(tmp_path, weekly_file, r)[0] == 2
    r = good_retro(); del r["did_not"]
    assert build(tmp_path, weekly_file, r)[0] == 2


def test_no_record_track_is_in_the_embedded_data_with_its_reason(tmp_path, weekly_file):
    weekly = json.loads(weekly_file.read_text(encoding="utf-8"))
    weekly["tracks"]["buy_hold"] = {"status": "no_record", "reason": "the ledger was unreadable on purpose"}
    wf = tmp_path / "nr.json"
    wf.write_text(json.dumps(weekly), encoding="utf-8")
    code, _, out_dir = build(tmp_path, wf, good_retro())
    assert code == 0
    html = (out_dir / f"weekly-{WEEK}.html").read_text(encoding="utf-8")
    assert "the ledger was unreadable on purpose" in html and "No record:" in html


def test_a_script_close_in_a_retro_string_cannot_break_out(tmp_path, weekly_file):
    r = good_retro()
    r["went_well"] = ["Evil </script><script>alert(1)</script> and <!-- here"]
    code, text, out_dir = build(tmp_path, weekly_file, r)
    assert code == 0, text
    html = (out_dir / f"weekly-{WEEK}.html").read_text(encoding="utf-8")
    assert html.count("</script>") == 3          # the template's own three: two data blobs and the code
    assert "<script>alert" not in html and "<!--" not in html
    blob = html.split('<script id="retro-data" type="application/json">')[1].split("</script>")[0]
    assert "<" not in blob and json.loads(blob)["went_well"] == r["went_well"]


def test_writes_nothing_outside_out_dir(tmp_path, weekly_file):
    before = {p for p in tmp_path.rglob("*")}
    rp = tmp_path / "retro.json"
    rp.write_text(json.dumps(good_retro()), encoding="utf-8")
    bwd.main(["--weekly", str(weekly_file), "--retro", str(rp), "--out-dir", str(tmp_path / "only")], out=io.StringIO())
    new = {p for p in tmp_path.rglob("*")} - before - {rp}
    assert {p for p in new if (tmp_path / "only") not in p.parents and p != tmp_path / "only"} == set()


def test_template_has_no_network_references_and_no_emoji():
    t = TEMPLATE.read_text(encoding="utf-8")
    assert not re.search(r"https?://|//cdn|@import|<link\b|src=\"[^_]", t)
    assert not [c for c in t if ord(c) > 0x2000 and c != "…" or ord(c) in range(0x1F000, 0x20000)]


def test_the_crypto_trader_figures_and_fees_reach_the_page(tmp_path):
    """Plan 38 chunk 38.4: the page reads the crypto track's fees (fees_paid_usd) and shows them as a tile, and a
    retro may quote a figure that is in the crypto block of the weekly file."""
    out = io.StringIO()
    assert wr.main(["--week", WEEK, "--out-dir", str(tmp_path / "w"), "--coin-ledger", str(FX / "coin_ledger.jsonl")],
                   out=out) == 0
    wf = tmp_path / "w" / f"{WEEK}.json"
    weekly = json.loads(wf.read_text(encoding="utf-8"))
    c = weekly["tracks"]["crypto_trader"]
    assert c["status"] == "ok" and c["fees_paid_usd"] == 22.85
    retro = {"week": WEEK, "went_well": ["The crypto trader paid 22.85 dollars in fees."], "did_not": [],
             "suggestions": []}
    code, text, out_dir = build(tmp_path, wf, retro)
    assert code == 0, text
    html = (out_dir / f"weekly-{WEEK}.html").read_text(encoding="utf-8")
    assert '"fees_paid_usd": 22.85' in html or '"fees_paid_usd":22.85' in html
    assert 'tile("Fees paid", t.fees_paid_usd' in TEMPLATE.read_text(encoding="utf-8")


def test_the_options_trader_figures_reach_the_page_and_the_page_says_all_four_are_counted(tmp_path):
    """Plan 38, the options chunk: the page has a view for the options track (its profit and loss after fees, spreads
    opened and closed, the open units at their last mark, the latches), and a retro may quote a figure from its block."""
    out = io.StringIO()
    assert wr.main(["--week", WEEK, "--out-dir", str(tmp_path / "w"),
                    "--options-ledger", str(FX / "options_ledger.jsonl")], out=out) == 0
    wf = tmp_path / "w" / f"{WEEK}.json"
    o = json.loads(wf.read_text(encoding="utf-8"))["tracks"]["options_trader"]
    assert o["status"] == "ok" and o["pot"]["pnl_usd"] == 158.05
    retro = {"week": WEEK, "went_well": ["The options pot made 158.05 dollars after fees on paper."], "did_not": [],
             "suggestions": []}
    code, text, out_dir = build(tmp_path, wf, retro)
    assert code == 0, text
    html = (out_dir / f"weekly-{WEEK}.html").read_text(encoding="utf-8")
    assert '"pnl_usd": 158.05' in html or '"pnl_usd":158.05' in html
    t = TEMPLATE.read_text(encoding="utf-8")
    assert "function optionsView(" in t and 'id="tab-options_trader"' in t and "all four counted" in t
    assert "all three" not in t
    body = t.split("function optionsView(")[1].split("function buyHoldView(")[0]
    for what in ("Spreads opened", "Spreads closed", "Open units at their last mark", "Latches", "after fees"):
        assert what in body
    # a refused retro still holds for the new block: a number the file does not hold is refused
    bad = dict(retro, went_well=["The options pot made 999.5 dollars."])
    assert build(tmp_path, wf, bad, "bad")[0] == 2


# ---- plan 40, chunk 40.9 (A13, A14): the agent, decisions, trades and what-changed blocks on the page ----------------------

def test_A13_the_page_draws_the_four_blocks_the_hypothetical_label_and_the_count_under_an_average(tmp_path, weekly_file):
    html = (ROOT / "docs" / "dashboard" / "weekly-template.html").read_text(encoding="utf-8")
    for fn in ("agentView", "decisionsView", "tradesView", "changedView", "analyticsView"):
        assert f"function {fn}(" in html
    assert "hypothetical" in html and "Not recorded" in html and "n = " in html
    assert "small_sample" in html and "prefers-reduced-motion" in html
    code, text, out_dir = build(tmp_path, weekly_file, good_retro())
    assert code == 0, text
    page = (out_dir / f"weekly-{WEEK}.html").read_text(encoding="utf-8")
    assert '"analytics"' in page and '"small_sample"' in page
    assert not re.search(r"""(?:src|href)\s*=\s*["']https?:|url\(\s*["']?https?:|@import|fetch\(|XMLHttpRequest""", page)


def test_A13_a_retro_may_use_a_figure_of_the_new_blocks_and_not_one_they_lack(tmp_path, weekly_file):
    w = json.loads(weekly_file.read_text(encoding="utf-8"))
    w["tracks"]["stock_daytrader"]["analytics"]["agent"] = {"calls": {"count": 777}, "trace": None, "why": {}}
    weekly_file.write_text(json.dumps(w), encoding="utf-8")
    r = good_retro()
    r["went_well"] = ["The agent made 777 script calls."]
    assert build(tmp_path, weekly_file, r)[0] == 0
    r["went_well"] = ["The agent made 778 script calls."]
    code, text, _ = build(tmp_path, weekly_file, r, name="out2")
    assert code == 2 and "778" in text
