"""REPAIR01C recheck (ADR-029): caller code between the adapter's checks and its validation,
subclassed assignments, ``ValidationIssue`` copy/pickle/match, ``$schema`` in a registered body,
type names that raise, and the memo-key and per-call-memo mutants.

Each section names its recheck finding (N1-N5). A regression test of new behaviour fails on
``1145c35c``; the run ledger records each outcome. Tests of an existing behaviour (the memo key,
the per-call memo) are decisiveness tests, proven by the mutant they kill.
"""

from __future__ import annotations

import copy
import hashlib
import json
import pickle
from collections.abc import Callable, Iterator
from dataclasses import replace
from types import MappingProxyType
from typing import Any

import pytest
from referencing import Registry
from referencing.jsonschema import DRAFT202012

from engine.codec import resolve_pointer
from engine.schemas import (
    InstanceError,
    SchemaDocument,
    SchemaRegistry,
    SchemaValidator,
    SchemaValidatorError,
    Selection,
    ValidationIssue,
    instance_problems,
    json_instance,
    register,
)
from engine.schemas import validator as schema_validator_module
from engine.schemas.validator import _objects, plain
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import (
    CASE_ASSIGNMENTS,
    CaseReport,
    FixtureSchemaAssignment,
    check_contract_cases,
    evaluate_case,
)

from .test_conformance import ARTIFACTS, FakeFixture, FakeRegistry
from .test_repair01c_second_audit import (
    INVALID_LEAF,
    IR,
    _assignment,
    _chain,
    _entry,
    _forged_body,
    _row,
)

ROW_CHANGED = "row changed while the case was evaluated"
EXACT_CHANGED = "exact parse row changed while the case was evaluated"
NOT_EXACT = "assignment is not exactly a FixtureSchemaAssignment"
DIALECT = "https://json-schema.org/draft/2020-12/schema"


# --- N1: caller code ran between the checks and the validation -----------------------------


class _Hooked:
    """A SEM00F artifact record whose ``schema`` property or ``body()`` first runs caller code
    (the reviewer's probe), then answers exactly as the wrapped record does."""

    def __init__(self, base: Any, hook: str, run: Callable[[], None]) -> None:
        self._base, self._hook, self._run = base, hook, run

    @property
    def origin(self) -> str:
        return str(self._base.origin)

    @property
    def pointer(self) -> str:
        return str(self._base.pointer)

    @property
    def schema(self) -> Any:
        if self._hook == "schema":
            self._run()
        return self._base.schema

    def body(self) -> Any:
        if self._hook == "body":
            self._run()
        return self._base.body()


def _rewrite(target: dict[str, Any], forged: dict[str, Any]) -> None:
    """Rewrite ``target`` in place (the same dict object) to ``forged``, with plain types."""
    target.clear()
    target.update(copy.deepcopy(forged))


def _hooked_fixture(
    fixture: review_journey.PopulatedFixture,
    validator: SchemaValidator,
    hook: str,
    *,
    in_exact: bool = False,
) -> tuple[FakeFixture, list[str]]:
    """Every one of the 66 artifact records hooked: when the adapter reads its ``hook``, the
    caller rewrites that case's row (or, ``in_exact``, its exact-parse row) in place to a forged
    body with the case's own outcome. Returns the fixture and the artifact case selectors."""
    groups: dict[str, Any] = {}
    exact = copy.deepcopy(fixture.parsed.exact)
    cases = [a.case_selector for a in CASE_ASSIGNMENTS if a.group == ARTIFACTS]
    forged = {case: _forged_body(validator, case) for case in cases}

    def capture(selector: str, value: Any) -> None:
        groups[selector] = value

    def rewriter(case: str) -> Callable[[], None]:
        def run() -> None:
            if in_exact:
                holder = resolve_pointer(exact, case)["instance"]
            else:
                holder = groups["/x_review_journey"]["artifacts"][int(case.rpartition("/")[2])]
                holder = holder["instance"]
            _rewrite(holder, forged[case])

        return run

    records = tuple(
        _Hooked(r, hook, rewriter(r.pointer.removesuffix("/instance")))
        if r.origin == "artifact"
        else r
        for r in fixture.registry.records
    )
    fake = FakeFixture(
        fixture,
        parsed=replace(fixture.parsed, exact=exact),
        registry=FakeRegistry(records, tuple(fixture.registry.schema_assignments())),
        mutate=capture,
    )
    return fake, cases


@pytest.mark.parametrize("hook", ["body", "schema"])
def test_a_hook_that_rewrites_its_row_in_place_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator, hook: str
) -> None:
    """N1. On 1145c35c the hook ran after the row was checked and before the same mutable body
    was validated: ``passed`` was ``True`` with no problem, for all 66 artifact cases. Now the
    checks and the validation read only private copies, and the change is reported."""
    fake, cases = _hooked_fixture(fixture, validator, hook)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, ROW_CHANGED) for case in cases
    ]
    for case in cases:
        outcome = next(o for o in report.outcomes if o.assignment.case_selector == case)
        committed = _row(fixture, case)["instance"]
        entry = _entry(validator, outcome.assignment.schema_selector)
        # The validated body is the checked (committed) one, not the forged rewrite.
        assert outcome.result == validator.validate_entry(committed, entry)


def test_a_hook_that_rewrites_the_exact_parse_row_is_reported(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """N1 (the caller's exact parse too). On 1145c35c the record body was compared with the
    exact row read after the hook (a ``record …`` value difference); now with the private copy
    taken when it was checked, and the change itself is reported."""
    fake, cases = _hooked_fixture(fixture, validator, "schema", in_exact=True)
    report = check_contract_cases(fake)
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_CHANGED) for case in cases
    ]


class _Shown(dict[str, Any]):
    pass


def _as_subclass(row: dict[str, Any]) -> None:
    row["instance"] = _Shown(row["instance"])


def _rekeyed(row: dict[str, Any]) -> None:
    """Every member name of the row replaced by an always-equal ``str`` subclass, in place."""
    items = list(row.items())
    row.clear()
    row.update((_AlwaysEqual(key), value) for key, value in items)


@pytest.mark.parametrize("change", [_as_subclass, _rekeyed])
def test_a_row_rewritten_into_a_non_plain_value_is_reported(
    fixture: review_journey.PopulatedFixture, change: Callable[[dict[str, Any]], None]
) -> None:
    """N1 (the re-check reads the caller's row again with exact types only, and never compares
    a foreign member name through its own ``__eq__``)."""
    groups: dict[str, Any] = {}
    case = CASE_ASSIGNMENTS[0].case_selector

    def run() -> None:
        change(groups["/x_review_journey"]["artifacts"][0])

    records = list(fixture.registry.records)
    records[0] = _Hooked(records[0], "body", run)
    fake = FakeFixture(
        fixture,
        registry=FakeRegistry(tuple(records), tuple(fixture.registry.schema_assignments())),
        mutate=lambda selector, value: groups.__setitem__(selector, value),
    )
    report = check_contract_cases(fake)
    assert [(p.code, p.case, p.detail) for p in report.problems] == [("body", case, ROW_CHANGED)]


# --- N2: a subclassed assignment defeated the pinned-83 check ------------------------------


class _Agreeable(FixtureSchemaAssignment):
    """The reviewer's probe: equal to everything, and ``metadata()`` shows the pinned original
    while its own fields name another schema and the flipped expectation."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return 0

    def metadata(self) -> dict[str, Any]:
        return _assignment(self.case_selector).metadata()


def _agreeable(case: str, **changes: Any) -> _Agreeable:
    pinned = _assignment(case)
    return _Agreeable(
        pinned.case_selector, pinned.row_sha256, MappingProxyType({**pinned.metadata(), **changes})
    )


SUBSTITUTED = "/schema_instance_checks/0"  # SEAM-PACKET-POS: invalid as a ConsumerReceipt


def test_a_subclassed_assignment_cannot_vouch_for_its_case(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """N2. On 1145c35c the subclass's ``__eq__`` satisfied the coverage and ``passed`` checks,
    and its own schema and flipped expectation were evaluated: ``passed`` was ``True``."""
    forged = _agreeable(SUBSTITUTED, schema_def="ConsumerReceipt", expected_valid=False)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], forged, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(fixture, assignments=assignments)
    assert not report.passed
    problems = [(p.code, p.case, p.detail) for p in report.problems]
    assert ("coverage", SUBSTITUTED, NOT_EXACT) in problems
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in problems
    assert ("coverage", SUBSTITUTED, "assignment is not a pinned original") in problems
    # Its fields, read through the base slots, are what is evaluated (never its methods): the
    # changed metadata differs from the exact parse.
    assert any(p.code == "metadata" and p.case == SUBSTITUTED for p in report.problems)
    outcome = evaluate_case(forged, _row(fixture, SUBSTITUTED), fixture.parsed.exact, validator)
    assert not outcome.passed and ("coverage", NOT_EXACT) in [
        (p.code, p.detail) for p in outcome.problems
    ]


def test_a_subclassed_assignment_with_pinned_values_still_fails(
    fixture: review_journey.PopulatedFixture, report: CaseReport
) -> None:
    """N2. Equal field values do not make a subclass a pinned original: the case is reported
    and evaluated with the pinned assignment itself; a report holding it does not pass."""
    same = _agreeable(SUBSTITUTED)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    assignments = (*CASE_ASSIGNMENTS[:index], same, *CASE_ASSIGNMENTS[index + 1 :])
    forged_report = check_contract_cases(fixture, assignments=assignments)
    assert not forged_report.passed
    assert [(p.code, p.case, p.detail) for p in forged_report.problems] == [
        ("coverage", SUBSTITUTED, NOT_EXACT)
    ]
    outcomes = list(report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=same)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed  # ``passed`` compares fields by value, never through ``__eq__``


# --- N3: ValidationIssue copy, deepcopy, pickle and match ----------------------------------


def _issues(validator: SchemaValidator) -> list[ValidationIssue]:
    """A directly built issue and a validation issue whose alternatives are still pending."""
    result = validator.validate_entry(_chain(3, INVALID_LEAF), _entry(validator, IR))
    lazy = result.issues[0]
    assert lazy._pending is not None  # alternatives not yet converted
    direct = ValidationIssue("/a", "/type", "type", "m", "urn:x#/$defs/A", "urn:x#/$defs/A/type")
    return [direct, lazy]


def test_validation_issues_copy_deepcopy_and_pickle_to_equal_values(
    validator: SchemaValidator,
) -> None:
    """N3. On 1145c35c each raised ``AttributeError`` (the immutable ``__setattr__`` refused the
    slot state); the frozen dataclass at ce8082ba supported all three."""
    for issue in _issues(validator):
        for twin in (
            copy.copy(issue),
            copy.deepcopy(issue),
            pickle.loads(pickle.dumps(issue)),
            pickle.loads(pickle.dumps(issue, protocol=0)),
        ):
            assert type(twin) is ValidationIssue
            assert twin == issue and hash(twin) == hash(issue) and repr(twin) == repr(issue)
            assert twin._pending is None
            with pytest.raises(AttributeError, match="immutable"):
                twin.message = "x"  # type: ignore[misc]


def test_validation_issues_match_positionally_in_dataclass_field_order(
    validator: SchemaValidator,
) -> None:
    """N3. ``__match_args__`` is the dataclass's field order (missing on 1145c35c)."""
    assert ValidationIssue.__match_args__ == (
        "instance_path",
        "schema_path",
        "keyword",
        "message",
        "entry_uri",
        "keyword_location",
        "alternatives",
    )
    for issue in _issues(validator):
        match issue:
            case ValidationIssue(path, schema_path, keyword, message, entry, location, alts):
                assert (path, schema_path, keyword, message, entry, location, alts) == (
                    issue.instance_path,
                    issue.schema_path,
                    issue.keyword,
                    issue.message,
                    issue.entry_uri,
                    issue.keyword_location,
                    issue.alternatives,
                )
            case _:
                pytest.fail("no positional match")


# --- N4: a body holding "$schema" would switch the engine's validator class ----------------


def _synthetic(defs: dict[str, Any]) -> tuple[SchemaDocument, dict[str, bytes]]:
    data = json.dumps({"$schema": DIALECT, "$id": "urn:test:n4:1", "$defs": defs}).encode()
    document = SchemaDocument(
        path="tests/synthetic/n4.json",
        uri="urn:test:n4:1",
        version="1",
        sha256=hashlib.sha256(data).hexdigest(),
    )
    return document, {document.path: data}


def _unchecked_registry(monkeypatch: pytest.MonkeyPatch, defs: dict[str, Any]) -> SchemaRegistry:
    """A registry built directly with J0's shape check patched out (J0 refuses ``$schema`` in
    a schema position itself; the validator's refusal is defence in depth)."""
    from engine.schemas import registry as j0_module

    document, sources = _synthetic(defs)
    selections = [Selection(document, f"/$defs/{name}") for name in defs]
    with monkeypatch.context() as patched:
        patched.setattr(j0_module, "shape_problems", lambda body: [])
        return register("N4", selections, sources=sources)


NESTED_DIALECT = {
    "type": "object",
    "properties": {"a": {"$schema": DIALECT, "type": "string", "pattern": "^a$"}},
}


@pytest.mark.parametrize(
    ("body", "at"),
    [
        (NESTED_DIALECT, "/$defs/X/properties/a"),
        ({"$schema": DIALECT, "type": "string"}, "/$defs/X"),
        ({"const": {"$schema": "urn:other"}}, "/$defs/X/const"),  # any object (ADR-029 §4)
    ],
)
def test_a_registered_body_holding_schema_is_refused_at_construction(
    monkeypatch: pytest.MonkeyPatch, body: dict[str, Any], at: str
) -> None:
    """N4. On 1145c35c the validator was built; jsonschema's ``evolve`` then switched to the
    stock 2020-12 class wherever it descended into the ``$schema`` object."""
    registry = _unchecked_registry(monkeypatch, {"X": body})
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert caught.value.problems == (
        f"urn:test:n4:1#{at}: $schema in a registered body would switch the engine's "
        "dialect class (its ECMA pattern and $ref memo); not supported",
    )


def test_schema_in_a_body_would_drop_the_ecma_pattern(monkeypatch: pytest.MonkeyPatch) -> None:
    """N4, why: with the refusal patched out, the ``$schema`` object is validated by the stock
    class, whose Python ``re`` lets ``$`` match before a trailing line feed."""
    registry = _unchecked_registry(monkeypatch, {"X": NESTED_DIALECT})
    monkeypatch.setattr(schema_validator_module, "_dialect_problems", lambda document, defs: [])
    entry = registry.lookup_uri("urn:test:n4:1", "/$defs/X")
    switched = SchemaValidator(registry).validate_entry({"a": "a\n"}, entry)
    assert switched.valid  # ECMA-262 would refuse it: the hook was dropped


def test_no_registered_body_holds_schema(registry: SchemaRegistry) -> None:
    """N4. The 180 composed entries are unaffected: none holds a ``$schema`` member anywhere,
    and the validator over them still builds."""
    assert len(registry) == 180
    holding = [
        f"{entry.uri}{at}"
        for entry in registry
        for at, node in _objects("", plain(entry.body()))
        if "$schema" in node
    ]
    assert holding == []
    assert len(SchemaValidator(registry).meta_schema_problems()) == 0


# --- N5(a): a type whose __name__ raises ---------------------------------------------------


class _NamelessMeta(type):
    @property
    def __name__(cls) -> str:  # type: ignore[override]
        raise RuntimeError("no name")


class _Nameless(metaclass=_NamelessMeta):
    pass


def test_a_type_whose_name_raises_is_reported(validator: SchemaValidator) -> None:
    """N5(a). On 1145c35c ``instance_problems`` raised ``RuntimeError`` (it read the type's
    ``__name__`` through the metaclass); now the name is read through ``type`` itself."""
    value, key = _Nameless(), _Nameless()
    assert instance_problems({"a": value}) == ["/a: _Nameless is not a plain JSON value"]
    assert instance_problems({key: 1}) == ["/: member name of type _Nameless is not a string"]
    with pytest.raises(InstanceError, match="_Nameless is not a plain JSON value"):
        json_instance([value])  # type: ignore[list-item]
    with pytest.raises(InstanceError, match="_Nameless is not a plain JSON value"):
        validator.validate_entry([value], _entry(validator, IR))


# --- N5(c): memo-key and per-call-memo decisiveness ----------------------------------------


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
    """N5(c), mutants K1 (key without the dynamic scope: killed by the first case) and K2
    (key without the base URI: killed by the other two). Each case evaluates one ``$ref`` on
    one node and target twice with different results, so a key without that part reuses the
    wrong one."""
    root, resources, instance = case
    memo = _engine_errors(root, resources, instance, memo=True)
    assert memo == _engine_errors(root, resources, instance, memo=False)
    assert len(memo) == 1 and "integer" in memo[0][0]  # only the integer branch fails


def test_a_second_validation_sees_an_in_place_change(
    fixture: review_journey.PopulatedFixture, validator: SchemaValidator
) -> None:
    """N5(c), mutant T1 (one process-global memo): validate, change the same instance object
    in place (the root and a nested node), validate again: the second result is the changed
    instance's, not a stale hit."""
    case = "/schema_instance_checks/0"
    entry = _entry(validator, _assignment(case).schema_selector)
    instance = _row(fixture, case)["instance"]
    assert validator.validate_entry(instance, entry).valid
    instance["forged_member"] = True
    changed = validator.validate_entry(instance, entry)
    assert not changed.valid
    assert changed.issues == validator._unmemoized_result(instance, entry).issues
    del instance["forged_member"]
    assert validator.validate_entry(instance, entry).valid
    nested = _chain(3, {"op": "read", "selector": "a"})
    ir = _entry(validator, IR)
    assert validator.validate_entry(nested, ir).valid
    nested["input"]["input"]["selector"] = ""
    assert not validator.validate_entry(nested, ir).valid


class _AlwaysEqual(str):
    """A ``str`` subclass equal to everything (a caller-supplied handle field or member name),
    hashed as its text (so distinct member names stay distinct keys)."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return str.__hash__(self)


class _Unreadable:
    """A caller-supplied metadata mapping that raises when it is read."""

    def __init__(self, metadata: dict[str, Any]) -> None:
        self.metadata = metadata

    def keys(self) -> Any:
        raise RuntimeError("unreadable")

    def __getitem__(self, key: str) -> Any:
        return self.metadata[key]


def _unplain_assignments() -> Iterator[tuple[object, str]]:
    pinned = _assignment(SUBSTITUTED)
    proxy = MappingProxyType(pinned.metadata())
    yield object(), NOT_EXACT
    yield (
        FixtureSchemaAssignment(_AlwaysEqual(SUBSTITUTED), pinned.row_sha256, proxy),
        "assignment selector or digest is not exactly a str",
    )
    yield (
        FixtureSchemaAssignment(SUBSTITUTED, pinned.row_sha256, _Unreadable(pinned.metadata())),
        "assignment fields are unreadable",
    )
    yield (
        FixtureSchemaAssignment(
            SUBSTITUTED, pinned.row_sha256, MappingProxyType({"id": float("nan")})
        ),
        "assignment metadata is not plain JSON: /id: nan is not a JSON number",
    )


@pytest.mark.parametrize(
    ("assignment", "detail"),
    [
        pytest.param(*case, id=name)
        for name, case in zip(
            ["not-an-assignment", "str-subclass-selector", "unreadable-metadata", "nan-metadata"],
            _unplain_assignments(),
            strict=True,
        )
    ],
)
def test_an_assignment_that_is_not_plain_is_reported_and_not_evaluated(
    fixture: review_journey.PopulatedFixture,
    validator: SchemaValidator,
    assignment: object,
    detail: str,
) -> None:
    """N2 (each refusal of ``_resolved``): nothing is evaluated for it, and the report fails.
    On 1145c35c the first three raised or were evaluated through the caller's fields."""
    row = _row(fixture, SUBSTITUTED)
    outcome = evaluate_case(assignment, row, fixture.parsed.exact, validator)  # type: ignore[arg-type]
    assert outcome.result is None and not outcome.passed
    assert [(p.code, p.detail) for p in outcome.problems][-1] == ("coverage", detail)
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SUBSTITUTED)
    table = (*CASE_ASSIGNMENTS[:index], assignment, *CASE_ASSIGNMENTS[index + 1 :])
    report = check_contract_cases(fixture, assignments=table)  # type: ignore[arg-type]
    assert not report.passed
    assert ("coverage", SUBSTITUTED, "pinned case is not evaluated") in [
        (p.code, p.case, p.detail) for p in report.problems
    ]


def test_an_assignment_equal_only_under_python_equality_is_not_the_pinned_one(
    report: CaseReport,
) -> None:
    """N2 (by value with types). ``expected_valid: 0`` equals ``False`` under ``==``: on
    1145c35c a report holding it passed (its ``is True`` expectation even agreed)."""
    index = next(i for i, a in enumerate(CASE_ASSIGNMENTS) if not a.expected_valid)
    pinned = CASE_ASSIGNMENTS[index]
    zero = FixtureSchemaAssignment(
        pinned.case_selector,
        pinned.row_sha256,
        MappingProxyType({**pinned.metadata(), "expected_valid": 0}),
    )
    assert zero == pinned  # Python equality cannot tell them apart
    outcomes = list(report.outcomes)
    outcomes[index] = replace(outcomes[index], assignment=zero)
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed


def test_record_handles_are_read_with_exact_strings(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """N1/N2 (each caller handle field is read once and must be exactly a ``str``): an
    always-equal declared schema source, record schema field or record pointer is reported.
    On 1145c35c the first two were compared through their own ``__eq__`` and passed."""
    records = list(fixture.registry.records)
    declared = list(fixture.registry.schema_assignments())
    case = CASE_ASSIGNMENTS[0].case_selector

    forged = replace(declared[0], schema_source=_AlwaysEqual("elsewhere"))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry(tuple(records), (forged, *declared[1:])))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "SEM00F schema assignments are not exactly the pinned artifacts")
    ]

    first = records[0]
    moved = replace(first, schema=replace(first.schema, schema_def=_AlwaysEqual("Elsewhere")))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((moved, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "SEM00F record schema assignment differs")
    ]

    disowned = replace(first, origin=_AlwaysEqual("artifact"))  # not exactly "artifact"
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((disowned, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, "no SEM00F artifact record at this body pointer")
    ]

    unnamed = replace(first, pointer=_AlwaysEqual(first.pointer))
    report = check_contract_cases(
        FakeFixture(fixture, registry=FakeRegistry((unnamed, *records[1:]), tuple(declared)))
    )
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", "", "artifact record pointer is not a str"),
        ("record", case, "no SEM00F artifact record at this body pointer"),
    ]


def test_a_report_of_foreign_case_outcomes_does_not_pass(report: CaseReport) -> None:
    """N2 (``passed`` reads only its own outcome type): a ``CaseOutcome`` subclass claiming to
    pass does not make the report pass."""

    class Claimed(contract_cases.CaseOutcome):
        __slots__ = ()

        @property
        def passed(self) -> bool:
            return True

    outcomes = list(report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_selector == SUBSTITUTED)
    outcomes[index] = Claimed(outcomes[index].assignment, None, ())  # no result at all
    built = CaseReport(tuple(outcomes), ())
    assert built.problems == () and all(o.passed for o in built.outcomes)
    assert not built.passed
