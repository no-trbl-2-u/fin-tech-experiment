"""What a result file was made from (plan spec 18, chunk 18.9, acceptance A9).

pins(csv_paths, limits_path) -> {"engine_commit", "engine_dirty", "limits_version", "data_sha256"}
- engine_commit: `git rev-parse HEAD` of the checkout this engine runs from, or "unknown" (no git, not a checkout).
- engine_dirty: True when `git status --porcelain` lists a change under engine/ or scripts/ (the code that ran
  is then not exactly the commit); None when unknown.
- limits_version: "sha256:<hex>" of the limits file's bytes (config/limits.yaml has no version field).
- data_sha256: {path as given: sha256 hex of the file's bytes} for every CSV the run read.
Fields are added to result files, never renamed. Nothing here reads a price.
"""
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNKNOWN = "unknown"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git(*args):
    try:
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def engine_commit():
    out = _git("rev-parse", "HEAD")
    return out.strip() if out and out.strip() else UNKNOWN


def engine_dirty():
    out = _git("status", "--porcelain", "--", "engine", "scripts")
    return None if out is None else bool(out.strip())


def pins(csv_paths, limits_path):
    seen = []
    for p in csv_paths:
        if str(p) not in seen:
            seen.append(str(p))
    return {"engine_commit": engine_commit(), "engine_dirty": engine_dirty(),
            "limits_version": "sha256:" + sha256_file(limits_path),
            "data_sha256": {p: sha256_file(p) for p in seen}}
