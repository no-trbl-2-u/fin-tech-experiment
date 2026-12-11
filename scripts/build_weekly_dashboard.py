"""Build the weekly review page from the weekly file and the session's retro (plan 38, chunk 38.6, A9).

  python3 scripts/build_weekly_dashboard.py --weekly results/weekly/YYYY-Www.json --retro retro.json \\
      --out-dir DIR [--template docs/dashboard/weekly-template.html]

Writes one file, <out-dir>/weekly-YYYY-Www.html, and prints its path. The page is the fixed template with the weekly
file and the retro embedded as two JSON blobs (every `<` is written \\u003c, so no string can close the
script tag or open a comment); its JavaScript draws everything from them. Same inputs, same bytes. Nothing is written outside --out-dir.
It imports no engine module and reads no ledger or branch: it reads two files.

retro.json: {"week": "YYYY-Www", "went_well": [str], "did_not": [str],
             "suggestions": [{"kind": "profit|organisation|speed|cost", "what": str, "source": str,
                              "confidence": int 0-100, "needs": str}]}
Checked, every one a refusal (exit 2, one JSON object on stdout): the week equals the weekly file's; at most 5
suggestions; kinds from the closed list; confidence an integer 0 to 100 (not a bool); every field present; every string
non-empty (the two lists may be empty, their items may not).

The number rule (the page may carry no figure of its own). The text checked is each went_well item, each did_not item
and each suggestion's `what` and `needs`; `source` must be non-empty and is not checked. From that text:

 1. ISO dates (2026-12-07) are cut out first; each must appear inside a string of the weekly file, else refused.
 2. Identifiers are cut out: ADR-0037, and "plan 38", "spec 37", "chunk 38.6" (a word plus NN or NN.N).
 3. Every remaining number token is found with  (?<![\\d.,])(?:\\d{1,3}(?:,\\d{3})+|\\d+)(?:\\.\\d+)?  (digits glued to
    a letter count, so "W51" or "R3" is a token). Currency and percent signs, a leading minus and thousands commas are dropped;
    the sign is ignored (a loss may be written "-3.35%" or "3.35").
 4. A token is allowed if one of these holds:
      a. it equals a number held by the weekly file at the token's own precision: for each numeric leaf v (bool
         excluded) and each of v, |v| and |v| * 100 (so -0.0335 allows 3.35%), the value rounded half-up to the
         token's decimals (0 to 6) equals the token. Numeric leaves are every int or float in the file, and every
         number written inside a string of the file (a rule label saying "vol target 15%"), except under `sources`
         (hashes). Small integers are NOT allowed wholesale.
      b. it is the week or the year of the week label (2026-W50 allows 2026 and 50);
      c. it is the suggestion's own `confidence` (in that suggestion's `what` and `needs` only);
      d. it is len(went_well), len(did_not) or len(suggestions).
 Any other token refuses the retro, naming the number and the item ("did_not[1]", "suggestions[0].what").
"""
import argparse
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "docs" / "dashboard" / "weekly-template.html"
KINDS = ("profit", "organisation", "speed", "cost")
MAX_SUGGESTIONS = 5
WEEK_RE = re.compile(r"\d{4}-W\d{2}")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
IDENT_RE = re.compile(r"\bADR-\d+\b|\b(?:plan|spec|chunk|chunks)\s+\d+(?:\.\d+)?\b", re.I)
NUM_RE = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
SLOT_RE = re.compile(r"__(?:WEEKLY_JSON|RETRO_JSON|WEEK)__")


class Refused(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused(f"usage: {message}")


def _parser():
    ap = _Parser(prog="build_weekly_dashboard.py", description=__doc__.split("\n")[0])
    ap.add_argument("--weekly", required=True, help="results/weekly/YYYY-Www.json")
    ap.add_argument("--retro", required=True, help="the session's retro.json")
    ap.add_argument("--out-dir", required=True, help="where weekly-YYYY-Www.html is written")
    ap.add_argument("--template", default=str(TEMPLATE))
    return ap


def _load(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Refused(f"{what} {path} cannot be read: {e}")


# ---- the retro's shape ---------------------------------------------------------------------------------------------

def _need_str(v, where):
    if not isinstance(v, str) or not v.strip():
        raise Refused(f"retro: {where} must be a non-empty string")


def validate_retro(retro, week):
    if not isinstance(retro, dict):
        raise Refused("retro: the file must hold one JSON object")
    for k in ("week", "went_well", "did_not", "suggestions"):
        if k not in retro:
            raise Refused(f"retro: field {k} is missing")
    if retro["week"] != week:
        raise Refused(f"retro: week {retro['week']!r} is not the weekly file's week {week!r}")
    for k in ("went_well", "did_not"):
        if not isinstance(retro[k], list):
            raise Refused(f"retro: {k} must be a list")
        for i, s in enumerate(retro[k]):
            _need_str(s, f"{k}[{i}]")
    sug = retro["suggestions"]
    if not isinstance(sug, list):
        raise Refused("retro: suggestions must be a list")
    if len(sug) > MAX_SUGGESTIONS:
        raise Refused(f"retro: {len(sug)} suggestions; at most {MAX_SUGGESTIONS}")
    for i, s in enumerate(sug):
        if not isinstance(s, dict):
            raise Refused(f"retro: suggestions[{i}] must be an object")
        for k in ("kind", "what", "source", "confidence", "needs"):
            if k not in s:
                raise Refused(f"retro: suggestions[{i}].{k} is missing")
        if s["kind"] not in KINDS:
            raise Refused(f"retro: suggestions[{i}].kind {s['kind']!r} is not one of {', '.join(KINDS)}")
        c = s["confidence"]
        if isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= 100:
            raise Refused(f"retro: suggestions[{i}].confidence must be an integer 0 to 100")
        for k in ("what", "source", "needs"):
            _need_str(s[k], f"suggestions[{i}].{k}")


# ---- the number rule -----------------------------------------------------------------------------------------------

def _dec(x):
    try:
        return Decimal(repr(x)) if isinstance(x, float) else Decimal(x)
    except (InvalidOperation, ValueError):
        return None


def _walk(node, nums, strings, in_sources=False):
    if isinstance(node, bool) or node is None:
        return
    if isinstance(node, (int, float)):
        d = _dec(node)
        if d is not None and d.is_finite():
            nums.append(abs(d))
    elif isinstance(node, str):
        strings.append(node)
        if not in_sources:
            for t in NUM_RE.findall(DATE_RE.sub(" ", node)):
                nums.append(Decimal(t.replace(",", "")))
    elif isinstance(node, list):
        for x in node:
            _walk(x, nums, strings, in_sources)
    elif isinstance(node, dict):
        for k, v in node.items():
            _walk(v, nums, strings, in_sources or k == "sources")


def allowed_numbers(weekly):
    """(numbers, strings): the absolute numeric values the weekly file holds, and all its strings (for dates)."""
    nums, strings = [], []
    _walk(weekly, nums, strings)
    cands = set()
    for n in nums:
        cands.add(n)
        cands.add(n * 100)
    return cands, strings


def _matches(token, cands):
    d = Decimal(token)
    places = -d.as_tuple().exponent if d.as_tuple().exponent < 0 else 0
    if places > 6:
        return False
    q = Decimal(1).scaleb(-places)
    return any(c.quantize(q, rounding=ROUND_HALF_UP) == d for c in cands)


def foreign_numbers(text, cands, strings, extra):
    """Number tokens of `text` the weekly file does not hold; each as the token text. `extra` is a set of Decimals."""
    bad = []
    for dt in DATE_RE.findall(text):
        if not any(dt in s for s in strings):
            bad.append(dt)
    rest = IDENT_RE.sub(" ", DATE_RE.sub(" ", text))
    for t in NUM_RE.findall(rest):
        clean = t.replace(",", "")
        try:
            d = Decimal(clean)
        except InvalidOperation:
            bad.append(t)
            continue
        if d in extra or _matches(clean, cands):
            continue
        bad.append(t)
    return bad


def check_numbers(retro, weekly):
    cands, strings = allowed_numbers(weekly)
    m = re.fullmatch(r"(\d{4})-W(\d{2})", weekly["week"])
    base = {Decimal(m.group(1)), Decimal(m.group(2)), Decimal(int(m.group(2)))}
    base |= {Decimal(len(retro["went_well"])), Decimal(len(retro["did_not"])), Decimal(len(retro["suggestions"]))}
    items = [(f"went_well[{i}]", s, base) for i, s in enumerate(retro["went_well"])]
    items += [(f"did_not[{i}]", s, base) for i, s in enumerate(retro["did_not"])]
    for i, s in enumerate(retro["suggestions"]):
        own = base | {Decimal(s["confidence"])}
        items += [(f"suggestions[{i}].what", s["what"], own), (f"suggestions[{i}].needs", s["needs"], own)]
    for name, text, extra in items:
        bad = foreign_numbers(text, cands, strings, extra)
        if bad:
            raise Refused(f"retro refused: the number {bad[0]} in {name} is not a figure in the weekly file "
                          f"({text!r})")


# ---- the page ------------------------------------------------------------------------------------------------------

def embed(obj):
    """JSON safe inside a script element: ASCII only, every `<` as \\u003c. JSON.parse reads it back unchanged."""
    s = json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return s.replace("<", "\\u003c")


def build(weekly, retro, template_text):
    fill = {"__WEEKLY_JSON__": embed(weekly), "__RETRO_JSON__": embed(retro), "__WEEK__": weekly["week"]}
    return SLOT_RE.sub(lambda m: fill[m.group(0)], template_text)


def run(args):
    weekly = _load(args.weekly, "weekly file")
    retro = _load(args.retro, "retro file")
    if not isinstance(weekly, dict) or not WEEK_RE.fullmatch(str(weekly.get("week", ""))):
        raise Refused("weekly file: no valid `week` (YYYY-Www)")
    validate_retro(retro, weekly["week"])
    check_numbers(retro, weekly)
    try:
        tpl = Path(args.template).read_text(encoding="utf-8")
    except OSError as e:
        raise Refused(f"template {args.template} cannot be read: {e}")
    html = build(weekly, retro, tpl)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"weekly-{weekly['week']}.html"
    path.write_bytes(html.encode("utf-8"))
    return path


def main(argv=None, out=sys.stdout):
    try:
        path = run(_parser().parse_args(argv))
    except Refused as e:
        out.write(json.dumps({"ok": False, "error": str(e)}) + "\n")
        return 2
    except SystemExit as e:                                  # --help
        return int(e.code or 0)
    out.write(str(path) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
