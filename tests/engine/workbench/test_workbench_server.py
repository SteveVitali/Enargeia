"""The browser suite starts the workbench test server by one module name.

``frontend/tests/browser/shell.spec.ts`` names the server in one constant,
``WORKBENCH_SERVER_MODULE``, and runs it with ``python -m``; renaming or moving
``tests/support/workbench_server.py`` without the constant fails here before the browser suite
would (finding APP-TESTS-08).
"""

from __future__ import annotations

import importlib.util
import re

from tests.support import workbench_server
from tests.support.paths import REPO_ROOT

SPEC = REPO_ROOT / "frontend/tests/browser/shell.spec.ts"
CONSTANT = re.compile(r'^const WORKBENCH_SERVER_MODULE = "([^"]+)";$', re.MULTILINE)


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
