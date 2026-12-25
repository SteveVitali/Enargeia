"""Reserved artifact kinds are bound to their producer's seal, not to a free string (review
MINOR-2, audit 6, ADR-193 §6), and the seal cannot be borrowed (re-review MINOR-A, ADR-194 §2):
each reserved producer mints its one seal at import and keeps it in a closure of the function
that uses it, no module attribute holds a seal or the registry of minted seals, no one mints a
seal again, constructs, copies or pickles one, and only the owner modules mint. In-process Python
cannot defend against deliberate reflection (a closure cell is readable): this is a guard against
misuse among trusted owners."""

from __future__ import annotations

import importlib
import json
import os
import pkgutil
import re
import subprocess
import sys
from datetime import UTC, datetime
from types import ModuleType
from typing import Any

import pytest

from engine.canonical_commits import (
    ARTIFACT_KIND_PRODUCERS,
    CommitRefusal,
    ProducerSeal,
    phase_guard,
    producer_seal,
    seal_artifact,
)
from engine.canonical_commits import artifacts as kernel_artifacts
from engine.native_handles import registration
from tests.support.paths import REPO_ROOT

MINTERS = {
    "canonical commits": "engine/canonical_commits/artifacts.py",
    "canonical content": "engine/canonical_content/staging.py",
    "native handles": "engine/native_handles/registration.py",
}
PRODUCER_REF = {"kind": "SubtypeValidator", "id": "v", "version": "1", "digest": "a" * 64}
OWNER_PACKAGES = ("engine.canonical_commits", "engine.canonical_content", "engine.native_handles")


def _modules() -> list[ModuleType]:
    found = []
    for name in OWNER_PACKAGES:
        package = importlib.import_module(name)
        found.append(package)
        for info in pkgutil.iter_modules(package.__path__, f"{name}."):
            found.append(importlib.import_module(info.name))
    return found


def _holds_seal(value: object) -> bool:
    if type(value) is ProducerSeal:
        return True
    if isinstance(value, dict):
        return any(_holds_seal(v) or _holds_seal(k) for k, v in value.items())
    if isinstance(value, list | tuple | set | frozenset):
        return any(type(v) is ProducerSeal for v in value)
    return False


def test_no_module_attribute_holds_a_seal_or_the_minted_registry() -> None:
    """Re-review MINOR-A: ``artifacts._MINTED``, ``artifacts.SEAL``, ``staging._SEAL`` and
    ``registration._SEAL`` were importable, so any module could borrow a seal."""
    modules = _modules()
    assert len(modules) > len(OWNER_PACKAGES)
    holders = {
        f"{module.__name__}.{name}"
        for module in modules
        for name, value in vars(module).items()
        if _holds_seal(value) or name in {"_MINTED", "_MINT", "_SEAL", "SEAL"}
    }
    assert holders == set()


def test_only_the_owner_modules_mint_a_seal() -> None:
    calls = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "engine").rglob("*.py")
        if re.search(r"\bproducer_seal\(", path.read_text(encoding="utf-8"))
        and path.name != "__init__.py"
    }
    assert calls == set(MINTERS.values())


@pytest.mark.parametrize("name", sorted(MINTERS))
def test_no_seal_is_minted_twice(name: str) -> None:
    with pytest.raises(RuntimeError, match="already minted"):
        producer_seal(name)


def test_a_name_that_reserves_nothing_has_no_seal() -> None:
    with pytest.raises(ValueError):
        producer_seal("another producer")


def test_a_seal_is_never_constructed() -> None:
    with pytest.raises(TypeError):
        ProducerSeal("canonical content", object())


def test_a_forged_seal_object_is_not_a_minted_seal() -> None:
    """Re-review NIT (R13): an instance made without the constructor, under a reserved name, is
    refused because it is not the minted object."""
    forged = object.__new__(ProducerSeal)
    object.__setattr__(forged, "name", "canonical content")
    with pytest.raises(CommitRefusal) as caught:
        kernel_artifacts._producer_name(forged, "PartitionContent")
    assert (caught.value.code, caught.value.detail) == ("artifact_kind_owned", "not a minted seal")


@pytest.mark.parametrize(
    ("producer", "kind"),
    [("canonical content", "PartitionContent"), ("native handles", "FixtureRecord")],
)
def test_a_reserved_name_needs_its_seal(producer: str, kind: str) -> None:
    with pytest.raises(CommitRefusal) as caught:
        kernel_artifacts._producer_name(producer, kind)
    assert (caught.value.code, caught.value.disposition) == ("artifact_kind_owned", "forbidden")


def test_the_kernels_writer_stores_only_its_records_and_only_from_its_own_writes() -> None:
    """The kernel's closure writer stores only the transaction's own kinds, only while an
    acceptance runs on the connection and outside its subtype phases; the native owner's writer
    stores no other owner's reserved kind (all refused before the connection is touched)."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    receipt = seal_artifact({"note": "x"}, "CommitGroupReceipt", "receipt:x")
    unreserved = seal_artifact({"note": "x"}, "FixtureRecord", "fixture:x")
    conn: Any = object()

    def store(record: dict[str, Any]) -> str:
        with pytest.raises(CommitRefusal) as caught:
            kernel_artifacts._store_kernel_record(
                conn, "A", record, producer_ref={}, retention_ref="r", recorded_at=now
            )
        return caught.value.code

    assert store(receipt) == "artifact_kind_owned"  # no acceptance runs
    with phase_guard.guarding(conn, ["A"]) as guard:
        assert store(unreserved) == "artifact_kind_owned"
        guard.in_phase = True
        assert store(receipt) == "artifact_kind_owned"  # a subtype phase is running
    foreign = seal_artifact({"note": "x"}, "PartitionContent", "foreign")
    with pytest.raises(CommitRefusal) as caught:
        registration._store_attachment(None, "A", foreign, PRODUCER_REF, "r", now)
    assert caught.value.code == "artifact_kind_owned"


_CHILD = """
import copy, json, pickle, sys
import engine
from engine.canonical_commits import CommitRefusal, producer_seal
from engine.canonical_commits import artifacts
seal = producer_seal("native handles")  # minted before its owner module is imported
out = {"engine": engine.__file__}
for name, attempt in (("copy", copy.copy), ("deepcopy", copy.deepcopy), ("pickle", pickle.dumps)):
    try:
        attempt(seal)
        out[name] = "allowed"
    except TypeError:
        out[name] = "refused"
for kind in ("NativeHandleAttachment", "FixtureRecord", "PartitionContent", "CommitGroupReceipt"):
    try:
        out[kind] = artifacts._producer_name(seal, kind)
    except CommitRefusal as refusal:
        out[kind] = refusal.code
try:
    import engine.native_handles.registration
    out["owner import"] = "imported"
except RuntimeError as error:
    out["owner import"] = str(error)
print(json.dumps(out))
"""


def test_a_seal_writes_only_its_own_kinds_and_its_owner_cannot_be_preempted() -> None:
    """In a fresh interpreter, a module that mints an owner's seal first: the seal is never
    copied or pickled, stores its owner's and unreserved kinds only, and the owner's own import
    then fails loudly (no seal is borrowed from a running owner, ADR-194 §2)."""
    env = dict(os.environ, PYTHONPATH=str(REPO_ROOT), PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run(
        [sys.executable, "-c", _CHILD], cwd=REPO_ROOT, env=env, capture_output=True, text=True,
        timeout=120, check=True,
    )  # fmt: skip
    out = json.loads(done.stdout)
    assert out.pop("engine") == str(REPO_ROOT / "engine" / "__init__.py")
    assert out == {
        "copy": "refused",
        "deepcopy": "refused",
        "pickle": "refused",
        "NativeHandleAttachment": "native handles",
        "FixtureRecord": "native handles",
        "PartitionContent": "artifact_kind_owned",
        "CommitGroupReceipt": "artifact_kind_owned",
        "owner import": "the seal of 'native handles' is already minted",
    }


def test_every_reserved_kind_has_a_minting_owner() -> None:
    assert set(ARTIFACT_KIND_PRODUCERS.values()) == set(MINTERS)
