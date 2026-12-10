"""Guard for footgun test-file-global-names-shadow: a module-level name bound twice in one test file.

A constant added at the end of tests/test_governor.py (`OPT`) replaced the one an earlier test reads at call
time and broke it, and the same goes for a helper or a test function defined twice (the first never runs).
This lint parses every file under tests/ and fails on a name bound twice at module level by an assignment,
a def, a class or an import followed by an assignment. A new test's constants take a prefix (`MU_OPT`).
No network, no imports of the files it reads."""
import ast
from collections import defaultdict
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def _targets(node):
    out = []
    for t in ast.walk(node):
        if isinstance(t, ast.Name) and isinstance(t.ctx, ast.Store):
            out.append(t.id)
    return out


def rebound_names(source):
    """{name: [line, ...]} of module-level names bound by more than one statement of `source`."""
    seen = defaultdict(list)
    for node in ast.parse(source).body:
        names = []
        if isinstance(node, ast.Assign):
            for t in node.targets:
                names += _targets(t)
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            names += _targets(node.target)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names += [(a.asname or a.name).split(".")[0] for a in node.names if a.name != "*"]
        for n in names:
            seen[n].append(node.lineno)
    out = {}
    for n, lines in seen.items():
        if len(lines) > 1:
            out[n] = lines
    return out


def _repeats_that_shadow(source):
    """Repeated imports of one name are harmless; any other repeat shadows an earlier binding."""
    tree = ast.parse(source)
    imports = defaultdict(int)
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                imports[(a.asname or a.name).split(".")[0]] += 1
    bad = {}
    for n, lines in rebound_names(source).items():
        non_import = len(lines) - imports.get(n, 0)
        if non_import >= 1 and len(lines) > 1:
            bad[n] = lines
    return bad


def test_no_test_file_binds_a_module_level_name_twice():
    found = []
    for p in sorted(TESTS.rglob("*.py")):
        for name, lines in _repeats_that_shadow(p.read_text(encoding="utf-8")).items():
            found.append(f"{p.relative_to(TESTS.parent)}: `{name}` bound at lines {lines}")
    assert not found, "a later module-level name replaces the earlier one; prefix the new one (MU_OPT):\n" + "\n".join(found)


def test_the_lint_flags_a_constant_added_at_the_end_of_a_file():
    src = 'OPT = "a"\n\n\ndef test_reads_opt():\n    assert OPT == "a"\n\n\nOPT = "b"\n'
    assert _repeats_that_shadow(src) == {"OPT": [1, 8]}


def test_the_lint_flags_a_test_function_defined_twice():
    src = "def test_x():\n    pass\n\n\ndef test_x():\n    pass\n"
    assert _repeats_that_shadow(src) == {"test_x": [1, 5]}


def test_the_lint_flags_an_assignment_over_an_import_or_a_class():
    assert _repeats_that_shadow("import json\njson = 1\n") == {"json": [1, 2]}
    assert _repeats_that_shadow("class A:\n    pass\n\n\nA = 3\n") == {"A": [1, 5]}


def test_the_lint_passes_a_prefixed_name_and_a_repeated_import():
    assert _repeats_that_shadow('OPT = "a"\nMU_OPT = "b"\n') == {}
    assert _repeats_that_shadow("import json\nimport json\n") == {}
    assert _repeats_that_shadow("OPT, OTHER = 1, 2\nMU_OPT = 3\n") == {}


def test_the_lint_reads_tuple_targets_and_annotated_names():
    assert _repeats_that_shadow("A, B = 1, 2\nB = 3\n") == {"B": [1, 2]}
    assert _repeats_that_shadow("X: int = 1\nX = 2\n") == {"X": [1, 2]}
