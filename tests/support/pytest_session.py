"""Run a test source in a separate pytest session with this checkout's root conftest loaded as a
plugin and stand-in fixtures, to prove that a root-conftest hook or fixture is wired (not only
that the rule it calls is right)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from .paths import REPO_ROOT

SESSION_INI = "[pytest]\nmarkers =\n    pg: stand-in for the suite marker\n"


def run_session(
    tmp_path: Path, test_source: str, stand_ins: str
) -> subprocess.CompletedProcess[str]:
    """Run ``test_source`` in a fresh pytest session in ``tmp_path`` with the root conftest
    (``tests.conftest`` from this checkout) and ``stand_ins`` as the session's own conftest."""
    (tmp_path / "pytest.ini").write_text(SESSION_INI, encoding="utf-8")
    (tmp_path / "conftest.py").write_text(stand_ins, encoding="utf-8")
    (tmp_path / "test_case.py").write_text(test_source, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
    env.pop("PYTEST_ADDOPTS", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tests.conftest",
         "-c", str(tmp_path / "pytest.ini"), "--rootdir", str(tmp_path), str(tmp_path)],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=300, check=False,
    )  # fmt: skip


__all__ = ["SESSION_INI", "run_session"]
