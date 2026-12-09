"""The short-term tax rate for after-tax reporting, read from a file the owner writes (plan/14, ADR-0025).

load_rate(path) reads `short_term_tax_rate` from a YAML file: a number from 0 to 1 (0.3 is 30%).
It returns (rate, None), or (None, reason) when there is no rate: the file is missing, or it is
there but wrong (not YAML, not a mapping, no such key, not a number, out of range).
It never raises for a bad file, never falls back to another rate and never repeats what the file
holds in a reason. The path is always given: nothing here names a default file.
The rate is used in reports only (engine.metrics.after_tax_return). Not tax advice.
Example of the file: config/tax.example.yaml. Spec: docs/specs/sim-broker.md, "Which tax rate is used where".
"""
import math

KEY = "short_term_tax_rate"
NO_FILE = "there is no tax file"
NOT_READABLE = "the tax file cannot be read as YAML"
NOT_A_MAPPING = "the tax file is not a mapping of names to values"
NO_KEY = f"the tax file has no {KEY}"
NOT_A_NUMBER = f"{KEY} is not a number (the example file's placeholder is not one)"
OUT_OF_RANGE = f"{KEY} is not from 0 to 1 (a fraction: 30% is written 0.3)"


def load_rate(path):
    """(rate, None) or (None, reason). `rate` is a float from 0 to 1."""
    import yaml
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        return None, NO_FILE
    except (OSError, ValueError, yaml.YAMLError):
        return None, NOT_READABLE
    if not isinstance(data, dict):
        return None, NOT_A_MAPPING
    if KEY not in data:
        return None, NO_KEY
    v = data[KEY]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None, NOT_A_NUMBER
    try:
        finite = math.isfinite(v)
    except OverflowError:                       # a whole number too big for a float
        return None, NOT_READABLE
    if not finite or not 0 <= v <= 1:
        return None, OUT_OF_RANGE
    return float(v), None
