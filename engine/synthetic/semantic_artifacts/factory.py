"""The semantic fixture factory: the journey's semantic bodies, selected exactly and checked.

``build_semantic_artifacts(contracts)`` reads the pinned journey
(``engine.synthetic.execution_journey``), selects exactly ``OWNED_SELECTORS`` and checks the
selection (``selection_problems``):

1. the exact ordered inventory of the 59 bodies and the 22 imports; each import's file, hash,
   place and identity, its body located by the review journey the caller loaded and held to the
   committed C202 bytes (``imports``);
2. every body, owned and imported, against its registered C202 schema through exactly
   ``schema_validator()``, and its identity recomputed by the codec's declared fixture codec;
3. the existing owners' static rules (``owners``);
4. the relations of the bodies among themselves (``checks``), and the workload binding's files by
   the SHA-256 of their committed bytes.

Every malformed input is a problem, never an exception. A member past the bounds blocks every
later check, reported. Without the review journey the imports have no bodies:
reported, and no owner or relation check can then pass. What the owners refuse of the committed
bodies, and what those name without a body, is pinned (``findings``): a build carries exactly
those in ``source_conflicts``, and anything else is a problem.

``SemanticArtifacts`` is the journey's sealed slice (``JourneySlice``): ``passed`` holds only for
the exact object this build sealed from the pinned bytes. ``oracle_problems`` holds a consumer's
produced value to the exact original member; it is the only judge of the members no check reads
(``checks.ORACLE_ONLY``).

Static fixture conformance only: the recorded reviews, evaluation, replay, promotion and
activation are fixture text. Nothing here is recorded in an owner's store, approved, evaluated,
promoted, activated or authorized.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, ClassVar, Final

from engine.codec import (
    C202ArtifactRef,
    CodecError,
    typed_problems,
    verify_fixture_identity,
)
from engine.schemas import C202, SchemaValidator, schema_validator
from engine.synthetic.execution_journey import (
    JourneyProblem,
    JourneySlice,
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

from .bodies import HeldBody, JourneyBodies, held_rows
from .checks import relation_problems, unresolved_problems
from .findings import PINNED_FINDINGS
from .imports import Contracts, ContractsJourney, imported_bodies, read_contracts
from .owners import owner_problems
from .source import (
    ARTIFACT_ROWS,
    JOURNEY_FILE,
    OWNED_SELECTORS,
    SHARED_TEXTS,
)

SEMANTIC_ARTIFACTS_QUALIFICATION: Final = (
    "static synthetic fixture conformance of the D203 semantic bodies only; the recorded reviews, "
    "evaluation, replay, promotion and activation are fixture text, never current approval, "
    "execution, authority or truth; the owners' refusals and the names without a body are pinned "
    "source findings, not vouched for"
)
_ARTIFACT_MEMBERS: Final = ("id", "schema", "instance")


@dataclass(frozen=True, slots=True, eq=False)
class SemanticArtifacts(JourneySlice):
    """The selected owned members and every problem found (see the module doc)."""

    OWNED: ClassVar[tuple[str, ...]] = OWNED_SELECTORS
    CONFLICTS: ClassVar[tuple[JourneyProblem, ...]] = PINNED_FINDINGS
    NAME: ClassVar[str] = "semantic"

    qualification: str = SEMANTIC_ARTIFACTS_QUALIFICATION


def selection_problems(
    selected: Mapping[str, Any],
    contracts: ContractsJourney | None,
    *,
    validator: SchemaValidator | None = None,
    read: Reader | None = None,
) -> tuple[list[JourneyProblem], list[SchemaOutcome]]:
    """Every problem of an owned-member selection (``selector -> stdlib body``) and the schema
    outcomes. ``contracts`` is the loaded review journey the imports resolve in (``None``: they
    are unavailable, which is a problem). The pinned findings are not problems here (a build
    carries them); any other refusal, or a pinned one that no longer holds, is. Never raises on a
    malformed selection."""
    available, problems = read_contracts(contracts, None)
    found, outcomes, _ = _problems(selected, validator, available, read)
    return problems + found, outcomes


def _problems(
    selected: Mapping[str, Any],
    validator: SchemaValidator | None,
    contracts: Contracts | None,
    read: Reader | None,
) -> tuple[list[JourneyProblem], list[SchemaOutcome], list[JourneyProblem]]:
    if validator is None:  # never ``or``: a caller's validator is used and recorded
        validator = schema_validator()
    if not isinstance(selected, Mapping):
        return [JourneyProblem("inventory", "", "the selection is not an object")], [], []
    problems, unbounded = inventory_problems(selected, OWNED_SELECTORS)
    outcomes: list[SchemaOutcome] = []
    if unbounded or any(s not in selected for s in OWNED_SELECTORS):
        problems.append(JourneyProblem("bound", "", "every later check is blocked"))
        return problems, outcomes, []
    for selector, text in SHARED_TEXTS.items():
        if typed_problems(text, selected[selector]):
            problems.append(JourneyProblem("inventory", selector, "not the shared text"))
    problems += _artifact_row_problems(selected["/artifacts"])
    owned = held_rows(selected["/artifacts"], "/artifacts", "instance")
    imported, refused = imported_bodies(selected["/imports"], contracts)
    problems += refused
    for held in (*owned, *imported):
        problems += _body_problems(held, validator, outcomes)
    bodies = JourneyBodies.of(owned, imported, [] if contracts is None else contracts.activations())
    found = owner_problems(bodies) + relation_problems(bodies)
    found += guarded("unresolved:name", lambda: unresolved_problems(bodies))
    findings, others = split_conflicts(found, PINNED_FINDINGS)
    problems += others
    for held in bodies.of_kind("SemanticEvidenceView")[:1]:
        problems += workload_file_problems(held.body, held.pointer, read or checkout_reader())
    return problems, outcomes, findings


def _artifact_row_problems(rows: Any) -> list[JourneyProblem]:
    """The rows are exactly ``ARTIFACT_ROWS``, each naming its own body and that body's schema."""
    check = "inventory:artifacts"
    if not isinstance(rows, list):
        return [JourneyProblem(check, "/artifacts", "not an array")]
    problems = []
    if len(rows) != len(ARTIFACT_ROWS):
        problems.append(JourneyProblem(check, "/artifacts", f"not {len(ARTIFACT_ROWS)} rows"))
    for i, row in enumerate(rows):
        at = f"/artifacts/{i}"
        if not isinstance(row, dict) or tuple(row) != _ARTIFACT_MEMBERS:
            problems.append(JourneyProblem(check, at, f"not exactly {_ARTIFACT_MEMBERS}"))
            continue
        expected = ARTIFACT_ROWS[i] if i < len(ARTIFACT_ROWS) else None
        held = held_rows([row], "/artifacts", "instance")
        if not held:
            problems.append(JourneyProblem(check, f"{at}/instance", "no artifact identity"))
        elif (held[0].id, held[0].kind) != expected:
            problems.append(JourneyProblem(check, f"{at}/instance", f"not {expected}"))
        elif row["id"] != held[0].id:
            problems.append(JourneyProblem(check, f"{at}/id", "not the body's own identifier"))
        elif row["schema"] != f"{JOURNEY_FILE}#/$defs/{held[0].kind}":
            problems.append(JourneyProblem(check, f"{at}/schema", "not the body's own kind"))
    return problems


def _body_problems(
    held: HeldBody, validator: SchemaValidator, outcomes: list[SchemaOutcome]
) -> list[JourneyProblem]:
    """One body under its kind's registered schema and its recomputed fixture identity."""
    problems = guarded(
        f"schema:{held.kind}",
        lambda: validate_body(held.pointer, held.body, C202, held.kind, validator, outcomes),
    )
    try:
        verify_fixture_identity(C202ArtifactRef(**held.ref), held.body)
    except (CodecError, TypeError, ValueError) as exc:
        problems.append(JourneyProblem("digest:body", f"{held.pointer}/artifact/digest", str(exc)))
    return problems


def build_semantic_artifacts(
    contracts: ContractsJourney | None,
    *,
    data: bytes | None = None,
    root: Path | None = None,
    validator: SchemaValidator | None = None,
) -> SemanticArtifacts:
    """Select and check the owned members of the pinned journey (see the module doc).
    ``contracts`` is the review journey the caller loaded (``None``: no import has a body, so the
    build never passes). ``data`` replaces the committed bytes and must still be the pinned bytes
    (``JourneySourceError`` otherwise); ``root`` is the checkout the pinned documents and the
    workload files are read from; a caller's ``validator`` is used and recorded, and never
    passes."""
    if validator is None:
        validator = schema_validator()
    views = load_journey_views(read_journey_bytes(root) if data is None else data)
    selected, problems = select_members(views, OWNED_SELECTORS)
    available, unavailable = read_contracts(contracts, root)
    found, outcomes, findings = _problems(selected, validator, available, checkout_reader(root))
    built = SemanticArtifacts(
        selectors=tuple(s for s in OWNED_SELECTORS if s in selected),
        problems=tuple(problems + unavailable + found),
        schema_outcomes=tuple(outcomes),
        _bodies=MappingProxyType(selected),
        schema_validated=validator is schema_validator(),
        source_conflicts=tuple(findings),
    )
    seal_slice(built)
    return built
