"""Guard for the footgun `crlf-broker-py` (plan 99.2, A2).

engine/broker.py has CRLF line endings. A Python read and write in text mode turns every line into LF, which
makes the diff the whole file. This test fails when the file is no longer pure CRLF (all LF, or mixed), and when
any tracked .py file mixes the two endings (the half-rewritten state). Made-up bytes prove the check can fail.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRLF_PINNED = ["engine/broker.py"]


def endings(data: bytes):
    """(lines ending CRLF, lines ending bare LF)."""
    crlf = data.count(b"\r\n")
    return crlf, data.count(b"\n") - crlf


def is_pure_crlf(data: bytes) -> bool:
    crlf, lf = endings(data)
    return crlf > 0 and lf == 0


def is_mixed(data: bytes) -> bool:
    crlf, lf = endings(data)
    return crlf > 0 and lf > 0


def test_broker_py_is_still_all_crlf():
    for rel in CRLF_PINNED:
        data = (ROOT / rel).read_bytes()
        assert is_pure_crlf(data), (
            f"{rel} must keep CRLF line endings on every line (footgun crlf-broker-py): "
            f"edit it in newline-preserving mode (open(..., newline='')), then check git diff --stat is small")


def test_no_tracked_python_file_mixes_line_endings():
    files = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    mixed = [f for f in files if (ROOT / f).is_file() and is_mixed((ROOT / f).read_bytes())]
    assert not mixed, f"these .py files mix CRLF and LF lines: {mixed}"


def test_the_check_fails_on_a_text_mode_rewrite_and_on_a_half_rewrite(tmp_path):
    crlf = b"a = 1\r\nb = 2\r\n"
    assert is_pure_crlf(crlf)
    p = tmp_path / "broker.py"
    p.write_bytes(crlf)
    text = p.read_text(encoding="utf-8")            # text mode read turns CRLF into \n
    p.write_text(text, encoding="utf-8")            # and the write keeps LF on Linux
    assert not is_pure_crlf(p.read_bytes())         # the trap: caught
    half = crlf + b"c = 3\n"
    assert not is_pure_crlf(half) and is_mixed(half)
