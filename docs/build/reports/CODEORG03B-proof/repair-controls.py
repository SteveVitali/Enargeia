# ruff: noqa: E501  (the patch texts are exact source lines)
"""Removal controls for the CODEORG03B repair round (ADR-078), run on a scratch copy of the tree.

Usage: python repair-controls.py <scratch copy of the checkout> <python> > repair-controls.json

The same procedure as ``controls.py``: for each control the copy's file is patched (one exact,
unique replacement), the listed tests run from inside the copy (so the copy is first on
``sys.path``; the import identity of ``engine`` and ``tests.support.codec_guard`` is recorded),
the outcome is compared with the expected one, and the file is restored. The intact copy must
pass every listed test first. A removed work budget makes the scans run for minutes, so a run
is limited to 600 s and a timeout counts as a failure. Exit 1 when any outcome differs.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT, PYTHON = Path(sys.argv[1]).resolve(), sys.argv[2]
GUARD = "tests/support/codec_guard.py"
SOLE_FILE = "tests/architecture/test_codec_sole_owner.py"
SOLE = f"{SOLE_FILE}::test_a_seeded_pointer_or_loader_copy_is_reported"
ALLOWED = f"{SOLE_FILE}::test_codec_consumers_and_unrelated_hashing_are_allowed"
BUDGET = f"{SOLE_FILE}::test_a_fold_beyond_its_work_budget_fails_closed_and_fast"
FAST = f"{SOLE_FILE}::test_a_wide_fold_with_results_stays_fast_and_exact"
DEEP = f"{SOLE_FILE}::test_a_fold_too_deep_to_evaluate_fails_closed"


def seed(*ids: str) -> list[str]:
    return [f"{SOLE}[{i}]" for i in ids]


# (id, file, old text, new text, tests, expected outcome)
CONTROLS = [
    (
        "budget: the charge never raises",
        GUARD,
        "        if self._work > _FOLD_BUDGET:\n            raise FoldBudgetExceeded(",
        "        if False:\n            raise FoldBudgetExceeded(",
        [f"{BUDGET}[a method over every combination of its arguments]"],
        "fail",
    ),
    (
        "fail closed: sole_owner_violations passes a module over budget",
        GUARD,
        "        return _sole_owner_violations(text)\n    except FoldBudgetExceeded:\n        return [FOLD_BUDGET_HIT]\n",
        "        return _sole_owner_violations(text)\n    except FoldBudgetExceeded:\n        return []\n",
        [f"{BUDGET}[a method over every combination of its arguments]"],
        "fail",
    ),
    (
        "fail closed: codec_violations passes a module over budget",
        GUARD,
        "        return _codec_violations(text, path)\n    except FoldBudgetExceeded:\n        return [FOLD_BUDGET_HIT]\n",
        "        return _codec_violations(text, path)\n    except FoldBudgetExceeded:\n        return []\n",
        [f"{BUDGET}[a method over every combination of its arguments]"],
        "fail",
    ),
    (
        "lazy method fold: no stop at the 64th result",
        GUARD,
        "                if len(results) >= _MAX_CANDIDATES:\n                    return results[:_MAX_CANDIDATES]\n        return results[:_MAX_CANDIDATES] or [_UNKNOWN]\n",
        "        return results[:_MAX_CANDIDATES] or [_UNKNOWN]\n",
        [f"{FAST}[a chain of replaces with results]"],
        "fail",
    ),
    (
        "replace sized before it is built",
        GUARD,
        '                elif method != "replace" or _replaced_length(owner, *combination) <= (\n',
        "                elif True or (\n",
        [f"{FAST}[a replace that would grow every binding]"],
        "fail",
    ),
    (
        "too deep: a RecursionError swallowed as a pass",
        GUARD,
        "        return _sole_owner_violations(text)\n    except FoldBudgetExceeded:\n",
        "        return _sole_owner_violations(text)\n    except RecursionError:\n        return []\n    except FoldBudgetExceeded:\n",
        [DEEP],
        "fail",
    ),
    (
        "fold: augmented assignment",
        GUARD,
        "                if isinstance(node, ast.AugAssign) and name in current:\n",
        "                if False:\n",
        seed("escape built by an augmented assignment", "escape through an augmented code point"),
        "fail",
    ),
    (
        "fold: integer |",
        GUARD,
        "        return a | b\n",
        "        return None\n",
        seed("escape spelled with chr bitwise or"),
        "fail",
    ),
    (
        "fold: integer &",
        GUARD,
        "        return a & b\n",
        "        return None\n",
        seed("escape spelled with chr bitwise and"),
        "fail",
    ),
    (
        "fold: integer ^",
        GUARD,
        "        return a ^ b\n",
        "        return None\n",
        seed("escape spelled with chr bitwise xor"),
        "fail",
    ),
    (
        "fold: integer <<",
        GUARD,
        "        return a << b\n",
        "        return None\n",
        seed("escape spelled with chr left shift"),
        "fail",
    ),
    (
        "fold: integer >>",
        GUARD,
        "        return a >> b\n",
        "        return None\n",
        seed("escape spelled with chr right shift"),
        "fail",
    ),
    (
        "fold: integer **",
        GUARD,
        "    return int(a**b)\n",
        "    return None\n",
        seed("escape spelled with chr power"),
        "fail",
    ),
    (
        "fold: the bitwise operators at all",
        GUARD,
        "        elif isinstance(node, ast.BinOp) and isinstance(node.op, _BIT_OPERATORS):\n",
        "        elif False:\n",
        seed("escape spelled with chr bitwise or", "escape spelled with chr power"),
        "fail",
    ),
    (
        "fold: a container item at all",
        GUARD,
        "        items = self._container_items(node, seen)\n",
        "        items = None\n",
        seed("escape through a constant tuple item", "escape through a constant dict item"),
        "fail",
    ),
    (
        "fold: a tuple or list item",
        GUARD,
        "        for elements in sequences:\n            for i in indexes:\n",
        "        for elements in []:\n            for i in indexes:\n",
        seed(
            "escape through a constant tuple item",
            "escape through an item of a name bound to a list",
        ),
        "fail",
    ),
    (
        "fold: a dict item",
        GUARD,
        "        for mapping in mappings:\n",
        "        for mapping in []:\n",
        seed("escape through a constant dict item"),
        "fail",
    ),
    (
        "fold: an integer dict key",
        GUARD,
        "        keys |= set(indexes)\n",
        "",
        seed("escape through an integer dict key"),
        "fail",
    ),
    (
        "exact dict keys: a string key never matches an integer index",
        GUARD,
        "                    and type(key.value) in {str, int}\n                    and key.value in keys\n",
        "                    and str(key.value) in {str(k) for k in keys}\n",
        [ALLOWED],
        "fail",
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
            timeout=600,
        )
    except subprocess.TimeoutExpired:
        return "fail", "timed out after 600 s"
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
