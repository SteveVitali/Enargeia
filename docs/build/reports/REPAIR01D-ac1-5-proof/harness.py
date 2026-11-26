#!/usr/bin/env python3
"""REPAIR01D AC1-5 comparison harness (verification.md item 2).

Each run materializes `engine/` from a commit with `git archive` into a scratch copy, applies at
most one decision change (every edit must match exactly once), runs only the selected tests with
`PYTHONPATH=<copy>` under `python -P` (the copy's `docs`/`frontend` are symlinks to the
worktree's unchanged data) and records the imported engine realpath, the exact diff,
command, exit code and per-test outcome. Intact runs use the worktree itself. Copies are deleted.

Usage: harness.py SPECS.py OUT.jsonl [run-id ...]
"""

import difflib
import io
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

WT = Path(__file__).resolve().parents[4]
SCRATCH = Path(os.environ.get("AC15_SCRATCH", "/Users/stevenvitali/Enargeia-wt/ac15-scratch"))
PY = WT / ".venv" / "bin" / "python"
COMMITS = {"pre": "aaeb1491", "head": "5f680797"}
PLUGIN = '''import json, os, sys
def pytest_collection_finish(session):
    names = ("engine", "engine.foundation.fund03.identity", "engine.admin.admin01a1.reader")
    with open(os.environ["AC15_ORIGIN"], "w") as fh:
        json.dump({n: os.path.realpath(sys.modules[n].__file__) for n in names
                   if n in sys.modules}, fh)
'''
LOC = re.compile(r"^(\S+\.py):(\d+): (\w+)", re.M)


def utc() -> str:
    return subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip()


def materialize(dest: Path, commit: str) -> None:
    blob = subprocess.check_output(["git", "-C", str(WT), "archive", commit, "engine"])
    tarfile.open(fileobj=io.BytesIO(blob)).extractall(dest, filter="data")


def mutate(root: Path, edits: list) -> str:
    original: dict[str, str] = {}
    for path, old, new in edits:
        target = root / path
        text = target.read_text()
        original.setdefault(path, text)
        if text.count(old) != 1:
            raise SystemExit(f"edit does not match exactly once in {path}: {old!r}")
        target.write_text(text.replace(old, new))
    return "".join(
        "".join(difflib.unified_diff(
            before.splitlines(True), (root / path).read_text().splitlines(True),
            f"a/{path}", f"b/{path}", n=0))
        for path, before in original.items()
    )


def outcomes(xml: Path) -> list[dict]:
    rows = []
    for case in ET.parse(xml).iter("testcase"):
        row = {"test": f"{case.get('file') or case.get('classname')}::{case.get('name')}",
               "outcome": "passed"}
        for kind in ("failure", "error", "skipped"):
            found = case.find(kind)
            if found is not None:
                text = found.text or ""
                locs = LOC.findall(text)
                in_test = [x for x in locs if x[0].startswith("tests/")]
                row.update(outcome=kind, message=(found.get("message") or "")[:400],
                           test_line=":".join(in_test[-1][:2]) if in_test else None,
                           raised=locs[-1][2] if locs else None)
                msg = row["message"]
                row["failure_kind"] = (
                    "comparison" if ("assert " in msg or msg.startswith(("Failed:", "AssertionError")))
                    else "uncaught_exception")
        rows.append(row)
    return rows


def run(spec: dict) -> dict:
    rid = spec["id"]
    work = SCRATCH / rid
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    (work / "ac15_origin.py").write_text(PLUGIN)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST")}
    env.update(PYTHONDONTWRITEBYTECODE="1", AC15_ORIGIN=str(work / "origin.json"))
    diff = ""
    if spec["base"] == "intact":
        env["PYTHONPATH"] = str(work)
        base = "worktree@" + subprocess.check_output(
            ["git", "-C", str(WT), "rev-parse", "HEAD"], text=True).strip()
    else:
        copy = work / "copy"
        materialize(copy, COMMITS[spec["base"]])
        for shared in ("docs", "frontend"):  # read-only data the packages locate via parents[3]
            (copy / shared).symlink_to(WT / shared)
        diff = mutate(copy, spec.get("edits", []))
        if spec.get("edits") and not diff:
            raise SystemExit(f"{rid}: empty mutation")
        env["PYTHONPATH"] = f"{copy}{os.pathsep}{work}"
        base = COMMITS[spec["base"]]
    xml = work / "junit.xml"
    cmd = [str(PY), "-P", "-m", "pytest", "-p", "ac15_origin", "-p", "no:cacheprovider", "-q",
           "--no-header", f"--junitxml={xml}", *spec["nodes"]]
    started = utc()
    proc = subprocess.run(cmd, cwd=WT, env=env, capture_output=True, text=True, timeout=900)
    finished = utc()
    origin = json.loads((work / "origin.json").read_text()) if (work / "origin.json").exists() else {}
    rows = outcomes(xml) if xml.exists() else []
    record = {
        "id": rid, "ac": spec["ac"], "decision": spec["decision"], "role": spec["role"],
        "base": base, "mutation_summary": spec.get("summary", ""), "mutation_diff": diff,
        "command": " ".join(["PYTHONPATH=" + env["PYTHONPATH"].replace(str(SCRATCH), "$SCRATCH"),
                             ".venv/bin/python", *cmd[1:]]).replace(str(SCRATCH), "$SCRATCH"),
        "exit": proc.returncode, "started": started, "finished": finished,
        "engine_origin": {k: v.replace(str(SCRATCH), "$SCRATCH") for k, v in origin.items()},
        "expect": spec["expect"], "tests": rows,
    }
    want_fail = spec["expect"] == "fail"
    record["as_expected"] = bool(rows) and all(
        (r["outcome"] in ("failure", "error")) == want_fail for r in rows
    ) and (proc.returncode == (1 if want_fail else 0))
    shutil.rmtree(work, ignore_errors=True)
    return record


def main() -> None:
    specs = runpy.run_path(sys.argv[1])["SPECS"]
    wanted = set(sys.argv[3:])
    with open(sys.argv[2], "a") as out:
        for spec in specs:
            if wanted and spec["id"] not in wanted:
                continue
            rec = run(spec)
            out.write(json.dumps(rec) + "\n")
            out.flush()
            bad = [t for t in rec["tests"] if (t["outcome"] != "passed")]
            print(f"{rec['id']}: exit={rec['exit']} as_expected={rec['as_expected']} "
                  f"n={len(rec['tests'])} failed={len(bad)} origin={rec['engine_origin'].get('engine')}")
            for t in bad[:3]:
                print(f"    {t['test'].split('::')[-1]} [{t.get('failure_kind')}] "
                      f"{t.get('test_line')} {t.get('message', '')[:160]!r}")


if __name__ == "__main__":
    main()
