"""The native starting-state factory: the owned journey members, selected exactly and checked.

``build_native_starting_state()`` reads the pinned journey (``source``), selects exactly
``OWNED_SELECTORS`` in the journey's member order (each node the same JSON value in both parsed
views), and checks the selection (``selection_problems``):

1. every assigned body against its registered schema through exactly ``schema_validator()``
   (original URI, version and digest; an unregistered definition blocks, it is never skipped);
2. the native handles, subject bindings and parent packet through their existing owners
   (``owners``);
3. the digests, references, joins, clocks and recorded policy bindings (``checks``), and the
   packet's workload-binding files by the SHA-256 of their committed bytes (read only as the C201
   ``WorkloadBinding`` allows: a bounded regular file inside the checkout, ``read_checkout_file``).

Every malformed input is a problem, never an exception: each member is first bounded
(``MAX_MEMBER_DEPTH`` containers, ``MAX_MEMBER_VALUES`` values; an unbounded member blocks the
cross-member checks, reported), and every owner and relation leg runs inside the same
``unevaluable`` wrapper. The intake owner's refusals of the journey's own packet are its pinned
source conflicts (``SOURCE_CONFLICTS``, ADR-210 §1): a state carries them in ``source_conflicts``
and passes only with exactly those; any other refusal, or a pinned one that no longer holds, is a
problem. A passed state therefore never vouches for the receipt's ``accepted``.

``NativeStartingState.passed`` is derived: only the exact object the build sealed from the pinned
bytes with exactly ``schema_validator()`` passes, with no problem, exactly the pinned conflicts
and every sealed field unchanged since: selectors, problems, conflicts, schema outcomes,
``schema_validated``, qualification, and the bodies (member order, JSON types, list never tuple,
compared with a private copy taken at the build; ADR-210 §2). A constructed or altered state never
does. ``oracle_problems`` compares a candidate value with the exact original member (value, exact
JSON type, member and array order, null; an exact ``JsonNumber`` is never the original's ``int``):
the oracle a later consumer's produced state is held to.

Static fixture conformance only: nothing here registers, accepts, admits, evaluates or authorizes;
recorded policy bindings and epochs stay recorded values, never current authority, and no runtime
acceptance, source truth or human truth is claimed.
"""

from __future__ import annotations

import copy
import functools
import os
import stat
import weakref
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import MAX_NESTING_DEPTH, JsonNumber, escape, typed_problems
from engine.schemas import InstanceError, SchemaLookupError, SchemaValidator, schema_validator

from .assignments import SCHEMA_ASSIGNMENTS, SOURCE_CONFLICTS, SchemaAssignment
from .checks import UNEVALUABLE, Reader, static_problems, workload_file_problems
from .owners import intake_problems, native_handle_problems, packet_problems
from .problems import StartingStateProblem
from .source import (
    OWNED_SELECTORS,
    JourneyViews,
    load_journey_views,
    read_journey_bytes,
)

STARTING_STATE_QUALIFICATION: Final = (
    "static synthetic fixture conformance of the D203 native starting state only; no source "
    "acquisition, runtime acceptance, registration, current authorization, source or human truth; "
    "the semantic-intake owner refuses the journey's packet (pinned source conflicts), so the "
    "receipt's acceptance is not vouched for"
)
# A member sits inside the journey object, so it may open one container fewer than the codec's
# document bound; and at most this many JSON values (75 times the largest owned member).
MAX_MEMBER_DEPTH: Final = MAX_NESTING_DEPTH - 1
MAX_MEMBER_VALUES: Final = 100_000
# The largest workload-binding file read (the committed ones are far smaller).
MAX_WORKLOAD_BYTES: Final = 16 * 2**20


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
    source_conflicts: tuple[StartingStateProblem, ...] = ()

    @property
    def passed(self) -> bool:
        return (
            _sealed(self)
            and self.schema_validated is True
            and not self.problems
            and self.source_conflicts == SOURCE_CONFLICTS
            and self.selectors == OWNED_SELECTORS
        )

    def selection(self, selector: str) -> Any:
        """A fresh copy of the exact owned member (stdlib view, source member order)."""
        if selector not in self._bodies:
            raise LookupError(f"{selector} is not an owned starting-state member")
        return copy.deepcopy(self._bodies[selector])

    def oracle_problems(self, selector: str, candidate: object) -> list[str]:
        """Every difference between ``candidate`` and the exact original member."""
        expected = self.selection(selector)
        return sorted(typed_problems(expected, candidate) + _number_types(expected, candidate))


@dataclass(frozen=True, slots=True)
class _Seal:
    fields: tuple[object, ...]
    bodies: dict[str, Any]  # a private deep copy of the bodies at the build, in member order


# States the build sealed -> their seal (identity-keyed; the corpus's sealing pattern).
_SEALED: Final[weakref.WeakKeyDictionary[NativeStartingState, _Seal]] = weakref.WeakKeyDictionary()


def _fields(state: NativeStartingState) -> tuple[object, ...]:
    return (
        state.selectors,
        state.problems,
        state.source_conflicts,
        state.schema_outcomes,
        state.schema_validated,
        state.qualification,
    )


def _seal(state: NativeStartingState) -> _Seal:
    return _Seal(_fields(state), copy.deepcopy(dict(state._bodies)))


def _sealed(state: NativeStartingState) -> bool:
    """The state's fields are the sealed ones and its bodies the sealed copy exactly (an exact
    ``JsonNumber`` where the copy holds an ``int`` is not the copy, ADR-211 §1)."""
    seal = _SEALED.get(state)
    if seal is None or _fields(state) != seal.fields:
        return False
    bodies = state._bodies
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


def _key(selector: str) -> str:
    return selector.removeprefix("/")


def _bound_problem(selector: str, body: Any) -> StartingStateProblem | None:
    """A member deeper or larger than the bounds (iterative: never the interpreter's stack)."""
    stack: list[tuple[Any, int]] = [(body, 0)]
    count = 0
    while stack:
        value, depth = stack.pop()
        count += 1
        if count > MAX_MEMBER_VALUES:
            return StartingStateProblem("bound", selector, f"more than {MAX_MEMBER_VALUES} values")
        if isinstance(value, Mapping):
            children: Any = value.values()
        elif isinstance(value, list | tuple):
            children = value
        else:
            continue
        if depth + 1 > MAX_MEMBER_DEPTH:
            return StartingStateProblem(
                "bound", selector, f"nesting deeper than {MAX_MEMBER_DEPTH} containers"
            )
        stack.extend((child, depth + 1) for child in children)
    return None


def _guarded(
    check: str, run: Callable[[], list[StartingStateProblem]]
) -> list[StartingStateProblem]:
    """``run``'s problems; a body it cannot read is one ``unevaluable`` problem of ``check``."""
    try:
        return run()
    except UNEVALUABLE as exc:
        return [StartingStateProblem(check, "", f"unevaluable: {type(exc).__name__}: {exc}")]


def read_checkout_file(root: Path, path: object) -> bytes:
    """The committed file at ``path`` of the checkout ``root``, read only as the C201
    ``WorkloadBinding`` allows a committed design file: ``path`` is exactly a ``str``, relative,
    ``/``-separated, without an empty, ``.`` or ``..`` step (so never absolute), NUL or backslash,
    and stays inside
    ``root``; the file is regular (never a FIFO, device or directory), opened without blocking and
    at most ``MAX_WORKLOAD_BYTES``. Anything else is an ``OSError``."""
    if (
        type(path) is not str
        or not path
        or "\\" in path
        or "\x00" in path
        or any(step in ("", ".", "..") for step in path.split("/"))
    ):
        raise OSError(f"{path!r} is not a checkout-relative file path")
    base = root.resolve()
    full = (base / path).resolve()
    if not full.is_relative_to(base):
        raise OSError(f"{path!r} leaves the checkout")
    descriptor = os.open(full, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise OSError(f"{path!r} is not a regular file")
        chunks: list[bytes] = []
        size = 0
        while chunk := os.read(descriptor, 1 << 20):
            size += len(chunk)
            if size > MAX_WORKLOAD_BYTES:
                raise OSError(f"{path!r} is larger than {MAX_WORKLOAD_BYTES} bytes")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def _checkout_reader(root: Path | None) -> Reader:
    return lambda path: read_checkout_file(repository_root() if root is None else root, path)


def selection_problems(
    selected: Mapping[str, Any],
    *,
    validator: SchemaValidator | None = None,
    read: Reader | None = None,
) -> tuple[list[StartingStateProblem], list[SchemaOutcome]]:
    """Every problem of an owned-member selection (``selector -> stdlib body``) and the schema
    outcomes. A missing member is an inventory problem and blocks every check that reads it; a
    member another producer owns (or any other key) is an inventory problem too. The pinned
    ``SOURCE_CONFLICTS`` are not problems here (a state carries them); any other intake refusal,
    or a pinned one that no longer holds, is. Never raises on a malformed selection."""
    problems, outcomes, _ = _problems(selected, validator, read)
    return problems, outcomes


def _problems(
    selected: Mapping[str, Any],
    validator: SchemaValidator | None,
    read: Reader | None,
) -> tuple[list[StartingStateProblem], list[SchemaOutcome], list[StartingStateProblem]]:
    if validator is None:  # never ``or``: a caller's validator is used and recorded
        validator = schema_validator()
    if not isinstance(selected, Mapping):
        return [StartingStateProblem("inventory", "", "the selection is not an object")], [], []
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
    unbounded = set()
    for selector in OWNED_SELECTORS:
        if selector in selected and (bound := _bound_problem(selector, selected[selector])):
            problems.append(bound)
            unbounded.add(selector)
    outcomes: list[SchemaOutcome] = []
    for assignment in SCHEMA_ASSIGNMENTS:
        if assignment.selector not in selected or assignment.selector in unbounded:
            continue
        problems += _guarded(
            f"schema:{assignment.definition}",
            functools.partial(
                _schema_problems, assignment, selected[assignment.selector], validator, outcomes
            ),
        )
    conflicts: list[StartingStateProblem] = []
    if any(s not in selected for s in OWNED_SELECTORS):
        return problems, outcomes, conflicts
    if unbounded:
        problems.append(
            StartingStateProblem("bound", "", "the owner and relation checks are blocked")
        )
        return problems, outcomes, conflicts
    slice_ = {_key(s): selected[s] for s in OWNED_SELECTORS}
    problems += _guarded(
        "owner:native_handles",
        lambda: native_handle_problems(
            slice_["native_handles"], slice_["bindings"], slice_["native_observations"]
        ),
    )
    problems += _guarded("owner:semantic_packet", lambda: packet_problems(slice_["parent_packet"]))
    refusals = _guarded(
        "owner:semantic_intake",
        lambda: intake_problems(
            slice_["parent_packet"],
            slice_["consumer_receipt_boundary"],
            slice_["accepted_batch"],
            slice_["native_observations"],
        ),
    )
    conflicts = [p for p in refusals if p in SOURCE_CONFLICTS]
    problems += [p for p in refusals if p not in SOURCE_CONFLICTS]
    problems += [
        StartingStateProblem(
            p.check, p.pointer, f"pinned source conflict no longer holds: {p.detail}"
        )
        for p in SOURCE_CONFLICTS
        if p not in refusals
    ]
    problems += static_problems(slice_)
    problems += _guarded(
        "file:workload_binding",
        lambda: workload_file_problems(slice_["parent_packet"], read or _checkout_reader(None)),
    )
    return problems, outcomes, conflicts


def _schema_problems(
    assignment: SchemaAssignment,
    body: Any,
    validator: SchemaValidator,
    outcomes: list[SchemaOutcome],
) -> list[StartingStateProblem]:
    check = f"schema:{assignment.definition}"
    if assignment.each and not isinstance(body, list):
        return [StartingStateProblem(check, assignment.selector, "not an array")]
    targets = (
        [(f"{assignment.selector}/{i}", item) for i, item in enumerate(body)]
        if assignment.each
        else [(assignment.selector, body)]
    )
    problems: list[StartingStateProblem] = []
    document = assignment.document
    for pointer, instance in targets:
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
    return problems


def build_native_starting_state(
    *,
    data: bytes | None = None,
    root: Path | None = None,
    validator: SchemaValidator | None = None,
) -> NativeStartingState:
    """Select and check the owned members of the pinned journey (see the module doc). ``data``
    replaces the committed bytes and must still be the pinned bytes (``StartingStateSourceError``
    otherwise); ``root`` is the checkout the journey and the workload files are read from; a
    caller's ``validator`` is used and recorded, and never passes."""
    if validator is None:
        validator = schema_validator()
    views = load_journey_views(read_journey_bytes(root) if data is None else data)
    selected, problems = _select(views)
    found, outcomes, conflicts = _problems(selected, validator, _checkout_reader(root))
    built = NativeStartingState(
        selectors=tuple(s for s in OWNED_SELECTORS if s in selected),
        problems=tuple(problems + found),
        schema_outcomes=tuple(outcomes),
        _bodies=MappingProxyType(selected),
        schema_validated=validator is schema_validator(),
        source_conflicts=tuple(conflicts),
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
