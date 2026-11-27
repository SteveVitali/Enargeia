"""The per-call ``$ref`` memo never changes a result: memoized validation equals unmemoized
validation, validity and every issue (nested alternatives included), on every registered schema,
the C202 cases, the policy records and recursive IR chains; the memo key holds the dynamic scope
and the base URI; the memo lives for one call; deep chains complete quickly.

See ADR-028 and ADR-029 (operator decision B32).
"""

from __future__ import annotations

import copy
import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from engine.codec import resolve_pointer
from engine.schemas import (
    SchemaEntry,
    SchemaValidator,
    ValidationIssue,
)
from engine.schemas import validator as schema_validator_module
from engine.synthetic import review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS
from tests.engine.schemas.support import (
    INVALID_LEAF,
    IR,
    VALID_LEAF,
    c202_entry,
    ir_chain,
    mutants,
    policy_record_corpus,
)
from tests.support.deadlines import time_limit

# Memoized results equal unmemoized results.


def _same(validator: SchemaValidator, instance: object, entry: SchemaEntry) -> None:
    """Memoized and unmemoized results are identical: validity and every issue, nested
    alternatives included, field for field and in order."""
    memo = validator.validate_entry(instance, entry)
    reference = validator._unmemoized_result(instance, entry)
    assert memo.valid is reference.valid
    assert memo.issues == reference.issues, (entry.uri, instance)


def _sampled(items: list[Any], count: int) -> list[Any]:
    """At most ``count`` items, evenly spread (deterministic)."""
    if len(items) <= count:
        return items
    step = len(items) / count
    return [items[int(i * step)] for i in range(count)]


def case_assignment(case: str) -> Any:
    """The pinned assignment of a C202 case."""
    return next(a for a in CASE_ASSIGNMENTS if a.case_selector == case)


def case_row(journey_fixture: review_journey.PopulatedFixture, case: str) -> dict[str, Any]:
    """A deep copy of the committed row of ``case`` (the journey's fixture view)."""
    row = copy.deepcopy(resolve_pointer(journey_fixture.parsed.fixture_view, case))
    assert isinstance(row, dict)
    return row


def test_memoized_results_equal_unmemoized_for_the_c202_cases_and_their_mutants(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """All 83 C202 bodies and, per case, 24 of its mutants (missing, extra, wrong-type, date-time
    and enum changes, evenly sampled)."""
    checked = 0
    for assignment in CASE_ASSIGNMENTS:
        body = case_row(journey_fixture, assignment.case_selector)["instance"]
        entry = c202_entry(composed_validator, assignment.schema_selector)
        for instance in (body, *_sampled(list(mutants(body)), 24)):
            _same(composed_validator, instance, entry)
            checked += 1
    assert checked > 83 * 20


GENERIC: tuple[object, ...] = (
    None, True, 0, -1, 2**70, 1.0, 1.5, "", "x", "x\n", [], [None], [{}], {}, {"op": "read"},
    {"kind": "x"}, {"algorithm": "sha256", "subject": "manifest", "hex": "0" * 64},
)  # fmt: skip


def test_memoized_results_equal_unmemoized_for_every_registered_schema(
    composed_validator: SchemaValidator,
) -> None:
    """Every one of the 180 registered entries against generic instances: each
    ``oneOf``/``anyOf`` of references (D201 ``LogicalRef`` among them) meets one instance node
    under several targets, so a memo keyed without the target fails here."""
    entries = list(composed_validator.registry)
    assert len(entries) == 180
    for entry in entries:
        for instance in GENERIC:
            _same(composed_validator, instance, entry)


def test_memoized_results_equal_unmemoized_for_the_policy_records(
    composed_validator: SchemaValidator,
) -> None:
    """The use-policy records built from ``World`` and their mutants (the F2 entries)."""
    from engine.use_policy.record_schemas import F2_URI

    checked = 0
    for name, base in policy_record_corpus():
        entry = composed_validator.registry.lookup_uri(f"{F2_URI}#/$defs/{name}")
        for instance in (base, *_sampled(list(mutants(base)), 40)):
            _same(composed_validator, instance, entry)
            checked += 1
    assert checked > 200


def _ir_mutants() -> Iterator[object]:
    """Recursive IRExpression shapes: two-reference ``case`` and list ``compose_key`` nodes,
    invalid leaves at depth, a wrong ``op`` and an extra member."""
    ref = {"artifact_id": "x"}
    yield {"op": "case", "condition_rule_ref": ref, "then": VALID_LEAF, "else": INVALID_LEAF}
    yield {"op": "case", "condition_rule_ref": ref, "then": INVALID_LEAF, "else": INVALID_LEAF}
    yield {"op": "compose_key", "components": [VALID_LEAF, INVALID_LEAF, ir_chain(2, INVALID_LEAF)],
           "namespace_ref": ref, "epoch_ref": ref}  # fmt: skip
    yield ir_chain(3, {"op": "nope"})
    yield {**ir_chain(3, VALID_LEAF), "extra": 1}
    yield ir_chain(4, {"op": "literal", "value": [1]})


def _ir_trees() -> Iterator[object]:
    for instance in _ir_mutants():
        yield json.loads(json.dumps(instance))  # a tree (deepcopy would keep the reuse above)


@pytest.mark.parametrize("levels", [1, 2, 3, 4, 5])
def test_memoized_results_equal_unmemoized_for_invalid_ir_chains(
    composed_validator: SchemaValidator, levels: int
) -> None:
    """The invalid chain, fully materialized (4 levels: 23,259 issues; 5 levels: 162,860). 6
    levels (1,140,067 issues; 21 s unmemoized, 4 GB) is run once by the REPAIR01C run ledger's
    script."""
    _same(composed_validator, ir_chain(levels, INVALID_LEAF), c202_entry(composed_validator, IR))


def test_memoized_results_equal_unmemoized_for_valid_and_mixed_ir_chains(
    composed_validator: SchemaValidator,
) -> None:
    entry = c202_entry(composed_validator, IR)
    for levels in (1, 2, 3, 4, 5, 6, 32, 128):
        _same(composed_validator, ir_chain(levels, VALID_LEAF), entry)
    for instance in _ir_trees():
        _same(composed_validator, instance, entry)


# The memo key and its lifetime.


def _engine_errors(
    root: dict[str, Any], resources: list[tuple[str, Any]], instance: object, *, memo: bool
) -> list[tuple[str, list[object], list[object]]]:
    """The validator's own engine (its ``$ref`` keyword included) over a synthetic resource
    registry, with the per-call memo on (as ``validate_entry`` sets it) or off."""
    from engine.schemas import validator as module

    registry: Registry[Any] = Registry().with_resources(
        [(uri, DRAFT202012.create_resource(contents)) for uri, contents in resources]
    )
    engine = module._Engine(root, registry=registry)
    token = module._REF_MEMO.set({} if memo else None)
    try:
        return [
            (e.message, list(e.absolute_path), list(e.absolute_schema_path))
            for e in engine.iter_errors(instance)
        ]
    finally:
        module._REF_MEMO.reset(token)


def _dynamic_scope_case() -> tuple[dict[str, Any], list[tuple[str, Any]], object]:
    """One ``$ref`` (``list``) evaluated on one node, at one target and base URI, under two
    dynamic scopes (``strlist``, ``intlist``) that bind its ``$dynamicRef`` differently."""
    base = "https://n5.test/"
    generic = {
        "$id": f"{base}list",
        "type": "array",
        "items": {"$dynamicRef": "#item"},
        "$defs": {"item": {"$dynamicAnchor": "item"}},
    }

    def typed(name: str, kind: str) -> dict[str, Any]:
        return {
            "$id": f"{base}{name}",
            "$ref": "list",
            "$defs": {"item": {"$dynamicAnchor": "item", "type": kind}},
        }

    resources = [
        (f"{base}list", generic),
        (f"{base}strlist", typed("strlist", "string")),
        (f"{base}intlist", typed("intlist", "integer")),
    ]
    root = {"allOf": [{"$ref": f"{base}strlist"}, {"$ref": f"{base}intlist"}]}
    return root, resources, ["a"]


def _two_bases_case(embedded: bool) -> tuple[dict[str, Any], list[tuple[str, Any]], object]:
    """One target object reached under two base URIs (two retrieval URIs of one resource, or
    one object embedded under two ``$id`` bases), whose relative ``$ref`` then differs."""
    base = "https://n5.test/"
    target = {"$ref": "leaf"}
    leaves = [(f"{base}a/leaf", {"type": "string"}), (f"{base}b/leaf", {"type": "integer"})]
    if embedded:
        resources = [
            (f"{base}a/", {"$id": f"{base}a/", "$defs": {"t": target}}),
            (f"{base}b/", {"$id": f"{base}b/", "$defs": {"t": target}}),
            *leaves,
        ]
        refs = [f"{base}a/#/$defs/t", f"{base}b/#/$defs/t"]
    else:
        resources = [(f"{base}a/t", target), (f"{base}b/t", target), *leaves]
        refs = [f"{base}a/t", f"{base}b/t"]
    return {"allOf": [{"$ref": ref} for ref in refs]}, resources, "x"


def _memo_cases() -> Iterator[tuple[str, tuple[dict[str, Any], list[tuple[str, Any]], object]]]:
    yield "dynamic scope", _dynamic_scope_case()
    yield "two retrieval URIs", _two_bases_case(False)
    yield "two $id bases", _two_bases_case(True)


@pytest.mark.parametrize("case", [pytest.param(case, id=name) for name, case in _memo_cases()])
def test_the_memo_key_holds_the_dynamic_scope_and_the_base_uri(
    case: tuple[dict[str, Any], list[tuple[str, Any]], object],
) -> None:
    """Each case evaluates one ``$ref`` on one node and target twice with different results, so a
    key without the dynamic scope (mutant K1: the first case) or without the base URI (mutant K2:
    the other two) reuses the wrong one. See ADR-029."""
    root, resources, instance = case
    memo = _engine_errors(root, resources, instance, memo=True)
    assert memo == _engine_errors(root, resources, instance, memo=False)
    assert len(memo) == 1 and "integer" in memo[0][0]  # only the integer branch fails


def test_a_second_validation_sees_an_in_place_change(
    journey_fixture: review_journey.PopulatedFixture, composed_validator: SchemaValidator
) -> None:
    """Validate, change the same instance object in place (the root and a nested node), validate
    again: the second result is the changed instance's, never a stale hit (mutant T1, one
    process-global memo). See ADR-029."""
    case = "/schema_instance_checks/0"
    entry = c202_entry(composed_validator, case_assignment(case).schema_selector)
    instance = case_row(journey_fixture, case)["instance"]
    assert composed_validator.validate_entry(instance, entry).valid
    instance["forged_member"] = True
    changed = composed_validator.validate_entry(instance, entry)
    assert not changed.valid
    assert changed.issues == composed_validator._unmemoized_result(instance, entry).issues
    del instance["forged_member"]
    assert composed_validator.validate_entry(instance, entry).valid
    nested = ir_chain(3, {"op": "read", "selector": "a"})
    ir = c202_entry(composed_validator, IR)
    assert composed_validator.validate_entry(nested, ir).valid
    nested["input"]["input"]["selector"] = ""
    assert not composed_validator.validate_entry(nested, ir).valid


def test_the_memo_is_per_call_and_issues_are_immutable_values(
    composed_validator: SchemaValidator,
) -> None:
    """Two calls on one instance give equal results; a lazily expanded issue equals and hashes
    like its eagerly built twin, and cannot be changed."""
    entry = c202_entry(composed_validator, IR)
    instance = ir_chain(3, INVALID_LEAF)
    first = composed_validator.validate_entry(instance, entry)
    second = composed_validator.validate_entry(instance, entry)
    reference = composed_validator._unmemoized_result(instance, entry)
    assert first.issues == second.issues == reference.issues
    assert hash(first.issues[0]) == hash(reference.issues[0])
    assert repr(first.issues[0]) == repr(reference.issues[0])
    with pytest.raises(AttributeError, match="immutable"):
        first.issues[0].message = "x"  # type: ignore[misc]
    with pytest.raises(AttributeError, match="immutable"):
        del first.issues[0].message
    assert ValidationIssue("", "", "type", "m") != object()
    assert schema_validator_module._REF_MEMO.get() is None  # no memo outlives its call


# Deep chains complete quickly.


@pytest.mark.parametrize("levels", [8, 128])
def test_a_deep_invalid_ir_chain_completes_quickly(
    composed_validator: SchemaValidator, levels: int
) -> None:
    """An invalid chain of 8 or 128 levels completes within the time budget (each level re-
    evaluated its input under every ``oneOf`` alternative; 6 levels took 20 s). The issue tree is
    exponential in the depth, so it is read only along the ``preserve_native`` spine: every issue
    there names the expected instance location, and its leaf issue equals the unmemoized 1-level
    result there (with the spine's paths). See ADR-028."""
    instance = ir_chain(levels, INVALID_LEAF)
    entry = c202_entry(composed_validator, IR)
    with time_limit(5):
        result = composed_validator.validate_entry(instance, entry)
        assert not result.valid and len(result.issues) == 1
        issue = result.issues[0]
        for depth in range(levels - 1):
            assert issue.instance_path == "/input" * depth and issue.keyword == "oneOf"
            # the preserve_native alternative's failure is its input's oneOf failure
            nested = [a for a in issue.alternatives if a.instance_path == "/input" * (depth + 1)]
            assert {a.keyword for a in nested} == {"oneOf"}
            issue = nested[0]
    leaf = composed_validator._unmemoized_result(INVALID_LEAF, entry).issues[0]
    assert issue.instance_path == "/input" * (levels - 1)
    assert (issue.keyword, issue.message, issue.keyword_location) == (
        leaf.keyword, leaf.message, leaf.keyword_location
    )  # fmt: skip
    spine = issue.schema_path.removesuffix(leaf.schema_path)
    assert [
        (a.instance_path, a.schema_path, a.keyword, a.message, a.keyword_location)
        for a in issue.walk()
    ] == [
        (issue.instance_path + a.instance_path, spine + a.schema_path, a.keyword, a.message,
         a.keyword_location)
        for a in leaf.walk()
    ]  # fmt: skip


def test_a_valid_128_level_ir_chain_stays_fast(composed_validator: SchemaValidator) -> None:
    """A valid 128-level chain validates in under a second (linear before the memo too)."""
    instance = ir_chain(128, VALID_LEAF)
    start = time.monotonic()
    with time_limit(5):
        assert composed_validator.validate_entry(instance, c202_entry(composed_validator, IR)).valid
    assert time.monotonic() - start < 1
