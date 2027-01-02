"""Only declared owners read the minted context an ``Invocation`` carries (ADR-216 §R6).

``Invocation.security`` is passed only to a handler installed with
``with_handler(..., reads_security=True)``. This pins the declaring call sites and every read of
``<invocation>.security`` under ``engine/`` to the bulk owner and the grant issuer, so a new
reader needs its own decision (and a change here), never a silent widening.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.support.paths import REPO_ROOT

ENGINE = REPO_ROOT / "engine"
# file -> what it may do with the minted context
DECLARERS = {
    "engine/workbench/bulk/owner.py": {"e201_bulk_1", "e201_bulk_2"},
    "engine/workbench/access/owner.py": {"e201_access_4"},
}
READERS = {"engine/workbench/bulk/owner.py", "engine/workbench/access/owner.py"}
# The protocol that builds the invocations (it decides, it does not read).
BUILDERS = {"engine/workbench/commands/submission.py", "engine/workbench/bulk/owner.py"}


def _sources() -> dict[str, ast.Module]:
    return {
        path.relative_to(REPO_ROOT).as_posix(): ast.parse(path.read_text())
        for path in sorted(ENGINE.rglob("*.py"))
    }


def declaring_sites(trees: dict[str, ast.Module]) -> dict[str, list[str]]:
    """Each file's ``reads_security=`` keywords: the constant ``True`` ones by the operation
    literal they install, anything else as ``<non-constant>``."""
    found: dict[str, list[str]] = {}
    for name, tree in trees.items():
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if keyword.arg != "reads_security":
                    continue
                value = keyword.value
                if isinstance(value, ast.Constant) and value.value is False:
                    continue
                first = node.args[0] if node.args else None
                if (
                    isinstance(value, ast.Constant)
                    and value.value is True
                    and isinstance(first, ast.Constant)
                ):
                    found.setdefault(name, []).append(str(first.value))
                elif isinstance(value, ast.Constant) and value.value is True:
                    found.setdefault(name, []).append("<variable operation>")
                else:
                    found.setdefault(name, []).append("<non-constant>")
    return found


def security_readers(trees: dict[str, ast.Module]) -> set[str]:
    """Every file that reads ``.security`` from a name or attribute called ``invocation``."""
    readers = set()
    for name, tree in trees.items():
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and node.attr == "security"
                and isinstance(node.ctx, ast.Load)
                and (
                    (isinstance(node.value, ast.Name) and "invocation" in node.value.id)
                    or (isinstance(node.value, ast.Attribute) and "invocation" in node.value.attr)
                )
            ):
                readers.add(name)
    return readers


def test_only_the_bulk_owner_and_the_grant_issuer_declare_reads_security() -> None:
    sites = declaring_sites(_sources())
    bulk = sites.pop("engine/workbench/bulk/owner.py")
    assert bulk == ["<variable operation>"]  # its install loop: exactly e201_bulk_1 and _2
    assert sites == {"engine/workbench/access/owner.py": ["e201_access_4"]}


def test_only_the_declared_owners_read_the_minted_context() -> None:
    assert security_readers(_sources()) == READERS


def test_the_guards_report_a_seeded_reader_and_declarer() -> None:
    """Removal-sensitive controls: a new reader or declarer is reported."""
    seeded = {
        "engine/elsewhere.py": ast.parse(
            "def handle(invocation):\n    return invocation.security\n"
            "registry.with_handler('x_1', handle, reads_security=flag)\n"
        )
    }
    assert security_readers(seeded) == {"engine/elsewhere.py"}
    assert declaring_sites(seeded) == {"engine/elsewhere.py": ["<non-constant>"]}


def test_the_bulk_owner_installs_exactly_its_two_commands_as_readers() -> None:
    from engine.workbench.bulk import COMMANDS, BulkOwner
    from engine.workbench.capability_catalog import catalog
    from engine.workbench.commands import CommandRegistry

    registry = BulkOwner(catalog(), lambda: None).install(  # type: ignore[arg-type,return-value]
        CommandRegistry(catalog())
    )
    assert {op for op in COMMANDS if registry.reads_security(op)} == DECLARERS[
        "engine/workbench/bulk/owner.py"
    ]
    assert Path(REPO_ROOT / "engine/workbench/commands/submission.py").is_file()
    assert set(_sources()) >= BUILDERS
