"""The guard and the sandbox are libraries that hold no network route of their own.

Neither package imports a socket, HTTP client, URL opener or proxy handler, and neither reads
the process environment (so a proxy variable cannot reach a request); the only route out is the
dialer a caller injects. No production module uses them yet: the connector planner, collector
and extractor adopt them (DEFERRALS D-SEC01-2), and each adopting change updates
``ADOPTERS`` here (AC-DISABLED).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from engine import egress, parser_sandbox
from tests.support.paths import REPO_ROOT

PACKAGES = (Path(egress.__file__).parent, Path(parser_sandbox.__file__).parent)
NETWORK_MODULES = frozenset(
    {"socket", "http", "http.client", "urllib.request", "ftplib", "smtplib", "asyncio", "ssl"}
)
# Modules allowed one network-adjacent import, with why: the TLS context is built here.
ALLOWED_NETWORK_IMPORTS = {("engine/egress/connection.py", "ssl")}
# The connector planner builds every EgressPlan from a qualified stream plan (ADR-150 §8).
ADOPTERS: frozenset[str] = frozenset(
    {"engine/native_contracts/egress_planning.py", "engine/native_contracts/registry.py"}
)


def module_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)


def imported_modules(source: str) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def network_problems(relative: str, source: str) -> list[str]:
    problems = [
        f"{relative} imports {name}"
        for name in sorted(imported_modules(source))
        if (name in NETWORK_MODULES or name.split(".")[0] in {"socket", "http"})
        and (relative, name) not in ALLOWED_NETWORK_IMPORTS
    ]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in ("environ", "getenv", "getproxies"):
            problems.append(f"{relative} reads {node.attr}")
    return problems


def test_the_packages_hold_no_network_route_and_read_no_environment() -> None:
    """No socket, HTTP, URL-opener or proxy import and no environment read in either package
    (the sandbox child script reads none either; its environment is empty)."""
    files = [path for root in PACKAGES for path in module_files(root)]
    assert len(files) >= 15, "the packages were not scanned"
    problems: list[str] = []
    for path in files:
        relative = path.relative_to(REPO_ROOT).as_posix()
        problems += network_problems(relative, path.read_text(encoding="utf-8"))
    assert problems == []


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("import socket\n", "x.py imports socket", id="socket"),
        pytest.param("from urllib.request import urlopen\n", "x.py imports urllib.request",
                     id="url-opener"),
        pytest.param("import os\nos.environ.get('HTTPS_PROXY')\n", "x.py reads environ",
                     id="environment"),
        pytest.param("import urllib.request\nurllib.request.getproxies()\n",
                     "x.py reads getproxies", id="proxies"),
    ],
)  # fmt: skip
def test_the_network_scan_reports_a_seeded_route(source: str, expected: str) -> None:
    """Seeded controls: each forbidden import or environment read is reported."""
    assert expected in network_problems("x.py", source)


def test_no_production_module_uses_the_guard_or_the_sandbox_yet() -> None:
    """Library and test entry points only: no other engine module imports either package
    until an adopting owner lands (then it is listed in ``ADOPTERS``)."""
    owned = {egress.__name__, parser_sandbox.__name__}
    engine_root = REPO_ROOT / "engine"
    users = set()
    for path in module_files(engine_root):
        if any(root in path.parents for root in PACKAGES):
            continue
        names = imported_modules(path.read_text(encoding="utf-8"))
        if any(name == o or name.startswith(o + ".") for name in names for o in owned):
            users.add(path.relative_to(REPO_ROOT).as_posix())
    assert users == ADOPTERS
    assert imported_modules("from engine.egress import check_url\n") & owned == {"engine.egress"}


# The test-only activations of future paths: redirect hops and archive inspection.
ACTIVATION_NAMES = frozenset({"fixture_activation", "fixture_enabled", "_ACTIVATION"})


def activation_uses(source: str) -> set[str]:
    used: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name) and node.id in ACTIVATION_NAMES:
            used.add(node.id)
        elif isinstance(node, ast.Attribute) and node.attr in ACTIVATION_NAMES:
            used.add(node.attr)
        elif isinstance(node, ast.alias) and node.name in ACTIVATION_NAMES:
            used.add(node.name)
    return used


def test_no_production_module_grants_a_fixture_activation() -> None:
    """Nothing outside the two packages names a fixture activation, so production never
    lists a redirect hop or enables archive inspection (ADR-148)."""
    engine_root = REPO_ROOT / "engine"
    users = sorted(
        path.relative_to(REPO_ROOT).as_posix()
        for path in module_files(engine_root)
        if not any(root in path.parents for root in PACKAGES)
        and activation_uses(path.read_text(encoding="utf-8"))
    )
    assert users == []
    assert activation_uses("from engine.egress import fixture_activation\n") == {
        "fixture_activation"
    }
    assert activation_uses("ArchivePolicy.fixture_enabled()\n") == {"fixture_enabled"}
