"""What the landed owners answer the assertion handler, without a database: the ontology's
signature check and what stays unknown (AC2; D-SEM04E-4)."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from engine.ontology import OntologyRegistry
from engine.semantic_acceptance import OntologySignatures, StoredEvidence
from engine.semantic_acceptance import owners as landed
from tests.engine.ontology.support import REALM, activated
from tests.support.canonical_commits import TENANT
from tests.support.ontology import permits
from tests.support.semantic_eligibility import RELATION, STATUS

CONTEXT: Any = SimpleNamespace(
    tenant_id=TENANT, union=SimpleNamespace(base_snapshot=(("A", 1), ("B", 1)))
)


class Asked:
    """Another owner's answers, each naming itself."""

    def placed(self, *_: Any) -> Any:
        return "placed"

    def located(self, *_: Any) -> Any:
        return "located"


def test_what_nobody_records_stays_unknown() -> None:
    alone, helped = StoredEvidence(), StoredEvidence(Asked())  # type: ignore[arg-type]
    connection: Any = None
    assert alone.placed(connection, STATUS, {}, CONTEXT) is None
    assert alone.located(connection, (), STATUS, {}, CONTEXT) is None
    assert helped.placed(connection, STATUS, {}, CONTEXT) == "placed"
    assert helped.located(connection, (), STATUS, {}, CONTEXT) == "located"


def observation(**changes: Any) -> dict[str, Any]:
    policy = {"id": "scenario-field-policy", "version": "1"}
    scope = {"source_jurisdictions": ["scenario-jurisdiction"]}
    return {
        "resource_ref": {"id": "synthetic-resource", "version": "1"},
        "fields": {"status": {"policy_ref": policy}},
        "policy_binding": {"f1_evaluation": {"request_scope": scope}},
        "observation_clock": STATUS["observation_clocks"][0]["clock"],
    } | changes


@pytest.fixture
def stored(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """What the native owner holds: (scope, body) by observation ID."""
    held: dict[str, Any] = {"native-v2-1": ("A", observation())}
    monkeypatch.setattr(
        landed, "read_observation", lambda _, tenant, name: held.get(name) if tenant == TENANT
        else None,
    )  # fmt: skip
    return held


def test_the_capture_clock_is_the_accepted_observations(stored: dict[str, Any]) -> None:
    entry, connection = STATUS["observation_clocks"][0], None
    clock = StoredEvidence().clock(connection, entry["observation_ref"], CONTEXT)  # type: ignore[arg-type]
    assert clock == entry["clock"]
    for ref in ({"kind": "C201.NativeObservationV2", "id": "none"},
                {"kind": "F2.NativeObservation", "id": "native-v2-1"}):  # fmt: skip
        assert StoredEvidence().clock(connection, ref, CONTEXT) is None  # type: ignore[arg-type]
    stored["native-v2-1"] = ("C", observation())  # a scope the change does not read
    assert StoredEvidence().clock(connection, entry["observation_ref"], CONTEXT) is None  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, True),
        ({"resource_ref": {"id": "synthetic-resource", "version": "2"}}, False),
        ({"fields": {"status": {"policy_ref": {"id": "another", "version": "1"}}}}, False),
        ({"policy_binding": {"f1_evaluation": {"request_scope": {
            "source_jurisdictions": ["elsewhere"]}}}}, False),
    ],
)  # fmt: skip
def test_a_bound_use_covers_the_evidence_or_does_not(
    stored: dict[str, Any], changes: Any, expected: bool
) -> None:
    body = copy.deepcopy(dict(STATUS))
    use = body["current_policy_binding"]["f1_evaluation"]["request_scope"]
    use["field_policy_versions"] = [{"id": "scenario-field-policy", "version": "1"}]
    stored["native-v2-1"] = ("A", observation(**changes))
    connection: Any = None
    assert StoredEvidence().covered(connection, body, CONTEXT) is expected
    other = copy.deepcopy(body["support"][0])
    other["observation_ref"]["id"] = "unknown-observation"
    body["contrary"] = [other]
    assert StoredEvidence().covered(connection, body, CONTEXT) is None


def test_a_reference_that_names_no_accepted_assertion_is_unknown() -> None:
    connection: Any = None
    for ref in (
        {"kind": "source_record", "id": "a"},
        {"kind": "AnotherArtifact", "id": "a", "version": "1", "digest": "0" * 64},
    ):
        assert StoredEvidence().replaced(connection, ref, STATUS, {}, CONTEXT) is None  # fmt: skip


class Registry:
    def resolve_predicate(self, realm: str, name: str, version: str) -> None:
        return None

    resolve_type = resolve_predicate


def test_a_predicate_the_ontology_does_not_know_is_unknown_not_wrong() -> None:
    """The pinned journey's predicates are fixture names, not a registered module's."""
    signatures = OntologySignatures(Registry())  # type: ignore[arg-type]
    for body in (STATUS, RELATION):
        assert signatures.conforms("synthetic", body, {}) is None
    assert signatures.conforms("synthetic", STATUS | {"polarity": 0.5}, {}) is False


def test_a_registered_signature_is_kept_or_broken() -> None:
    """Over the real registry: its own answer, carried through."""
    registry = OntologyRegistry()
    activated(registry, permits())
    signatures = OntologySignatures(registry)
    body = copy.deepcopy(dict(STATUS)) | {
        "subject": {"kind": "entity", "id": "permit-0007", "identity_scope": "permit",
                    "type": {"id": "permits/permit", "version": "1"}},
        "predicate": {"id": "permits/work_status", "version": "1"},
        "value": {"kind": "literal", "literal": {"kind": "concept", "id": "status/issued",
                                                 "version": "1"}},
        "output_grain": "permit",
    }  # fmt: skip
    day = {"domain": "date", "literal": "2026-01-02", "precision": "day", "timezone_basis": None}
    body["valid_extent"] = {
        "shape": "state_interval", "lower": day, "upper": None, "lower_state": "known",
        "upper_state": "unbounded", "bounds": "[)", "uncertainty_reason": None,
    }  # fmt: skip
    assert signatures.conforms(REALM, body, {}) is True
    wrong = body | {"value": {"kind": "literal", "literal": {"kind": "text", "value": "Issued"}}}
    assert signatures.conforms(REALM, wrong, {}) is False
    assert signatures.conforms("another-realm", body, {}) is None
