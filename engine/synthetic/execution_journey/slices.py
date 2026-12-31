"""One producer's slice of the execution journey: its exact selection, bounds, schema validation
and sealed result.

``JourneySlice.passed`` is derived: only the exact object a factory sealed (``_seal_build``, which
the journey factories alone call) from the pinned bytes with exactly ``schema_validator()``
passes, with no problem, exactly the producer's pinned source conflicts and every sealed field
unchanged since: selectors, problems, conflicts, schema outcomes, ``schema_validated``,
qualification, and the bodies (member order, JSON types, list never tuple, compared with a private
copy taken at the build). A constructed, copied or altered slice never does. ``oracle_problems``
compares a candidate value with the exact original member (value, exact JSON type, member and
array order, null; an exact ``JsonNumber`` is never the original's ``int``): the oracle a later
consumer's produced state is held to.
"""

from __future__ import annotations

import copy
import weakref
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, ClassVar, Final

from engine.codec import MAX_NESTING_DEPTH, JsonNumber, escape, typed_problems
from engine.schemas import InstanceError, SchemaDocument, SchemaLookupError, SchemaValidator

from .problems import JourneyProblem
from .source import JourneyViews

# A member sits inside the journey object, so it may open one container fewer than the codec's
# document bound; and at most this many JSON values (12 times the largest member, /artifacts).
MAX_MEMBER_DEPTH: Final = MAX_NESTING_DEPTH - 1
MAX_MEMBER_VALUES: Final = 100_000


@dataclass(frozen=True, slots=True)
class SchemaOutcome:
    """One body validated against one registered definition."""

    pointer: str
    schema_uri: str
    valid: bool


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class JourneySlice:
    """The selected owned members and every problem found (see the module doc). A producer's
    subclass states what it owns, the conflicts it pins and what to call itself."""

    OWNED: ClassVar[tuple[str, ...]] = ()
    CONFLICTS: ClassVar[tuple[JourneyProblem, ...]] = ()
    NAME: ClassVar[str] = "journey"

    selectors: tuple[str, ...]
    problems: tuple[JourneyProblem, ...]
    schema_outcomes: tuple[SchemaOutcome, ...]
    _bodies: Mapping[str, Any] = field(repr=False)
    schema_validated: bool = True  # checked with exactly ``schema_validator()``
    qualification: str = ""
    source_conflicts: tuple[JourneyProblem, ...] = ()

    @property
    def passed(self) -> bool:
        return (
            _sealed(self)
            and self.schema_validated is True
            and not self.problems
            and self.source_conflicts == self.CONFLICTS
            and self.selectors == self.OWNED
        )

    def _seal_build(self) -> None:
        """Bind this slice as its factory made it: a factory's last act. Not public: whoever calls
        it vouches for the bodies (``tests/architecture/test_journey_seal.py`` names the callers).
        """
        _SEALED[self] = _Seal(_fields(self), copy.deepcopy(dict(self._bodies)))

    def selection(self, selector: str) -> Any:
        """A fresh copy of the exact owned member (stdlib view, source member order)."""
        if selector not in self._bodies:
            raise LookupError(f"{selector} is not an owned {self.NAME} member")
        return copy.deepcopy(self._bodies[selector])

    def oracle_problems(self, selector: str, candidate: object) -> list[str]:
        """Every difference between ``candidate`` and the exact original member."""
        expected = self.selection(selector)
        return sorted(typed_problems(expected, candidate) + _number_types(expected, candidate))


@dataclass(frozen=True, slots=True)
class _Seal:
    fields: tuple[object, ...]
    bodies: dict[str, Any]  # a private deep copy of the bodies at the build, in member order


# Slices a build sealed -> their seal (identity-keyed; the corpus's sealing pattern).
_SEALED: Final[weakref.WeakKeyDictionary[JourneySlice, _Seal]] = weakref.WeakKeyDictionary()


def _fields(built: JourneySlice) -> tuple[object, ...]:
    return (
        built.selectors,
        built.problems,
        built.source_conflicts,
        built.schema_outcomes,
        built.schema_validated,
        built.qualification,
    )


def _sealed(built: JourneySlice) -> bool:
    """The slice's fields are the sealed ones and its bodies the sealed copy exactly (an exact
    ``JsonNumber`` where the copy holds an ``int`` is not the copy, ADR-211 §1)."""
    seal = _SEALED.get(built)
    if seal is None or _fields(built) != seal.fields:
        return False
    bodies = built._bodies
    if type(bodies) is not MappingProxyType or list(bodies) != list(seal.bodies):
        return False
    return all(
        not typed_problems(seal.bodies[s], bodies[s])
        and not _number_types(seal.bodies[s], bodies[s])
        for s in seal.bodies
    )


def _number_types(expected: Any, candidate: object) -> list[str]:
    """Where the original holds an exact ``int``, a candidate's exact ``JsonNumber`` (``3.0``,
    ``30e-1``) has another text and fixture hash, though ``typed_problems`` takes its value."""
    problems: list[str] = []
    stack: list[tuple[object, object, str]] = [(expected, candidate, "")]
    while stack:
        a, b, at = stack.pop()
        if type(a) is int and type(b) is JsonNumber:
            problems.append(f"{at or '/'}: an exact JsonNumber is not the original int {a!r}")
        elif type(a) is list and type(b) is list and len(a) == len(b):
            stack.extend((x, y, f"{at}/{i}") for i, (x, y) in enumerate(zip(a, b, strict=True)))
        elif type(a) is dict and type(b) is dict:
            stack.extend((a[k], b[k], f"{at}/{escape(k)}") for k in a if k in b)
    return problems


def select_members(
    views: JourneyViews, owned: Sequence[str]
) -> tuple[dict[str, Any], list[JourneyProblem]]:
    """The owned members in the journey's member order, each the same value in both views."""
    problems: list[JourneyProblem] = []
    exact, plain = views.exact, views.plain
    if not isinstance(exact, Mapping) or not isinstance(plain, dict):
        return {}, [JourneyProblem("inventory", "", "the journey is not an object")]
    order = [f"/{name}" for name in plain if f"/{name}" in owned]
    if order != [s for s in owned if s in order]:
        problems.append(JourneyProblem("inventory", "", "owned members out of order"))
    selected: dict[str, Any] = {}
    for selector in owned:
        name = selector.removeprefix("/")
        if name not in plain:
            continue  # reported by inventory_problems
        differences = typed_problems(exact[name], plain[name])
        problems += [JourneyProblem("inventory", selector, d) for d in differences]
        selected[selector] = plain[name]
    return selected, problems


def inventory_problems(
    selected: Mapping[str, Any], owned: Sequence[str]
) -> tuple[list[JourneyProblem], frozenset[str]]:
    """Every missing or foreign member of a selection and every owned one past the bounds, with
    the selectors of the latter (no check may read them)."""
    problems = [
        JourneyProblem("inventory", s, "owned member missing") for s in owned if s not in selected
    ]
    problems += [
        JourneyProblem("inventory", str(s), "not an owned member")
        for s in selected
        if s not in owned
    ]
    bounds = [
        found
        for s in owned
        if s in selected and (found := _bound_problem(s, selected[s])) is not None
    ]
    return problems + bounds, frozenset(p.pointer for p in bounds)


def _bound_problem(selector: str, body: Any) -> JourneyProblem | None:
    """A member deeper or larger than the bounds (iterative: never the interpreter's stack)."""
    stack: list[tuple[Any, int]] = [(body, 0)]
    count = 0
    while stack:
        value, depth = stack.pop()
        count += 1
        if count > MAX_MEMBER_VALUES:
            return JourneyProblem("bound", selector, f"more than {MAX_MEMBER_VALUES} values")
        if isinstance(value, Mapping):
            children: Any = value.values()
        elif isinstance(value, list | tuple):
            children = value
        else:
            continue
        if depth + 1 > MAX_MEMBER_DEPTH:
            return JourneyProblem(
                "bound", selector, f"nesting deeper than {MAX_MEMBER_DEPTH} containers"
            )
        stack.extend((child, depth + 1) for child in children)
    return None


def validate_body(
    pointer: str,
    body: Any,
    document: SchemaDocument,
    definition: str,
    validator: SchemaValidator,
    outcomes: list[SchemaOutcome],
) -> list[JourneyProblem]:
    """The problems of one body under one registered definition (its original URI, version and
    digest); the outcome is appended. An unregistered definition blocks, it is never skipped."""
    check, fragment = f"schema:{definition}", f"/$defs/{definition}"
    try:
        result = validator.validate(
            body, document.uri, fragment, version=document.version, digest=document.sha256
        )
    except SchemaLookupError as exc:
        return [JourneyProblem(check, pointer, f"schema unavailable: {exc}")]
    except InstanceError as exc:
        return [JourneyProblem(check, pointer, f"not plain JSON: {exc}")]
    outcomes.append(SchemaOutcome(pointer, f"{document.uri}#{fragment}", result.valid))
    return [
        JourneyProblem(check, f"{pointer}{p}", "schema issue")
        for p in sorted(result.instance_paths())
    ]
