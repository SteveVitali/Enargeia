# ruff: noqa: E501 -- mutant rows quote exact source lines
"""Run the time_limit controls against isolated copies of tests/support/deadlines.py."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WT = Path("/Users/stevenvitali/Enargeia-wt/codeorg11a-fix")
SCRATCH = Path("/Users/stevenvitali/Enargeia-wt/scratch-11a-fix")
CUR = (WT / "tests/support/deadlines.py").read_text()
OLD = subprocess.run(
    ["git", "-C", str(WT), "show", "a6de50d2:tests/support/deadlines.py"],
    capture_output=True,
    text=True,
    check=True,
).stdout


def sub(old, new):
    assert CUR.count(old) == 1, old
    return CUR.replace(old, new)


MUTANTS = {
    "identity": CUR,
    "interrupt-main-version": OLD,
    "no-enter-exit-deferral": sub(
        "        if frame.f_code in _PROTECTED_CODE:\n            return True",
        "        if False:\n            return True",
    ),
    "interrupt-main-delivery": sub(
        "signal.pthread_kill(threading.main_thread().ident or 0, signal.SIGINT)",
        "__import__('_thread').interrupt_main(signal.SIGINT)",
    ),
    "real-sigint-as-timeout": sub(
        "    previous = _Armed.previous\n    if previous is not None:\n        previous(signum, frame)",
        "    raise _Armed.active[-1].error",
    ),
    "exit-drops-real-sigint": sub(
        "        if not isinstance(outcome, TimeoutError):\n            previous(signal.SIGINT, outcome)",
        "        if not isinstance(outcome, TimeoutError):\n            pass",
    ),
    "no-wait-for-own-signal": sub(
        "        while self.fired and not self.raised and time.monotonic() < deadline:",
        "        while False:",
    ),
}
only = sys.argv[1:] or list(MUTANTS)
results = {}
for name in only:
    text = MUTANTS[name]
    root = SCRATCH / name
    shutil.rmtree(root, ignore_errors=True)
    (root / "tests/support").mkdir(parents=True)
    (root / "tests/harness").mkdir(parents=True)
    (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n")
    for rel in (
        "tests/support/__init__.py",
        "tests/support/paths.py",
        "tests/harness/test_deadlines.py",
    ):
        shutil.copy(WT / rel, root / rel)
    (root / "tests/support/deadlines.py").write_text(text)
    ident = subprocess.run(
        [
            sys.executable,
            "-c",
            "import tests.support.deadlines as d, tests.support.paths as p; print(d.__file__, p.REPO_ROOT)",
        ],
        cwd=root,
        capture_output=True,
        text=True,
    ).stdout.strip()
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "no:randomly",
            "-rf",
            "tests/harness/test_deadlines.py",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=900,
    )
    failed = sorted(set(re.findall(r"^FAILED (\S+)", run.stdout, re.M)))
    results[name] = {
        "import": ident,
        "summary": run.stdout.strip().splitlines()[-1],
        "failed": [f.split("::")[1] for f in failed],
    }
    print(name, json.dumps(results[name], indent=1), flush=True)
out = SCRATCH / "controls.json"
prev = json.loads(out.read_text()) if out.exists() else {}
prev.update(results)
out.write_text(json.dumps(prev, indent=1) + "\n")
