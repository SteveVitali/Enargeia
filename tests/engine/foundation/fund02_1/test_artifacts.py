"""AC1 offline: the packaged successor SQL is the exact accepted bytes plus exactly the declared
AM-01 amendment, in order, and every installer-side declaration (source amendment, deferred
bodies, D201 handle registration) is derived, not guessed."""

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
    SOURCE_AMENDMENTS,
    SUCCESSORS,
    SuccessorIntegrityError,
    apply_source_amendments,
    load_successor,
    verify_artifact_bytes,
)
from engine.foundation.fund02_1 import artifacts as artifacts_module
from engine.foundation.fund02_1.artifacts import (
    AM_01,
    DeferredBodyCheck,
    deferred_body_check,
    sequence_digest,
    statement_sha256,
)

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
def test_packaged_bytes_are_the_unchanged_source_plus_exactly_the_declared_amendments(
    identity: object,
) -> None:
    assert isinstance(identity, artifacts_module.SqlArtifactIdentity)
    packaged = (ROOT / identity.artifact_path).read_bytes()
    source = (ROOT / identity.source_path).read_bytes()
    assert source == PACKET_COPIES[identity.name].read_bytes()  # sources stay byte-identical
    assert hashlib.sha256(source).hexdigest() == identity.source_sha256
    assert packaged == apply_source_amendments(source, identity.name)
    assert hashlib.sha256(packaged).hexdigest() == identity.sha256
    if identity.name == "d201_schema":
        assert packaged == source and identity.sha256 == identity.source_sha256


def test_am01_is_exactly_one_substitution_in_overlay_statement_59() -> None:
    """The ADR-014 delta table: one occurrence, one line, old/new statement digests."""
    (amendment,) = SOURCE_AMENDMENTS
    assert amendment == AM_01 and amendment.artifact == "platform_overlay"
    source = (ROOT / PLATFORM_OVERLAY.source_path).read_bytes()
    packaged = (ROOT / PLATFORM_OVERLAY.artifact_path).read_bytes()
    assert source.count(amendment.old) == 1 and packaged.count(amendment.old) == 0
    assert packaged.count(amendment.new) == 1
    assert amendment.new == amendment.old.replace(b"<> CASE", b"<> (CASE") + b")"
    assert len(packaged) - len(source) == 2
    differing = [
        n for n, (a, b) in enumerate(zip(source.split(b"\n"), packaged.split(b"\n"), strict=True))
        if a != b
    ]  # fmt: skip
    assert differing == [amendment.line - 1]
    assert amendment.source_sha256 == PLATFORM_OVERLAY.source_sha256
    before = verify_artifact_bytes(
        source,
        dataclasses.replace(
            PLATFORM_OVERLAY,
            sha256=PLATFORM_OVERLAY.source_sha256,
            byte_length=len(source),
            sequence_sha256="97a70b250c526c98038683f1c302d132988bb8b21f8ef3f9488fbbc9de54cb16",
        ),
    )
    after = load_successor()[0]
    old_stmt = before.statements[amendment.ordinal - 1]
    new_stmt = after.statements[amendment.ordinal - 1]
    assert (old_stmt.start_line, old_stmt.end_line) == (new_stmt.start_line, new_stmt.end_line)
    assert old_stmt.start_line <= amendment.line <= old_stmt.end_line
    assert statement_sha256(old_stmt) == amendment.old_statement_sha256
    assert statement_sha256(new_stmt) == amendment.new_statement_sha256
    assert new_stmt.text.startswith("CREATE FUNCTION platform_contract.check_page_tokens()")
    unchanged = [
        (a.text, b.text)
        for a, b in zip(before.statements, after.statements, strict=True)
        if a.ordinal != amendment.ordinal
    ]
    assert all(a == b for a, b in unchanged)


@pytest.mark.parametrize(
    "mutate",
    [lambda b: b + b"-- x\n", lambda b: b.replace(AM_01.old, b"<> CASE")],
    ids=["appended byte", "old bytes removed"],
)
def test_an_amendment_against_other_source_bytes_is_refused(mutate: object) -> None:
    assert callable(mutate)
    source = (ROOT / PLATFORM_OVERLAY.source_path).read_bytes()
    with pytest.raises(SuccessorIntegrityError, match="source is not the pinned one"):
        apply_source_amendments(mutate(source), "platform_overlay")


def test_an_amendment_whose_old_bytes_do_not_occur_exactly_once_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = (ROOT / PLATFORM_OVERLAY.source_path).read_bytes()
    twice = dataclasses.replace(AM_01, old=b"platform_contract")
    monkeypatch.setattr(artifacts_module, "SOURCE_AMENDMENTS", (twice,))
    with pytest.raises(SuccessorIntegrityError, match="exactly once"):
        apply_source_amendments(source, "platform_overlay")


def test_the_packet_recipe_pins_the_same_source_digests() -> None:
    recipe = json.loads((PACKET / "recipe.json").read_text())
    pinned = {r["output"]: r["extract_sha256"] for r in recipe["prose_recipe"] if "output" in r}
    assert pinned == {
        "platform_overlay-1-1123.sql": PLATFORM_OVERLAY.source_sha256,
        "D201-schema-1-924.sql": D201_SCHEMA.source_sha256,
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


def test_no_body_check_is_deferred_after_am01() -> None:
    """AM-01 made check_page_tokens compile, so no statement runs with body checks off."""
    assert DEFERRED_BODY_CHECKS == ()
    assert all(
        deferred_body_check(a.identity.name, s) is None
        for a in load_successor()
        for s in a.statements
    )


def test_a_declared_deferral_that_no_longer_matches_its_statement_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The mechanism stays: a future deferral is a declared record bound to exact bytes."""
    statement = load_successor()[0].statements[AM_01.ordinal - 1]
    check = DeferredBodyCheck(
        artifact="platform_overlay",
        ordinal=statement.ordinal,
        start_line=statement.start_line,
        statement_sha256=statement_sha256(statement),
        function="platform_contract.check_page_tokens()",
        reason="test-only declared deferral",
    )
    monkeypatch.setattr(artifacts_module, "DEFERRED_BODY_CHECKS", (check,))
    assert deferred_body_check("platform_overlay", statement) == check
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
        "apply_source_amendments",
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
