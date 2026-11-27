"""The C202 example cases checked against their registered schemas: all 83 original cases.

The invariant: a report passes only when every one of exactly the 83 pinned original cases
(``CASE_ASSIGNMENTS``, in order) was taken unchanged from the committed C202 bytes, validated by
the one ``schema_validator()``, and reached its own expected outcome. Nothing a caller supplies
can vouch for itself: not the fixture, not an assignment, not a row, not a validator. Hence the
anti-forgery scaffolding below: each caller value is read once, through exact types and base-class
slots (never a subclass's ``__eq__``, properties or methods), copied privately before it is
checked, and held to pins taken from the committed bytes; a caller's own validator is used and
recorded but never passes.

The bodies come only from the loaded review journey (``load_journey``, realm
``engine.synthetic.REALM``), which the caller passes in: this module never imports the review
journey and never reads or parses ``C202-contracts.json`` itself, so there is no second loader.
Each body is transported unchanged into the registered-schema validator and the structural
outcome is compared with the case's own ``expected_valid``.

``check_contract_cases`` refuses a fixture outside the synthetic realm, one claiming runtime
authority, or one whose declared source (path and SHA-256) is not the C202 document the registry
holds; byte integrity of the source is the journey loader's, and every case row is additionally
checked against its own pinned original digest here. It reports, per case and in total:

* ``coverage``: a pinned case with no fixture row, a fixture row with no assignment, a pinned
  ``CASE_ASSIGNMENTS`` case that was not evaluated, or an evaluated assignment that is not a
  pinned original (a pass requires exactly the pinned 83, in order);
* ``record``: a journey artifact whose record (pointer, artifact id, schema source) differs from
  the assignment, journey schema assignments that are not exactly the 66 pinned ones, two
  artifact records at one body pointer, or an artifact record at a pointer no pinned assignment
  names; or a case row of the journey's exact parse (``parsed.exact``, which the caller supplies)
  that is not a plain codec value or is not the committed original: its plain view must hash to
  the pinned row digest and hold the pinned member order;
* ``body``: a case row or artifact record body that is not a plain JSON value (exact
  ``dict``/``list``/``str`` types, a tree, no lone surrogate, no over-deep nesting, no over-long
  integer: checked first, and nothing else is read from a refused row); a case row (body
  included) whose digest under the declared C202 fixture codec is not the pinned original, that
  is not, value for value, the node of the journey's exact parse, or that holds the pinned
  original value with its members in another order (``CASE_MEMBER_ORDER``: the fixture codec's
  digest sorts members, so the order is pinned separately);
* ``coverage`` also: an assignment that is not exactly a ``FixtureSchemaAssignment`` (a subclass
  may override ``__eq__`` or its properties; its fields are read through the base slots only and
  it never vouches for a case);
* ``body``/``record`` also: a case row or exact-parse row that the caller's own code (a record's
  ``schema`` or ``body()``) changed while its case was evaluated. Every check and the validation
  read private copies taken as each caller value was checked;
* ``metadata``: case metadata (id, schema_def, expected_valid, evidence_class, reason) that
  differs from the pinned original, i.e. a changed expectation;
* ``schema``: a schema target missing from the registry or not at the pinned version/digest;
* ``outcome``: a structural result other than the expected one.

A pass also requires that every case was validated by exactly ``schema_validator()`` (the default;
a caller's own ``SchemaValidator`` is used and reported but never passes). A pass is structural
only. Every non-schema integrity check stays the review journey's; runtime enforcement of the R1
mutation guards, eligibility and the ordered journey belong to later owners; nothing here is
runtime, source, human or production evidence. See ADR-016, ADR-019, ADR-021, ADR-026, ADR-028,
ADR-029 and ADR-030.
"""

from __future__ import annotations

import copy
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.codec import (
    BindingError,
    Json,
    PointerError,
    fixture_python_json_ascii_sha256,
    resolve_pointer,
    value_problems,
)
from engine.schemas import (
    C202,
    InstanceError,
    SchemaLookupError,
    SchemaValidator,
    ValidationResult,
    instance_problems,
    json_instance,
    schema_validator,
)
from engine.synthetic import REALM

from .assignments import CASE_ASSIGNMENTS, GROUPS, FixtureSchemaAssignment
from .member_order import CASE_MEMBER_ORDER, member_order_sha256

QUALIFICATION: Final = (
    "structural C202 fixture-schema conformance only: no runtime eligibility, mutation-guard "
    "enforcement, source use, human truth or production activation"
)
ARTIFACTS: Final = "/x_review_journey/artifacts"
# The pinned original row digest of each case (the member-order pin applies to that value only).
_PINNED_ROW_SHA256: Final = {a.case_selector: a.row_sha256 for a in CASE_ASSIGNMENTS}
_PINNED_ARTIFACT_BODIES: Final = frozenset(
    a.body_selector for a in CASE_ASSIGNMENTS if a.group == ARTIFACTS
)
_PINNED_BY_CASE: Final = {a.case_selector: a for a in CASE_ASSIGNMENTS}
_PINNED_SELECTOR_BY_ID: Final = {a.case_id: a.case_selector for a in CASE_ASSIGNMENTS}
# The base class's slot descriptors: a subclass's properties or methods are never consulted.
_CASE_SLOT: Final[Any] = FixtureSchemaAssignment.__dict__["case_selector"]
_DIGEST_SLOT: Final[Any] = FixtureSchemaAssignment.__dict__["row_sha256"]
_METADATA_SLOT: Final[Any] = FixtureSchemaAssignment.__dict__["_metadata"]
NOT_EXACT: Final = "assignment is not exactly a FixtureSchemaAssignment"


def _metadata_key(metadata: dict[str, Any]) -> str:
    """A by-value key of plain metadata (exact types checked first): ``repr`` keeps member
    order and tells ``True`` from ``1`` and ``"1"``."""
    return repr(list(dict.items(metadata)))


_PINNED_KEYS: Final = {
    a.case_selector: (a.row_sha256, _metadata_key(a.metadata())) for a in CASE_ASSIGNMENTS
}


def _resolved(assignment: object) -> tuple[FixtureSchemaAssignment | None, tuple[str, ...]]:
    """The assignment to evaluate in place of the caller's, and its problems (ADR-029).

    Its three fields are read once each through the base class's slots (never a subclass's
    properties, methods or ``__eq__``), must be exact types (the metadata a plain JSON object)
    and are copied. A copy equal by value to a pinned original is replaced by that original;
    otherwise the copy is evaluated (each of its fields is held to the pins by the case checks).
    A subclass is reported even when its values are a pinned original's."""
    problems: tuple[str, ...] = ()
    if type(assignment) is not FixtureSchemaAssignment:
        problems = (NOT_EXACT,)
        if not issubclass(type(assignment), FixtureSchemaAssignment):
            return None, problems
    try:
        case = _CASE_SLOT.__get__(assignment)
        digest = _DIGEST_SLOT.__get__(assignment)
        metadata = dict(_METADATA_SLOT.__get__(assignment))  # the one read of the mapping
    except Exception:  # a caller-supplied mapping may raise anything
        return None, (*problems, "assignment fields are unreadable")
    if type(case) is not str or type(digest) is not str:
        return None, (*problems, "assignment selector or digest is not exactly a str")
    refused = instance_problems(metadata)
    if refused:
        return None, (*problems, f"assignment metadata is not plain JSON: {'; '.join(refused[:8])}")
    if _PINNED_KEYS.get(case) == (digest, _metadata_key(metadata)):
        return _PINNED_BY_CASE[case], problems
    own = FixtureSchemaAssignment(case, digest, MappingProxyType(copy.deepcopy(metadata)))
    return own, problems


def _is_pinned(assignment: object, pinned: FixtureSchemaAssignment) -> bool:
    """``assignment`` is exactly ``pinned`` by type and value (never the caller's ``__eq__``)."""
    if assignment is pinned:
        return True
    resolved, problems = _resolved(assignment)
    return resolved is pinned and not problems  # identity: a copy's own ``==`` is not used


def _same_tree(a: object, b: object) -> bool:
    """``a`` (any caller value) is the same JSON value as ``b`` (a private plain tree), written
    the same way. Types are compared first and exactly, so ``a`` is only ever read through the
    builtin ``dict``/``list`` methods or compared as an exact scalar (no caller code runs); a
    cycle or sharing in ``a`` ends at the first node where ``b``, a finite tree, differs."""
    stack: list[tuple[object, object]] = [(a, b)]
    while stack:
        x, y = stack.pop()
        if type(x) is not type(y):
            return False
        if type(x) is dict:
            assert type(y) is dict
            keys = list(dict.keys(x))
            if any(type(k) is not str for k in keys) or keys != list(dict.keys(y)):
                return False  # a foreign key is never compared through its own ``__eq__``
            stack.extend(zip(dict.values(x), dict.values(y), strict=True))
        elif type(x) is list:
            assert type(y) is list
            if list.__len__(x) != list.__len__(y):
                return False
            stack.extend(zip(x, y, strict=True))
        elif x != y:  # exact str/int/float/bool/None or codec JsonNumber
            return False
    return True


# --- the review-journey handles consumed here (structural types; the journey is not imported) -


class _Source(Protocol):
    @property
    def path(self) -> str: ...
    @property
    def sha256(self) -> str: ...


class _Parsed(Protocol):
    @property
    def source(self) -> _Source: ...
    @property
    def exact(self) -> Json: ...


class _SchemaAssignment(Protocol):
    @property
    def artifact_id(self) -> str: ...
    @property
    def schema_def(self) -> str: ...
    @property
    def schema_source(self) -> str: ...


class _Record(Protocol):
    @property
    def origin(self) -> str: ...
    @property
    def pointer(self) -> str: ...
    @property
    def schema(self) -> _SchemaAssignment | None: ...
    def body(self) -> Any: ...


class _Registry(Protocol):
    @property
    def records(self) -> Sequence[_Record]: ...
    def schema_assignments(self) -> Sequence[_SchemaAssignment]: ...


class PopulatedFixtureLike(Protocol):
    """What the conformance run reads from ``review_journey.PopulatedFixture``."""

    @property
    def realm(self) -> str: ...
    @property
    def runtime_authority(self) -> bool: ...
    @property
    def parsed(self) -> _Parsed: ...
    @property
    def registry(self) -> _Registry: ...
    def selection(self, selector: str) -> Any: ...


class CaseRefusal(ValueError):
    """The fixture is not the synthetic, authority-free, pinned C202 fixture."""


@dataclass(frozen=True, slots=True)
class CaseProblem:
    code: str  # coverage | record | body | metadata | schema | outcome
    case: str  # the case selector ('' for whole-fixture problems)
    detail: str


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    """One original case: the expected and the actual structural outcome."""

    # The resolved assignment that was evaluated (a pinned original or a private copy), or the
    # caller's own object only when it could not be resolved (then it always has a problem).
    assignment: FixtureSchemaAssignment
    result: ValidationResult | None  # None when the body or schema was unavailable
    problems: tuple[CaseProblem, ...]
    # The validator used was exactly ``schema_validator()`` (ADR-030): a caller's own validator,
    # even a fresh ``SchemaValidator`` over the same registry, never makes a case pass.
    schema_validated: bool = False

    @property
    def expected_valid(self) -> bool:
        return self.assignment.expected_valid

    @property
    def valid(self) -> bool | None:
        return None if self.result is None else self.result.valid

    @property
    def passed(self) -> bool:
        return (
            not self.problems
            and self.schema_validated is True
            and self.valid is self.expected_valid
        )


@dataclass(frozen=True, slots=True)
class CaseReport:
    """Every case outcome plus the whole-fixture problems, in assignment order."""

    outcomes: tuple[CaseOutcome, ...]
    fixture_problems: tuple[CaseProblem, ...]
    qualification: str = QUALIFICATION

    @property
    def problems(self) -> tuple[CaseProblem, ...]:
        return self.fixture_problems + tuple(p for o in self.outcomes for p in o.problems)

    @property
    def schema_validated(self) -> bool:
        """There are case outcomes, and every one was validated by exactly ``schema_validator()``
        (ADR-030)."""
        return bool(self.outcomes) and all(
            type(o) is CaseOutcome and o.schema_validated is True for o in self.outcomes
        )

    @property
    def passed(self) -> bool:
        """No problem, and exactly the pinned ``CASE_ASSIGNMENTS`` (every member, digest and
        metadata equal, in order) were evaluated by ``schema_validator()``, each to its expected
        outcome (``CaseOutcome.passed`` requires the validator, ADR-030)."""
        return (
            not self.problems
            and len(self.outcomes) == len(CASE_ASSIGNMENTS)
            and all(
                type(o) is CaseOutcome and _is_pinned(o.assignment, p) and o.passed
                for o, p in zip(self.outcomes, CASE_ASSIGNMENTS, strict=True)
            )
        )

    def outcome(self, case_id: str) -> CaseOutcome:
        """The outcome of the pinned case ``case_id``, found by its pinned case selector in the
        resolved assignments (read through the base slot, exact ``str``), never through a
        caller value (ADR-030)."""
        selector = _PINNED_SELECTOR_BY_ID.get(case_id)
        if selector is not None:
            for outcome in self.outcomes:
                assignment = outcome.assignment
                if type(assignment) is FixtureSchemaAssignment:
                    case = _CASE_SLOT.__get__(assignment)
                    if type(case) is str and case == selector:
                        return outcome
        raise KeyError(case_id)

    def require_passed(self) -> CaseReport:
        if not self.passed:
            details = [f"{p.code} {p.case}: {p.detail}" for p in self.problems[:8]]
            raise AssertionError("C202 fixture-schema adapter failed: " + "; ".join(details))
        return self


def require_fixture(fixture: PopulatedFixtureLike, validator: SchemaValidator) -> None:
    """Refuse anything but the synthetic, authority-free fixture of the pinned C202 bytes."""
    if fixture.realm != REALM:
        raise CaseRefusal(f"realm {fixture.realm!r} is not {REALM!r}")
    if fixture.runtime_authority is not False:
        raise CaseRefusal("a fixture claiming runtime authority is refused")
    source = fixture.parsed.source
    document = validator.registry.document(uri=C202.uri)
    if (source.path, source.sha256) != (document.path, document.sha256):
        raise CaseRefusal(
            f"fixture source {source.path}@{source.sha256} is not the registered "
            f"{document.path}@{document.sha256}"
        )


def check_contract_cases(
    fixture: PopulatedFixtureLike,
    validator: SchemaValidator | None = None,
    *,
    assignments: Sequence[FixtureSchemaAssignment] = CASE_ASSIGNMENTS,
) -> CaseReport:
    """Validate every assigned original C202 body from ``fixture`` (see the module doc)."""
    if validator is None:  # never ``or``: a caller's validator is used and recorded (ADR-030)
        validator = schema_validator()
    require_fixture(fixture, validator)
    exact = fixture.parsed.exact
    fixture_problems: list[CaseProblem] = []

    rows: dict[str, Any] = {}
    for top, inner in GROUPS:
        try:
            listed = resolve_pointer(fixture.selection(top), inner)
        except (LookupError, ValueError) as exc:
            fixture_problems.append(CaseProblem("coverage", f"{top}{inner}", f"unavailable: {exc}"))
            continue
        if type(listed) is not list:  # exactly a list: a subclass may override iteration
            fixture_problems.append(CaseProblem("coverage", f"{top}{inner}", "is not a list"))
            continue
        rows.update({f"{top}{inner}/{i}": row for i, row in enumerate(list.__iter__(listed))})
    # The caller's table is read once; each assignment is resolved to a pinned original or a
    # private exact copy (ADR-029), and everything below uses only the resolved values.
    supplied = [(a, *_resolved(a)) for a in assignments]
    resolved = [r for _, r, _ in supplied if r is not None]
    pinned = {a.case_selector for a in resolved}
    if len(pinned) != len(resolved):
        fixture_problems.append(CaseProblem("coverage", "", "an assignment is repeated"))
    canonical = [a.case_selector for a in CASE_ASSIGNMENTS if a.case_selector in pinned]
    if [a.case_selector for a in resolved if a.case_selector in set(canonical)] != canonical:
        fixture_problems.append(
            CaseProblem("coverage", "", "assignments are not in original order")
        )
    fixture_problems += [
        CaseProblem("coverage", case, "fixture case has no schema assignment")
        for case in rows
        if case not in pinned
    ]
    # Coverage is against the pinned originals, not the caller's table: a pinned case left out
    # (or replaced) is not evaluated, and an assignment that is not a pinned original (another
    # case, digest or metadata) cannot vouch for its row. By identity with the resolved
    # assignment (a by-value comparison of exact fields), never the caller's ``__eq__``.
    fixture_problems += [
        CaseProblem("coverage", a.case_selector, "pinned case is not evaluated")
        for a in CASE_ASSIGNMENTS
        if not any(r is a for r in resolved)
    ]
    fixture_problems += [
        CaseProblem("coverage", a.case_selector, "assignment is not a pinned original")
        for a in resolved
        if a is not _PINNED_BY_CASE.get(a.case_selector)
    ]

    # Each record's origin and pointer are read once (exact ``str``), and the registry once.
    registry = fixture.registry
    artifacts: list[tuple[str, _Record]] = []
    for record in registry.records:
        origin = record.origin
        if type(origin) is not str or origin != "artifact":
            continue
        pointer = record.pointer
        if type(pointer) is not str:
            fixture_problems.append(
                CaseProblem("record", "", "artifact record pointer is not a str")
            )
            continue
        artifacts.append((pointer, record))
    # Two records at one pointer are reported, never resolved by keeping one silently; a record
    # no pinned assignment names is reported too (it would otherwise never be evaluated).
    repeated = Counter(pointer for pointer, _ in artifacts)
    fixture_problems += [
        CaseProblem(
            "record", pointer.removesuffix("/instance"), "artifact record pointer is repeated"
        )
        for pointer, count in repeated.items()
        if count > 1
    ]
    fixture_problems += [
        CaseProblem("record", pointer.removesuffix("/instance"), "artifact record is not assigned")
        for pointer, _ in artifacts
        if pointer not in _PINNED_ARTIFACT_BODIES
    ]
    records: dict[str, _Record] = {}
    for pointer, record in artifacts:
        records.setdefault(pointer, record)
    expected_artifacts = [a for a in resolved if a.group == ARTIFACTS]
    declared = [
        _exact_strs(s, "artifact_id", "schema_source") for s in registry.schema_assignments()
    ]
    pinned_artifacts = [(a.case_id, a.schema_target) for a in expected_artifacts]
    if declared != pinned_artifacts:
        fixture_problems.append(
            CaseProblem(
                "record", "", "SEM00F schema assignments are not exactly the pinned artifacts"
            )
        )

    outcomes = tuple(
        _evaluate(
            original,
            assignment,
            problems,
            None if assignment is None else rows.get(assignment.case_selector),
            exact,
            validator,
            record=None if assignment is None else records.get(assignment.body_selector),
        )
        for original, assignment, problems in supplied
    )
    return CaseReport(outcomes, tuple(fixture_problems))


def _exact_strs(handle: object, *names: str) -> tuple[str, ...] | None:
    """Each named attribute of a caller-supplied handle, read once; ``None`` unless every one
    is exactly a ``str`` (a subclass may override ``__eq__``)."""
    values = tuple(getattr(handle, name) for name in names)
    return values if all(type(v) is str for v in values) else None


def evaluate_case(
    assignment: FixtureSchemaAssignment,
    row: Any,
    exact: Json,
    validator: SchemaValidator,
    *,
    record: _Record | None = None,
    is_artifact: bool = False,
) -> CaseOutcome:
    """One case: its row (from the journey's selection), the exact parse, and the validator. The
    assignment is resolved first (``_resolved``): its schema, expectation, digest and metadata
    are a pinned original's, or a private exact copy's, never read from a subclass."""
    resolved, problems = _resolved(assignment)
    return _evaluate(
        assignment, resolved, problems, row, exact, validator, record=record, artifact=is_artifact
    )


def _evaluate(
    original: object,
    assignment: FixtureSchemaAssignment | None,
    resolve_problems: Iterable[str],
    row: Any,
    exact: Json,
    validator: SchemaValidator,
    *,
    record: _Record | None = None,
    artifact: bool | None = None,
) -> CaseOutcome:
    """``evaluate_case`` with the assignment already resolved (``check_contract_cases`` resolves the
    caller's table once). Each caller-supplied value (the row, the exact row, the record's
    ``schema`` and ``body()``) is read once, checked with exact types, then privately copied
    before any further caller code runs; every check and the validation read only the copies.
    After the caller's record code has run, the row and the exact row are read again: a change
    is reported (ADR-029)."""
    case = "" if assignment is None else assignment.case_selector
    problems: list[CaseProblem] = [CaseProblem("coverage", case, d) for d in resolve_problems]
    schema_validated = validator is schema_validator()  # identity: never the caller's ``__eq__``

    def problem(code: str, details: Iterable[str]) -> None:
        problems.extend(CaseProblem(code, case, d) for d in details)

    def done(result: ValidationResult | None = None) -> CaseOutcome:
        # The outcome names the resolved assignment that was evaluated; the caller's own object
        # only when it could not be resolved, and then ``resolve_problems`` is never empty
        # (ADR-030).
        named = original if assignment is None else assignment
        return CaseOutcome(named, result, tuple(problems), schema_validated)  # type: ignore[arg-type]

    if assignment is None:
        return done()
    if artifact is None:
        artifact = assignment.group == ARTIFACTS
    if not isinstance(row, dict):
        problem("coverage", ["no fixture row with an instance for this assignment"])
        return done()
    # The whole row first, exactly typed and a tree: a subclass could show the digest and the
    # order pin (``items``) another body than the one validated (``[...]``), and a shared or
    # over-long value would stall or crash the hashing below (ADR-028). Nothing else is read
    # from a refused row.
    refused = instance_problems(row)
    if refused:
        problem("body", [f"row is not a plain JSON value: {'; '.join(refused[:8])}"])
        return done()
    # A private copy at once (exact types: no caller code runs in the check or the copy). The
    # copy is checked again: another thread may have changed the row between the check and the
    # copy (ADR-030).
    own_row = copy.deepcopy(row)
    refused = instance_problems(own_row)
    if refused:
        problem("body", [f"row is not a plain JSON value: {'; '.join(refused[:8])}"])
        return done()
    if "instance" not in own_row:
        problem("coverage", ["no fixture row with an instance for this assignment"])
        return done()
    body = own_row["instance"]
    try:
        exact_row = resolve_pointer(exact, case)
    except PointerError as exc:
        problem("body", [f"not in the exact parse: {exc}"])
        return done()
    # The caller supplies the exact parse too: its row must be a plain codec value and the
    # committed original, by the pins taken from the committed bytes (ADR-028).
    try:
        exact_plain = json_instance(exact_row)
    except InstanceError as exc:
        problem("record", [f"exact parse row is not a plain FUND02 value: {exc}"])
        return done()
    own_exact = copy.deepcopy(exact_row)  # checked exact types: our own classes only
    if fixture_python_json_ascii_sha256(exact_plain) != _PINNED_ROW_SHA256.get(
        case
    ) or member_order_sha256(exact_plain) != CASE_MEMBER_ORDER.get(case):
        problem("record", ["exact parse row is not the committed original (digest or order)"])
    problem("body", (f"row {p}" for p in value_problems(own_exact, own_row)))
    try:
        digest = fixture_python_json_ascii_sha256(own_row)
    except BindingError as exc:
        digest = f"unencodable ({exc})"
    if digest != assignment.row_sha256:
        problem("body", [f"row digest {digest} is not the pinned original {assignment.row_sha256}"])
    if (
        digest == _PINNED_ROW_SHA256.get(case)
        and member_order_sha256(own_row) != CASE_MEMBER_ORDER[case]
    ):
        # The pinned original value (the digest sorts members) in another member order.
        problem("body", ["row members are not in the pinned original order"])

    exact_metadata = (
        {k: v for k, v in dict.items(own_exact) if k != "instance"}
        if type(own_exact) is dict
        else own_exact
    )
    problem("metadata", value_problems(exact_metadata, assignment.metadata()))

    if artifact:
        if record is None:
            problem("record", ["no SEM00F artifact record at this body pointer"])
        else:
            schema = record.schema  # caller code: read once
            fields = (
                None
                if schema is None
                else _exact_strs(schema, "artifact_id", "schema_def", "schema_source")
            )
            if fields != (assignment.case_id, assignment.schema_def, assignment.schema_target):
                problem("record", ["SEM00F record schema assignment differs"])
            exact_body = dict.get(own_exact, "instance") if type(own_exact) is dict else None
            record_body = record.body()  # caller code: read once
            refused = instance_problems(record_body)
            if refused:
                problem("body", [f"record is not a plain JSON value: {'; '.join(refused[:8])}"])
            else:  # compared at once: no caller code runs between the check and here
                problem("body", (f"record {p}" for p in value_problems(exact_body, record_body)))
        # The caller's record code has run: its row and exact row must still be what was
        # checked and copied (``_same_tree`` reads them again with exact types only).
        if not _same_tree(row, own_row):
            problem("body", ["row changed while the case was evaluated"])
        if not _same_tree(exact_row, own_exact):
            problem("record", ["exact parse row changed while the case was evaluated"])

    try:
        entry = validator.registry.require(
            C202.uri, assignment.schema_selector, version=C202.version, digest=C202.sha256
        )
    except SchemaLookupError as exc:
        problem("schema", [str(exc)])
        return done()
    try:
        result = validator.validate_entry(body, entry)
    except InstanceError as exc:
        problem("body", [f"not a plain JSON instance: {exc}"])
        return done()
    if result.valid is not assignment.expected_valid:
        problem(
            "outcome",
            [
                f"expected {'valid' if assignment.expected_valid else 'invalid'}, got "
                f"{'valid' if result.valid else 'invalid'}: "
                + "; ".join(f"{i.instance_path or '/'} {i.message}" for i in result.issues[:3])
            ],
        )
    return done(result)
