# ruff: noqa: E501, RUF005  (the patch texts are exact source lines; the lists read as written)
"""Removal and seeded-defect controls for CODEORG03B, run on a scratch copy of the tree.

Usage: python controls.py <scratch copy of the checkout> <python> > controls.json

For each control the copy's file is patched (one exact, unique replacement), the listed tests
run from inside the copy (so the copy is first on ``sys.path``; the import identity of
``engine`` and ``tests.support.codec_guard`` is recorded), the outcome is compared with the
expected one, and the file is restored. The intact copy must pass every listed test first. Exit 1
when any outcome differs.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT, PYTHON = Path(sys.argv[1]).resolve(), sys.argv[2]
GUARD = "tests/support/codec_guard.py"
SOLE_FILE = "tests/architecture/test_codec_sole_owner.py"
SOLE = (
    "tests/architecture/test_codec_sole_owner.py::test_a_seeded_pointer_or_loader_copy_is_reported"
)
SHAPES = (
    "tests/engine/codec/test_codec_guard_shapes.py::"
    "test_the_guard_flags_a_second_codec_or_digest_serializer"
)
ALLOW = "tests/engine/codec/test_digest_allowlist.py::"
BOUNDS = "tests/engine/codec/test_canonical_json_bounds.py::test_the_codec_maps_no_recursion_error"
LIBRARY = "tests/architecture/test_library_entry_points.py::test_the_codec_package_is_library_only"


def seed(*ids: str) -> list[str]:
    return [f"{SOLE}[{i}]" for i in ids]


# (id, file, old text, new text, tests, expected outcome)
CONTROLS = [
    (
        "fold: repeat",
        GUARD,
        "            return self._fold_repeat(node, seen)\n",
        "            return None\n",
        seed("escape repeated"),
        "fail",
    ),
    (
        "fold: subscript",
        GUARD,
        "            return self._fold_subscript(node, seen)\n",
        "            return None\n",
        seed("escape reversed by a slice", "escape through a negative index")
        + [f"{SHAPES}[codec name reversed by a slice]"],
        "fail",
    ),
    (
        "fold: str of text",
        GUARD,
        "                    return self.fold(node.args[0], seen)\n",
        "                    return None\n",
        seed("escape through str of text"),
        "fail",
    ),
    (
        "fold: bytes of an integer list",
        GUARD,
        "            return self._fold_byte_list(node.args[0], seen)\n",
        "            return None\n",
        seed("escape decoded from a byte list")
        + [f"{SHAPES}[codec name decoded from a byte list]"],
        "fail",
    ),
    (
        "fold: getattr of a method",
        GUARD,
        "            return self._fold_method(owner, names[0], node.args, node.keywords, seen)\n",
        "            return None\n",
        seed("escape through getattr of a method"),
        "fail",
    ),
    (
        "fold: str methods",
        GUARD,
        "                return self._fold_method(owner, node.func.attr, node.args, node.keywords, seen)\n",
        "                return [_UNKNOWN]\n",
        seed("escape through a str method", "escape through replace")
        + [f"{SHAPES}[domain prefix lowercased]"],
        "fail",
    ),
    (
        "fold: join over map(chr, ...)",
        GUARD,
        "                if mapped is not None:\n",
        "                if False:\n",
        seed("escape joined from mapped code points"),
        "fail",
    ),
    (
        "fold: unary sign",
        GUARD,
        "        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub | ast.UAdd):\n",
        "        elif False:\n",
        seed("escape through a negative index"),
        "fail",
    ),
    (
        "fold: integer +",
        GUARD,
        "                        found.append(a + b)\n",
        "                        pass\n",
        seed("escape spelled with chr arithmetic", "escape spelled with ord"),
        "fail",
    ),
    (
        "fold: integer -",
        GUARD,
        "                        found.append(a - b)\n",
        "                        pass\n",
        seed("escape spelled with chr subtraction"),
        "fail",
    ),
    (
        "fold: integer *",
        GUARD,
        "                        found.append(a * b)\n",
        "                        pass\n",
        seed("escape spelled with chr multiplication"),
        "fail",
    ),
    (
        "fold: integer // and %",
        GUARD,
        "                        found.append(a // b if isinstance(node.op, ast.FloorDiv) else a % b)\n",
        "                        pass\n",
        seed("escape spelled with chr floor division", "escape spelled with chr modulo"),
        "fail",
    ),
    (
        "fold: ord",
        GUARD,
        "                found = [ord(text) for text in texts if len(text) == 1 and text != _UNKNOWN]\n",
        "                found = []\n",
        seed("escape spelled with ord"),
        "fail",
    ),
    (
        "fold: int of text",
        GUARD,
        "                    if text.isascii() and text.isdigit() and len(text) <= 19\n",
        "                    if False\n",
        seed("escape spelled with int of text"),
        "fail",
    ),
    (
        "parse: json.decoder module",
        GUARD,
        '_JSON_PARSE_MODULES = frozenset({"json", "json.decoder"})\n',
        '_JSON_PARSE_MODULES = frozenset({"json"})\n',
        seed("pinned loader on a json.decoder import"),
        "fail",
    ),
    (
        "parse: star import",
        GUARD,
        '                if alias.name == "*" and (module in _JSON_PARSE_MODULES or in_codec(module)):\n',
        "                if False:\n",
        seed("pinned loader on a star import"),
        "fail",
    ),
    (
        "parse: from json import decoder",
        GUARD,
        '                elif module == "json" and alias.name == "decoder":\n',
        "                elif False:\n",
        seed("pinned loader on the decoder module from json"),
        "fail",
    ),
    (
        "parse: json.decoder attribute",
        GUARD,
        '        if isinstance(expr, ast.Attribute) and expr.attr == "decoder":\n',
        "        if False:\n",
        seed("pinned loader on json.decoder by attribute"),
        "fail",
    ),
    (
        "parse: json module through import_module or sys.modules",
        GUARD,
        "        return scan._is_json_module(expr) or scan._imported_module(expr) in _JSON_PARSE_MODULES\n",
        "        return False\n",
        seed("pinned loader through import_module", "pinned loader through sys.modules"),
        "fail",
    ),
    (
        "parse: codec through import_module",
        GUARD,
        "        return in_codec(_dotted(expr)) or in_codec(scan._imported_module(expr))\n",
        "        return in_codec(_dotted(expr))\n",
        seed("pinned loader on the codec through import_module"),
        "fail",
    ),
    (
        "parse: getattr",
        GUARD,
        "            names = set(scan._folder.fold(expr.args[1]) or [])\n",
        "            names: set[str] = set()\n",
        seed("pinned loader through getattr", "pinned loader on the codec through getattr"),
        "fail",
    ),
    (
        "parse: names bound to a parser",
        GUARD,
        "        for name, value in bindings:\n",
        "        for name, value in []:\n",
        seed("pinned loader through a name bound to the decoder module"),
        "fail",
    ),
    (
        "parse: a reference, not only a call",
        GUARD,
        "    return any(isinstance(node, ast.expr) and is_parser(node) for node in ast.walk(tree))\n",
        "    return any(isinstance(node, ast.Call) and is_parser(node.func) for node in ast.walk(tree))\n",
        seed("pinned loader passing the parser along"),
        "fail",
    ),
    (
        "fold: cache per node (linear time)",
        GUARD,
        "        if key not in self._fold_cache:\n            self._fold_cache[key] = self._fold(node, seen)\n",
        "        self._fold_cache[key] = self._fold(node, seen)\n",
        [f"{SOLE_FILE}::test_the_folder_stays_linear_and_bounded"],
        "fail",
    ),
    (
        "fold: a run-time list in map(chr, ...) is unknown",
        GUARD,
        "                    if not mapped:\n                        return [_UNKNOWN]\n",
        '                    if not mapped:\n                        return [""]\n',
        [f"{SOLE_FILE}::test_codec_consumers_and_unrelated_hashing_are_allowed"],
        "fail",
    ),
    (
        "tautology replaced: a selection that drifts from the reviewed table",
        "tests/engine/codec/test_digest_allowlist.py",
        "    return DigestScan(ast.parse(text)).hashlib_imported\n",
        '    return DigestScan(ast.parse(text)).hashlib_imported or "StorageEvidence" in text\n',
        [ALLOW + "test_the_hashing_entries_are_the_entries_with_a_reviewed_hash_site"],
        "fail",
    ),
    (
        "second reviewed site: the insertion is what fails the guard",
        "tests/engine/codec/test_digest_allowlist.py",
        "    functions[0].body.insert(len(functions[0].body) - 1, extra)\n",
        "",
        [ALLOW + "test_a_second_site_inside_a_reviewed_function_fails_the_guard"],
        "fail",
    ),
    (
        "RecursionError AST check: a handler in the codec",
        "engine/codec/canonical_json.py",
        "def _reject(code: str, detail: str) -> NoReturn:\n",
        "def _mapped() -> None:\n    try:\n        pass\n    except RecursionError:\n        pass\n\n\n"
        "def _reject(code: str, detail: str) -> NoReturn:\n",
        [BOUNDS],
        "fail",
    ),
    (
        "RecursionError AST check: a comment is not code",
        "engine/codec/canonical_json.py",
        "def _reject(code: str, detail: str) -> NoReturn:\n",
        "# A RecursionError is never caught here.\ndef _reject(code: str, detail: str) -> NoReturn:\n",
        [BOUNDS],
        "pass",
    ),
    (
        "file-access AST check: open in the codec",
        "engine/codec/literals.py",
        "from __future__ import annotations\n",
        "from __future__ import annotations\n\n\ndef _read(path: str) -> object:\n    return open(path)\n",
        [LIBRARY],
        "fail",
    ),
    (
        "file-access AST check: a string is not a call",
        "engine/codec/literals.py",
        "from __future__ import annotations\n",
        'from __future__ import annotations\n\nNOTE = "this module never calls open( or read_bytes()"\n',
        [LIBRARY],
        "pass",
    ),
]


def run(tests: list[str]) -> tuple[str, str]:
    try:
        result = subprocess.run(
            [PYTHON, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        return "fail", "timed out after 120 s"
    tail = (result.stdout.strip().splitlines() or [""])[-1]
    return ("pass" if result.returncode == 0 else "fail"), tail


identity = subprocess.run(
    [
        PYTHON,
        "-c",
        "import engine, tests.support.codec_guard as g; print(engine.__file__); print(g.__file__)",
    ],
    cwd=ROOT,
    capture_output=True,
    text=True,
    check=True,
).stdout.split()
report: dict[str, object] = {"copy": str(ROOT), "engine": identity[0], "codec_guard": identity[1]}
rows, ok = [], identity[0].startswith(str(ROOT)) and identity[1].startswith(str(ROOT))
for name, relative, old, new, tests, expected in CONTROLS:
    path = ROOT / relative
    original = path.read_text(encoding="utf-8")
    intact, intact_tail = run(tests)
    if original.count(old) != 1:
        rows.append({"control": name, "error": "patch text not found exactly once"})
        ok = False
        continue
    path.write_text(original.replace(old, new), encoding="utf-8")
    try:
        outcome, tail = run(tests)
    finally:
        path.write_text(original, encoding="utf-8")
    good = intact == "pass" and outcome == expected
    ok &= good
    rows.append(
        {
            "control": name,
            "file": relative,
            "tests": tests,
            "intact": intact,
            "seeded": outcome,
            "expected": expected,
            "ok": good,
            "seeded_tail": tail,
        }
    )
report["controls"] = rows
report["all_ok"] = ok
print(json.dumps(report, indent=1))
sys.exit(0 if ok else 1)
