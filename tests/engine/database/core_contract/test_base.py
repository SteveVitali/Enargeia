"""AC1/AC3 offline: exact base bytes, pinned original range, statement boundary, binding.

The original J1 SQL and the reviewed packet copy are frozen documents in this repository,
so comparing against them is an invariant, not a living-record pin.
"""

from __future__ import annotations

import dataclasses
import hashlib

import pytest

import engine.database.core_contract as core_contract
from engine.database.catalog_inventory import COMPLETENESS_GUARDS, declared_objects
from engine.database.core_contract import (
    BASE,
    BaseIntegrityError,
    assembly_binding,
    load_base,
    verify_assembly_binding,
    verify_base_bytes,
)
from engine.database.core_contract.base import ARTIFACT_RESOURCE
from engine.database.sql_script import split_statements
from tests.support.database.seams import replace_packaged_sql
from tests.support.paths import REPO_ROOT, packet

PACKET_COPY = packet("FUND01.1") / "P01_schema-1-1213.sql"


def original_lines() -> list[bytes]:
    data = (REPO_ROOT / BASE.source_path).read_bytes()
    assert hashlib.sha256(data).hexdigest() == BASE.source_sha256, "original J1 SQL changed"
    lines = data.splitlines(keepends=True)
    assert len(lines) == BASE.source_line_count
    return lines


def test_packaged_bytes_match_pinned_identity() -> None:
    artifact = load_base()
    assert hashlib.sha256(artifact.sql).hexdigest() == BASE.sha256
    assert len(artifact.sql) == BASE.byte_length
    assert (REPO_ROOT / BASE.artifact_path).read_bytes() == artifact.sql


def test_base_is_exactly_the_original_line_range() -> None:
    lines = original_lines()
    selected = b"".join(lines[BASE.source_first_line - 1 : BASE.source_last_line])
    assert load_base().sql == selected
    assert PACKET_COPY.read_bytes() == selected


def test_base_ends_on_a_whole_statement_boundary_of_the_original() -> None:
    """Splitting the full original equals splitting base and tail separately."""
    lines = original_lines()
    base = load_base()
    tail = b"".join(lines[BASE.source_last_line :]).decode()
    tail_statements = split_statements(tail, first_line=BASE.source_last_line + 1)
    whole = split_statements(b"".join(lines).decode())
    assert [s.text for s in whole] == [s.text for s in (*base.statements, *tail_statements)]
    assert [(s.start_line, s.end_line) for s in whole[: len(base.statements)]] == [
        (s.start_line, s.end_line) for s in base.statements
    ]
    assert base.statements[-1].end_line <= BASE.source_last_line < tail_statements[0].start_line


@pytest.mark.parametrize(
    "mutate",
    [
        lambda b: b[:-1],  # truncated
        lambda b: b + b"\n",  # appended
        lambda b: b.replace(b"g2_contract.tenant", b"g2_contract.tenanT", 1),  # one byte
        lambda b: b.replace(b"\n", b"\r\n"),  # line endings
        lambda b: b"",  # empty
    ],
)
def test_any_byte_change_is_rejected(mutate: object) -> None:
    data = load_base().sql
    with pytest.raises(BaseIntegrityError):
        verify_base_bytes(mutate(data))  # type: ignore[operator]


def test_identity_checks_statement_structure_not_only_hash() -> None:
    """A forged identity whose hash matches still needs whole statements in the pinned count."""
    data = load_base().sql
    forged = dataclasses.replace(BASE, statement_count=BASE.statement_count + 1)
    with pytest.raises(BaseIntegrityError, match="statements"):
        verify_base_bytes(data, forged)
    partial = data + b"SELECT 1\n"
    lying = dataclasses.replace(
        BASE,
        sha256=hashlib.sha256(partial).hexdigest(),
        byte_length=len(partial),
        line_count=BASE.line_count + 1,
    )
    with pytest.raises(BaseIntegrityError, match="complete statements"):
        verify_base_bytes(partial, lying)


def test_identity_is_frozen_and_denied() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        BASE.sha256 = "0" * 64  # type: ignore[misc]
    assert BASE.install_complete is False
    assert BASE.runtime_grants == ()
    assert BASE.completion_owner == "core-contract installer"


def test_assembly_binding_round_trips_and_detects_other_bytes() -> None:
    binding = assembly_binding()
    assert verify_assembly_binding(binding).sql == load_base().sql
    for key in binding:
        stale = dict(binding)
        stale[key] = "other" if isinstance(binding[key], str) else -1
        with pytest.raises(BaseIntegrityError, match=key):
            verify_assembly_binding(stale)
    with pytest.raises(BaseIntegrityError, match="fields"):
        verify_assembly_binding({**binding, "install_complete": True})


def test_changed_packaged_bytes_invalidate_a_recorded_binding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AC3: evidence recorded against the base stops verifying once the bytes change."""
    recorded = assembly_binding()
    changed = load_base().sql.replace(b"g2_contract.tenant", b"g2_contract.tenanT", 1)
    replace_packaged_sql(monkeypatch, core_contract, ARTIFACT_RESOURCE, lambda _: changed)
    with pytest.raises(BaseIntegrityError, match="base bytes changed"):
        verify_assembly_binding(recorded)
    with pytest.raises(BaseIntegrityError):
        load_base()


def test_binding_never_carries_a_completion_or_grant_claim() -> None:
    assert not {"install_complete", "runtime_grants"} & set(assembly_binding())


def test_later_guards_are_created_only_by_the_original_tail() -> None:
    lines = original_lines()
    tail = split_statements(b"".join(lines[BASE.source_last_line :]).decode())
    in_base = declared_objects(load_base().statements)
    in_tail = declared_objects(tail)
    for guard in COMPLETENESS_GUARDS:
        assert guard.name in getattr(in_tail, guard.kind), guard
        assert guard.name not in getattr(in_base, guard.kind), guard


def test_declared_inventory_reads_every_create_head() -> None:
    """Each statement whose head creates a named object is counted exactly once."""
    base = load_base()
    objects = declared_objects(base.statements)
    creates = [s for s in base.statements if "CREATE " in s.text.split("(")[0]]
    named = (
        sum(
            len(getattr(objects, kind))
            for kind in ("schemas", "domains", "tables", "views", "functions", "indexes")
        )
        + len(objects.triggers)
        + len(objects.policies)
    )
    assert named == len(creates)
    assert objects.rls_forced == objects.rls_enabled
    assert {p.rsplit(".", 1)[0] for p in objects.policies} == objects.rls_enabled
