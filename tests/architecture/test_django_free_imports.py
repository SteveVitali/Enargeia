"""The installers, the use-policy evaluator and the light packages import without Django.

Django is loaded only by ``engine.security.passwords``, ``engine.security.middleware`` and the
workbench's Django modules (conventions rule 11); the workbench package root, its capability
catalog and its registration read load none. The suite configures Django for the whole test process
(``tests.support.django``), so an in-process check could not fail: each check imports in a fresh
child interpreter and reports whether ``django`` reached ``sys.modules``. Scratch copies of the
engine with an eager middleware import in the security package root, an eager façade import in
the identity package root, a ``passwords`` import in the identity store, a Django response import
in the registration read or an eager account-forms import in the workbench root show the check
can fail. See ADR-070 §3, ADR-071 §4, ADR-085 and ADR-094.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.paths import REPO_ROOT

# The installers and policy paths that must stay Django-free: the database package and its four
# setup steps (isolation needs the security package's sealed ``Decision``), the use-policy
# evaluator, the current-control witness, the codec, the security package root itself, the
# identity package root and the identity store interface (a durable store implements it in
# ``engine/database/`` without Django, ADR-071 §4), the checkout locator, the schema registry
# and validator, and the workbench package root with its capability catalog and registration
# read (domain logic builds no HTTP response; the views do, conventions rule 20, ADR-094), and
# the durable-execution kernel (ADR-106) and the current-control controller (ADR-110), the
# ontology registry and the workbench's ONT-REG and ARCH-C01 owners over the shared read shapes
# (ADR-122, ADR-123), the acquisition library and its workbench owner (ADR-152), the
# extraction library and its workbench owner (ADR-158), the canonical transaction kernel and
# its workbench owner (ADR-162, ADR-163), and the native handle registration library and its
# workbench owner (ADR-166, ADR-167), and the durable identity records backend, which resolves
# the identity store interface names through the security package root (ADR-214, ADR-215), and the
# policy-registry schema installer (ADR-219).
DJANGO_FREE_MODULES = (
    "engine.database",
    "engine.database.core_contract",
    "engine.database.storage",
    "engine.database.isolation",
    "engine.database.row_security",
    "engine.use_policy",
    "engine.control",
    "engine.codec",
    "engine.security",
    "engine.security.identity",
    "engine.security.identity.store",
    "engine.checkout",
    "engine.schemas",
    "engine.workbench",
    "engine.workbench.capability_catalog",
    "engine.workbench.registration",
    "engine.execution",
    "engine.current_control",
    "engine.ontology",
    "engine.workbench.resources",
    "engine.workbench.ontology_registry",
    "engine.workbench.inventory",
    "engine.workbench.jobs",
    "engine.scheduling",
    "engine.provenance",
    "engine.workbench.containment",
    "engine.acquisition",
    "engine.workbench.acquisition",
    "engine.extraction",
    "engine.workbench.extraction",
    "engine.canonical_commits",
    "engine.workbench.commits",
    "engine.native_handles",
    "engine.canonical_content",
    "engine.interpreter",
    "engine.semantic_programs",
    "engine.workbench.native_handles",
    "engine.security.grants",
    "engine.workbench.bulk",
    "engine.workbench.access",
    "engine.workbench.filters",
    "engine.database.identity_records",
    "engine.database.policy_registry",
    "engine.release",
    "engine.workbench.qualification",
    "engine.semantic_eligibility",
    "engine.normalization",
    "engine.semantic_acceptance",
    "engine.reconciliation",
    "engine.relation_planning",
    "engine.canonical_projections",
    "engine.generation_releases",
    "engine.canonical_segments",
    "engine.resolution_candidates",
    "engine.workbench.resolution_candidates",
    "engine.repair_runs",
    "engine.workbench.repairs",
)

_CHILD = """
import importlib, json, sys
sys.path.insert(0, sys.argv[1])
loaded = []
for name in json.loads(sys.argv[2]):
    importlib.import_module(name)
    loaded.append(name)
import engine
print(json.dumps({"engine": engine.__file__, "loaded": loaded,
                  "django": sorted(m for m in sys.modules if m == "django"
                                   or m.startswith("django."))[:5]}))
"""


def import_in_child(root: Path, modules: tuple[str, ...]) -> dict[str, object]:
    """Import ``modules`` in a fresh interpreter with ``root`` first on ``sys.path``."""
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, str(root), json.dumps(modules)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        cwd=root,
    )
    assert done.returncode == 0, done.stderr
    result: dict[str, object] = json.loads(done.stdout)
    return result


def test_installers_and_policy_paths_import_without_django() -> None:
    """Importing the database installers, the policy evaluator, the control witness, the codec
    and the security package root leaves ``django`` out of ``sys.modules`` (ADR-070 §3)."""
    result = import_in_child(REPO_ROOT, DJANGO_FREE_MODULES)
    assert result["engine"] == str(REPO_ROOT / "engine" / "__init__.py")
    assert result["loaded"] == list(DJANGO_FREE_MODULES)
    assert result["django"] == []


@pytest.mark.parametrize(
    ("module", "seed"),
    [
        pytest.param(
            "security/__init__.py",
            "from . import middleware  # seeded",
            id="eager-middleware-in-the-security-root",
        ),
        pytest.param(
            "security/identity/__init__.py",
            "from .authority import IdentityAuthority  # seeded",
            id="eager-facade-in-the-identity-root",
        ),
        pytest.param(
            "security/identity/store.py",
            "from .. import passwords  # seeded",
            id="passwords-in-the-identity-store",
        ),
        pytest.param(
            "workbench/registration.py",
            "from django.http import HttpResponse  # seeded",
            id="http-response-in-the-registration-read",
        ),
        pytest.param(
            "workbench/__init__.py",
            "from . import account_forms  # seeded",
            id="account-forms-in-the-workbench-root",
        ),
    ],
)
def test_a_seeded_django_import_is_reported(tmp_path: Path, module: str, seed: str) -> None:
    """Seeded controls: a copy of the engine whose security root imports the Django middleware,
    whose identity root imports the façade (and so the flows and ``passwords``) eagerly, or whose
    identity store imports ``passwords`` makes the same child-process check see Django."""
    copy = tmp_path / "engine"
    shutil.copytree(
        REPO_ROOT / "engine", copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    target = copy / module
    target.write_text(target.read_text("utf-8") + f"\n{seed}\n", "utf-8")
    result = import_in_child(tmp_path, DJANGO_FREE_MODULES)
    assert result["engine"] == str(copy / "__init__.py")
    assert result["django"] != []
