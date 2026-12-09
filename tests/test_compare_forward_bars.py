import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import compare_forward_bars as cfb  # noqa: E402


def _file(tmp_path, name, bars):
    p = tmp_path / name
    body = {"last_date": "2026-12-08"}
    if bars is not None:
        body["last_bars"] = [{"date": d, "close": c, "volume": v} for d, c, v in bars]
    p.write_text(json.dumps(body))
    return str(p)


def test_agree(tmp_path, capsys):
    a = _file(tmp_path, "a.json", [("2026-12-07", 100.0, 10), ("2026-12-08", 101.0, 20)])
    b = _file(tmp_path, "b.json", [("2026-12-08", 101.0, 20), ("2026-12-09", 102.0, 30)])
    assert cfb.main([a, b]) == 0
    assert "agree" in capsys.readouterr().out


def test_disagree_on_close_or_volume(tmp_path, capsys):
    a = _file(tmp_path, "a.json", [("2026-12-07", 100.0, 10), ("2026-12-08", 101.0, 20)])
    b = _file(tmp_path, "b.json", [("2026-12-07", 100.0, 10), ("2026-12-08", 101.0, 25)])
    assert cfb.main([a, b]) == 1
    out = capsys.readouterr().out
    assert "2026-12-08" in out and "volume" in out


def test_old_file_with_no_key_is_not_a_pass(tmp_path, capsys):
    a = _file(tmp_path, "a.json", None)
    b = _file(tmp_path, "b.json", [("2026-12-08", 101.0, 20)])
    assert cfb.main([a, b]) == 2
    assert "a.json" in capsys.readouterr().err


def test_no_shared_date_is_not_a_pass(tmp_path):
    a = _file(tmp_path, "a.json", [("2026-12-01", 1.0, 1)])
    b = _file(tmp_path, "b.json", [("2026-12-08", 1.0, 1)])
    assert cfb.main([a, b]) == 2


def test_unreadable_file(tmp_path):
    a = _file(tmp_path, "a.json", [("2026-12-08", 1.0, 1)])
    assert cfb.main([a, str(tmp_path / "missing.json")]) == 2
