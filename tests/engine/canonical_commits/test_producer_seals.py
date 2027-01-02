"""Reserved artifact kinds are bound to their producer's seal, not to a free string (review
MINOR-2, audit 6, ADR-193 §6), and the seal cannot be borrowed (re-review MINOR-A, ADR-194 §2):
each reserved producer mints its one seal at import and keeps it in a closure of the function
that uses it, no module attribute holds a seal or the registry of minted seals, no one mints a
seal again, constructs, copies or pickles one, and only the owner modules mint. In-process Python
cannot defend against deliberate reflection (a closure cell is readable): this is a guard against
misuse among trusted owners."""

from __future__ import annotations

import contextlib
import dataclasses
import importlib
import json
import os
import pkgutil
import re
import subprocess
import sys
from datetime import UTC, datetime
from types import ModuleType, SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import (
    ARTIFACT_KIND_PRODUCERS,
    CommitRefusal,
    ProducerSeal,
    bind_producer_validator,
    phase_guard,
    producer_seal,
    seal_artifact,
    store_artifact,
    store_exact_record,
)
from engine.canonical_commits import artifacts as kernel_artifacts
from engine.codec import VersionRef
from engine.native_handles import registration
from tests.support.generation_releases import example, resealed
from tests.support.paths import REPO_ROOT

MINTERS = {
    "canonical commits": "engine/canonical_commits/artifacts.py",
    "canonical content": "engine/canonical_content/staging.py",
    "native handles": "engine/native_handles/registration.py",
    "repair runs": "engine/repair_runs/plans.py",
    "canonical projections": "engine/canonical_projections/record_store.py",
    "generation releases": "engine/generation_releases/record_store.py",
    "canonical segments": "engine/canonical_segments/record_store.py",
    "resolution candidates": "engine/resolution_candidates/record_store.py",
}
PRODUCER_REF = {"kind": "SubtypeValidator", "id": "v", "version": "1", "digest": "a" * 64}
OWNER_PACKAGES = (
    "engine.canonical_commits",
    "engine.canonical_content",
    "engine.native_handles",
    "engine.repair_runs",
    "engine.canonical_projections",
    "engine.generation_releases",
    "engine.canonical_segments",
    "engine.resolution_candidates",
)


class _IdleConnection:
    """A connection a phase checks for an open transaction but never queries."""

    closed = False
    info = SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.INTRANS)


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


def test_the_kernels_writer_stores_only_its_records_and_only_from_its_own_writes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The kernel's closure writer stores only the transaction's own kinds, only while an
    acceptance runs on the connection and outside its subtype phases; the native owner's writer
    stores no other owner's reserved kind (all refused before the connection is touched)."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    receipt = seal_artifact({"note": "x"}, "CommitGroupReceipt", "receipt:x")
    unreserved = seal_artifact({"note": "x"}, "FixtureRecord", "fixture:x")
    conn: Any = _IdleConnection()

    def store(record: dict[str, Any]) -> str:
        with pytest.raises(CommitRefusal) as caught:
            kernel_artifacts._store_kernel_record(
                conn, "A", record, producer_ref={}, retention_ref="r", recorded_at=now
            )
        return caught.value.code

    assert store(receipt) == "artifact_kind_owned"  # no acceptance runs
    monkeypatch.setattr(phase_guard, "_require_unwritten", lambda conn, state: None)
    with phase_guard.guarding(
        conn, ["A"], validator=VersionRef.from_json(PRODUCER_REF), validator_type=object
    ) as guard:
        assert store(unreserved) == "artifact_kind_owned"
        with guard.phase(conn):
            assert store(receipt) == "artifact_kind_owned"  # a subtype phase is running
    foreign = seal_artifact({"note": "x"}, "PartitionContent", "foreign")
    with pytest.raises(CommitRefusal) as caught:
        registration._store_attachment(None, "A", foreign, PRODUCER_REF, "r", now)
    assert caught.value.code == "artifact_kind_owned"


def test_the_native_writer_stores_nothing_outside_its_registration() -> None:
    """Re-review MINOR-4 (probe P8): the native owner's writer was a module-level function any
    importer could call to store a reserved ``NativeHandleAttachment`` under the native seal;
    outside the owner's own registration flow it is refused before the connection is touched."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    attachment = seal_artifact({"note": "x"}, "NativeHandleAttachment", "attachment:x")
    with pytest.raises(CommitRefusal) as caught:
        registration._store_attachment(object(), "A", attachment, PRODUCER_REF, "r", now)
    assert (caught.value.code, caught.value.disposition) == ("artifact_kind_owned", "forbidden")


# One case per condition of the native writer (re-review MINOR-5, NIT-E, ADR-200 §7): each breaks
# exactly one condition while every other holds, so each refusal pins its own condition.
WRITER_CASES = (
    "other-kind",
    "artifact-not-a-mapping",
    "no-registration-slot",
    "another-registrations-slot",
    "not-the-registrations-then",
    "no-acceptance",
    "between-phases",
    "replayed",
    "other-validator-type",
    "other-producer",
    "producer-not-a-mapping",
)


@pytest.mark.parametrize("case", ("all-hold", *WRITER_CASES))
def test_each_condition_of_the_native_writer_refuses_alone(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """Both earlier probes called the writer with no acceptance running, so every condition but
    the first was redundant there and its removal survived. Here the acceptance's view and the
    kernel's store are stand-ins (the integration paths run the all-true case): with every
    condition holding the writer stores; breaking any one alone is ``artifact_kind_owned``
    before the store is reached. The writer is bound to the registration's own ``then``
    (``registration._writing``, entered only by ``_phase``), not to any post-assignment phase."""
    from types import MappingProxyType

    from engine.native_handles import validator as native_validator
    from engine.native_handles.validator import NativeRegistrationValidator

    now = datetime(2026, 1, 1, tzinfo=UTC)
    conn: Any = object()
    record: Any = seal_artifact({"note": "x"}, "NativeHandleAttachment", "attachment:x")
    producer_ref: Any = dict(PRODUCER_REF)
    view: Any = phase_guard.PhaseView(
        True, frozenset({"A"}), MappingProxyType({"A": 2}), VersionRef.from_json(PRODUCER_REF),
        NativeRegistrationValidator,
    )  # fmt: skip
    slot = native_validator._Slot("fingerprint")
    active, writing = slot, slot
    if case == "other-kind":
        record = seal_artifact({"note": "x"}, "FixtureRecord", "attachment:x")
    elif case == "artifact-not-a-mapping":
        record = dict(record, artifact="NativeHandleAttachment")
    elif case == "no-registration-slot":
        active = None
    elif case == "another-registrations-slot":
        active = native_validator._Slot("fingerprint")
    elif case == "not-the-registrations-then":
        writing = None
    elif case == "no-acceptance":
        view = None
    elif case == "between-phases":
        view = dataclasses.replace(view, in_phase=False)
    elif case == "replayed":
        view = dataclasses.replace(view, cuts=None)
    elif case == "other-validator-type":
        view = dataclasses.replace(view, validator_type=object)
    elif case == "other-producer":
        producer_ref = dict(PRODUCER_REF, id="other")
    elif case == "producer-not-a-mapping":
        producer_ref = "SubtypeValidator"
    stored: list[str] = []
    monkeypatch.setattr(registration, "active_phase", lambda c: view if c is conn else None)
    monkeypatch.setattr(
        registration, "store_artifact", lambda c, scope, *args, **kwargs: stored.append(scope)
    )
    token = native_validator._ACTIVE.set(active)
    try:
        with contextlib.ExitStack() as stack:
            if writing is not None:
                stack.enter_context(registration._writing(conn, writing))
            if case == "all-hold":
                registration._store_attachment(conn, "A", record, producer_ref, "r", now)
                assert stored == ["A"]
                return
            with pytest.raises(CommitRefusal) as caught:
                registration._store_attachment(conn, "A", record, producer_ref, "r", now)
    finally:
        native_validator._ACTIVE.reset(token)
    assert (caught.value.code, caught.value.disposition) == ("artifact_kind_owned", "forbidden")
    assert stored == []


def _closure_seal(writer: Any) -> ProducerSeal:
    """The one seal in a writer's closure, by deliberate reflection (the stated residual)."""
    seals = [
        cell.cell_contents
        for cell in writer.__closure__ or ()
        if type(cell.cell_contents) is ProducerSeal
    ]
    assert len(seals) == 1
    return seals[0]


def _writers() -> dict[str, Any]:
    from engine.canonical_content import stage_content
    from engine.canonical_projections import record_store
    from engine.canonical_segments import record_store as segment_records
    from engine.generation_releases import record_store as release_records
    from engine.repair_runs import plans
    from engine.resolution_candidates import record_store as candidate_records

    return {
        "canonical commits": kernel_artifacts._store_kernel_record,
        "canonical content": stage_content,
        "native handles": registration._store_attachment,
        "repair runs": plans.store_record,
        "canonical projections": record_store.store_record,
        "generation releases": release_records.store_record,
        "canonical segments": segment_records.store_record,
        "resolution candidates": candidate_records.store_record,
    }


@pytest.mark.parametrize("owner", sorted(MINTERS))
def test_each_owners_seal_writes_its_own_and_unreserved_kinds_only(owner: str) -> None:
    """Re-review NIT-5: the removed ``test_the_owner_seals_write_their_reserved_kinds`` covered
    all three owners; the kernel's and the content owner's seals were left to integration paths.
    Each owner's one seal (taken from its writer's closure) names its owner for its own reserved
    kinds and for an unreserved kind, and is refused for every other owner's kind."""
    seal = _closure_seal(_writers()[owner])
    assert kernel_artifacts._producer_name(seal, "FixtureRecord") == owner
    for kind, producer in sorted(ARTIFACT_KIND_PRODUCERS.items()):
        if producer == owner:
            assert kernel_artifacts._producer_name(seal, kind) == owner
            continue
        with pytest.raises(CommitRefusal) as caught:
            kernel_artifacts._producer_name(seal, kind)
        assert caught.value.code == "artifact_kind_owned", kind


def test_a_producer_binds_its_validator_type_once_and_only_with_its_seal() -> None:
    """ADR-197 §4: the content owner bound ``ContentValidator`` at import; no second binding,
    and nothing but a minted seal binds."""
    from engine.canonical_content import ContentValidator

    seal = _closure_seal(_writers()["canonical content"])
    with pytest.raises(RuntimeError, match="already bound"):
        bind_producer_validator(seal, ContentValidator)
    forged = object.__new__(ProducerSeal)
    object.__setattr__(forged, "name", "native handles")
    with pytest.raises(TypeError):
        bind_producer_validator(forged, object)


def test_the_guards_counter_is_issued_once() -> None:
    """Re-review MINOR-3 (probe P9): the counting call is the kernel path's alone; the guard's
    view is immutable and holds no counting call."""
    with pytest.raises(RuntimeError, match="already issued"):
        phase_guard.counter()
    fields = {f.name for f in dataclasses.fields(phase_guard.PhaseView)}
    assert fields == {"in_phase", "owning_scopes", "cuts", "validator", "validator_type"}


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


def test_a_record_with_a_profile_of_its_own_is_stored_as_it_is_or_not_at_all() -> None:
    """``release-record/1`` (ADR-330 §3): the whole manifest, its digest beside it, and only with
    the seal of its producer. No sealed artifact takes the place of it."""
    seal, now = _closure_seal(_writers()["generation releases"]), datetime(2026, 1, 1, tzinfo=UTC)
    written: list[Any] = []

    class Keeps(_IdleConnection):
        def execute(self, query: bytes, params: Any) -> Any:
            written.append(params)
            return SimpleNamespace(rowcount=1)

    conn: Any = Keeps()
    given: Any = {"producer_ref": PRODUCER_REF, "retention_ref": "r", "recorded_at": now}
    kind, manifest = "EngineReleaseManifest", resealed(example())

    def refused(act: Any) -> str:
        with pytest.raises(CommitRefusal) as caught:
            act()
        return caught.value.code

    def exact(named: str, record: Any, producer: Any = seal) -> Any:
        return store_exact_record(conn, "A", named, "r-1", record, producer=producer, **given)

    assert refused(lambda: exact("FixtureRecord", manifest)) == "artifact_profile"
    assert refused(lambda: exact(kind, manifest, "fixture subtype")) == "artifact_kind_owned"
    other = manifest | {"fingerprint": "a" * 64}  # not the one of its own members
    assert refused(lambda: exact(kind, other)) == "artifact_shape"
    sealed = seal_artifact({"manifest": manifest}, kind, "r-1")

    def artifact() -> Any:
        return store_artifact(conn, "A", sealed, producer=seal, **given)

    assert refused(artifact) == "artifact_profile" and written == []
    ref = exact(kind, manifest)
    (row,) = written
    assert json.loads(row[6]) == manifest  # with nothing added
    assert row[7:10] == (ref.digest, "release-record/1", "engine-cjson/1")
