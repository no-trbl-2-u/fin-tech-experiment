"""scripts/bil_rate_check.py on made-up files (plan 23, chunk 23.1, A1)."""
import importlib.util
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bil_rate_check", ROOT / "scripts" / "bil_rate_check.py")
brc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brc)

START, END = date(2016, 1, 4), date(2016, 1, 22)


def days():
    d, out = START, []
    while d <= END:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def write(tmp_path, bil_daily, rate_daily, bar_days=None, rate_days=None):
    bar_days = bar_days or days()
    rate_days = rate_days or days()
    px, rows = 100.0, ["date,open,high,low,close,volume"]
    for i, d in enumerate(bar_days):
        if i:
            px *= 1 + bil_daily
        rows.append(f"{d},{px},{px},{px},{px},1000")
    (tmp_path / "bil.csv").write_text("\n".join(rows) + "\n")
    (tmp_path / "rf.csv").write_text("date,rf\n" + "".join(f"{d},{rate_daily}\n" for d in rate_days))
    return ["--bars", str(tmp_path / "bil.csv"), "--rates", str(tmp_path / "rf.csv"),
            "--start", str(bar_days[0]), "--end", str(bar_days[-1])]


def test_inside_tolerance(tmp_path, capsys):
    # 0.0001 a day against 0.00009 a day is about 0.25 points a year
    args = write(tmp_path, 0.0001, 0.00009)
    assert brc.main(args) == 0
    out = capsys.readouterr().out
    assert "points a year" in out and "INSIDE" in out


def test_outside_tolerance(tmp_path, capsys):
    args = write(tmp_path, 0.0003, 0.00009)
    assert brc.main(args) == 1
    assert "OUTSIDE" in capsys.readouterr().out


def test_tolerance_flag(tmp_path):
    args = write(tmp_path, 0.0003, 0.00009)
    assert brc.main(args + ["--tolerance", "10"]) == 0


def test_difference_number(tmp_path):
    args = write(tmp_path, 0.0001, 0.0001)
    res = brc.compare(tmp_path / "bil.csv", tmp_path / "rf.csv", days()[0], days()[-1])
    assert abs(res["diff_pts"]) < 1e-6
    assert brc.main(args) == 0


def test_date_mismatch(tmp_path, capsys):
    ds = days()
    args = write(tmp_path, 0.0001, 0.0001, rate_days=[d for d in ds if d != ds[5]])
    assert brc.main(args) == 2
    assert "do not line up" in capsys.readouterr().err


def test_bars_do_not_cover_window(tmp_path, capsys):
    ds = days()
    args = write(tmp_path, 0.0001, 0.0001, bar_days=ds[:-2], rate_days=ds)
    args[-1] = str(ds[-1])
    assert brc.main(args) == 2
    assert "not" in capsys.readouterr().err
