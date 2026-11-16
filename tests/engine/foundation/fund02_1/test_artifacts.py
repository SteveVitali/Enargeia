"""AC1 offline: the packaged successor SQL is the exact accepted bytes, in order, and every
installer-side declaration (deferred body, D201 handle registration) is derived, not guessed."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import pytest

from engine.foundation.fund02_1 import (
    D201_CONTRACTS_PATH,
    D201_CONTRACTS_SCHEMA_ID,
    D201_CONTRACTS_SHA256,
    D201_HANDLE_REGISTRATION,
    D201_SCHEMA,
    DEFERRED_BODY_CHECKS,
    PLATFORM_OVERLAY,
    SUCCESSORS,
    SuccessorIntegrityError,
    load_successor,
    verify_artifact_bytes,
)
from engine.foundation.fund02_1 import artifacts as artifacts_module
from engine.foundation.fund02_1.artifacts import deferred_body_check, sequence_digest

ROOT = Path(__file__).resolve().parents[4]
PACKET = ROOT / "docs/build/planning/v09/packets/FUND02.1"
PACKET_COPIES = {
    "platform_overlay": PACKET / "platform_overlay-1-1123.sql",
    "d201_schema": PACKET / "D201-schema-1-924.sql",
}


def test_composition_order_is_overlay_then_d201() -> None:
    assert [a.name for a in SUCCESSORS] == ["platform_overlay", "d201_schema"]
    assert [a.identity for a in load_successor()] == [PLATFORM_OVERLAY, D201_SCHEMA]


@pytest.mark.parametrize("identity", SUCCESSORS, ids=lambda i: i.name)
def test_packaged_bytes_equal_the_accepted_source_and_the_ticket_packet(identity: object) -> None:
    assert isinstance(identity, artifacts_module.SqlArtifactIdentity)
    packaged = (ROOT / identity.artifact_path).read_bytes()
    assert packaged == (ROOT / identity.source_path).read_bytes()
    assert packaged == PACKET_COPIES[identity.name].read_bytes()
    assert hashlib.sha256(packaged).hexdigest() == identity.sha256


def test_the_packet_recipe_pins_the_same_source_digests() -> None:
    recipe = json.loads((PACKET / "recipe.json").read_text())
    pinned = {r["output"]: r["extract_sha256"] for r in recipe["prose_recipe"] if "output" in r}
    assert pinned == {
        "platform_overlay-1-1123.sql": PLATFORM_OVERLAY.sha256,
        "D201-schema-1-924.sql": D201_SCHEMA.sha256,
    }


@pytest.mark.parametrize("identity", SUCCESSORS, ids=lambda i: i.name)
def test_statements_cover_every_byte_in_original_order(identity: object) -> None:
    assert isinstance(identity, artifacts_module.SqlArtifactIdentity)
    artifact = next(a for a in load_successor() if a.identity == identity)
    assert [s.ordinal for s in artifact.statements] == list(range(1, identity.statement_count + 1))
    text = artifact.sql.decode()
    pos = 0
    for statement in artifact.statements:
        gap = text[pos : statement.start_offset]
        assert all(line.strip() == "" or line.strip().startswith("--") for line in gap.split("\n"))
        pos = statement.end_offset
    assert sequence_digest(artifact.statements) == identity.sequence_sha256


@pytest.mark.parametrize(
    ("label", "mutate", "match"),
    [
        ("changed byte", lambda b: b.replace(b"CHECK(", b"CHECK (", 1), "bytes changed"),
        ("truncated", lambda b: b[:-200], "bytes changed"),
        ("empty", lambda b: b"", "no bytes"),
    ],
)
@pytest.mark.parametrize("identity", SUCCESSORS, ids=lambda i: i.name)
def test_changed_or_missing_bytes_are_refused(
    identity: object, label: str, mutate: object, match: str
) -> None:
    assert isinstance(identity, artifacts_module.SqlArtifactIdentity) and callable(mutate)
    data = (ROOT / identity.artifact_path).read_bytes()
    with pytest.raises(SuccessorIntegrityError, match=match):
        verify_artifact_bytes(mutate(data), identity)


def test_reordered_statements_are_refused_even_with_a_matching_file_digest() -> None:
    """The sequence digest pins order independently of the whole-file SHA."""
    data = (ROOT / PLATFORM_OVERLAY.artifact_path).read_bytes()
    forged = dataclasses.replace(PLATFORM_OVERLAY, sequence_sha256="0" * 64)
    with pytest.raises(SuccessorIntegrityError, match="statement sequence"):
        verify_artifact_bytes(data, forged)


def test_a_missing_packaged_file_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    missing = dataclasses.replace(D201_SCHEMA, artifact_path=f"{D201_SCHEMA.artifact_path}.gone")
    monkeypatch.setattr(artifacts_module, "SUCCESSORS", (PLATFORM_OVERLAY, missing))
    with pytest.raises(SuccessorIntegrityError, match="missing successor artifact"):
        artifacts_module.load_successor()


def test_the_deferred_body_is_exactly_the_uncompilable_overlay_function() -> None:
    (check,) = DEFERRED_BODY_CHECKS
    overlay = load_successor()[0]
    statement = overlay.statements[check.ordinal - 1]
    assert statement.text.startswith(f"CREATE FUNCTION {check.function.removesuffix('()')}()")
    assert "<> CASE WHEN" in statement.text  # the unparenthesized CASE inside an IF condition
    assert deferred_body_check("platform_overlay", statement) == check
    assert all(
        deferred_body_check(a.identity.name, s) is None
        for a in load_successor()
        for s in a.statements
        if (a.identity.name, s.ordinal) != ("platform_overlay", check.ordinal)
    )


def test_a_deferred_body_that_no_longer_matches_its_statement_is_refused() -> None:
    (check,) = DEFERRED_BODY_CHECKS
    statement = load_successor()[0].statements[check.ordinal - 1]
    moved = dataclasses.replace(statement, text=statement.text + " ")
    with pytest.raises(SuccessorIntegrityError, match="no longer matches"):
        deferred_body_check("platform_overlay", moved)


def test_d201_handle_registration_is_derived_from_the_accepted_d201_contract() -> None:
    contract_bytes = (ROOT / D201_CONTRACTS_PATH).read_bytes()
    assert hashlib.sha256(contract_bytes).hexdigest() == D201_CONTRACTS_SHA256
    contract = json.loads(contract_bytes)
    assert contract["$id"] == D201_CONTRACTS_SCHEMA_ID
    uri, pointer = D201_HANDLE_REGISTRATION.schema_uri.split("#", 1)
    assert uri == contract["$id"] and pointer == "/$defs/SourceRecordHandleV2"
    definition = contract["$defs"]["SourceRecordHandleV2"]
    assert definition["properties"]["kind"] == {"const": "SourceRecordHandleV2"}
    # The D201 SQL comment: owner D201, identity_shape=id, tenant_private=false.
    comment = load_successor()[1].sql.decode()
    assert (
        "Installer registers D201.SourceRecordHandleV2, owner D201, identity_shape=id,\n"
        "-- tenant_private=false, exact D201 schema URI/digest" in comment
    )
    registration = dataclasses.astuple(D201_HANDLE_REGISTRATION)
    assert registration[:2] == ("D201.SourceRecordHandleV2", "D201")
    assert (D201_HANDLE_REGISTRATION.identity_shape, D201_HANDLE_REGISTRATION.tenant_private) == (
        "id",
        False,
    )


def test_the_accepted_d201_contract_digest_is_the_one_the_reviewed_packet_cites() -> None:
    cited = (ROOT / "docs/design/engine-phase2/D201-inputs.json").read_text()
    assert D201_CONTRACTS_SHA256 in cited


def test_registration_statement_quotes_every_value() -> None:
    statement = D201_HANDLE_REGISTRATION.insert_statement()
    assert statement == (
        "INSERT INTO g2_contract.schema_catalog VALUES ('D201.SourceRecordHandleV2', 'D201', "
        f"'{D201_CONTRACTS_SCHEMA_ID}#/$defs/SourceRecordHandleV2', '{D201_CONTRACTS_SHA256}', "
        "'id', false);"
    )
    hostile = dataclasses.replace(D201_HANDLE_REGISTRATION, record_type="x'); DROP --")
    assert "'x''); DROP --'" in hostile.insert_statement()


def test_only_library_and_migration_entrypoints_are_published() -> None:
    """AC-DISABLED: no CLI, server, handler or registry entrypoint; library/migration only."""
    import tomllib

    import engine.foundation.fund02_1 as fund02_1

    package = Path(fund02_1.__file__).parent
    assert not (package / "__main__.py").exists()
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "scripts" not in pyproject["project"] and "entry-points" not in pyproject["project"]
    callables = {name for name in fund02_1.__all__ if name[0].islower()}
    assert callables == {
        "dry_run",
        "install",
        "j1_delta_problems",
        "load_successor",
        "preflight_problems",
        "require_complete_installation",
        "verify_artifact_bytes",
        "verify_installation",
        "verify_installation_evidence",
    }
