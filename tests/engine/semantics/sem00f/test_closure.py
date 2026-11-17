"""AC-AUTH: every interpreted/hashed body is in the materialized packet closure, and every
omitted producer body is reached only through its landed owner interface (FUND02, FUND04)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.foundation.fund02.producers import FIXTURE_PYTHON_JSON_ASCII
from engine.foundation.fund04 import Binding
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


def test_fixture_policy_bindings_never_become_an_executable_binding(
    loaded: sem00f.PopulatedFixture,
) -> None:
    """SEM00F hands out plain JSON bodies; FUND04 seals only bindings its own gate produced."""
    bindings = [r for r in loaded.registry if r.identity.kind == "PolicyBinding"]
    assert bindings
    for record in bindings:
        body = record.body()
        assert type(body) is dict and body["f1_evaluation"]["result"] == "permit"
        forged = Binding(record=body, executable=True)
        assert forged.sealed is False


def test_the_e201_packet_selections_are_delegated_not_consumed(packet_root: Any) -> None:
    s1 = packet_root["sources"]["s1"]["path"]
    delegated = [s["selector"] for s in packet_root["selections"] if s["source"] == "s1"]
    # shared-http / authoring-storage owners (ADMIN01, FUND01/02/05); not read by SEM00F
    assert delegated == [
        "/x-semantic-guards",
        "/x-http-command-identity",
        "/x-precondition-protocol",
        "/x-authoring-storage",
    ]
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        assert s1 not in text and not any(sel in text for sel in delegated), path.name


def test_no_production_engine_module_imports_the_test_only_library() -> None:
    """Compensating control for the declared realm guard (ADR-016): only tests import it."""
    engine = PACKAGE.parents[1]
    for path in engine.rglob("*.py"):
        if PACKAGE in path.parents or "__pycache__" in path.parts:
            continue
        text = path.read_text()
        assert "semantics.sem00f" not in text and "import sem00f" not in text, path
