"""AC1/AC3 offline: the manifest is exactly FUND01.1's base + the original tail, in order.

The original J1 SQL and the reviewed packet copy are frozen documents in this repository, so
comparing against them asserts a fixed artifact, not a living record.
"""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

import engine.foundation.fund01_1.artifact as base_artifact
import engine.foundation.fund01_2 as fund01_2
from engine.foundation.fund01_1 import (
    BASE,
    LATER_GUARDS,
    BaseArtifact,
    BaseIntegrityError,
    assembly_binding,
    declared_objects,
    load_base,
    split_statements,
    verify_assembly_binding,
)
from engine.foundation.fund01_2 import (
    INTEGRATED,
    TAIL,
    TYPED_DOCUMENT_PROJECTIONS,
    ManifestIntegrityError,
    assemble,
    assemble_from,
    declared_function_bodies,
)
from engine.foundation.fund01_2 import manifest as manifest_module

ROOT = Path(__file__).resolve().parents[4]
ORIGINAL = ROOT / "docs/research/J1_artifacts/P01_schema.sql"
PACKET = ROOT / "docs/build/planning/v09/packets/FUND01.2"


def original_bytes() -> bytes:
    data = ORIGINAL.read_bytes()
    assert hashlib.sha256(data).hexdigest() == INTEGRATED.sha256, "original J1 SQL changed"
    return data


def test_tail_is_exactly_the_original_line_range_and_the_packet_copy() -> None:
    lines = original_bytes().splitlines(keepends=True)
    tail = manifest_module.load_tail_bytes()
    assert tail == b"".join(lines[TAIL.source_first_line - 1 : TAIL.source_last_line])
    assert tail == (PACKET / "P01_schema-1214-1853.sql").read_bytes()
    recipe = json.loads((PACKET / "recipe.json").read_text())
    (sql_recipe,) = [r for r in recipe["prose_recipe"] if r.get("output")]
    assert sql_recipe["lines"] == [TAIL.source_first_line, TAIL.source_last_line]
    assert sql_recipe["extract_sha256"] == TAIL.sha256
    assert sql_recipe["sha256"] == INTEGRATED.sha256


def test_full_sha_is_the_contract_sql_identity() -> None:
    contracts = json.loads((PACKET / "contracts.json").read_text())
    (sql_root,) = [r for r in contracts["roots"] if r["source"]["selector"] == "/sql"]
    assert sql_root["value"]["sha256"] == INTEGRATED.sha256 == BASE.source_sha256


def test_assembly_is_the_original_file_in_original_order() -> None:
    manifest = assemble()
    original = original_bytes()
    assert manifest.sql == original
    assert len(manifest.sql) == INTEGRATED.byte_length
    expected = split_statements(original.decode())
    assert [s.text for s in manifest.statements] == [s.text for s in expected]
    assert [e.ordinal for e in manifest.entries] == list(range(1, INTEGRATED.statement_count + 1))
    assert manifest.base_statements == load_base().statements
    assert [e.segment for e in manifest.entries] == (
        ["base"] * BASE.statement_count + ["tail"] * TAIL.statement_count
    )
    assert manifest.tail_statements[0].start_line == TAIL.source_first_line
    assert manifest.tail_statements[-1].end_line == TAIL.source_last_line


def test_manifest_stores_the_fund01_1_assembly_binding() -> None:
    record = assemble().record()
    assert record["base_binding"] == assembly_binding()
    verify_assembly_binding(record["base_binding"])  # type: ignore[arg-type]
    assert record["sha256"] == INTEGRATED.sha256
    assert record["sequence_sha256"] == INTEGRATED.sequence_sha256


def test_g2_ddl_is_never_concatenated_a_second_time() -> None:
    texts = [s.text for s in assemble().statements]
    assert sum(t.endswith("CREATE SCHEMA g2_contract;") for t in texts) == 1
    assert sum("CREATE TABLE g2_contract.tenant (" in t for t in texts) == 1


def test_later_guards_are_declared_by_the_assembled_tail() -> None:
    manifest = assemble()
    tail = declared_objects(manifest.tail_statements)
    for guard in LATER_GUARDS:
        assert guard.name in getattr(tail, guard.kind), guard


def test_final_refund_capacity_body_is_the_tail_replacement() -> None:
    manifest = assemble()
    final = declared_function_bodies(manifest.statements)["j1_contract.check_refund_capacity"]
    base = declared_function_bodies(manifest.base_statements)["j1_contract.check_refund_capacity"]
    assert final != base
    assert "current_refund_invoice(NEW.invoice_key)" in final
    assert "current_refund_invoice" not in base
    signature = "FUNCTION j1_contract.check_refund_capacity()"
    replacements = [s for s in manifest.tail_statements if signature in s.text]
    assert len(replacements) == 1 and "CREATE OR REPLACE FUNCTION" in replacements[0].text


def test_declared_function_bodies_cover_every_declared_function() -> None:
    manifest = assemble()
    assert (
        set(declared_function_bodies(manifest.statements))
        == declared_objects(manifest.statements).functions
    )


# --- refusals: missing/changed base, missing/changed tail, reordered/duplicated statements ---


def test_missing_tail_is_refused() -> None:
    with pytest.raises(ManifestIntegrityError, match="missing tail"):
        assemble_from(load_base(), b"")


def test_changed_tail_byte_is_refused() -> None:
    tail = bytearray(manifest_module.load_tail_bytes())
    tail[-10] ^= 0x01
    with pytest.raises(ManifestIntegrityError, match="tail bytes changed"):
        assemble_from(load_base(), bytes(tail))


def test_reordered_tail_statements_are_refused() -> None:
    lines = manifest_module.load_tail_bytes().splitlines(keepends=True)
    swapped = b"".join([lines[0], lines[2], lines[1], *lines[3:]])  # two catalog rows swapped
    assert sorted(swapped) == sorted(b"".join(lines))
    with pytest.raises(ManifestIntegrityError, match="tail bytes changed"):
        assemble_from(load_base(), swapped)


def test_duplicated_tail_statement_is_refused() -> None:
    tail = manifest_module.load_tail_bytes()
    with pytest.raises(ManifestIntegrityError, match="tail bytes changed"):
        assemble_from(load_base(), tail + tail.splitlines(keepends=True)[-1])


def test_changed_base_is_refused_even_if_handed_over_unverified() -> None:
    base = load_base()
    forged_sql = base.sql.replace(b"(", b"( ", 1)
    forged = BaseArtifact(identity=base.identity, sql=forged_sql, statements=base.statements)
    with pytest.raises(ManifestIntegrityError, match="not the original"):
        assemble_from(forged, manifest_module.load_tail_bytes())


def test_changed_or_missing_packaged_base_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    original = base_artifact._read_packaged_bytes()
    monkeypatch.setattr(base_artifact, "_read_packaged_bytes", lambda: original[:-2] + b"X\n")
    with pytest.raises(BaseIntegrityError, match="base bytes changed"):
        assemble()
    monkeypatch.setattr(base_artifact, "_read_packaged_bytes", lambda: b"")
    with pytest.raises(BaseIntegrityError):
        assemble()


def test_a_split_that_differs_from_the_pinned_sequence_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The sequence digest pins the statement list itself, independently of the file hash."""
    pinned = manifest_module.INTEGRATED
    other = type(pinned)(**{**_fields(pinned), "sequence_sha256": "0" * 64})
    monkeypatch.setattr(manifest_module, "INTEGRATED", other)
    with pytest.raises(ManifestIntegrityError, match="sequence digest"):
        assemble()


def _fields(identity: Any) -> dict[str, Any]:
    return {name: getattr(identity, name) for name in identity.__dataclass_fields__}


# --- typed guards: the contract map and the SQL that enforces it ------------------------


def test_typed_projections_equal_the_j1_contract() -> None:
    contracts = json.loads((PACKET / "contracts.json").read_text())
    (root,) = [
        r for r in contracts["roots"] if r["source"]["selector"] == "/typed_document_projections"
    ]
    assert root["value"] == TYPED_DOCUMENT_PROJECTIONS


def test_every_typed_projection_has_one_tail_trigger_and_a_catalog_row() -> None:
    trigger = re.compile(
        r"CREATE TRIGGER \w+ BEFORE INSERT OR UPDATE ON j1_contract\.(\w+) FOR EACH ROW EXECUTE"
        r" FUNCTION j1_contract\.typed_document_reference\('(\w+)','([\w.]+)'\);"
    )
    found = [m.groups() for s in assemble().tail_statements if (m := trigger.fullmatch(s.text))]
    expected = {
        (table, column, record_type)
        for table, columns in TYPED_DOCUMENT_PROJECTIONS.items()
        for column, record_type in columns.items()
    }
    assert len(found) == len(set(found)) and set(found) == expected
    catalogued = {
        m.group(1)
        for s in assemble().tail_statements
        if (m := re.match(r"INSERT INTO j1_contract\.schema_catalog VALUES \('([^']+)'", s.text))
    }
    assert {record_type for _, _, record_type in expected} <= catalogued


# --- AC-DISABLED: only library/migration/test entrypoints --------------------------------


def test_only_library_and_migration_entrypoints_are_published() -> None:
    package = Path(fund01_2.__file__).parent
    assert not (package / "__main__.py").exists()
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "scripts" not in pyproject["project"] and "entry-points" not in pyproject["project"]
    callables = {name for name in fund01_2.__all__ if name[0].islower()}
    assert callables == {
        "assemble",
        "assemble_from",
        "declared_function_bodies",
        "definition_digest",
        "dry_run",
        "install",
        "installed_definition",
        "installed_function_bodies",
        "installed_typed_projections",
        "preflight_problems",
        "require_complete_installation",
        "verify_installation",
        "verify_installation_evidence",
    }
