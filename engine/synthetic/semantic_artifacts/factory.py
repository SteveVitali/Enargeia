"""The semantic fixture factory: the journey's semantic bodies, selected exactly and checked.

``build_semantic_artifacts()`` reads the pinned journey (``engine.synthetic.execution_journey``),
selects exactly ``OWNED_SELECTORS`` and checks the selection (``selection_problems``):

1. the exact ordered inventory of the 59 bodies and the 22 imports; each import's file, hash,
   place and identity, its body read through the review journey's own loader and registry;
2. every body, owned and imported, against its registered C202 schema through exactly
   ``schema_validator()``, and its identity recomputed by the codec's declared fixture codec;
3. the existing owners' static rules (``owners``);
4. the relations of the bodies among themselves (``checks``), and the workload binding's files by
   the SHA-256 of their committed bytes.

Every malformed input is a problem, never an exception. A member past the bounds blocks every
later check, reported. A review journey that cannot be read leaves the imports without bodies:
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
from engine.synthetic import REALM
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
from engine.synthetic.review_journey import (
    FixtureIntegrityError,
    FixtureResolutionError,
    FixtureSourceError,
    PopulatedFixture,
    load_journey,
)

from .bodies import Body, HeldBody, JourneyBodies, held_rows
from .checks import relation_problems, unresolved_problems
from .findings import PINNED_FINDINGS
from .owners import owner_problems
from .source import (
    ARTIFACT_ROWS,
    IMPORT_ROWS,
    JOURNEY_FILE,
    JOURNEY_MEMBER,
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
_IMPORT_MEMBERS: Final = ("file", "file_sha256", "selector", "schema_def", "ref")


@dataclass(frozen=True, slots=True, eq=False)
class SemanticArtifacts(JourneySlice):
    """The selected owned members and every problem found (see the module doc)."""

    OWNED: ClassVar[tuple[str, ...]] = OWNED_SELECTORS
    CONFLICTS: ClassVar[tuple[JourneyProblem, ...]] = PINNED_FINDINGS
    NAME: ClassVar[str] = "semantic"

    qualification: str = SEMANTIC_ARTIFACTS_QUALIFICATION


def selection_problems(
    selected: Mapping[str, Any],
    *,
    validator: SchemaValidator | None = None,
    contracts: PopulatedFixture | None = None,
    read: Reader | None = None,
) -> tuple[list[JourneyProblem], list[SchemaOutcome]]:
    """Every problem of an owned-member selection (``selector -> stdlib body``) and the schema
    outcomes. ``contracts`` is the review journey the imports resolve in (default: loaded from
    the checkout). The pinned findings are not problems here (a build carries them); any other
    refusal, or a pinned one that no longer holds, is. Never raises on a malformed selection."""
    unavailable: list[JourneyProblem] = []
    if contracts is None:
        contracts, unavailable = load_contracts(None)
    problems, outcomes, _ = _problems(selected, validator, contracts, read)
    return unavailable + problems, outcomes


def load_contracts(root: Path | None) -> tuple[PopulatedFixture | None, list[JourneyProblem]]:
    """The review journey the imports come from, or the problem that it cannot be read."""
    try:
        return load_journey(realm=REALM, root=root), []
    except (FixtureSourceError, FixtureIntegrityError, OSError) as exc:
        return None, [JourneyProblem("import:source", "/imports", f"unavailable: {exc}")]


def _problems(
    selected: Mapping[str, Any],
    validator: SchemaValidator | None,
    contracts: PopulatedFixture | None,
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
    imported, refused = _imports(selected["/imports"], contracts)
    problems += refused
    for held in (*owned, *imported):
        problems += _body_problems(held, validator, outcomes)
    bodies = JourneyBodies.of(owned, imported, _activations(contracts))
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


def _imports(
    rows: Any, contracts: PopulatedFixture | None
) -> tuple[list[HeldBody], list[JourneyProblem]]:
    """The rows are exactly ``IMPORT_ROWS``, each citing the pinned C202 file, one place in it
    and the exact identity of the body there; the bodies come from the review journey itself."""
    check = "import:rows"
    if not isinstance(rows, list):
        return [], [JourneyProblem(check, "/imports", "not an array")]
    held: list[HeldBody] = []
    problems: list[JourneyProblem] = []

    def require(holds: bool, pointer: str, detail: str) -> bool:
        if not holds:
            problems.append(JourneyProblem(check, pointer, detail))
        return holds

    require(len(rows) == len(IMPORT_ROWS), "/imports", f"not {len(IMPORT_ROWS)} rows")
    for i, row in enumerate(rows):
        at = f"/imports/{i}"
        if not require(
            isinstance(row, dict) and tuple(row) == _IMPORT_MEMBERS, at,
            f"not exactly {_IMPORT_MEMBERS}",
        ):  # fmt: skip
            continue
        if not require(i < len(IMPORT_ROWS), at, "not an import of the journey"):
            continue
        name, kind, place = IMPORT_ROWS[i]
        node = f"/artifacts/{place}/instance"
        ref = row["ref"]
        exact = isinstance(ref, dict) and (ref.get("id"), ref.get("kind")) == (name, kind)
        require(exact, f"{at}/ref", f"not {name} ({kind})")
        require(row["file"] == JOURNEY_FILE, f"{at}/file", f"not {JOURNEY_FILE}")
        require(row["file_sha256"] == C202.sha256, f"{at}/file_sha256", "not the pinned file")
        require(row["selector"] == JOURNEY_MEMBER + node, f"{at}/selector", "not the body's place")
        require(row["schema_def"] == kind, f"{at}/schema_def", "not the body's kind")
        if contracts is None:
            require(False, f"{at}/ref", "the imported body is unavailable")
            continue
        try:
            body: Body = contracts.registry.resolve(C202ArtifactRef(**ref)).body()
        except (FixtureResolutionError, CodecError, TypeError, ValueError) as exc:
            require(False, f"{at}/ref", f"no exact body: {exc}")
            continue
        require(not typed_problems(contracts.value(node), body), f"{at}/selector", "another body")
        held.append(HeldBody(f"{at}/body", ref, body))
    return held, problems


def _activations(contracts: PopulatedFixture | None) -> list[Body]:
    """The review journey's own activations."""
    if contracts is None:
        return []
    return [r.body() for r in contracts.registry if r.identity.kind == "ActivationBinding"]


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
    *,
    data: bytes | None = None,
    root: Path | None = None,
    validator: SchemaValidator | None = None,
) -> SemanticArtifacts:
    """Select and check the owned members of the pinned journey (see the module doc). ``data``
    replaces the committed bytes and must still be the pinned bytes (``JourneySourceError``
    otherwise); ``root`` is the checkout the journeys and the workload files are read from; a
    caller's ``validator`` is used and recorded, and never passes."""
    if validator is None:
        validator = schema_validator()
    views = load_journey_views(read_journey_bytes(root) if data is None else data)
    selected, problems = select_members(views, OWNED_SELECTORS)
    contracts, unavailable = load_contracts(root)
    found, outcomes, findings = _problems(selected, validator, contracts, checkout_reader(root))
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
