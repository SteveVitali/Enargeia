"""AC2 at the import boundary: the semantic intake library cannot fetch. Imported in a fresh
interpreter, it loads no egress guard, acquisition, discovery, native contract or parser owner
(the owners that reach a network or parse fetched bytes), no Django and no database driver; an
evidence need is a proposal handed to the admission owner's seam, never an act."""

from __future__ import annotations

import json
import subprocess
import sys

from tests.support.paths import REPO_ROOT

_CHILD = """
import json, sys
sys.path.insert(0, sys.argv[1])
import engine.semantic_intake
import engine
print(json.dumps({"engine": engine.__file__, "modules": sorted(sys.modules)}))
"""
FETCHING_OWNERS = (
    "engine.egress",
    "engine.acquisition",
    "engine.discovery",
    "engine.native_contracts",
    "engine.parser_sandbox",
    "engine.extraction",
    "engine.native_acceptance",
    "django",
    "psycopg",
)


def test_the_library_loads_no_owner_that_can_fetch() -> None:
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, str(REPO_ROOT)], capture_output=True, text=True,
        timeout=120, check=False, cwd=REPO_ROOT,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout)
    assert result["engine"] == str(REPO_ROOT / "engine" / "__init__.py")
    loaded = [m for m in result["modules"] if any(m == o or m.startswith(o + ".")
                                                  for o in FETCHING_OWNERS)]  # fmt: skip
    assert loaded == []
    assert "engine.semantic_intake.evidence" in result["modules"]
