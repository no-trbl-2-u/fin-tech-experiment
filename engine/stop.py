"""STOP-flag check (building block; the owner has not chosen the kill-switch design).

is_stopped(path) is True when the flag file exists. Fails closed: if the file's
existence cannot be determined (permission error, bad path, any error other than
"no such file") the answer is True. Currently read only by AlpacaPaperBroker.submit.
"""
import os


def is_stopped(path):
    try:
        os.stat(os.fspath(path))
        return True
    except FileNotFoundError:
        return False
    except Exception:
        return True
