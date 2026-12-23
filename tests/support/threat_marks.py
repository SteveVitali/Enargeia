"""Collect the G3-SEC ``threat`` markers a pytest collection of some test paths finds.

A child pytest collects the paths (with the suite's own configuration, so the marker is
registered) and prints, per collected item, its test function name and the case ids of its
``threat`` markers. ``coverage_problems`` compares a case-to-tests map with those marks and
with the packet's case ids; every difference is a problem.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Iterable, Mapping

from .paths import REPO_ROOT

_COLLECT = """
import json, sys
import pytest

class Record:
    def __init__(self):
        self.marks = []

    def pytest_collection_finish(self, session):
        for item in session.items:
            for mark in item.iter_markers("threat"):
                self.marks.append([item.originalname, list(mark.args), item.nodeid])

record = Record()
code = pytest.main(["--collect-only", "-q", "-p", "no:cacheprovider", *sys.argv[1:]],
                   plugins=[record])
print("THREAT-MARKS " + json.dumps({"code": int(code), "marks": record.marks}))
"""


class CollectionFailed(RuntimeError):
    """The child collection did not report exactly one clean result."""


def collected_threat_marks(paths: Iterable[str]) -> dict[str, set[str]]:
    """``case id -> {test function name}`` over the items a collection of ``paths`` finds."""
    done = subprocess.run(
        [sys.executable, "-c", _COLLECT, *paths],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
        cwd=REPO_ROOT,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("THREAT-MARKS ")]
    if len(lines) != 1:
        raise CollectionFailed(done.stdout[-2000:] + done.stderr[-2000:])
    result = json.loads(lines[0].removeprefix("THREAT-MARKS "))
    if result["code"] != 0:
        raise CollectionFailed(done.stdout[-2000:])
    marks: dict[str, set[str]] = {}
    for name, cases, nodeid in result["marks"]:
        if not cases:
            raise CollectionFailed(f"{nodeid}: a threat marker names no case")
        for case in cases:
            marks.setdefault(case, set()).add(name)
    return marks


def coverage_problems(
    coverage: Mapping[str, tuple[tuple[str, ...], str]],
    marks: Mapping[str, set[str]],
    expected_cases: list[str],
) -> list[str]:
    """Differences between the map, the expected case ids and the marked collected tests."""
    problems: list[str] = []
    if expected_cases != sorted(coverage):
        problems.append(f"map cases {sorted(coverage)} differ from {expected_cases}")
    for case, (tests, owner) in coverage.items():
        if not owner:
            problems.append(f"{case} has no owner")
        if not tests:
            problems.append(f"{case} lists no test")
        if set(tests) != marks.get(case, set()):
            problems.append(
                f"{case}: mapped {sorted(tests)}, marked {sorted(marks.get(case, set()))}"
            )
    problems += [f"{case} is marked but not mapped" for case in sorted(set(marks) - set(coverage))]
    return problems
