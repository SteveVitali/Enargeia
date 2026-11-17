"""AC-AUTH: every interpreted/hashed body is in the materialized packet closure, and every
omitted producer body is reached only through its landed owner interface (FUND02, FUND04)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from engine.foundation.fund02.producers import FIXTURE_PYTHON_JSON_ASCII
from engine.foundation.fund03.authorization import UNAVAILABLE_UNTIL_OPS01
from engine.foundation.fund04 import Binding, GateFailure, PolicyRegistry, gate
from engine.foundation.fund04.records import VersionRef as PolicyVersionRef
from engine.semantics import sem00f
from engine.semantics.sem00f import source

PACKAGE = Path(sem00f.__file__).parent


def test_library_selections_are_exactly_the_packet_closure(packet_root: Any, document: Any) -> None:
    s0 = packet_root["sources"]["s0"]
    assert s0["path"] == sem00f.C202_SOURCE.path
    assert s0["original_sha256"] == sem00f.C202_SOURCE.sha256
    packet = [s for s in packet_root["selections"] if s["source"] == "s0"]
    assert [s["selector"] for s in packet] == list(sem00f.C202_SOURCE.selectors)
    for selection in packet:  # the packet carries the complete bodies, value for value
        assert selection["body"] == source.resolve_pointer(document, selection["selector"])


def test_interface_audit_has_no_unresolved_interpreted_root(
    interface_audit: Any, loaded: sem00f.PopulatedFixture
) -> None:
    assert interface_audit["ticket"] == "SEM00F"
    assert interface_audit["unresolved_interpreted_body_roots"] == []
    assert interface_audit["no_summary_substitution"] is True
    whole = interface_audit["fixture_schema_and_body_edges"][-1]
    assert whole["whole_journey_present"] is True
    assert whole["artifacts"] == loaded.report.local_artifacts
    assert whole["scenario_registry"] == loaded.report.external_registry_records


def test_the_fixture_codec_is_the_fund02_declared_one(document: Any) -> None:
    assert FIXTURE_PYTHON_JSON_ASCII.qualification == "fixture-only"
    assert FIXTURE_PYTHON_JSON_ASCII.definition == document["x_digest_contract"]["fixture_codec"]
    assert FIXTURE_PYTHON_JSON_ASCII.source.endswith("#/x_digest_contract/fixture_codec")


def test_no_second_serializer_digest_or_ref_parser_in_the_library() -> None:
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        assert "json.dumps" not in text and "canonical_hash" not in text, path.name
        if path.name != "source.py":  # source.py only pins the committed file's bytes
            assert "hashlib" not in text, path.name


def test_fixture_permits_never_become_an_executable_policy_binding(
    loaded: sem00f.PopulatedFixture,
) -> None:
    bindings = [r for r in loaded.registry if r.identity.kind == "PolicyBinding"]
    assert bindings
    for record in bindings:
        forged = Binding(record=record.body(), executable=True)
        assert forged.sealed is False  # FUND04 seals only bindings its own gate produced
    outcome = gate(
        None,
        act="derive",
        stage="intake",
        policy=PolicyRegistry(),
        control=UNAVAILABLE_UNTIL_OPS01,
        retention_ref=PolicyVersionRef("scenario-retention", "1"),
        retention_allowed=True,
        evidence_locator="sem00f:fixture",
        now=datetime(2026, 11, 12, 12, 15, tzinfo=UTC),
    )
    assert isinstance(outcome, GateFailure)
    assert outcome.record["execution_eligible"] is False
