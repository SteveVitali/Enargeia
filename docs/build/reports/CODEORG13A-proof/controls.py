"""Removal-sensitive controls for CODEORG13A's frontend checks, on isolated copies.

Usage (from the worktree root, Node from .node-version on PATH):
    python3 docs/build/reports/CODEORG13A-proof/controls.py <scratch-dir>

Each control copies frontend/ (src, tests, configs; node_modules linked) to a fresh directory
under <scratch-dir>, applies one seeded change and runs the real runner there. A control is
decisive when the intact check gives the expected result and the seeded change flips it.
Writes controls.json and controls.log next to this script.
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
log: list[str] = []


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


results = []


def control(name: str, intact: bool, seeded: bool, expect: tuple[bool, bool]) -> None:
    results.append(
        {
            "control": name,
            "intact": intact,
            "seeded": seeded,
            "decisive": (intact, seeded) == expect,
        }
    )


UNIT = ("node", "tests/run-unit-tests.ts")
GUARD = """  else if (discoveredTests(readFileSync(report, "utf8")) === 0) {"""

# 1. Unit discovery guard: an empty discovery fails; without the guard it passes.
f = copy("unit-empty")
code, out = run(f, *UNIT, "tests/nothing/**/*.test.ts")
empty_refused = code == 1 and "No unit tests found" in out
edit(f / "tests/run-unit-tests.ts", GUARD, "  else if (false) {")
code, _ = run(f, *UNIT, "tests/nothing/**/*.test.ts")
control("unit-runner-refuses-empty-discovery", empty_refused, code == 1, (True, False))

# 2. Unit discovery is recursive: a test nested two levels under tests/unit/ runs.
f = copy("unit-nested")
code, out = run(f, *UNIT)
base = "\u2139 tests 108" in out and code == 0
deep = f / "tests/unit/seeded/deeper"
deep.mkdir(parents=True)
(deep / "nested.test.ts").write_text(
    'import { test } from "node:test";\ntest("seeded nested", () => {});\n'
)
code, out = run(f, *UNIT)
control(
    "unit-glob-finds-a-nested-test",
    base,
    "\u2139 tests 109" in out and "seeded nested" in out and code == 0,
    (True, True),
)

# 3. The default glob covers only tests/unit/: moving every unit test out fails the run.
f = copy("unit-misplaced")
for t in (f / "tests/unit").rglob("*.test.ts"):
    t.rename(f / "tests" / t.name)
code, out = run(f, *UNIT)
control(
    "unit-tests-outside-unit-dir-fail-the-guard",
    True,
    code == 1 and "No unit tests found" in out,
    (True, True),
)

# 4. A failing unit test fails the runner (status propagated).
f = copy("unit-failure")
(f / "tests/unit/seeded.test.ts").write_text(
    'import { test } from "node:test";\ntest("seeded failure", () => { throw new Error("x"); });\n'
)
code, _ = run(f, *UNIT)
control("unit-runner-propagates-a-failure", True, code != 0, (True, True))

# 5. Playwright: an empty tests/browser/ fails; --pass-with-no-tests (the guard removed) passes.
f = copy("browser-empty")
shutil.rmtree(f / "tests/browser")
(f / "tests/browser").mkdir()
code, out = run(f, "npx", "--no-install", "playwright", "test", "--list")
refused = code == 1 and "No tests found" in out
code, _ = run(f, "npx", "--no-install", "playwright", "test", "--list", "--pass-with-no-tests")
control("playwright-refuses-empty-discovery", refused, code == 1, (True, False))

# 6. Playwright discovery is recursive under tests/browser/ and excludes tests/ outside it.
f = copy("browser-nested")
code, out = run(f, "npx", "--no-install", "playwright", "test", "--list")
base = code == 0 and "Total: 31 tests in 2 files" in out
deep = f / "tests/browser/seeded/deeper"
deep.mkdir(parents=True)
(deep / "nested.spec.ts").write_text(
    'import { test } from "@playwright/test";\ntest("seeded nested spec", () => {});\n'
)
(f / "tests/outside.spec.ts").write_text(
    'import { test } from "@playwright/test";\ntest("seeded outside spec", () => {});\n'
)
code, out = run(f, "npx", "--no-install", "playwright", "test", "--list")
control(
    "playwright-finds-nested-specs-only-under-browser",
    base,
    code == 0
    and "seeded nested spec" in out
    and "seeded outside spec" not in out
    and "Total: 32 tests in 3 files" in out,
    (True, True),
)

# 7. Type-aware no-floating-promises in tests: a floating promise is reported; `void` is allowed;
#    without the tests block it is not reported.
SEED = (
    "\nexport function seeded(p: Promise<void>) {\n  p.then(() => undefined);\n}\n"
    "export function deliberate(p: Promise<void>) {\n  void p;\n}\n"
)
f = copy("lint-floating")
for helper in (
    "tests/browser/support/signin-reflow.ts",
    "tests/unit/api/transport-refusal.test.ts",
):
    (f / helper).write_text((f / helper).read_text() + SEED)
code, out = run(f, "npx", "--no-install", "eslint", "tests")
reported = code == 1 and out.count("no-floating-promises") == 2
config = f / "eslint.config.js"
config.write_text(
    config.read_text()
    .replace(
        '"@typescript-eslint/no-floating-promises": [',
        '"@typescript-eslint/no-floating-promises": ["off",',
        1,
    )
    .replace('["off",\n        "error",', '["off",', 1)
)
code, out = run(f, "npx", "--no-install", "eslint", "tests")
control(
    "eslint-reports-floating-promises-in-tests",
    reported,
    "no-floating-promises" in out,
    (True, False),
)

# 8. node:test registrations are the only allowed floating calls: another floating async call
#    is reported, and without the allow list the registration itself is reported too.
f = copy("lint-known-safe")
(f / "tests/unit/seeded.test.ts").write_text(
    'import { test } from "node:test";\nconst other = async () => undefined;\n'
    'test("registered", () => {});\nother();\n'
)
code, out = run(f, "npx", "--no-install", "eslint", "tests/unit/seeded.test.ts")
only_other = code == 1 and out.count("no-floating-promises") == 1 and " 4:1 " in out
config = f / "eslint.config.js"
lines = config.read_text().split("\n")
start = next(i for i, line in enumerate(lines) if "allowForKnownSafeCalls" in line)
end = next(i for i in range(start, len(lines)) if lines[i] == "          ],")
config.write_text("\n".join(lines[:start] + lines[end + 1 :]))  # drop the allow list
code, out = run(f, "npx", "--no-install", "eslint", "tests/unit/seeded.test.ts")
control(
    "eslint-allows-only-node-test-registrations",
    only_other,
    out.count("no-floating-promises") == 2 and " 3:1 " in out,
    (True, True),
)

(HERE / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
(HERE / "controls.log").write_text("\n".join(log))
for r in results:
    print(
        ("DECISIVE " if r["decisive"] else "NOT DECISIVE ") + r["control"], r["intact"], r["seeded"]
    )
print(f"{sum(r['decisive'] for r in results)}/{len(results)} decisive")
