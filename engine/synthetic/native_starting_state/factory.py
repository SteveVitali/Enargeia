"""The native starting-state factory: the owned journey members, selected exactly and checked.

``build_native_starting_state()`` reads the pinned journey (``engine.synthetic.
execution_journey``), selects exactly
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

``NativeStartingState`` is the journey's sealed slice (``JourneySlice``): ``passed`` is derived,
and holds only for the exact object this build sealed from the pinned bytes with exactly
``schema_validator()``, with no problem, exactly the pinned conflicts and nothing changed since
(ADR-210 §2, ADR-275). ``oracle_problems`` holds a later consumer's produced value to the exact
original member.

Static fixture conformance only: nothing here registers, accepts, admits, evaluates or authorizes;
recorded policy bindings and epochs stay recorded values, never current authority, and no runtime
acceptance, source truth or human truth is claimed.
"""

from __future__ import annotations

import functools
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, ClassVar, Final

from engine.schemas import SchemaValidator, schema_validator
from engine.synthetic.execution_journey import (
    JourneySlice,
    JourneyViews,
    Reader,
    SchemaOutcome,
    checkout_reader,
    guarded,
    inventory_problems,
    load_journey_views,
    read_journey_bytes,
    seal_slice,
    select_members,
    split_conflicts,
    validate_body,
    workload_file_problems,
)

from .assignments import SCHEMA_ASSIGNMENTS, SOURCE_CONFLICTS, SchemaAssignment
from .checks import static_problems
from .owners import intake_problems, native_handle_problems, packet_problems
from .problems import StartingStateProblem
from .source import OWNED_SELECTORS

STARTING_STATE_QUALIFICATION: Final = (
    "static synthetic fixture conformance of the D203 native starting state only; no source "
    "acquisition, runtime acceptance, registration, current authorization, source or human truth; "
    "the semantic-intake owner refuses the journey's packet (pinned source conflicts), so the "
    "receipt's acceptance is not vouched for"
)


@dataclass(frozen=True, slots=True, eq=False)
class NativeStartingState(JourneySlice):
    """The selected owned members and every problem found (see the module doc)."""

    OWNED: ClassVar[tuple[str, ...]] = OWNED_SELECTORS
    CONFLICTS: ClassVar[tuple[StartingStateProblem, ...]] = SOURCE_CONFLICTS
    NAME: ClassVar[str] = "starting-state"

    qualification: str = STARTING_STATE_QUALIFICATION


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
    problems, unbounded = inventory_problems(selected, OWNED_SELECTORS)
    outcomes: list[SchemaOutcome] = []
    for assignment in SCHEMA_ASSIGNMENTS:
        if assignment.selector not in selected or assignment.selector in unbounded:
            continue
        problems += guarded(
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
    problems += guarded(
        "owner:native_handles",
        lambda: native_handle_problems(
            slice_["native_handles"], slice_["bindings"], slice_["native_observations"]
        ),
    )
    problems += guarded("owner:semantic_packet", lambda: packet_problems(slice_["parent_packet"]))
    refusals = guarded(
        "owner:semantic_intake",
        lambda: intake_problems(
            slice_["parent_packet"],
            slice_["consumer_receipt_boundary"],
            slice_["accepted_batch"],
            slice_["native_observations"],
        ),
    )
    conflicts, refused = split_conflicts(refusals, SOURCE_CONFLICTS)
    problems += refused
    problems += static_problems(slice_)
    problems += workload_file_problems(
        slice_["parent_packet"], "/parent_packet", read or checkout_reader()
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
    for pointer, instance in targets:
        problems += validate_body(
            pointer, instance, assignment.document, assignment.definition, validator, outcomes
        )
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
    found, outcomes, conflicts = _problems(selected, validator, checkout_reader(root))
    built = NativeStartingState(
        selectors=tuple(s for s in OWNED_SELECTORS if s in selected),
        problems=tuple(problems + found),
        schema_outcomes=tuple(outcomes),
        _bodies=MappingProxyType(selected),
        schema_validated=validator is schema_validator(),
        source_conflicts=tuple(conflicts),
    )
    seal_slice(built)
    return built


def _select(views: JourneyViews) -> tuple[dict[str, Any], list[StartingStateProblem]]:
    """The owned members, selected exactly from both views."""
    return select_members(views, OWNED_SELECTORS)
