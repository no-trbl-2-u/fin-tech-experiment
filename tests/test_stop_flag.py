"""The stop flag fails closed on every kind of thing at its path (chunk 24.20, A39, A62; docs/specs/stop-flag.md).

Made-up files in tmp_path only. Symlink cases skip where the OS cannot make a symlink.
"""
import os

import pytest

from engine.stop import is_stopped


def _link(target, link):
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("this OS cannot make a symlink here")


def test_a_broken_symlink_at_the_flag_path_reads_as_stopped(tmp_path):          # A39
    flag = tmp_path / "STOP"
    _link(tmp_path / "nowhere", flag)
    assert not flag.exists() and os.path.lexists(flag)
    assert is_stopped(flag) is True
    assert is_stopped(os.fspath(flag)) is True


def test_a_symlink_loop_reads_as_stopped(tmp_path):                             # A62 pin
    a, b = tmp_path / "a", tmp_path / "STOP"
    _link(b, a)
    _link(a, b)
    assert is_stopped(b) is True


def test_a_symlink_to_a_folder_reads_as_stopped(tmp_path):                      # A62 pin
    (tmp_path / "dir").mkdir()
    _link(tmp_path / "dir", tmp_path / "STOP")
    assert is_stopped(tmp_path / "STOP") is True


def test_an_absent_flag_in_a_real_folder_reads_as_not_stopped(tmp_path):        # A62 pin
    assert is_stopped(tmp_path / "STOP") is False


def test_a_working_symlink_to_a_file_and_a_plain_file_read_as_stopped(tmp_path):
    (tmp_path / "real").write_text("", encoding="utf-8")
    _link(tmp_path / "real", tmp_path / "STOP")
    assert is_stopped(tmp_path / "STOP") is True
    assert is_stopped(tmp_path / "real") is True
