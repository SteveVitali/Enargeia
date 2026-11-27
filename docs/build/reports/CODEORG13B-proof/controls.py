"""Removal-sensitive controls for CODEORG13B's frontend checks, on isolated copies.

Usage (from the worktree root, Node from .node-version on PATH):
    python3 docs/build/reports/CODEORG13B-proof/controls.py <scratch-dir>

Each control copies frontend/ (src, tests, configs; node_modules linked) to a fresh directory
under <scratch-dir>, applies one seeded change and runs the real tool there. A control is
decisive when the intact check gives the expected result and the seeded change gives its
expected result. Writes controls.json and controls.log next to this script.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
SCRATCH = Path(sys.argv[1]).resolve()
FILES = [
    "src",
    "tests",
    "package.json",
    "playwright.config.ts",
    "tsconfig.json",
    "eslint.config.js",
]
UNIT = ("node", "tests/run-unit-tests.ts")
ESLINT = ("npx", "--no-install", "eslint")
log: list[str] = []
results: list[dict[str, object]] = []


def copy(name: str) -> Path:
    target = SCRATCH / name / "frontend"
    if target.parent.exists():
        shutil.rmtree(target.parent)
    target.mkdir(parents=True)
    for f in FILES:
        src = ROOT / "frontend" / f
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, target / f)
    (target / "node_modules").symlink_to(ROOT / "frontend/node_modules")
    journeys = "docs/design/engine-phase2/E201-journeys.json"  # read by one unit test
    (target.parent / journeys).parent.mkdir(parents=True)
    shutil.copy2(ROOT / journeys, target.parent / journeys)
    return target


def run(cwd: Path, *cmd: str) -> tuple[int, str]:
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=600)
    out = done.stdout + done.stderr
    log.append(f"$ (cd {cwd} && {' '.join(cmd)})\nexit {done.returncode}\n{out[-1500:]}\n")
    return done.returncode, out


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert text.count(old) == 1, (path, old)
    path.write_text(text.replace(old, new))


def control(name: str, intact: bool, seeded: bool, expect: tuple[bool, bool]) -> None:
    decisive = (intact, seeded) == expect
    results.append({"control": name, "intact": intact, "seeded": seeded, "decisive": decisive})


PASSING = 'import { test } from "node:test";\ntest("seeded misplaced", () => {});\n'
GUARD = "if (misplaced.length) {"

# 1. One misplaced unit test outside tests/unit/ is refused; without the guard it is skipped.
f = copy("misplaced-top")
(f / "tests/seed.test.ts").write_text(PASSING)
code, out = run(f, *UNIT)
refused = code == 1 and "tests/seed.test.ts" in out and "seeded misplaced" not in out
edit(f / "tests/run-unit-tests.ts", GUARD, "if (false) {")
code, out = run(f, *UNIT)
control("runner-refuses-a-misplaced-test", refused, code == 1, (True, False))

# 2. A misplaced test nested under tests/browser/ is refused too (recursive walk).
f = copy("misplaced-nested")
(f / "tests/browser/support/seed.test.ts").write_text(PASSING)
code, out = run(f, *UNIT)
control(
    "runner-refuses-a-nested-misplaced-test",
    True,
    code == 1 and "tests/browser/support/seed.test.ts" in out,
    (True, True),
)

# 3. The intact tree passes: support modules (client-fakes.ts) and specs are not test files.
f = copy("intact")
code, out = run(f, *UNIT)
control(
    "runner-passes-the-intact-tree", True, code == 0 and "\u2139 tests 138" in out, (True, True)
)

# 4. An un-awaited subtest is an ESLint error; without the new rule the known-safe
#    exemption for node:test names lets it through.
SUBTEST = (
    'import { test } from "node:test";\n'
    'test("parent", (t) => {\n  t.test("child", () => {});\n});\n'
)
RULE = '"no-restricted-syntax": ['
f = copy("eslint-subtest")
(f / "tests/unit/seeded.test.ts").write_text(SUBTEST)
code, out = run(f, *ESLINT, "tests/unit/seeded.test.ts")
reported = code == 1 and "Await the subtest" in out
edit(f / "eslint.config.js", RULE, '"no-restricted-syntax": ["off", ')
code, out = run(f, *ESLINT, "tests/unit/seeded.test.ts")
control("eslint-refuses-an-unawaited-subtest", reported, code == 1, (True, False))

# 5. Module-level registrations, awaited and explicitly voided subtests stay allowed; any other
#    floating promise is still reported.
f = copy("eslint-allowed")
(f / "tests/unit/allowed.test.ts").write_text(
    'import { test } from "node:test";\n'
    'test("a", async (t) => {\n  await t.test("b", () => {});\n  void t.test("c", () => {});\n});\n'
)
(f / "tests/unit/floating.test.ts").write_text(
    'import { test } from "node:test";\ntest("a", () => {\n  Promise.resolve(1);\n});\n'
)
code, out = run(f, *ESLINT, "tests/unit/allowed.test.ts")
allowed = code == 0
code, out = run(f, *ESLINT, "tests/unit/floating.test.ts")
control(
    "eslint-allows-registrations-and-reports-other-floating-promises",
    allowed,
    code == 1 and "no-floating-promises" in out,
    (True, True),
)

# 6. Shared fixtures are frozen: a test that mutates one fails; without the freeze it passes.
MUTATE = (
    'import assert from "node:assert/strict";\nimport { test } from "node:test";\n'
    'import { emptyCapabilityPage, pollBinding } from "./client-fakes.ts";\n'
    'test("seeded mutation", () => {\n'
    "  assert.throws(() => {\n"
    '    (pollBinding as { version: string }).version = "changed";\n  });\n'
    "  assert.throws(() => {\n"
    '    (emptyCapabilityPage.omission_codes as string[]).push("x");\n  });\n});\n'
)
f = copy("frozen-fixtures")
(f / "tests/unit/seeded.test.ts").write_text(MUTATE)
code, out = run(f, "node", "--test", "tests/unit/seeded.test.ts")
refused = code == 0
edit(f / "tests/unit/client-fakes.ts", "    Object.freeze(value);\n", "")
code, out = run(f, "node", "--test", "tests/unit/seeded.test.ts")
control("shared-fixtures-are-frozen", refused, code == 0, (True, False))

# 7. A named subtest reports the failing case: a seeded production bound defect fails the
#    exact case, by name, and the intact tree passes.
f = copy("named-case")
code, out = run(f, "node", "--test", "tests/unit/api/json.test.ts")
intact = code == 0
edit(f / "src/api/client.ts", ": 1024 * 1024;", ": 1024 * 1024 + 1;")
code, out = run(f, "node", "--test", "tests/unit/api/json.test.ts")
control(
    "a-named-subtest-reports-the-failing-case",
    intact,
    code != 0 and "capability list of 1048577 bytes" in out,
    (True, True),
)

(HERE / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
(HERE / "controls.log").write_text("\n".join(log))
print(json.dumps(results, indent=2))
sys.exit(0 if all(r["decisive"] for r in results) else 1)
