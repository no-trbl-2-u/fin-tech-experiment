"""Which environment names hold the Alpaca paper keys, and a small .env reader for local runs.

resolve(env) -> (key_id, secret), or (None, None) when no pair is whole.
read_env_file(path) -> {name: value} for the four key names only.
with_env_file(env, path) -> env, or a copy with the file's pair laid in when env has no pair.

Rules:
- Two pairs of names are read, in this order: APCA_API_KEY_ID + APCA_API_SECRET_KEY (what the
  GitHub workflows set), then ALPACA_API_KEY + ALPACA_API_SECRET (the names in the owner's .env
  and in the repository secrets). A pair counts only when both of its names are set and not
  blank. One name from each pair is never joined into a pair.
- read_env_file keeps the four names above and drops every other line of the file unread into
  the result: the file holds unrelated secrets. ALPACA_API_BASE_URL is dropped too. No code here
  or in the callers chooses an endpoint from the environment or from the file; the paper
  endpoint is fixed in engine/alpaca_adapter.py.
- The real environment always wins: with_env_file reads the file only when the environment has
  no whole pair, and a half pair in the environment is never completed from the file.
- Values are never logged, printed, written to a file or put in an exception. A missing or
  unreadable file is the same as an empty one. os.environ is never changed.
- Standard library only.
"""
PAIRS = (("APCA_API_KEY_ID", "APCA_API_SECRET_KEY"), ("ALPACA_API_KEY", "ALPACA_API_SECRET"))
NAMES = tuple(name for pair in PAIRS for name in pair)
MISSING = (PAIRS[0][0] + " and " + PAIRS[0][1] + ", or " + PAIRS[1][0] + " and " + PAIRS[1][1]
           + ", must be set in the environment (both names of one pair)")


def _set(value):
    return isinstance(value, str) and value.strip() != ""


def resolve(env):
    """The first whole pair in `env` as (key_id, secret); (None, None) when there is none."""
    for key_name, secret_name in PAIRS:
        key, secret = env.get(key_name), env.get(secret_name)
        if _set(key) and _set(secret):
            return key, secret
    return None, None


def _value(raw):
    raw = raw.strip()
    if raw[:1] in ("\"", "'"):                       # a quoted value, alone or then a trailing comment
        end = raw.find(raw[0], 1)
        rest = raw[end + 1:]
        if end > 0 and (not rest.strip() or (rest[:1] in (" ", "\t") and rest.lstrip(" \t").startswith("#"))):
            return raw[1:end]
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    for mark in (" #", "\t#"):                       # an unquoted value ends at a trailing comment
        if mark in raw:
            raw = raw.split(mark, 1)[0].rstrip()
    return raw


def read_env_file(path):
    """The four key names found in a KEY=VALUE file. Every other name in the file is ignored."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return {}
    found = {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export ") or line.startswith("export\t"):
            line = line[7:].lstrip()
        name, raw = line.split("=", 1)
        name = name.strip()
        if name in NAMES:
            found[name] = _value(raw)
    return found


def with_env_file(env, path):
    """`env` itself when it holds a whole pair. Otherwise a copy of it with the file's first whole
    pair laid in (the file's two names replace a half-set pair of the same names), or `env` when
    the file has no whole pair either."""
    if resolve(env) != (None, None):
        return env
    from_file = read_env_file(path)
    for pair in PAIRS:
        if all(_set(from_file.get(name)) for name in pair):
            merged = dict(env)
            merged.update({name: from_file[name] for name in pair})
            return merged
    return env
