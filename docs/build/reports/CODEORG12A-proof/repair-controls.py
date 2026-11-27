"""Removal receipts for the CODEORG12A repair-round controls on an isolated copy.

The copy is the repair worktree rsynced to ``<scratch>/copy`` (without .venv, node_modules,
.git); each mutant edits the copy, runs the two test modules from inside it (the copy is first
on ``sys.path``; ``engine.__file__`` is recorded) and is reverted. Writes ``controls.json``.
"""

import json
import shutil
import subprocess
from pathlib import Path

S = Path("/Users/stevenvitali/Enargeia-wt/codeorg12a-fix-scratch")
COPY = S / "copy"
PY = "/Users/stevenvitali/Enargeia-wt/codeorg12a-fix/.venv/bin/python"
DEP = "tests/architecture/test_dependency_rules.py"
COPYT = "tests/engine/workbench/test_page_copy.py"
ROUTES = "engine/workbench/routes.py"
OLD_PATTERN = (
    "from tests.support.ticket_ids import TICKET_TOKEN",
    # the former eleven-prefix pattern of test_page_copy.py (527e18f1)
    "import re\nTICKET_TOKEN = re.compile("
    'r"(?<![A-Za-z0-9])(?:ADMIN|AMEND|CODEORG|DATA|DISC|FUND|OPS|PROOF|REPAIR|SEC|SEM)\\d", '
    "re.IGNORECASE)",
)
MUTANTS = {
    "clean": [],
    "exemption-unnarrowed": [
        (DEP, "refused = framework_import_problem(found, tree)\n", "refused = None\n")
    ],
    "names-unchecked": [(DEP, "beyond = sorted(taken - exported)", "beyond: list[str] = []")],
    "importer-unchecked": [(DEP, "if found.importer not in entry.importers:", "if False:")],
    "bare-use-unchecked": [(DEP, "elif bare_uses(", "elif False and bare_uses(")],
    "bound-unchecked": [(DEP, "elif found.bound is None:", "elif False:")],
    "importer-layer-unchecked": [
        (DEP, "if layer_of(importer, tree.layers) != FRAMEWORK_IMPORTER_LAYER:", "if False:")
    ],
    "stale-importer-unchecked": [
        (DEP, "elif importer not in tree.sources or not any(", "elif False and not any(")
    ],
    "literal-all-unchecked": [(DEP, "if literal_all(source) is None:", "if False:")],
    "copy-token-disabled": [
        (COPYT, "return [match.group(0) for match in TICKET_TOKEN.finditer(text)]", "return []")
    ],
    "copy-old-eleven-prefixes": [(COPYT, *OLD_PATTERN)],
    "copy-label-seeded": [
        (
            ROUTES,
            '"catalog": "Catalog & acquisition"',
            '"catalog": "Catalog & acquisition (DISC01)"',
        )
    ],
}
TESTS = [DEP, COPYT]
results = {}
originals = {p: (COPY / p).read_text() for p in (DEP, COPYT, ROUTES)}
for name, edits in MUTANTS.items():
    for p, t in originals.items():
        (COPY / p).write_text(t)
    for p, old, new in edits:
        text = (COPY / p).read_text()
        assert text.count(old) == 1, (name, old)
        (COPY / p).write_text(text.replace(old, new))
    shutil.rmtree(COPY / ".pytest_cache", ignore_errors=True)
    ident = subprocess.run(
        [
            PY,
            "-c",
            "import engine,tests.support.ticket_ids as t;print(engine.__file__);print(t.__file__)",
        ],
        cwd=COPY,
        capture_output=True,
        text=True,
    ).stdout.split()
    r = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not pg", "-rf", *TESTS],
        cwd=COPY,
        capture_output=True,
        text=True,
    )
    failed = sorted(
        line.split(" ", 1)[1].split(" - ")[0]
        for line in r.stdout.splitlines()
        if line.startswith("FAILED ")
    )
    results[name] = {
        "exit": r.returncode,
        "engine": ident[0],
        "support": ident[1],
        "summary": r.stdout.strip().splitlines()[-1],
        "failed": failed,
    }
    print(name, r.returncode, results[name]["summary"], len(failed))
for p, t in originals.items():
    (COPY / p).write_text(t)
(S / "controls.json").write_text(json.dumps(results, indent=1))
