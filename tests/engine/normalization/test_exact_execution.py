"""The six exact D202 cases of the native-registered execution-AB: the operational request and its
expected result through the whole kernel, the consumer's expected rejections, the comparison rules
and the two schema-only cut-zero examples. Static synthetic fixture evidence only."""

from __future__ import annotations

import copy
import itertools
from functools import cache
from typing import Any

import pytest

from engine.normalization import NormalizationRefusal
from engine.normalization.documents import check_result, decode_request, effect_identity
from engine.schemas import D202, SchemaValidator, Selection, schema_registry
from engine.semantic_rules import plain
from tests.support.canonical_commits import _d202
from tests.support.normalization import (
    LICENCE,
    PERMIT,
    PERMIT_RECORD,
    NormalizationWorld,
    expected_result,
    request_document,
)
from tests.support.semantic_eligibility import AssertionWorld, content_context, item

# The two places where the kernel's result is not the documentary body of schema example 33, and
# why. Everything else is compared exactly.
#  * the abstention's wording: C202 leaves it free text; ours is the engine's own stable code;
#  * the status cell's policy reference: the example cites ``synthetic-field-policy`` where the
#    accepted observation it was read from (C202 ``primary_native_observation``) states
#    ``scenario-field-policy``. The native cell is copied unchanged from the accepted record.
OWN_WORDS = {
    ("emission_batch", "abstentions", 0, "reason"): "target_not_emitted:source_broader_than_target",
    ("emission_batch", "proposals", 0, "value", "value", "cell", "policy_ref", "id"):
        "scenario-field-policy",
}  # fmt: skip


def put(document: Any, path: tuple[Any, ...], value: Any) -> None:
    for step in path[:-1]:
        document = document[step]
    document[path[-1]] = value


def bijected(result: dict[str, Any], expected: dict[str, Any]) -> dict[str, Any]:
    """``result`` with its generated effect IDs mapped one to one onto the expected ones."""
    ours = [p["effect_id"] for p in result["emission_batch"]["proposals"]]
    theirs = [p["effect_id"] for p in expected["emission_batch"]["proposals"]]
    assert len(ours) == len(theirs) == len(set(ours)) == len(set(theirs))
    for proposal, name in zip(result["emission_batch"]["proposals"], theirs, strict=True):
        proposal["effect_id"] = name
    return result


def test_execution_ab_gives_exactly_the_expected_result(world: NormalizationWorld) -> None:
    run = world.run(exact=True)
    expected = expected_result()
    for path, value in OWN_WORDS.items():
        put(expected, path, value)
    assert not run.replayed
    assert bijected(plain(run.result), expected) == expected


def test_execution_ab_forbids_what_the_source_does_not_say(world: NormalizationWorld) -> None:
    """No review_pending claim, identity, current interval, commit or replacement."""
    proposals = plain(world.run().result)["emission_batch"]["proposals"]
    assert {p["predicate"]["id"] for p in proposals} == {
        "predicate.source_permit_status", "predicate.source_declared_shared_site",
    }  # fmt: skip
    for proposal in proposals:
        assert proposal["subject"] == {"kind": "source_record", "id": PERMIT_RECORD}
        assert proposal["valid_extent"]["shape"] == "unknown"
        assert proposal["knowledge_commit"] is None and proposal["replaces"] == []
        assert proposal["produced_at"] == world.execution["inference_at"]
    assert world.facts.lineages[0]["inputs"] == [
        {"kind": "C201.NativeObservationV2", "id": n} for n in (LICENCE, PERMIT)
    ]


def test_the_emitted_assertions_pass_the_landed_acceptance_check(world: NormalizationWorld) -> None:
    """Each proposal is one the eligibility owner accepts; its own ports are fixtures."""
    acceptance = AssertionWorld(world.chain)
    for proposal in plain(world.run().result)["emission_batch"]["proposals"]:
        acceptance.handler().judge(world.conn, content_context(), (item(proposal),))


def test_the_order_records_arrive_in_changes_nothing(world: NormalizationWorld) -> None:
    expected = plain(world.run().result)
    for request_order, batch_order in itertools.product((1, -1), repeat=2):
        other = NormalizationWorld()
        for member in ("observation_ids", "native_subject_bindings"):
            other.execution[member] = other.execution[member][::request_order]
        other.execution["native_batch_refs"] = other.execution["native_batch_refs"][::batch_order]
        result = plain(other.run().result)
        assert result["emission_batch"] == expected["emission_batch"]


REJECTIONS: dict[str, tuple[Any, str, str]] = {
    "a legacy record is no native subject": (
        lambda w: w.native.handles.pop(PERMIT_RECORD), "absent", "native_handle_absent",
    ),
    "a handle at commit zero": (
        lambda w: w.native.handles[PERMIT_RECORD].update(sequence=0), "invalid",
        "handle_not_committed",
    ),
    "a handle body of another commit scope": (
        lambda w: w.native.handles[PERMIT_RECORD]["body"]["created_commit"].update(scope_id="B"),
        "invalid", "created_commit_differs",
    ),
    "a binding before registration": (
        lambda w: w.native.handles[PERMIT_RECORD]["body"].update(created_at="2026-11-12T12:16:01Z"),
        "invalid", "binding_precedes_registration",
    ),
    "a base without a registration scope": (
        lambda w: (w.request["base_snapshot"].pop(), w.facts.head.pop()), "stale",
        "batch_scope_not_in_base",
    ),
}  # fmt: skip


@pytest.mark.parametrize("case", REJECTIONS)
def test_the_consumers_expected_rejections(world: NormalizationWorld, case: str) -> None:
    edit, kind, code = REJECTIONS[case]
    edit(world)
    with pytest.raises(NormalizationRefusal) as refused:
        world.run()
    assert (refused.value.kind, refused.value.code) == (kind, code)
    assert world.runs.rows == {}


@cache
def oracle() -> SchemaValidator:
    """The one validator over its registry extended with the D202 request root (test only)."""
    roots = [Selection(D202, f"/$defs/{n}") for n in ("NormalizeRequest", "ExecutionRequest")]
    return SchemaValidator(schema_registry().extend("NORMALIZE-REQUEST-TEST-ORACLE", roots))


def valid(instance: Any, definition: str) -> bool:
    where = (D202.uri, f"/$defs/{definition}")
    return oracle().validate(instance, *where, version=D202.version, digest=D202.sha256).valid


def test_the_cut_zero_examples_are_schema_only(world: NormalizationWorld) -> None:
    """Examples 8 and 9 decode and agree with each other, and the kernel does not run them."""
    request, result = (copy.deepcopy(_d202()["schema_examples"][i]["instance"]) for i in (8, 9))
    assert valid(request, "NormalizeRequest") and valid(result, "NormalizeResult")
    check_result(decode_request(request), result)
    world.request = request
    with pytest.raises(NormalizationRefusal) as refused:
        world.run(exact=True)
    assert (refused.value.kind, refused.value.code) == ("forbidden", "job_scope_not_in_base")


BROKEN: dict[str, Any] = {
    "a missing member": lambda r: r.pop("fence"),
    "an unknown member": lambda r: r.update(extra=1),
    "another type": lambda r: r.update(contract_type="NormalizeResult"),
    "an empty run": lambda r: r.update(run_id=""),
    "a fence of zero": lambda r: r.update(fence=0),
    "a fence that is a truth": lambda r: r.update(fence=True),
    "a negative generation": lambda r: r.update(cancellation_generation=-1),
    "a digest that is none": lambda r: r.update(request_fingerprint="F" * 64),
    "a head that is none": lambda r: r.update(expected_heads=[{}]),
    "heads that are no list": lambda r: r.update(expected_heads={}),
    "a base that is no vector": lambda r: r.update(base_snapshot=[{"scope_id": "A"}]),
    "limits without bytes": lambda r: r["limits"].pop("max_bytes"),
    "an execution request without its program": lambda r: r["execution_request"].pop("program_ref"),
}


@pytest.mark.parametrize("case", BROKEN)
def test_the_closed_request_decoder_agrees_with_the_schema(case: str) -> None:
    request = request_document()
    assert valid(request, "NormalizeRequest")
    decode_request(request)
    BROKEN[case](request)
    assert not valid(request, "NormalizeRequest")
    with pytest.raises(NormalizationRefusal) as refused:
        decode_request(request)
    assert (refused.value.kind, refused.value.code) == ("invalid", "request_malformed")


@pytest.mark.parametrize("member", ["run_id", "job_id", "cancellation_scope_id"])
def test_a_text_no_store_can_hold_is_refused(member: str) -> None:
    """The schema allows a NUL and PostgreSQL text does not: refused here, not at the insert."""
    request = request_document()
    request[member] += "\x00"
    assert valid(request, "NormalizeRequest")
    with pytest.raises(NormalizationRefusal) as refused:
        decode_request(request)
    assert (refused.value.kind, refused.value.code) == ("invalid", "request_malformed")


@pytest.mark.parametrize("raw", [None, [], "x", 1])
def test_a_request_that_is_no_document_is_refused(raw: Any) -> None:
    with pytest.raises(NormalizationRefusal) as refused:
        decode_request(raw)
    assert refused.value.code == "request_malformed"


def test_an_effect_identity_names_its_run_observations_rule_and_ordinal_only() -> None:
    rule = {"id": "r", "version": "1", "digest": "a" * 64}
    ids = {
        effect_identity("k", ["o"], rule, 0),
        effect_identity("k2", ["o"], rule, 0),
        effect_identity("k", ["o2"], rule, 0),
        effect_identity("k", ["o", "o2"], rule, 0),
        effect_identity("k", ["o"], rule | {"version": "2"}, 0),
        effect_identity("k", ["o"], rule, 1),
    }
    assert len(ids) == 6
    assert effect_identity("k", ["o"], rule | {"kind": "EmissionRule"}, 0) in ids
