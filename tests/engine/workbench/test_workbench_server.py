"""The browser suite starts the workbench test server by one module name and one protocol.

``frontend/tests/browser/support/workbench-server.ts`` names the server in one constant,
``WORKBENCH_SERVER_MODULE``, and runs it with ``python -m``; renaming or moving
``tests/support/workbench_server.py`` without the constant fails here before the browser suite
would (finding APP-TESTS-08). Its ``ServerCommand`` union names exactly the server's ``Op``
commands, and the server declares ``Content-Length`` on every buffered response (D-REPAIR01D-2).
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request

from tests.support import workbench_server
from tests.support.paths import REPO_ROOT

SPEC = REPO_ROOT / "frontend/tests/browser/support/workbench-server.ts"
CONSTANT = re.compile(r'^const WORKBENCH_SERVER_MODULE = "([^"]+)";$', re.MULTILINE)
UNION = re.compile(r"^export type ServerCommand =\n((?:  \| \{[^\n]*\n)+)", re.MULTILINE)
OP = re.compile(r'\{ op: "([a-z_]+)"')


def protocol_ops(text: str) -> list[str]:
    """The ``op`` literals of the spec's ``ServerCommand`` union, in order."""
    union = UNION.search(text)
    return OP.findall(union.group(1)) if union else []


def test_the_browser_spec_names_this_server_module_once_and_runs_it():
    """The spec's one constant is this module's name, it resolves to this file, and the spec
    spawns the interpreter with ``-m`` and that constant."""
    text = SPEC.read_text("utf-8")
    assert CONSTANT.findall(text) == [workbench_server.__name__]
    assert text.count('"-m", WORKBENCH_SERVER_MODULE') == 1
    spec = importlib.util.find_spec(workbench_server.__name__)
    assert spec is not None and spec.origin == str(REPO_ROOT / "tests/support/workbench_server.py")


def test_the_constant_pattern_reports_a_changed_module_name():
    """Removal-sensitive control: a spec naming another module does not match this server."""
    changed = SPEC.read_text("utf-8").replace(
        '"tests.support.workbench_server"', '"tests.engine.workbench.server"'
    )
    assert CONSTANT.findall(changed) != [workbench_server.__name__]


def test_the_browser_protocol_union_names_exactly_the_server_commands():
    """The TypeScript ``ServerCommand`` union and the Python ``Op`` enum list the same ten
    commands, once each (APP-TESTS-08)."""
    ops = protocol_ops(SPEC.read_text("utf-8"))
    assert len(ops) == len(set(ops)) == len(workbench_server.Op)
    assert set(ops) == {op.value for op in workbench_server.Op}


def test_the_protocol_check_reports_a_missing_or_extra_command():
    """Removal-sensitive control: dropping a union member or adding one is reported."""
    text = SPEC.read_text("utf-8")
    dropped = text.replace('  | { op: "stall_refusal" }\n', "")
    added = text.replace('  | { op: "disable" }\n', '  | { op: "disable" }\n  | { op: "reboot" }\n')
    assert dropped != text and added != text
    for changed in (dropped, added):
        assert set(protocol_ops(changed)) != {op.value for op in workbench_server.Op}


def test_the_server_declares_the_length_of_a_buffered_response():
    """The running server's buffered responses carry ``Content-Length`` equal to their body
    (D-REPAIR01D-2 gap 2); removing ``DeclaredLength`` from ``main`` fails this."""
    proc = subprocess.Popen(
        [sys.executable, "-u", "-m", workbench_server.__name__],
        cwd=REPO_ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None and proc.stdin is not None
        origin = json.loads(proc.stdout.readline())["origin"]
        for path, status in (("/workbench/registration", 403), ("/signup", 200)):
            try:
                response = urllib.request.urlopen(origin + path, timeout=30)
            except urllib.error.HTTPError as refused:
                response = refused
            with response:
                body = response.read()
                assert response.status == status
                assert response.headers["Content-Length"] == str(len(body))
                assert len(body) > 0
        proc.stdin.close()
        assert proc.wait(timeout=30) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
