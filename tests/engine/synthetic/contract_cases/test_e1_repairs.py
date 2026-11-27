"""REPAIR01C: the E1 boundary repairs of the DATA00F0 validator and C202 adapter (ADR-026).

Each section names its contract item and E1 finding. Regression tests of new behaviour fail (or
hang, under their timeout guard) on the pre-repair code; the run ledger records that. Tests of
existing checks (5(a)-(c), the item 6 differential) are characterization/decisiveness tests.
"""

from __future__ import annotations

import collections
import copy
import hashlib
import json
import re
import signal
import subprocess
import sys
import textwrap
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any

import pytest

from engine import schemas
from engine.codec import canonical_json as cjson
from engine.codec import resolve_pointer
from engine.codec.canonical_json import MAX_NESTING_DEPTH
from engine.schemas import (
    C201,
    C202,
    InstanceError,
    SchemaDocument,
    SchemaRegistrationError,
    SchemaRegistry,
    SchemaValidator,
    SchemaValidatorError,
    Selection,
    instance_problems,
    json_instance,
    register,
)
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases
from engine.synthetic.contract_cases.member_order import (
    CASE_MEMBER_ORDER,
    member_order_sha256,
    member_pointers,
)
from tests.support.paths import REPO_ROOT

from .child_output import output_after_ready
from .conftest import file_bytes
from .test_conformance import ARTIFACTS, EXACT_PROBLEM, FakeFixture, FakeRegistry

DIGEST = f"{C201.uri}#/$defs/Digest"
PINNED = {"version": C201.version, "digest": C201.sha256}
HEX64 = re.compile(r"^[a-f0-9]{64}$")


@contextmanager
def time_limit(seconds: float) -> Iterator[None]:
    """Fail (instead of hanging) when the body runs longer than ``seconds``."""

    def expire(signum: int, frame: object) -> None:
        raise TimeoutError(f"did not terminate within {seconds} s")

    previous = signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _digest(hex_value: str, subject: str = "manifest") -> dict[str, Any]:
    return {"algorithm": "sha256", "subject": subject, "hex": hex_value}


def _nested(depth: int) -> list[Any]:
    """``depth`` nested arrays: ``[]`` is 1, ``[[]]`` is 2 (cjson's count)."""
    value: list[Any] = []
    for _ in range(depth - 1):
        value = [value]
    return value


# --- 1. lone surrogates (E1-02-001, E1-02-r2-002) -----------------------------------------


def test_a_lone_surrogate_on_a_pattern_path_is_a_non_json_instance(
    validator: SchemaValidator,
) -> None:
    """Pre-repair: ``validate`` raised ``UnicodeEncodeError`` from the ECMA ``pattern``."""
    with pytest.raises(InstanceError, match="lone surrogate"):
        validator.validate(_digest("\ud800" * 64), DIGEST, **PINNED)
    assert instance_problems(_digest("\ud800" * 64)) == [
        "/hex: string holds a lone surrogate (not JSON text)"
    ]


def test_a_lone_surrogate_on_a_non_pattern_path_is_a_non_json_instance(
    validator: SchemaValidator,
) -> None:
    """Pre-repair: validated (to an enum failure) instead of being refused as non-JSON."""
    with pytest.raises(InstanceError, match="lone surrogate"):
        validator.validate(_digest("a" * 64, subject="\udfff"), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="lone surrogate"):
        json_instance({"a": ["ok", "x\udc00y"]})


def test_a_lone_surrogate_member_name_is_a_non_json_instance(validator: SchemaValidator) -> None:
    instance = {**_digest("a" * 64), "\ud83d": 1}
    assert instance_problems(instance) == ["/: member name holds a lone surrogate (not JSON text)"]
    with pytest.raises(InstanceError, match="lone surrogate"):
        validator.validate(instance, DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="lone surrogate"):
        json_instance({"\udfff": 1})
    # Scalar text outside the BMP (a valid pair decoded to one code point) stays JSON text.
    assert instance_problems({"\U0001f600": "\U0001f600"}) == []
    assert validator.validate(_digest("a" * 64), DIGEST, **PINNED).valid


def _replace_first_digest(node: Any) -> bool:
    """Replace the first 64-hex digest string under ``node`` by 64 lone surrogates."""
    items = node.items() if isinstance(node, dict) else enumerate(node)
    for key, value in list(items):
        if isinstance(value, str) and HEX64.match(value):
            node[key] = "\ud800" * 64
            return True
        if isinstance(value, dict | list) and _replace_first_digest(value):
            return True
    return False


def test_the_adapter_reports_a_surrogate_forged_body(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: ``check_contract_cases`` aborted with ``UnicodeEncodeError`` (the digest of
    ``view-permit-0007`` is on a ``pattern`` path)."""
    case = next(a for a in CASE_ASSIGNMENTS if a.case_id == "view-permit-0007")

    def forge(selector: str, value: Any) -> None:
        if selector == "/x_review_journey":
            assert _replace_first_digest(value["artifacts"][case.index]["instance"])

    report = check_contract_cases(FakeFixture(fixture, mutate=forge))
    assert not report.passed
    problems = [(p.code, p.case) for p in report.problems]
    assert set(problems) == {("body", case.case_selector)}
    outcome = report.outcome("view-permit-0007")
    assert outcome.result is None
    assert any("lone surrogate" in p.detail for p in outcome.problems)


# --- 2. cyclic and over-deep instances (E1-02-002, E1-02-r2-005) --------------------------


def _cycles() -> list[object]:
    direct: dict[str, Any] = {}
    direct["self"] = direct
    listed: list[Any] = []
    listed.append(listed)
    a: dict[str, Any] = {"x": 1}
    b: list[Any] = [a]
    a["back"] = {"via": b}  # a -> {via} -> b -> a
    return [direct, listed, a]


@pytest.mark.parametrize("index", range(3))
def test_a_cyclic_instance_is_reported_and_terminates(
    validator: SchemaValidator, index: int
) -> None:
    """Pre-repair: ``instance_problems`` looped forever (the guard turns that into a failure)."""
    instance = _cycles()[index]
    with time_limit(5):
        problems = instance_problems(instance)
        assert problems and all("cyclic reference" in p for p in problems)
        with pytest.raises(InstanceError, match="cyclic"):
            validator.validate(instance, DIGEST, **PINNED)


def test_json_instance_refuses_cycles_and_over_deep_values_without_recursion_error() -> None:
    """Pre-repair: ``json_instance`` raised ``RecursionError`` on both."""
    for cyclic in _cycles():
        with time_limit(5), pytest.raises(InstanceError, match="cyclic"):
            json_instance(cyclic)  # type: ignore[arg-type]
    with pytest.raises(InstanceError, match=f"deeper than {MAX_NESTING_DEPTH}"):
        json_instance(_nested(5000))
    with pytest.raises(InstanceError, match=f"deeper than {MAX_NESTING_DEPTH}"):
        json_instance(_nested(MAX_NESTING_DEPTH + 1))
    # The bound is cjson's: a value cjson itself would parse converts.
    deepest = _nested(MAX_NESTING_DEPTH)
    assert cjson.parse(json.dumps(deepest).encode()) == deepest
    assert json_instance(deepest) == deepest


def test_over_deep_and_shared_instances(validator: SchemaValidator) -> None:
    with pytest.raises(InstanceError, match="deeper than"):
        validator.validate(_nested(5000), DIGEST, **PINNED)
    assert instance_problems(_nested(MAX_NESTING_DEPTH)) == []
    assert len(instance_problems(_nested(MAX_NESTING_DEPTH + 1))) == 1
    # A container reached by two paths is not a cycle, but it is not a JSON tree either: it is
    # refused as shared (ADR-027; ADR-026 accepted it as its tree expansion).
    shared = [1, {"k": "v"}]
    assert instance_problems({"a": shared, "b": [shared, shared]}) == [
        "/b/0: container already reached by another path (shared)",
        "/b/1: container already reached by another path (shared)",
    ]
    with pytest.raises(InstanceError, match="shared"):
        json_instance({"a": shared, "b": shared})  # type: ignore[dict-item]
    # The same value as a tree (no container object twice) is plain JSON.
    tree = {"a": shared, "b": [copy.deepcopy(shared), copy.deepcopy(shared)]}
    assert instance_problems(tree) == []
    assert json_instance(tree) == {"a": shared, "b": [shared, shared]}  # type: ignore[arg-type]


def test_the_adapter_reports_a_cyclic_forged_body(fixture: review_journey.PopulatedFixture) -> None:
    """Pre-repair: ``check_contract_cases`` hung in ``instance_problems``."""

    def forge(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[0]["instance"]["self"] = value[0]["instance"]

    with time_limit(20):
        report = check_contract_cases(FakeFixture(fixture, mutate=forge))
    assert not report.passed
    assert {(p.code, p.case) for p in report.problems} == {("body", "/schema_instance_checks/0")}
    assert any("cyclic" in p.detail for p in report.problems)


# --- 3. single construction under concurrency (E1-02-003) ---------------------------------

# Child imports are built from the module objects (a move cannot leave a stale path).
CONCURRENT_FIRST_ACCESS = (
    "import json, sys, threading, time\n"
    f"from {schemas.__name__} import registry as registry_module\n"
    f"from {schemas.__name__} import validator as validator_module\n"
) + textwrap.dedent(
    """

    registry_builds, validator_builds = [], []
    original_register = registry_module.register

    def counting_register(*args, **kwargs):  # the registry's build starts with one register
        registry_builds.append(threading.get_ident())
        time.sleep(0.2)  # widen the window in which other threads arrive
        return original_register(*args, **kwargs)

    class CountingValidator(validator_module.SchemaValidator):
        def __init__(self, registry):
            validator_builds.append(threading.get_ident())
            time.sleep(0.2)
            super().__init__(registry)

    registry_module.register = counting_register
    validator_module.SchemaValidator = CountingValidator
    threads, registries, validators = 8, [], []
    barrier = threading.Barrier(threads)

    scenario = sys.argv[1]  # which accessor each thread calls first

    def first_access(index):
        registry_first = scenario == "registry-first" or (scenario == "mixed" and index % 2)
        barrier.wait()
        if registry_first:  # schema_registry's own lock alone must serialize these builds
            registries.append(registry_module.schema_registry())
            validators.append(validator_module.schema_validator())
        else:
            validators.append(validator_module.schema_validator())
            registries.append(registry_module.schema_registry())

    workers = [threading.Thread(target=first_access, args=(i,)) for i in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    print(json.dumps({
        "registry_builds": len(registry_builds),
        "validator_builds": len(validator_builds),
        "registries": len({id(r) for r in registries}),
        "validators": len({id(v) for v in validators}),
        "shared": all(v.registry is registries[0] for v in validators),
        "entries": len(registries[0]),
    }))
    """
)


@pytest.mark.parametrize("scenario", ["validator-first", "registry-first", "mixed"])
def test_the_registry_and_validator_are_built_once_on_concurrent_first_access(
    scenario: str,
) -> None:
    """In a fresh interpreter; pre-repair ``functools.cache`` built one per thread. Only the
    ``registry-first`` and ``mixed`` scenarios reach ``schema_registry()`` without the validator's
    lock, so only they decide the registry's own lock and its inner re-check (review finding 1:
    mutants L1/L2 survived ``validator-first`` alone)."""
    completed = subprocess.run(
        [sys.executable, "-c", CONCURRENT_FIRST_ACCESS, scenario],
        capture_output=True,
        text=True,
        timeout=180,
        check=True,
        cwd=REPO_ROOT,
    )
    outcome = json.loads(completed.stdout.strip().splitlines()[-1])
    assert outcome == {
        "registry_builds": 1,
        "validator_builds": 1,
        "registries": 1,
        "validators": 1,
        "shared": True,
        "entries": 180,
    }


def test_the_reset_seams_forget_only_the_cached_objects(
    registry: SchemaRegistry, validator: SchemaValidator
) -> None:
    """Each singleton's one test seam forgets its object (the next access builds a new one over
    the rebuilt registry) and puts back the session objects other fixtures hold."""
    from engine.schemas import registry as registry_module
    from engine.schemas import validator as validator_module

    assert registry_module.schema_registry() is registry
    assert validator_module.schema_validator() is validator
    try:
        validator_module._VALIDATOR.reset_for_tests()
        registry_module._REGISTRY.reset_for_tests()
        rebuilt = registry_module.schema_registry()
        assert rebuilt is not registry and rebuilt.inventory() == registry.inventory()
        assert registry_module.schema_registry() is rebuilt
        fresh = validator_module.schema_validator()
        assert fresh is not validator and fresh.registry is rebuilt
        assert validator_module.schema_validator() is fresh
    finally:  # restore the session objects other fixtures hold
        registry_module._REGISTRY.reset_for_tests(registry)
        validator_module._VALIDATOR.reset_for_tests(validator)


# --- 4. duplicate, extra and member-reordered records (E1-02-004, E1-02-r2-001) ------------


def _with_records(
    fixture: review_journey.PopulatedFixture, records: tuple[Any, ...]
) -> FakeFixture:
    return FakeFixture(
        fixture, registry=FakeRegistry(records, tuple(fixture.registry.schema_assignments()))
    )


def test_a_repeated_artifact_record_pointer_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: ``{r.pointer: r ...}`` silently kept one of the two records and passed."""
    records = tuple(fixture.registry.records)
    first = records[0]
    for repeated in (
        (first, first, *records[1:]),  # an identical copy
        (*records, replace(first, _body={**first.body(), "forged": True})),  # a later forgery
    ):
        report = check_contract_cases(_with_records(fixture, repeated))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", f"{ARTIFACTS}/0", "artifact record pointer is repeated")
        ]


def test_an_unassigned_artifact_record_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """Pre-repair: a record outside the pinned assignments was never looked at."""
    records = tuple(fixture.registry.records)
    for pointer in (f"{ARTIFACTS}/66/instance", "/schema_instance_checks/0/instance"):
        extra = replace(records[0], pointer=pointer)
        report = check_contract_cases(_with_records(fixture, (*records, extra)))
        assert not report.passed
        assert [(p.code, p.case, p.detail) for p in report.problems] == [
            ("record", pointer.removesuffix("/instance"), "artifact record is not assigned")
        ]


def _reordered(node: dict[str, Any], pointer: str = "") -> dict[str, Any]:
    """The same object with the members of the object at ``pointer`` in reverse order."""
    if pointer == "":
        return dict(reversed(list(node.items())))
    head, _, rest = pointer[1:].partition("/")
    out = dict(node)
    child = out[head]
    if isinstance(child, list):
        index, _, deeper = rest.partition("/")
        child = list(child)
        child[int(index)] = _reordered(child[int(index)], f"/{deeper}" if deeper else "")
        out[head] = child
    else:
        out[head] = _reordered(child, f"/{rest}" if rest else "")
    return out


def _forge_order(
    fixture: review_journey.PopulatedFixture,
    case: str,
    rewrite: Callable[[dict[str, Any]], dict[str, Any]],
) -> review_journey.PopulatedFixture:
    """Both SEM00F views of one case row rewritten consistently (declared source unchanged)."""
    forged = copy.deepcopy(fixture.parsed.fixture_view)
    group, _, index = case.rpartition("/")
    holder = resolve_pointer(forged, group)
    holder[int(index)] = rewrite(holder[int(index)])
    parsed = replace(
        fixture.parsed, exact=cjson.parse(json.dumps(forged).encode()), fixture_view=forged
    )
    return replace(fixture, parsed=parsed)


ORDER_PROBLEM = "row members are not in the pinned original order"


def test_a_member_reordered_body_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """Pre-repair: the row digest sorts members and the exact parse was forged consistently,
    so a reordered body passed."""
    case = "/schema_instance_checks/0"
    forged = _forge_order(
        fixture, case, lambda row: {**row, "instance": _reordered(row["instance"])}
    )
    row = forged.selection("/schema_instance_checks")[0]
    original = fixture.selection("/schema_instance_checks")[0]
    assert row == original and list(row["instance"]) != list(original["instance"])
    report = check_contract_cases(forged)
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_member_reordered_row_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """The body's position among the row's metadata members is pinned too."""
    case = "/x_review_correction_instances/2"
    forged = _forge_order(fixture, case, lambda row: {"instance": row["instance"], **row})
    report = check_contract_cases(forged)
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", case, EXACT_PROBLEM),
        ("body", case, ORDER_PROBLEM),
    ]


def test_a_nested_member_reorder_of_an_artifact_is_reported(
    fixture: review_journey.PopulatedFixture,
) -> None:
    """A nested object of a journey artifact reordered in both views and in its SEM00F record."""
    assignment = CASE_ASSIGNMENTS[0]
    body = fixture.selection("/x_review_journey")["artifacts"][0]["instance"]
    nested = next(k for k, v in body.items() if isinstance(v, dict) and len(v) > 1)
    forged = _forge_order(
        fixture,
        assignment.case_selector,
        lambda row: {**row, "instance": _reordered(row["instance"], f"/{nested}")},
    )
    reordered_body = forged.selection("/x_review_journey")["artifacts"][0]["instance"]
    records = list(fixture.registry.records)
    records[0] = replace(records[0], _body=reordered_body)
    report = check_contract_cases(_with_records(forged, tuple(records)))
    assert not report.passed
    # ADR-028 (changed assertion): the consistently forged exact parse is reported too.
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("record", assignment.case_selector, EXACT_PROBLEM),
        ("body", assignment.case_selector, ORDER_PROBLEM),
    ]


def test_the_order_pins_are_the_committed_document_order(report: contract_cases.CaseReport) -> None:
    """Re-derived from the committed bytes through FUND02's parser; the 83 originals pass with
    unchanged row digests and assignments; the line-feed join is injective (no member name
    holds a line feed)."""
    exact = cjson.parse(file_bytes(C202.path))
    assert list(CASE_MEMBER_ORDER) == [a.case_selector for a in CASE_ASSIGNMENTS]
    for assignment in CASE_ASSIGNMENTS:
        row = resolve_pointer(exact, assignment.case_selector)
        pointers = member_pointers(row)
        assert pointers is not None and not any("\n" in p for p in pointers)
        expected = hashlib.sha256("\n".join(pointers).encode()).hexdigest()
        assert CASE_MEMBER_ORDER[assignment.case_selector] == expected == member_order_sha256(row)
        assert pointers[0] == f"/{next(iter(row))}"  # document order, members first
    assert report.passed and report.problems == ()
    assert tuple(o.assignment for o in report.outcomes) == CASE_ASSIGNMENTS


def test_member_pointers_order_and_bounds() -> None:
    value = {"b": {"y": 1, "x": [{"q": 1, "p": 2}]}, "a": None}
    assert member_pointers(value) == ("/b", "/b/y", "/b/x", "/b/x/0/q", "/b/x/0/p", "/a")
    assert member_pointers({"a~/b": 1}) == ("/a~0~1b",)
    assert member_pointers({1: 2}) is None
    cyclic: dict[str, Any] = {}
    cyclic["c"] = cyclic
    with time_limit(5):
        assert member_pointers(cyclic) is None and member_order_sha256(cyclic) is None
    assert member_order_sha256({"\ud800": 1}) is not None  # hashed, never raised


# --- 5. decisive tests (E1-02-005..008, E1-02-r2-003, E1-02-r2-006) ------------------------


def _synthetic(defs: dict[str, Any]) -> tuple[SchemaDocument, dict[str, bytes]]:
    data = json.dumps(
        {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "urn:test:e1:1",
         "$defs": defs}
    ).encode()  # fmt: skip
    document = SchemaDocument(
        path="tests/synthetic/e1.json",
        uri="urn:test:e1:1",
        version="1",
        sha256=hashlib.sha256(data).hexdigest(),
    )
    return document, {document.path: data}


def test_meta_schema_problems_names_a_meta_invalid_body(monkeypatch: pytest.MonkeyPatch) -> None:
    """5(a). J0's shape check refuses the body first (defence in depth), so it is patched out
    here only; the validator's own meta-schema pass must then name the body."""
    from engine.schemas import registry as j0_module

    document, sources = _synthetic({"Bad": {"type": "string", "minLength": -1}, "Ok": {}})
    selections = [Selection(document, "/$defs/Bad"), Selection(document, "/$defs/Ok")]
    with pytest.raises(SchemaRegistrationError):
        register("E1", selections, sources=sources)
    monkeypatch.setattr(j0_module, "shape_problems", lambda body: [])
    problems = SchemaValidator(register("E1", selections, sources=sources)).meta_schema_problems()
    assert len(problems) == 1 and problems[0].startswith("urn:test:e1:1#/$defs/Bad /minLength:")


NESTED = "/$defs/X/properties/a/items/anyOf/1/properties/b"


@pytest.mark.parametrize(
    ("leaf", "expected"),
    [
        ({"patternProperties": {"^x": {}}}, "patternProperties would use Python regular"),
        ({"type": "string", "pattern": "\\Z"}, "is not ECMA-262"),
    ],
)
def test_the_construction_walker_finds_nested_keywords(leaf: dict[str, Any], expected: str) -> None:
    """5(b): through ``properties``, ``items`` and ``anyOf``, several levels deep."""
    body = {
        "type": "object",
        "properties": {
            "a": {
                "type": "array",
                "items": {"anyOf": [{"type": "string"}, {"properties": {"b": leaf}}]},
            }
        },
    }
    document, sources = _synthetic({"X": body})
    registry = register("E1", [Selection(document, "/$defs/X")], sources=sources)
    with pytest.raises(SchemaValidatorError) as caught:
        SchemaValidator(registry)
    assert caught.value.problems == (caught.value.problems[0],) and caught.value.problems[
        0
    ].startswith(f"urn:test:e1:1#{NESTED}: ")
    assert expected in caught.value.problems[0]


def test_seam_view_neg_fails_at_its_exact_keyword(report: contract_cases.CaseReport) -> None:
    """5(c): the missing ``parent_packet_ref`` is located exactly, not as an empty location."""
    result = report.outcome("SEAM-VIEW-NEG").result
    assert result is not None and not result.valid
    entry = f"{C202.uri}#/$defs/SemanticEvidenceView"
    assert [
        (i.instance_path, i.keyword, i.entry_uri, i.keyword_location) for i in result.issues
    ] == [("", "required", entry, f"{entry}/required")]
    assert "'parent_packet_ref' is a required property" in result.issues[0].message


# --- 6. FUND04's closed validator versus schema_validator (E1-02-009, E1-02-r2-004) ------------


def _fund04_corpus() -> list[tuple[str, object]]:
    """FUND04's own records from its conftest ``World`` as (F2 definition, instance) pairs."""
    from engine.use_policy import Binding, Evaluation, evaluate_use, gate
    from tests.support.use_policy import T1, World, ref

    corpus: list[tuple[str, object]] = []
    world = World()
    world.decide()
    world.entitle()
    requests = [world.request(), world.request(purpose_class="sensitive_unknown")]
    for request in requests:
        evaluation = evaluate_use(request, world.registry, world.control, T1)
        assert isinstance(evaluation, Evaluation)
        record = evaluation.to_json()
        corpus += [("F1UseEvaluation", record), ("F1UseScope", record["request_scope"])]
        corpus += [("F1VersionRef", r) for r in record["input_lineage_refs"]]
        corpus += [("F1VersionRef", r) for r in record["decision_versions"]]
        corpus += [("F1KnownValue", record["request_scope"]["actor_nexus"])]
        bound = gate(
            evaluation, act="serve", stage="serve", policy=world.registry, control=world.control,
            retention_ref=ref("RD-1"), retention_allowed=True, evidence_locator="fund04:e",
            now=T1,
        )  # fmt: skip
        if isinstance(bound, Binding):
            binding = bound.to_json()
            corpus += [("PolicyBinding", binding), ("VersionRef", binding["retention_ref"])]
    corpus.append(("F1KnownValue", {"value": None, "unknown_owner": "operator"}))
    return corpus


def _mutants(instance: object) -> Iterator[object]:
    """Missing member, extra member, wrong type, bad date-time and enum violations, at every
    object and leaf of the instance (one change per mutant)."""
    if isinstance(instance, dict):
        for key in instance:
            yield {k: v for k, v in instance.items() if k != key}  # missing (required?) member
            for child in _mutants(instance[key]):
                yield {**instance, key: child}
        yield {**instance, "unexpected_member": "x"}  # extra member
        yield [instance]  # wrong type
    elif isinstance(instance, list):
        for i, item in enumerate(instance):
            for child in _mutants(item):
                yield [*instance[:i], child, *instance[i + 1 :]]
        yield {}  # wrong type
    elif isinstance(instance, str):
        yield 5  # wrong type
        yield "zz-not-an-enum-member"  # enum violation where the string is an enum
        yield "2030-01-01 00:00:00"  # bad RFC 3339 date-time (space separator)
        yield "2030-13-45T25:61:61Z"  # bad date-time
        yield ""  # minLength
    elif isinstance(instance, bool) or instance is None:
        yield "true"
    elif isinstance(instance, int):
        yield -1
        yield "1"
        yield True


def test_fund04_is_never_more_permissive_than_f0_validator(
    validator: SchemaValidator, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every instance FUND04's closed validator accepts, ``schema_validator`` accepts; the instances
    FUND04 alone rejects are recorded: each is a ``format: date-time`` rejection (asserted only
    by FUND04; ``schema_validator`` treats ``format`` as an annotation)."""
    from engine.use_policy import record_schemas as fund04_schemas
    from engine.use_policy.record_schemas import F2_URI, SCHEMAS, SchemaError
    from engine.use_policy.record_schemas import validate as fund04_validate

    shared = list(SCHEMAS[F2_URI]["$defs"])
    assert shared == [
        "PolicyBinding", "F1UseEvaluation", "F1UseScope", "F1VersionRef", "F1KnownValue",
        "VersionRef",
    ]  # fmt: skip
    corpus = _fund04_corpus()
    assert {name for name, _ in corpus} == set(shared)
    checked, only_fund04_rejects = 0, collections.Counter[str]()
    rejected_by_fund04_only: list[tuple[str, object]] = []
    for name, base in corpus:
        uri = f"{F2_URI}#/$defs/{name}"
        entry = validator.registry.lookup_uri(uri)
        for instance in (base, *_mutants(base)):
            try:
                fund04_validate(uri, instance)
                fund04_ok = True
            except SchemaError:
                fund04_ok = False
            f0 = validator.validate(json_instance(instance), uri, version=entry.version,  # type: ignore[arg-type]
                                    digest=entry.digest)  # fmt: skip
            checked += 1
            assert f0.valid or not fund04_ok, (name, instance, f0.issues)
            if instance is base:
                assert fund04_ok and f0.valid, name
            if f0.valid and not fund04_ok:
                only_fund04_rejects[name] += 1
                rejected_by_fund04_only.append((uri, instance))
    assert checked > 1000
    # The named example: a bad date-time FUND04 rejects and schema_validator (annotation) accepts.
    evaluation = next(b for n, b in corpus if n == "F1UseEvaluation")
    assert isinstance(evaluation, dict)
    bad = {**evaluation, "evaluated_at": "2030-01-01 00:00:00"}
    with pytest.raises(SchemaError, match="date-time"):
        fund04_validate(f"{F2_URI}#/$defs/F1UseEvaluation", bad)
    entry = validator.registry.lookup_uri(f"{F2_URI}#/$defs/F1UseEvaluation")
    assert validator.validate(bad, entry.uri, version=entry.version, digest=entry.digest).valid
    assert only_fund04_rejects["F1UseEvaluation"] > 0
    # Every FUND04-only rejection is date-time: without that one assertion FUND04 accepts them.
    monkeypatch.setattr(fund04_schemas, "_date_time", lambda text: True)
    for uri, instance in rejected_by_fund04_only:
        fund04_validate(uri, instance)


# --- 5(d). killing tests for the mutation-pass survivors (run ledger, mutation table) ------


def test_an_unavailable_case_group_is_reported(fixture: review_journey.PopulatedFixture) -> None:
    """Survivor A04: a group SEM00F cannot select is a named coverage problem of its own."""

    class Unavailable(FakeFixture):
        def selection(self, selector: str) -> Any:
            if selector == "/x_review_correction_instances":
                raise LookupError("not selectable")
            return self.base.selection(selector)

    report = check_contract_cases(Unavailable(fixture))
    assert not report.passed
    assert [(p.code, p.case, p.detail) for p in report.fixture_problems] == [
        ("coverage", "/x_review_correction_instances", "unavailable: not selectable")
    ]
    assert {o.assignment.case_selector for o in report.outcomes if o.problems} == {
        f"/x_review_correction_instances/{i}" for i in range(7)
    }


def test_passed_requires_each_expected_outcome_even_without_problems(
    report: contract_cases.CaseReport,
) -> None:
    """Survivors A28/A29: a directly built outcome with no problem but the wrong (or no)
    structural result does not pass, and neither does a report holding it."""
    outcomes = list(report.outcomes)
    index = next(i for i, o in enumerate(outcomes) if o.assignment.case_id == "SEAM-PACKET-POS")
    invalid = report.outcome("SEAM-BATCH-NEG").result
    assert invalid is not None and not invalid.valid
    for result in (invalid, None):
        wrong = contract_cases.CaseOutcome(outcomes[index].assignment, result, ())
        assert not wrong.passed
        forged = contract_cases.CaseReport((*outcomes[:index], wrong, *outcomes[index + 1 :]), ())
        assert forged.problems == () and not forged.passed


def test_the_inventory_oracle_names_each_unregistered_selection(
    companion: dict[str, Any],
) -> None:
    """Survivor R06: over J0's registry alone each of DATA00F0's 66 selections is named."""
    from engine.schemas import selection_inventory_problems
    from tests.support.schemas import SHARED_FIXTURE_SELECTIONS, closure_registry

    problems = selection_inventory_problems(closure_registry(), companion["selections"])
    unregistered = [p for p in problems if p.startswith("not registered ")]
    assert unregistered == [f"not registered {d.path}{s}" for d, s in SHARED_FIXTURE_SELECTIONS]


def test_a_container_reached_shallow_and_again_deep_is_refused_as_shared() -> None:
    """ADR-027 (was ``..._rechecked_where_it_sits_deeper``, ADR-026): the shared container is
    refused where it recurs; the same value as a tree is still held to the nesting bound."""
    shared = _nested(MAX_NESTING_DEPTH - 2)  # fits at depth 1, too deep at depth 3
    assert instance_problems([shared, [[shared]]]) == [
        "/1/0/0: container already reached by another path (shared)"
    ]
    assert instance_problems([shared, [shared]]) == [
        "/1/0: container already reached by another path (shared)"
    ]
    tree = [shared, [[copy.deepcopy(shared)]]]
    problems = instance_problems(tree)
    assert len(problems) == 1 and problems[0].startswith("/1/0/0/")
    assert "deeper than" in problems[0]
    with pytest.raises(InstanceError, match="deeper than"):
        json_instance(tree)  # type: ignore[arg-type]
    assert instance_problems([shared, [copy.deepcopy(shared)]]) == []


# --- ADR-027: independent-review corrections ------------------------------------------------


def _shared_levels(levels: int) -> list[Any]:
    """``n = [n, n]`` ``levels`` times: ``levels + 1`` containers deep, 2**levels leaves as a
    tree, but only ``levels + 1`` container objects."""
    value: list[Any] = []
    for _ in range(levels):
        value = [value, value]
    return value


SHARED = "container already reached by another path (shared)"


SHARED_VALUE = (
    f"from {schemas.__name__} import InstanceError, schema_validator, json_instance\n"
    f"from {schemas.__name__} import C201\n"
) + textwrap.dedent(
    """

    validator = schema_validator()
    value = []
    for _ in range(40):
        value = [value, value]
    calls = {
        "validate": lambda: validator.validate(
            value, f"{C201.uri}#/$defs/Digest", version=C201.version, digest=C201.sha256
        ),
        "json_instance": lambda: json_instance(value),
    }
    print("ready", flush=True)
    for name, call in calls.items():
        try:
            call()
            print(name, "accepted", flush=True)
        except InstanceError as exc:
            print(name, "refused:", str(exc).partition(";")[0], flush=True)
    """
)


def test_ready_child_output_is_preserved_when_the_writer_finishes_first() -> None:
    """Force the pipe's readiness and both result lines to be available in the same read."""
    with subprocess.Popen(
        [sys.executable, "-c", "print('ready'); print('first'); print('second')"],
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        process.wait(timeout=30)  # Only this tiny capture fixture runs to completion up front.
        assert output_after_ready(process, "a 40-level shared value").splitlines() == [
            "first",
            "second",
        ]


def test_a_shared_container_value_is_refused_quickly() -> None:
    """Review finding 3. On 6abd64c8 ``validate`` (the engine's error message is the repr of the
    2**40-leaf expansion, built in C where no signal handler runs) and ``json_instance`` (the
    conversion) never finished; a fresh interpreter is killed after the time budget instead."""
    with subprocess.Popen(
        [sys.executable, "-c", SHARED_VALUE], stdout=subprocess.PIPE, text=True, cwd=REPO_ROOT
    ) as process:
        output = output_after_ready(process, "a 40-level shared value")
    first = f"{'/0' * 39}/1: {SHARED}"  # the deepest shared level is met first
    assert output.splitlines() == [f"validate refused: {first}", f"json_instance refused: {first}"]


def test_shared_containers_are_refused_by_the_walk() -> None:
    """Review finding 3 (in-process half). On 6abd64c8 the walk accepted each value (``[]``)."""
    instance = _shared_levels(40)
    # One problem per shared level (the second occurrence of each list object), deepest first.
    with time_limit(2):
        assert instance_problems(instance) == [
            f"{'/0' * k}/1: {SHARED}" for k in reversed(range(40))
        ]
    # A dict placed twice is refused too (cjson and stdlib json never share a container).
    member = {"k": "v"}
    with pytest.raises(InstanceError, match=re.escape(SHARED)):
        json_instance({"a": member, "b": [member]})
    for parsed in (cjson.parse(b'{"a":{"k":"v"},"b":[{"k":"v"}]}'),
                   json.loads('{"a":{"k":"v"},"b":[{"k":"v"}]}')):  # fmt: skip
        assert instance_problems(parsed) == []
        assert json_instance(parsed) == {"a": member, "b": [member]}


def test_instance_problems_walks_each_container_once() -> None:
    """Review finding 4 (mutant V6: the skip of an already-walked container removed walks the
    2**120-leaf expansion). On 6abd64c8 the walk accepted the value (``[]``)."""
    instance = _shared_levels(120)
    with time_limit(2):
        problems = instance_problems(instance)
    assert len(problems) == 120 and all(p.endswith(SHARED) for p in problems)


class _OverridingStr(str):
    """A ``str`` whose ``encode`` hides its surrogate (review finding 2)."""

    def encode(self, *args: Any, **kwargs: Any) -> bytes:  # type: ignore[override]
        return b"x"


def test_a_str_subclass_is_not_a_plain_json_value(validator: SchemaValidator) -> None:
    """Review finding 2. On 6abd64c8 ``validate`` raised ``UnicodeEncodeError`` from the ECMA
    ``pattern`` and ``json_instance`` returned the subclass unchanged."""
    hidden = _OverridingStr("\ud800" * 64)
    with pytest.raises(InstanceError, match="_OverridingStr is not a plain JSON value"):
        validator.validate(_digest(hidden), DIGEST, **PINNED)
    with pytest.raises(InstanceError, match="_OverridingStr is not a plain JSON value"):
        json_instance(_OverridingStr("plain text"))  # type: ignore[arg-type]
    assert instance_problems({"s": _OverridingStr("a")}) == [
        "/s: _OverridingStr is not a plain JSON value"
    ]


class _FlippingDict(dict[str, Any]):
    """Checked once, then a cycle on the next ``items()`` call (review finding 5)."""

    calls = 0

    def items(self) -> Any:
        self.calls += 1
        if self.calls > 1:
            return {"loop": self}.items()
        return super().items()


class _PlainList(list[Any]):
    pass


def test_dict_and_list_subclasses_are_not_plain_json_values(validator: SchemaValidator) -> None:
    """Review finding 5. On 6abd64c8 ``json_instance`` checked the dict subclass, then iterated
    it again to convert and raised ``RecursionError``; it also converted a list subclass."""
    flipping = _FlippingDict(a=1)
    with time_limit(5), pytest.raises(InstanceError, match="_FlippingDict is not a plain JSON"):
        json_instance(flipping)
    with pytest.raises(InstanceError, match="_PlainList is not a plain JSON value"):
        json_instance({"a": _PlainList([1])})
    with pytest.raises(InstanceError, match="_FlippingDict is not a plain JSON value"):
        validator.validate(_FlippingDict(_digest("a" * 64)), DIGEST, **PINNED)


@pytest.mark.parametrize("slow_setup", [True, False])
def test_child_timeout_starts_at_readiness_and_reaps_a_stall(slow_setup, monkeypatch):
    script = (
        "import time; time.sleep(5.2); print('ready', flush=True); print('finished')"
        if slow_setup
        else "import time; print('ready', flush=True); time.sleep(15)"
    )
    with subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True) as p:
        waits = []
        wait = p.wait

        def observed_wait(timeout=None):
            waits.append(timeout)
            return wait(timeout=timeout)

        monkeypatch.setattr(p, "wait", observed_wait)
        if slow_setup:
            assert output_after_ready(p, "fixture").splitlines() == ["finished"]
            assert waits == [5]
        else:
            with pytest.raises(pytest.fail.Exception, match="within 5 s"):
                output_after_ready(p, "fixture")
            assert waits == [5, None]  # real bounded wait, then reap the killed child
            assert p.returncode is not None and p.returncode < 0
