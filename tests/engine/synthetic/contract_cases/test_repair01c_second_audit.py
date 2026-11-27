"""REPAIR01C second audit (ADR-028): adapter forgeries, the memoized ``$ref`` evaluation, the
undocumented exceptions, the FUND04 differential's non-JSON mutants and two mutation survivors.

Each section names its audit finding. A regression test of new behaviour fails (or times out,
under its guard) on ``ce8082ba``; the run ledger records each outcome. Differential and
decisiveness tests are characterization tests, proven by removing the check they cover.
"""

from __future__ import annotations

import collections
import copy
import json
import subprocess
import sys
import textwrap
import time
from collections.abc import Callable, Iterator
from dataclasses import replace
from types import MappingProxyType
from typing import Any

import pytest

from engine import schemas, synthetic
from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.codec.canonical_json import JsonNumber
from engine.schemas import (
    C201,
    C202,
    InstanceError,
    SchemaEntry,
    SchemaValidator,
    ValidationIssue,
    instance_problems,
    json_instance,
)
from engine.schemas import validator as schema_validator_module
from engine.synthetic import REALM, contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases, evaluate_case
from engine.synthetic.contract_cases.member_order import member_pointers
from tests.support.paths import REPO_ROOT

from .child_output import output_after_ready
from .test_conformance import EXACT_PROBLEM, FakeFixture
from .test_e1_repairs import _fund04_corpus, _mutants, _with_records, time_limit

DIGEST = f"{C201.uri}#/$defs/Digest"
PINNED = {"version": C201.version, "digest": C201.sha256}
IR = "/$defs/IRExpression"


def _assignment(case: str) -> Any:
    return next(a for a in CASE_ASSIGNMENTS if a.case_selector == case)


def _row(fixture: review_journey.PopulatedFixture, case: str) -> dict[str, Any]:
    """A deep copy of the committed row of ``case`` (SEM00F's fixture view)."""
    row = copy.deepcopy(resolve_pointer(fixture.parsed.fixture_view, case))
    assert isinstance(row, dict)
    return row


def _entry(validator: SchemaValidator, selector: str) -> SchemaEntry:
    return validator.registry.require(C202.uri, selector, version=C202.version, digest=C202.sha256)


# --- finding 1: a forged case passed the adapter -------------------------------------------


class _ShowsCommitted(dict[str, Any]):
    """The auditor's forgery: its own storage (``[...]``) holds the forged row, while ``items``
    (the digest's and the order pin's view) shows the committed row."""

    def __init__(self, forged: dict[str, Any], committed: dict[str, Any]) -> None:
        super().__init__(forged)
        self.committed = committed

    def items(self) -> Any:
        return self.committed.items()


def _leaves(node: Any, at: str = "") -> Iterator[tuple[str, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, f"{at}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _leaves(value, f"{at}/{i}")
    else:
        yield at, node


def _set(node: Any, pointer: str, value: Any) -> None:
    parent, _, last = pointer.rpartition("/")
    holder = resolve_pointer(node, parent)
    holder[int(last) if isinstance(holder, list) else last] = value


def _forged_body(validator: SchemaValidator, case: str) -> dict[str, Any]:
    """A changed body with the case's own outcome: a changed string for a valid case (the first
    string leaf whose change keeps the body valid), an extra member for an invalid one."""
    assignment = _assignment(case)
    committed = _row(review_journey.load_journey(realm=REALM), case)["instance"]
    entry = _entry(validator, assignment.schema_selector)
    if not assignment.expected_valid:
        forged = {**copy.deepcopy(committed), "forged_member": "forged"}
        assert not validator.validate_entry(forged, entry).valid
        return forged
    for pointer, leaf in _leaves(committed):
        if isinstance(leaf, str):
            forged = copy.deepcopy(committed)
            _set(forged, pointer, leaf + "-forged")
            if validator.validate_entry(forged, entry).valid:
                return forged
    raise AssertionError(f"{case}: no string can change validly")


def _consistent(
    fixture: review_journey.PopulatedFixture, case: str, body: Any
) -> review_journey.PopulatedFixture:
    """Both SEM00F views of ``case`` rewritten with ``body`` (declared source unchanged)."""
    forged = copy.deepcopy(fixture.parsed.fixture_view)
    resolve_pointer(forged, case)["instance"] = body
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(fixture, parsed=parsed)


def _subclass_forgery(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, case: str
) -> FakeFixture:
    """The auditor's forgery of one ``/schema_instance_checks`` case: the forged body in both
    SEM00F views, and the row presented as ``_ShowsCommitted``."""
    committed = _row(fixture, case)
    forged_row = {**committed, "instance": _forged_body(validator, case)}
    base = _consistent(fixture, case, forged_row["instance"])
    index = int(case.rpartition("/")[2])

    def present(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[index] = _ShowsCommitted(forged_row, committed)

    return FakeFixture(base, mutate=present)


@pytest.mark.parametrize("case", ["/schema_instance_checks/0", "/schema_instance_checks/5"])
def test_a_subclass_row_forgery_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, case: str
) -> None:
    """Finding 1. On ce8082ba the report passed for both: the digest and the order pin read
    ``items()`` (the committed row) and the validator read ``["instance"]`` (the forged body)."""
    report = check_contract_cases(_subclass_forgery(fixture, validator, case))
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        (
            "body",
            case,
            "row is not a plain JSON value: /: _ShowsCommitted is not a plain JSON value",
        )
    ]
    outcome = next(o for o in report.outcomes if o.assignment.case_selector == case)
    assert outcome.result is None  # nothing read from the refused row is validated


def test_a_forged_exact_parse_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 1. The caller-supplied ``parsed.exact`` is checked against the committed pins.
    On ce8082ba neither problem existed (a consistent forgery showed only its row digest, and
    a genuine row with a subclass exact row passed)."""
    case = "/schema_instance_checks/0"
    assignment = _assignment(case)
    forged = _consistent(fixture, case, _forged_body(validator, case))
    report = check_contract_cases(forged)
    assert ("record", case, EXACT_PROBLEM) in [(p.code, p.case, p.detail) for p in report.problems]

    class Shown(dict[str, Any]):
        pass

    exact = copy.copy(fixture.parsed.exact)
    assert isinstance(exact, dict)
    checks = list(exact["schema_instance_checks"])
    checks[0] = Shown(checks[0])
    exact["schema_instance_checks"] = checks
    row = _row(fixture, case)
    outcome = evaluate_case(assignment, row, exact, validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [
        (
            "record",
            "exact parse row is not a plain FUND02 value: /: Shown is not a plain JSON value",
        )
    ]
    assert evaluate_case(assignment, row, fixture.parsed.exact, validator).passed


def test_the_exact_parse_is_held_to_the_pinned_digest_not_the_callers(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 1 (mutant A7): a forged exact parse with the original member order and an
    assignment recomputed for it is still reported: the exact row is compared with the pinned
    original digest, never the caller's assignment."""
    from engine.codec.producer_codecs import fixture_python_json_ascii_sha256
    from engine.synthetic.contract_cases import FixtureSchemaAssignment

    case = "/schema_instance_checks/0"
    pinned = _assignment(case)
    forged = _consistent(fixture, case, _forged_body(validator, case))
    row = _row(forged, case)
    recomputed = FixtureSchemaAssignment(
        case, fixture_python_json_ascii_sha256(row), MappingProxyType(pinned.metadata())
    )
    outcome = evaluate_case(recomputed, row, forged.parsed.exact, validator)
    assert [(p.code, p.detail) for p in outcome.problems] == [("record", EXACT_PROBLEM)]


def test_a_subclass_artifact_record_body_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 1 (artifact records too). On ce8082ba a record body that is a ``dict`` subclass
    equal by value to the committed body was accepted."""

    class Shown(dict[str, Any]):
        pass

    records = list(fixture.registry.records)
    first = records[0]
    records[0] = replace(first, _body=Shown(first.body()))
    report = check_contract_cases(_with_records(fixture, tuple(records)))
    case = CASE_ASSIGNMENTS[0].case_selector
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, "record is not a plain JSON value: /: Shown is not a plain JSON value")
    ]


def test_a_list_subclass_case_group_is_not_a_list(fixture: review_journey.PopulatedFixture) -> None:
    """Finding 1 (the group is read with exact types too). On ce8082ba a ``list`` subclass group
    was iterated through its own ``__iter__``."""

    class Group(list[Any]):
        pass

    class Grouped(FakeFixture):
        def selection(self, selector: str) -> Any:
            value = self.base.selection(selector)
            return Group(value) if selector == "/schema_instance_checks" else value

    report = check_contract_cases(Grouped(fixture))
    assert ("coverage", "/schema_instance_checks", "is not a list") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


# --- finding 3: a shared-container body stalled the adapter --------------------------------


# The child's imports are built from the module objects, so a move cannot leave it importing a
# path that no longer exists.
SHARED_ROW = (
    "import json\n"
    "import time\n"
    f"from {schemas.__name__} import schema_validator\n"
    f"from {contract_cases.__name__} import check_contract_cases\n"
    f"from {review_journey.__name__} import load_journey\n"
    f"from {synthetic.__name__} import REALM\n"
    f"from {FakeFixture.__module__} import FakeFixture\n"
) + textwrap.dedent(
    """
    schema_validator()
    fixture = load_journey(realm=REALM)
    shared = []
    for _ in range(40):
        shared = [shared, shared]

    def mutate(selector, value):
        if selector == "/schema_instance_checks":
            value[0]["instance"]["shared"] = shared

    print("ready", flush=True)
    start = time.monotonic()
    report = check_contract_cases(FakeFixture(fixture, mutate=mutate))
    body = [p.detail for p in report.problems if p.code == "body"]
    print(json.dumps([report.passed, body, round(time.monotonic() - start, 3)]), flush=True)
    """
)


def test_a_shared_container_row_is_refused_quickly_through_the_adapter() -> None:
    """Finding 3. On ce8082ba the row was hashed (``_check_fixture_view``, ``json.dumps``) before
    the body was refused: 24 levels took 9.9 s and 40 never finished."""
    with subprocess.Popen(
        [sys.executable, "-c", SHARED_ROW], stdout=subprocess.PIPE, text=True, cwd=REPO_ROOT
    ) as process:
        output = output_after_ready(process, "a 40-level shared row through the adapter")
    passed, body, _seconds = json.loads(output)
    assert passed is False and len(body) == 1
    prefix = "row is not a plain JSON value: "
    assert body[0].startswith(prefix) and body[0].endswith("(shared)")
    assert body[0].removeprefix(prefix).startswith(f"/instance/shared{'/0' * 39}/1: ")


# --- finding 2: the memoized $ref evaluation (operator decision B32) ------------------------


def _chain(levels: int, leaf: dict[str, Any]) -> dict[str, Any]:
    """``levels`` IRExpression objects (the auditor's count): ``levels - 1`` ``preserve_native``
    wrappers around ``leaf``."""
    value = leaf
    for _ in range(levels - 1):
        value = {"op": "preserve_native", "input": value}
    return value


INVALID_LEAF = {"op": "read", "selector": ""}  # minLength 1
VALID_LEAF = {"op": "read", "selector": "a"}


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


def test_memoized_results_equal_unmemoized_for_the_c202_cases_and_their_mutants(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """Finding 2 differential (a): all 83 C202 bodies and, per case, 24 of its mutants (missing,
    extra, wrong-type, date-time and enum changes, evenly sampled)."""
    checked = 0
    for assignment in CASE_ASSIGNMENTS:
        body = _row(fixture, assignment.case_selector)["instance"]
        entry = _entry(validator, assignment.schema_selector)
        for instance in (body, *_sampled(list(_mutants(body)), 24)):
            _same(validator, instance, entry)
            checked += 1
    assert checked > 83 * 20


GENERIC: tuple[object, ...] = (
    None, True, 0, -1, 2**70, 1.0, 1.5, "", "x", "x\n", [], [None], [{}], {}, {"op": "read"},
    {"kind": "x"}, {"algorithm": "sha256", "subject": "manifest", "hex": "0" * 64},
)  # fmt: skip


def test_memoized_results_equal_unmemoized_for_every_registered_schema(
    validator: SchemaValidator,
) -> None:
    """Finding 2 differential (a): every one of the 180 registered entries against generic
    instances (each ``oneOf``/``anyOf`` of references, D201 ``LogicalRef`` among them, meets one
    instance node under several targets: a memo keyed without the target fails here)."""
    entries = list(validator.registry)
    assert len(entries) == 180
    for entry in entries:
        for instance in GENERIC:
            _same(validator, instance, entry)


def test_memoized_results_equal_unmemoized_for_the_fund04_corpus(
    validator: SchemaValidator,
) -> None:
    """Finding 2 differential (a): FUND04's World records and their mutants (the F2 entries)."""
    from engine.use_policy.record_schemas import F2_URI

    checked = 0
    for name, base in _fund04_corpus():
        entry = validator.registry.lookup_uri(f"{F2_URI}#/$defs/{name}")
        for instance in (base, *_sampled(list(_mutants(base)), 40)):
            _same(validator, instance, entry)
            checked += 1
    assert checked > 200


def _ir_mutants() -> Iterator[object]:
    """Recursive IRExpression shapes: two-reference ``case`` and list ``compose_key`` nodes,
    invalid leaves at depth, a wrong ``op`` and an extra member."""
    ref = {"artifact_id": "x"}
    yield {"op": "case", "condition_rule_ref": ref, "then": VALID_LEAF, "else": INVALID_LEAF}
    yield {"op": "case", "condition_rule_ref": ref, "then": INVALID_LEAF, "else": INVALID_LEAF}
    yield {"op": "compose_key", "components": [VALID_LEAF, INVALID_LEAF, _chain(2, INVALID_LEAF)],
           "namespace_ref": ref, "epoch_ref": ref}  # fmt: skip
    yield _chain(3, {"op": "nope"})
    yield {**_chain(3, VALID_LEAF), "extra": 1}
    yield _chain(4, {"op": "literal", "value": [1]})


def _ir_trees() -> Iterator[object]:
    for instance in _ir_mutants():
        yield json.loads(json.dumps(instance))  # a tree (deepcopy would keep the reuse above)


@pytest.mark.parametrize("levels", [1, 2, 3, 4, 5])
def test_memoized_results_equal_unmemoized_for_invalid_ir_chains(
    validator: SchemaValidator, levels: int
) -> None:
    """Finding 2 differential (a): the auditor's invalid chain, fully materialized (4 levels:
    23,259 issues; 5 levels: 162,860). 6 levels (1,140,067 issues; 21 s unmemoized, 4 GB) is run
    once by the run ledger's script."""
    _same(validator, _chain(levels, INVALID_LEAF), _entry(validator, IR))


def test_memoized_results_equal_unmemoized_for_valid_and_mixed_ir_chains(
    validator: SchemaValidator,
) -> None:
    entry = _entry(validator, IR)
    for levels in (1, 2, 3, 4, 5, 6, 32, 128):
        _same(validator, _chain(levels, VALID_LEAF), entry)
    for instance in _ir_trees():
        _same(validator, instance, entry)


@pytest.mark.parametrize("levels", [8, 128])
def test_a_deep_invalid_ir_chain_completes_quickly(validator: SchemaValidator, levels: int) -> None:
    """Finding 2 (b). On ce8082ba 8 levels did not finish (each level re-evaluates its input
    under every ``oneOf`` alternative; 6 levels took 20 s). The issue tree is exponential in
    the depth, so it is read only along the ``preserve_native`` spine: every issue there names
    the expected instance location, and its leaf issue equals the unmemoized 1-level result
    there (with the spine's paths)."""
    instance = _chain(levels, INVALID_LEAF)
    entry = _entry(validator, IR)
    with time_limit(5):
        result = validator.validate_entry(instance, entry)
        assert not result.valid and len(result.issues) == 1
        issue = result.issues[0]
        for depth in range(levels - 1):
            assert issue.instance_path == "/input" * depth and issue.keyword == "oneOf"
            # the preserve_native alternative's failure is its input's oneOf failure
            nested = [a for a in issue.alternatives if a.instance_path == "/input" * (depth + 1)]
            assert {a.keyword for a in nested} == {"oneOf"}
            issue = nested[0]
    leaf = validator._unmemoized_result(INVALID_LEAF, entry).issues[0]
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


def test_a_valid_128_level_ir_chain_stays_fast(validator: SchemaValidator) -> None:
    """Finding 2 (c): linear on ce8082ba already (characterization)."""
    instance = _chain(128, VALID_LEAF)
    start = time.monotonic()
    with time_limit(5):
        assert validator.validate_entry(instance, _entry(validator, IR)).valid
    assert time.monotonic() - start < 1


def test_the_memo_is_per_call_and_issues_are_immutable_values(validator: SchemaValidator) -> None:
    """Two calls on one instance give equal results; a lazily expanded issue equals and hashes
    like its eagerly built twin, and cannot be changed."""
    entry = _entry(validator, IR)
    instance = _chain(3, INVALID_LEAF)
    first = validator.validate_entry(instance, entry)
    second = validator.validate_entry(instance, entry)
    reference = validator._unmemoized_result(instance, entry)
    assert first.issues == second.issues == reference.issues
    assert hash(first.issues[0]) == hash(reference.issues[0])
    assert repr(first.issues[0]) == repr(reference.issues[0])
    with pytest.raises(AttributeError, match="immutable"):
        first.issues[0].message = "x"  # type: ignore[misc]
    with pytest.raises(AttributeError, match="immutable"):
        del first.issues[0].message
    assert ValidationIssue("", "", "type", "m") != object()
    assert schema_validator_module._REF_MEMO.get() is None  # no memo outlives its call


# --- finding 4: undocumented exceptions ------------------------------------------------------


def test_an_over_long_integer_is_a_non_json_instance(validator: SchemaValidator) -> None:
    """Finding 4. On ce8082ba ``validate`` raised ``ValueError`` (the 4300-digit repr limit in
    the engine's messages). The bound is the interpreter's own limit, which the stdlib parser
    enforces, so no parsed instance is refused; it is exact at the boundary."""
    limit = sys.get_int_max_str_digits()
    assert limit == 4300
    with pytest.raises(InstanceError, match="integer-string limit"):
        validator.validate(10**5000, DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="integer-string limit"):
        validator.validate({"hex": -(10**limit)}, DIGEST, **PINNED)
    assert instance_problems(10**limit - 1) == []  # 4300 digits: within the limit
    assert instance_problems(-(10**limit) + 1) == []
    assert instance_problems([10**limit]) == [
        "/0: integer exceeds the interpreter's integer-string limit (ADR-028)"
    ]
    assert instance_problems(json.loads("9" * limit)) == []


def test_an_over_long_integer_body_is_reported_by_the_adapter(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Finding 4. On ce8082ba DATA00J0's ``value_problems`` raised ``ValueError`` (it repr-ed
    the 5000-digit int that replaced a committed member's value)."""
    case = "/schema_instance_checks/0"
    pointer, _ = next(_leaves(_row(fixture, case)["instance"]))

    def mutate(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            _set(value[0]["instance"], pointer, 10**5000)

    report = check_contract_cases(FakeFixture(fixture, mutate=mutate))
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, f"row is not a plain JSON value: /instance{pointer}: "
         "integer exceeds the interpreter's integer-string limit (ADR-028)")
    ]  # fmt: skip


def test_json_instance_refuses_out_of_range_exponents_with_instance_error() -> None:
    """Finding 4. On ce8082ba ``JsonNumber(False, "1", -10**30)`` raised ``CodecError``
    (``as_decimal``): only positive exponents were bounded."""
    for exponent in (-(10**30), -5000, -4096, 4096, 10**30):
        with pytest.raises(InstanceError, match=f"exponent {exponent} is out of range"):
            json_instance(JsonNumber(False, "1", exponent))
    assert json_instance(JsonNumber(False, "5", -1)) == 0.5
    assert json_instance(JsonNumber(False, "1", 4095)) == 10**4095


def test_json_instance_refuses_an_integer_beyond_a_lowered_limit() -> None:
    """Finding 4 (the conversion side of the bound): with a lowered interpreter limit a
    convertible ``JsonNumber`` that would exceed it is refused, not handed to ``validate``."""
    previous = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(1000)
    try:
        with pytest.raises(InstanceError, match="integer of 2001 digits"):
            json_instance(JsonNumber(False, "1", 2000))
        assert json_instance(JsonNumber(False, "1", 999)) == 10**999
    finally:
        sys.set_int_max_str_digits(previous)


class _UnprintableKey:
    def __repr__(self) -> str:
        raise RuntimeError("no repr")


def test_a_member_name_whose_repr_raises_is_reported() -> None:
    """Finding 4. On ce8082ba ``instance_problems`` itself raised (it repr-ed the key)."""
    key = _UnprintableKey()
    assert instance_problems({key: 1}) == ["/: member name of type _UnprintableKey is not a string"]
    with pytest.raises(InstanceError, match="member name of type _UnprintableKey"):
        json_instance({key: 1})  # type: ignore[dict-item]


# --- finding 5: FUND04's validator on non-JSON mutants (routed to REPAIR01A) ----------------

# Observed on the named corpus: the only mutants FUND04's closed validator accepts while
# schema_validator refuses are lone surrogates in a string value (U+D800 alone, or U+DC00 appended).
# FUND04 is unchanged here (routed to REPAIR01A, which updates this record when it repairs it).
FUND04_ONLY_ACCEPTS: dict[str, int] = {"lone surrogate": 117, "appended lone surrogate": 117}


def _non_json_mutants(instance: object) -> Iterator[tuple[str, object]]:
    """One change per mutant at every leaf and every member name: lone surrogates, ``1.0``,
    ``-0.0``, ``2**70``, NaN, a trailing line feed and the float of an integer."""
    if isinstance(instance, dict):
        for key, value in instance.items():
            for label, child in _non_json_mutants(value):
                yield label, {**instance, key: child}
            renamed = {(k + "\ud800" if k == key else k): v for k, v in instance.items()}
            yield "lone surrogate member name", renamed
        return
    if isinstance(instance, list):
        for i, item in enumerate(instance):
            for label, child in _non_json_mutants(item):
                yield label, [*instance[:i], child, *instance[i + 1 :]]
        return
    if isinstance(instance, str):
        yield "lone surrogate", "\ud800"
        yield "appended lone surrogate", instance + "\udc00"
        yield "trailing line feed", instance + "\n"
    if type(instance) is int:
        yield "float of an integer", float(instance)
    yield "1.0", 1.0
    yield "-0.0", -0.0
    yield "2**70", 2**70
    yield "NaN", float("nan")


def test_fund04_accepts_only_non_json_mutants_f0_refuses(validator: SchemaValidator) -> None:
    """Finding 5. FUND04 is never more permissive on JSON-valid instances of the named corpus;
    it accepts these non-JSON values: lone surrogates in strings (``FUND04_ONLY_ACCEPTS``)."""
    from engine.use_policy.record_schemas import F2_URI, SchemaError
    from engine.use_policy.record_schemas import validate as fund04_validate

    only_fund04: collections.Counter[str] = collections.Counter()
    checked: collections.Counter[str] = collections.Counter()
    for name, base in _fund04_corpus():
        uri = f"{F2_URI}#/$defs/{name}"
        entry = validator.registry.lookup_uri(uri)
        for label, instance in _non_json_mutants(base):
            checked[label] += 1
            try:
                fund04_validate(uri, instance)
                fund04_ok = True
            except SchemaError:
                fund04_ok = False
            try:
                plain = json_instance(instance)  # type: ignore[arg-type]
            except InstanceError:
                f0_ok = json_valid = False
            else:
                json_valid = True
                f0_ok = validator.validate(
                    plain, uri, version=entry.version, digest=entry.digest
                ).valid
            if fund04_ok and not f0_ok:
                assert not json_valid, (label, name)  # never on a JSON-valid instance
                only_fund04[label] += 1
    assert set(checked) == {
        "lone surrogate", "appended lone surrogate", "trailing line feed", "float of an integer",
        "1.0", "-0.0", "2**70", "NaN", "lone surrogate member name",
    }  # fmt: skip
    assert sum(checked.values()) > 1400
    assert dict(only_fund04) == FUND04_ONLY_ACCEPTS


# --- finding 7: mutation survivors -----------------------------------------------------------


class _Int(int):
    pass


class _Number(JsonNumber):
    pass


def test_int_and_json_number_subclasses_are_not_plain_json_values(
    validator: SchemaValidator,
) -> None:
    """Survivor V9 (``type(node) is int`` -> ``isinstance``) and its ``JsonNumber`` twin."""
    assert instance_problems({"n": _Int(3)}) == ["/n: _Int is not a plain JSON value"]
    with pytest.raises(InstanceError, match="_Int is not a plain JSON value"):
        json_instance(_Int(3))  # type: ignore[arg-type]
    with pytest.raises(InstanceError, match="_Int is not a plain JSON value"):
        validator.validate(_Int(3), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="_Number is not a plain JSON value"):
        json_instance(_Number(False, "1", 0))


def _cyclic_list() -> list[Any]:
    value: list[Any] = []
    value.append(value)
    return value


def _cyclic_dict() -> dict[str, Any]:
    value: dict[str, Any] = {}
    value["self"] = [value]
    return value


@pytest.mark.parametrize("make", [_cyclic_list, _cyclic_dict])
def test_member_pointers_refuses_a_cyclic_value(make: Callable[[], object]) -> None:
    """Survivor M4: without its list depth guard ``member_pointers`` looped on a cyclic list."""
    with time_limit(2):
        assert member_pointers(make()) is None


def test_shared_row_writer_can_finish_before_parent_reads(monkeypatch):
    """Force read-ahead in the actual row case, including its original JSON/path assertions."""
    popen = subprocess.Popen

    def already_complete(*args, **kwargs):
        process = popen(*args, **kwargs)
        try:
            process.wait(timeout=60)
        except BaseException:
            process.kill()
            process.wait()
            raise
        return process

    monkeypatch.setattr(subprocess, "Popen", already_complete)
    test_a_shared_container_row_is_refused_quickly_through_the_adapter()
