"""The stamp of a checkout: what ran (plan spec 40, chunk 40.1, A2).

stamp(skill_path, config_path, model, task, started_utc, ended_utc, root=None) -> dict

The dict has the fields of engine.analytics_shapes.STAMP:
  commit        `git rev-parse HEAD` of the checkout, or "unknown" (engine.provenance.engine_commit).
  skill_sha256  sha256 of the skill file's bytes, or "unknown" if it cannot be read.
  config_sha256 sha256 of the track's config file's bytes, or "unknown" if it cannot be read.
  model, task, started_utc, ended_utc   given by the caller, passed through as they are (the model id the session
                reports, the scheduled task's name, the session's start and end).

It reads and hashes and writes nothing but its return value. The same checkout and the same arguments give the same
stamp. It never raises for a missing file: a stamp is a record, and a missing record never stops a session. A relative
path is read against `root` (default: the repository root).
"""
from pathlib import Path

from engine import provenance
from engine.analytics_shapes import validate

ROOT = Path(__file__).resolve().parent.parent
UNKNOWN = provenance.UNKNOWN


def file_sha256(path, root=None):
    """sha256 hex of the file's bytes, or "unknown" when it cannot be read."""
    p = Path(path)
    if not p.is_absolute():
        p = Path(root or ROOT) / p
    try:
        return provenance.sha256_file(p)
    except OSError:
        return UNKNOWN


def stamp(skill_path, config_path, model, task, started_utc=None, ended_utc=None, root=None):
    record = {
        "commit": provenance.engine_commit(),
        "skill_sha256": file_sha256(skill_path, root),
        "config_sha256": file_sha256(config_path, root),
        "model": model or UNKNOWN,
        "task": task or UNKNOWN,
        "started_utc": started_utc,
        "ended_utc": ended_utc,
    }
    return validate("stamp", record)
