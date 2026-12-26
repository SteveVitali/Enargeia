"""The native starting-state factory: the owned journey members, selected exactly and checked.

``build_native_starting_state()`` reads the pinned journey (``source``), selects exactly
``OWNED_SELECTORS`` in the journey's member order (each node the same JSON value in both parsed
views), and checks the selection (``selection_problems``):

1. every assigned body against its registered schema through exactly ``schema_validator()``
   (original URI, version and digest; an unregistered definition blocks, it is never skipped);
2. the native handles, subject bindings and parent packet through their existing owners
   (``owners``);
3. the digests, references, joins, clocks and recorded policy bindings (``checks``), and the
   packet's workload-binding files by the SHA-256 of their committed bytes.

``NativeStartingState.passed`` is derived: only the exact object the build sealed from the pinned
bytes with exactly ``schema_validator()``, with no problem and bodies unchanged since, passes; a
constructed or altered state never does. ``oracle_problems`` compares a candidate value with the
exact original member (value, JSON type, member and array order, null): the oracle a later
consumer's produced state is held to.

Static fixture conformance only: nothing here registers, accepts, admits, evaluates or authorizes;
recorded policy bindings and epochs stay recorded values, never current authority, and no runtime
acceptance, source truth or human truth is claimed.
"""

from __future__ import annotations

import copy
import weakref
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import fixture_python_json_ascii_sha256, typed_problems
from engine.schemas import InstanceError, SchemaLookupError, SchemaValidator, schema_validator

from .assignments import SCHEMA_ASSIGNMENTS
from .checks import Reader, static_problems, workload_file_problems
from .owners import native_handle_problems, packet_problems
from .problems import StartingStateProblem
from .source import (
    OWNED_SELECTORS,
    JourneyViews,
    load_journey_views,
    read_journey_bytes,
)

STARTING_STATE_QUALIFICATION: Final = (
    "static synthetic fixture conformance of the D203 native starting state only; no source "
    "acquisition, runtime acceptance, registration, current authorization, source or human truth"
)


@dataclass(frozen=True, slots=True)
class SchemaOutcome:
    """One body validated against one registered definition."""

    pointer: str
    schema_uri: str
    valid: bool


@dataclass(frozen=True, slots=True, eq=False, weakref_slot=True)
class NativeStartingState:
    """The selected owned members and every problem found (see the module doc)."""

    selectors: tuple[str, ...]
    problems: tuple[StartingStateProblem, ...]
    schema_outcomes: tuple[SchemaOutcome, ...]
    _bodies: Mapping[str, Any] = field(repr=False)
    schema_validated: bool = True  # checked with exactly ``schema_validator()``
    qualification: str = STARTING_STATE_QUALIFICATION

    @property
    def passed(self) -> bool:
        sealed = _SEALED.get(self)
        return (
            sealed is not None
            and sealed == _seal(self)
            and self.schema_validated is True
            and not self.problems
            and self.selectors == OWNED_SELECTORS
        )

    def selection(self, selector: str) -> Any:
        """A fresh copy of the exact owned member (stdlib view, source member order)."""
        if selector not in self._bodies:
            raise LookupError(f"{selector} is not an owned starting-state member")
        return copy.deepcopy(self._bodies[selector])

    def oracle_problems(self, selector: str, candidate: object) -> list[str]:
        """Every difference between ``candidate`` and the exact original member."""
        return typed_problems(self.selection(selector), candidate)


# States the build sealed -> the fixture digest of their bodies and the fields they were built
# with (identity-keyed; the corpus's sealing pattern).
_SEALED: Final[weakref.WeakKeyDictionary[NativeStartingState, tuple[object, ...]]] = (
    weakref.WeakKeyDictionary()
)


def _seal(state: NativeStartingState) -> tuple[object, ...]:
    bodies = dict(state._bodies) if isinstance(state._bodies, Mapping) else None
    return (
        state.selectors,
        state.problems,
        state.schema_outcomes,
        fixture_python_json_ascii_sha256(bodies) if bodies is not None else None,
        state.qualification,
    )


def _key(selector: str) -> str:
    return selector.removeprefix("/")


def selection_problems(
    selected: Mapping[str, Any],
    *,
    validator: SchemaValidator | None = None,
    read: Reader | None = None,
) -> tuple[list[StartingStateProblem], list[SchemaOutcome]]:
    """Every problem of an owned-member selection (``selector -> stdlib body``) and the schema
    outcomes. A missing member is an inventory problem and blocks every check that reads it; a
    member another producer owns (or any other key) is an inventory problem too."""
    if validator is None:  # never ``or``: a caller's validator is used and recorded
        validator = schema_validator()
    problems = [
        StartingStateProblem("inventory", s, "owned member missing")
        for s in OWNED_SELECTORS
        if s not in selected
    ]
    problems += [
        StartingStateProblem("inventory", str(s), "not an owned member")
        for s in selected
        if s not in OWNED_SELECTORS
    ]
    outcomes: list[SchemaOutcome] = []
    for assignment in SCHEMA_ASSIGNMENTS:
        if assignment.selector not in selected:
            continue
        body = selected[assignment.selector]
        items = list(enumerate(body)) if assignment.each and isinstance(body, list) else None
        targets = (
            [(f"{assignment.selector}/{i}", item) for i, item in items]
            if items is not None
            else [(assignment.selector, body)]
        )
        if assignment.each and items is None:
            problems.append(
                StartingStateProblem(
                    f"schema:{assignment.definition}", assignment.selector, "not an array"
                )
            )
            continue
        for pointer, instance in targets:
            check = f"schema:{assignment.definition}"
            document = assignment.document
            try:
                result = validator.validate(
                    instance,
                    document.uri,
                    assignment.fragment,
                    version=document.version,
                    digest=document.sha256,
                )
            except SchemaLookupError as exc:
                problems.append(StartingStateProblem(check, pointer, f"schema unavailable: {exc}"))
                continue
            except InstanceError as exc:
                problems.append(StartingStateProblem(check, pointer, f"not plain JSON: {exc}"))
                continue
            outcomes.append(
                SchemaOutcome(pointer, f"{document.uri}#{assignment.fragment}", result.valid)
            )
            problems += [
                StartingStateProblem(check, f"{pointer}{p}", "schema issue")
                for p in sorted(result.instance_paths())
            ]
    slice_ = {_key(s): v for s, v in selected.items() if s in OWNED_SELECTORS}
    if all(_key(s) in slice_ for s in OWNED_SELECTORS):
        problems += native_handle_problems(
            slice_["native_handles"], slice_["bindings"], slice_["native_observations"]
        )
        problems += packet_problems(slice_["parent_packet"])
        problems += static_problems(slice_)
        problems += workload_file_problems(slice_["parent_packet"], read or _read_checkout)
    return problems, outcomes


def _read_checkout(path: str) -> bytes:
    return (repository_root() / path).read_bytes()


def build_native_starting_state(
    *,
    data: bytes | None = None,
    root: Path | None = None,
    validator: SchemaValidator | None = None,
) -> NativeStartingState:
    """Select and check the owned members of the pinned journey (see the module doc). ``data``
    replaces the committed bytes and must still be the pinned bytes (``StartingStateSourceError``
    otherwise); a caller's ``validator`` is used and recorded, and never passes."""
    if validator is None:
        validator = schema_validator()
    views = load_journey_views(read_journey_bytes(root) if data is None else data)
    selected, problems = _select(views)
    found, outcomes = selection_problems(
        selected,
        validator=validator,
        read=None if root is None else (lambda path: (root / path).read_bytes()),
    )
    built = NativeStartingState(
        selectors=tuple(s for s in OWNED_SELECTORS if s in selected),
        problems=tuple(problems + found),
        schema_outcomes=tuple(outcomes),
        _bodies=MappingProxyType(selected),
        schema_validated=validator is schema_validator(),
    )
    _SEALED[built] = _seal(built)
    return built


def _select(views: JourneyViews) -> tuple[dict[str, Any], list[StartingStateProblem]]:
    """The owned members in the journey's member order, each the same value in both views."""
    problems: list[StartingStateProblem] = []
    exact, plain = views.exact, views.plain
    if not isinstance(exact, Mapping) or not isinstance(plain, dict):
        return {}, [StartingStateProblem("inventory", "", "the journey is not an object")]
    order = [f"/{name}" for name in plain if f"/{name}" in OWNED_SELECTORS]
    if order != [s for s in OWNED_SELECTORS if s in order]:
        problems.append(StartingStateProblem("inventory", "", "owned members out of order"))
    selected: dict[str, Any] = {}
    for selector in OWNED_SELECTORS:
        name = _key(selector)
        if name not in plain:
            continue  # reported by selection_problems
        differences = typed_problems(exact[name], plain[name])
        problems += [StartingStateProblem("inventory", selector, d) for d in differences]
        selected[selector] = plain[name]
    return selected, problems
