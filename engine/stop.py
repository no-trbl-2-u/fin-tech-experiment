"""STOP-flag check.

The kill switch is chosen: ADR-0022 (Accepted) chose disabling the workflow in GitHub, and
CHARTER.md s4 adds this flag (default config/STOP) beside it. docs/specs/stop-flag.md has the
whole picture.

is_stopped(path) is True when the flag file exists. Fails closed: the answer is
False only when the flag is absent AND its parent directory exists and is a
directory (a bare filename's parent is the current directory). Anything else
(permission error, bad path, empty path, parent missing or not a directory, any
other error) is True. The parent is checked explicitly because a flag path whose
parent is a regular file raises NotADirectoryError on Linux but FileNotFoundError
on Windows. An empty path ("" or b"") is refused by name: its lookup fails as "not
found" and its parent would fall back to the current directory, which would read as
"not stopped" (spec 13, plan/ARCHIVE.md, chunk 13.2).

Three places read the flag: AlpacaPaperBroker.submit (every order),
scripts/daily_paper_run.py (once per run) and scripts/alerts.py (to report it).
Nothing in the repo writes it.
"""
import os
import stat


def is_stopped(path):
    try:
        p = os.fspath(path)
        if not p:               # "" or b"": no path was given, so nothing can be checked
            return True
        try:
            os.stat(p)
            return True
        except FileNotFoundError:
            parent = os.path.dirname(p) or os.curdir
            return not stat.S_ISDIR(os.stat(parent).st_mode)
    except Exception:
        return True
