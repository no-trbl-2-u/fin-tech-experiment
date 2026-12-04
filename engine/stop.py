"""STOP-flag check (building block; the owner has not chosen the kill-switch design).

is_stopped(path) is True when the flag file exists. Fails closed: the answer is
False only when the flag is absent AND its parent directory exists and is a
directory (a bare filename's parent is the current directory). Anything else
(permission error, bad path, parent missing or not a directory, any other error)
is True. The parent is checked explicitly because a flag path whose parent is a
regular file raises NotADirectoryError on Linux but FileNotFoundError on Windows.
Read by AlpacaPaperBroker.submit and scripts/daily_paper_run.py.
"""
import os
import stat


def is_stopped(path):
    try:
        p = os.fspath(path)
        try:
            os.stat(p)
            return True
        except FileNotFoundError:
            parent = os.path.dirname(p) or os.curdir
            return not stat.S_ISDIR(os.stat(parent).st_mode)
    except Exception:
        return True
