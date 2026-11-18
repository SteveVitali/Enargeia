"""The C202 fixture-schema adapter: all 83 original C202 cases through the composed validator.

The bodies come only from SEM00F's loaded fixture (SEM00F's ``load_fixture``, realm
``synthetic-fixture``), which the caller passes in: this module never imports SEM00F (ADR-016:
production modules must not) and never reads or parses ``C202-contracts.json`` itself, so there is
no second loader. The adapter transports each body unchanged into the registered-schema validator
and compares the structural outcome with the case's own ``expected_valid``.

``run_c202_adapter`` refuses a fixture outside the synthetic realm, one claiming runtime
authority, or one whose declared source (path and SHA-256) is not the C202 document the registry
holds; byte integrity of the source is SEM00F's loader's, and every case row is additionally
checked against its own pinned original digest here. It reports, per
case and in total:

* ``coverage``: a pinned case with no fixture row, a fixture row with no assignment, a pinned
  ``C202_ASSIGNMENTS`` case that was not evaluated, or an evaluated assignment that is not a
  pinned original (a pass requires exactly the pinned 83, in order: ADR-021);
* ``record``: a journey artifact whose SEM00F record (pointer, artifact id, schema source) differs
  from the assignment, SEM00F schema assignments that are not exactly the 66 pinned ones, two
  artifact records at one body pointer, or an artifact record at a pointer no pinned assignment
  names (ADR-026); or a case row of SEM00F's exact parse (``parsed.exact``, which the caller
  supplies) that is not a plain FUND02 value or is not the committed original: its plain view
  must hash to the pinned row digest and hold the pinned member order (ADR-028);
* ``body``: a case row or artifact record body that is not a plain JSON value (exact
  ``dict``/``list``/``str`` types, a tree, no lone surrogate, no over-deep nesting, no
  over-long integer: checked first, ADR-028, and nothing else is read from a refused row); a
  case row (body included) whose digest under the declared C202 fixture codec is not the pinned
  original, that is not, value for value, the node of SEM00F's exact parse, or that holds the
  pinned original value with its members in another order (``C202_MEMBER_ORDER``: the fixture
  codec's digest sorts members, so the order is pinned separately, ADR-026);
* ``metadata``: case metadata (id, schema_def, expected_valid, evidence_class, reason) that
  differs from the pinned original, i.e. a changed expectation;
* ``schema``: a schema target missing from the registry or not at the pinned version/digest;
* ``outcome``: a structural result other than the expected one.

A pass is structural only. Every non-schema integrity check stays SEM00F's; runtime enforcement
of the R1 mutation guards, eligibility and the ordered journey stay SEM04E/SEM05; nothing here
is runtime, source, human or production evidence.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Final, Protocol

from engine.data.data00j0 import C202, SchemaLookupError
from engine.data.data00j0.pointer import PointerError, resolve_pointer, value_problems
from engine.foundation.fund02.cjson import Json
from engine.foundation.fund02.producers import BindingError, fixture_python_json_ascii_sha256

from .assignments import C202_ASSIGNMENTS, GROUPS, FixtureSchemaAssignment
from .member_order import C202_MEMBER_ORDER, member_order_sha256
from .validator import (
    InstanceError,
    SchemaValidator,
    ValidationResult,
    f0_validator,
    instance_problems,
    json_instance,
)

SYNTHETIC_REALM: Final = "synthetic-fixture"
QUALIFICATION: Final = (
    "structural C202 fixture-schema conformance only: no runtime eligibility, mutation-guard "
    "enforcement, source use, human truth or production activation"
)
ARTIFACTS: Final = "/x_review_journey/artifacts"
# The pinned original row digest of each case (the member-order pin applies to that value only).
_PINNED_ROW_SHA256: Final = {a.case_selector: a.row_sha256 for a in C202_ASSIGNMENTS}
_PINNED_ARTIFACT_BODIES: Final = frozenset(
    a.body_selector for a in C202_ASSIGNMENTS if a.group == ARTIFACTS
)


# --- the SEM00F handles the adapter consumes (structural types; SEM00F is not imported) -------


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
    """What the adapter reads from ``sem00f.PopulatedFixture``."""

    @property
    def realm(self) -> str: ...
    @property
    def runtime_authority(self) -> bool: ...
    @property
    def parsed(self) -> _Parsed: ...
    @property
    def registry(self) -> _Registry: ...
    def selection(self, selector: str) -> Any: ...


class AdapterRefusal(ValueError):
    """The fixture is not the synthetic, authority-free, pinned C202 fixture."""


@dataclass(frozen=True, slots=True)
class Problem:
    code: str  # coverage | record | body | metadata | schema | outcome
    case: str  # the case selector ('' for whole-fixture problems)
    detail: str


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    """One original case: the expected and the actual structural outcome."""

    assignment: FixtureSchemaAssignment
    result: ValidationResult | None  # None when the body or schema was unavailable
    problems: tuple[Problem, ...]

    @property
    def expected_valid(self) -> bool:
        return self.assignment.expected_valid

    @property
    def valid(self) -> bool | None:
        return None if self.result is None else self.result.valid

    @property
    def passed(self) -> bool:
        return not self.problems and self.valid is self.expected_valid


@dataclass(frozen=True, slots=True)
class AdapterReport:
    """Every case outcome plus the whole-fixture problems, in assignment order."""

    outcomes: tuple[CaseOutcome, ...]
    fixture_problems: tuple[Problem, ...]
    qualification: str = QUALIFICATION

    @property
    def problems(self) -> tuple[Problem, ...]:
        return self.fixture_problems + tuple(p for o in self.outcomes for p in o.problems)

    @property
    def passed(self) -> bool:
        """No problem, and exactly the pinned ``C202_ASSIGNMENTS`` (every member, digest and
        metadata equal, in order) were evaluated, each to its expected outcome."""
        return (
            not self.problems
            and tuple(o.assignment for o in self.outcomes) == C202_ASSIGNMENTS
            and all(o.passed for o in self.outcomes)
        )

    def outcome(self, case_id: str) -> CaseOutcome:
        for outcome in self.outcomes:
            if outcome.assignment.case_id == case_id:
                return outcome
        raise KeyError(case_id)

    def require_passed(self) -> AdapterReport:
        if not self.passed:
            details = [f"{p.code} {p.case}: {p.detail}" for p in self.problems[:8]]
            raise AssertionError("C202 fixture-schema adapter failed: " + "; ".join(details))
        return self


def require_fixture(fixture: PopulatedFixtureLike, validator: SchemaValidator) -> None:
    """Refuse anything but the synthetic, authority-free fixture of the pinned C202 bytes."""
    if fixture.realm != SYNTHETIC_REALM:
        raise AdapterRefusal(f"realm {fixture.realm!r} is not {SYNTHETIC_REALM!r}")
    if fixture.runtime_authority is not False:
        raise AdapterRefusal("a fixture claiming runtime authority is refused")
    source = fixture.parsed.source
    document = validator.registry.document(uri=C202.uri)
    if (source.path, source.sha256) != (document.path, document.sha256):
        raise AdapterRefusal(
            f"fixture source {source.path}@{source.sha256} is not the registered "
            f"{document.path}@{document.sha256}"
        )


def run_c202_adapter(
    fixture: PopulatedFixtureLike,
    validator: SchemaValidator | None = None,
    *,
    assignments: Sequence[FixtureSchemaAssignment] = C202_ASSIGNMENTS,
) -> AdapterReport:
    """Validate every assigned original C202 body from ``fixture`` (see the module doc)."""
    validator = validator or f0_validator()
    require_fixture(fixture, validator)
    exact = fixture.parsed.exact
    fixture_problems: list[Problem] = []

    rows: dict[str, Any] = {}
    for top, inner in GROUPS:
        try:
            listed = resolve_pointer(fixture.selection(top), inner)
        except (LookupError, ValueError) as exc:
            fixture_problems.append(Problem("coverage", f"{top}{inner}", f"unavailable: {exc}"))
            continue
        if type(listed) is not list:  # exactly a list: a subclass may override iteration
            fixture_problems.append(Problem("coverage", f"{top}{inner}", "is not a list"))
            continue
        rows.update({f"{top}{inner}/{i}": row for i, row in enumerate(list.__iter__(listed))})
    pinned = {a.case_selector for a in assignments}
    if len(pinned) != len(assignments):
        fixture_problems.append(Problem("coverage", "", "an assignment is repeated"))
    canonical = [a.case_selector for a in C202_ASSIGNMENTS if a.case_selector in pinned]
    if [a.case_selector for a in assignments if a.case_selector in set(canonical)] != canonical:
        fixture_problems.append(Problem("coverage", "", "assignments are not in original order"))
    fixture_problems += [
        Problem("coverage", case, "fixture case has no schema assignment")
        for case in rows
        if case not in pinned
    ]
    # Coverage is against the pinned originals, not the caller's table: a pinned case left out
    # (or replaced) is not evaluated, and an assignment that is not a pinned original (another
    # case, digest or metadata) cannot vouch for its row. (Equality, not hashing: the metadata
    # is a read-only mapping.)
    supplied = list(assignments)
    fixture_problems += [
        Problem("coverage", a.case_selector, "pinned case is not evaluated")
        for a in C202_ASSIGNMENTS
        if a not in supplied
    ]
    fixture_problems += [
        Problem("coverage", a.case_selector, "assignment is not a pinned original")
        for a in assignments
        if a not in C202_ASSIGNMENTS
    ]

    artifacts = [r for r in fixture.registry.records if r.origin == "artifact"]
    # Two records at one pointer are reported, never resolved by keeping one silently; a record
    # no pinned assignment names is reported too (it would otherwise never be evaluated).
    repeated = Counter(r.pointer for r in artifacts)
    fixture_problems += [
        Problem("record", pointer.removesuffix("/instance"), "artifact record pointer is repeated")
        for pointer, count in repeated.items()
        if count > 1
    ]
    fixture_problems += [
        Problem("record", r.pointer.removesuffix("/instance"), "artifact record is not assigned")
        for r in artifacts
        if r.pointer not in _PINNED_ARTIFACT_BODIES
    ]
    records: dict[str, _Record] = {}
    for record in artifacts:
        records.setdefault(record.pointer, record)
    expected_artifacts = [a for a in assignments if a.group == ARTIFACTS]
    declared = [(s.artifact_id, s.schema_source) for s in fixture.registry.schema_assignments()]
    pinned_artifacts = [(a.case_id, a.schema_target) for a in expected_artifacts]
    if declared != pinned_artifacts:
        fixture_problems.append(
            Problem("record", "", "SEM00F schema assignments are not exactly the pinned artifacts")
        )

    outcomes = tuple(
        evaluate_case(
            assignment,
            rows.get(assignment.case_selector),
            exact,
            validator,
            record=records.get(assignment.body_selector),
            is_artifact=assignment.group == ARTIFACTS,
        )
        for assignment in assignments
    )
    return AdapterReport(outcomes, tuple(fixture_problems))


def evaluate_case(
    assignment: FixtureSchemaAssignment,
    row: Any,
    exact: Json,
    validator: SchemaValidator,
    *,
    record: _Record | None = None,
    is_artifact: bool = False,
) -> CaseOutcome:
    """One case: its row (from SEM00F's selection), the exact parse, and the validator."""
    case = assignment.case_selector
    problems: list[Problem] = []

    def problem(code: str, details: Iterable[str]) -> None:
        problems.extend(Problem(code, case, d) for d in details)

    if not isinstance(row, dict):
        problem("coverage", ["no fixture row with an instance for this assignment"])
        return CaseOutcome(assignment, None, tuple(problems))
    # The whole row first, exactly typed and a tree: a subclass could show the digest and the
    # order pin (``items``) another body than the one validated (``[...]``), and a shared or
    # over-long value would stall or crash the hashing below (ADR-028). Nothing else is read
    # from a refused row.
    refused = instance_problems(row)
    if refused:
        problem("body", [f"row is not a plain JSON value: {'; '.join(refused[:8])}"])
        return CaseOutcome(assignment, None, tuple(problems))
    if not dict.__contains__(row, "instance"):
        problem("coverage", ["no fixture row with an instance for this assignment"])
        return CaseOutcome(assignment, None, tuple(problems))
    body = dict.__getitem__(row, "instance")
    try:
        exact_row = resolve_pointer(exact, case)
    except PointerError as exc:
        problem("body", [f"not in the exact parse: {exc}"])
        return CaseOutcome(assignment, None, tuple(problems))
    # The caller supplies the exact parse too: its row must be a plain FUND02 value and the
    # committed original, by the pins taken from the committed bytes (ADR-028).
    try:
        exact_plain = json_instance(exact_row)
    except InstanceError as exc:
        problem("record", [f"exact parse row is not a plain FUND02 value: {exc}"])
        return CaseOutcome(assignment, None, tuple(problems))
    if fixture_python_json_ascii_sha256(exact_plain) != _PINNED_ROW_SHA256.get(
        case
    ) or member_order_sha256(exact_plain) != C202_MEMBER_ORDER.get(case):
        problem("record", ["exact parse row is not the committed original (digest or order)"])
    problem("body", (f"row {p}" for p in value_problems(exact_row, row)))
    try:
        digest = fixture_python_json_ascii_sha256(row)
    except BindingError as exc:
        digest = f"unencodable ({exc})"
    if digest != assignment.row_sha256:
        problem("body", [f"row digest {digest} is not the pinned original {assignment.row_sha256}"])
    if (
        digest == _PINNED_ROW_SHA256.get(case)
        and member_order_sha256(row) != C202_MEMBER_ORDER[case]
    ):
        # The pinned original value (the digest sorts members) in another member order.
        problem("body", ["row members are not in the pinned original order"])

    exact_metadata = (
        {k: v for k, v in dict.items(exact_row) if k != "instance"}
        if type(exact_row) is dict
        else exact_row
    )
    problem("metadata", value_problems(exact_metadata, assignment.metadata()))

    if is_artifact:
        if record is None:
            problem("record", ["no SEM00F artifact record at this body pointer"])
        else:
            schema = record.schema
            if schema is None or (schema.artifact_id, schema.schema_def, schema.schema_source) != (
                assignment.case_id,
                assignment.schema_def,
                assignment.schema_target,
            ):
                problem("record", ["SEM00F record schema assignment differs"])
            exact_body = dict.get(exact_row, "instance") if type(exact_row) is dict else None
            record_body = record.body()
            refused = instance_problems(record_body)
            if refused:
                problem("body", [f"record is not a plain JSON value: {'; '.join(refused[:8])}"])
            else:
                problem("body", (f"record {p}" for p in value_problems(exact_body, record_body)))

    try:
        entry = validator.registry.require(
            C202.uri, assignment.schema_selector, version=C202.version, digest=C202.sha256
        )
    except SchemaLookupError as exc:
        problem("schema", [str(exc)])
        return CaseOutcome(assignment, None, tuple(problems))
    try:
        result = validator.validate_entry(body, entry)
    except InstanceError as exc:
        problem("body", [f"not a plain JSON instance: {exc}"])
        return CaseOutcome(assignment, None, tuple(problems))
    if result.valid is not assignment.expected_valid:
        problem(
            "outcome",
            [
                f"expected {'valid' if assignment.expected_valid else 'invalid'}, got "
                f"{'valid' if result.valid else 'invalid'}: "
                + "; ".join(f"{i.instance_path or '/'} {i.message}" for i in result.issues[:3])
            ],
        )
    return CaseOutcome(assignment, result, tuple(problems))
