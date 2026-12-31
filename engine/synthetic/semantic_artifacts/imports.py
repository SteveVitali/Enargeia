"""The bodies the journey imports: each located by the review journey, taken from the pinned bytes.

The review journey's own loader stays the only reader of its fixture, and no engine module imports
it (ADR-016): the caller passes the loaded journey in, and its registry only locates a body by
complete identity. Nothing it answers is trusted: the identity must be exactly the reference and
the body exactly the node at the pinned place of the C202 document the schema registry pins, read
through the schemas' own document reader. The body kept is that committed node.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Protocol

from engine.codec import C202ArtifactRef, resolve_pointer, typed_problems
from engine.schemas import C202, SchemaSourceError, load_document, read_document
from engine.synthetic import REALM
from engine.synthetic.execution_journey import JourneyProblem

from .bodies import Body, HeldBody
from .source import IMPORT_ROWS, JOURNEY_FILE, JOURNEY_MEMBER

IMPORT_MEMBERS: Final = ("file", "file_sha256", "selector", "schema_def", "ref")


class ContractRecord(Protocol):
    """What is read of a review journey ``FixtureRecord``."""

    @property
    def identity(self) -> C202ArtifactRef: ...
    def body(self) -> Any: ...


class ContractRegistry(Protocol):
    def resolve(self, ref: C202ArtifactRef) -> ContractRecord: ...


class ContractSource(Protocol):
    @property
    def path(self) -> str: ...
    @property
    def sha256(self) -> str: ...


class ParsedContracts(Protocol):
    @property
    def source(self) -> ContractSource: ...


class ContractsJourney(Protocol):
    """What is read of ``engine.synthetic.review_journey.PopulatedFixture``."""

    @property
    def realm(self) -> str: ...
    @property
    def runtime_authority(self) -> bool: ...
    @property
    def parsed(self) -> ParsedContracts: ...
    @property
    def registry(self) -> ContractRegistry: ...


@dataclass(frozen=True, slots=True)
class Contracts:
    """The caller's registry and the committed C202 document its answers are held to."""

    registry: ContractRegistry
    document: Any

    def activations(self) -> list[Body]:
        """The committed activations of the review journey."""
        rows = resolve_pointer(self.document, f"{JOURNEY_MEMBER}/artifacts")
        bodies: list[Body] = [row["instance"] for row in rows]
        return [b for b in bodies if b["artifact"]["kind"] == "ActivationBinding"]


def read_contracts(
    journey: ContractsJourney | None, root: Path | None
) -> tuple[Contracts | None, list[JourneyProblem]]:
    """The review journey the imports resolve in, or why there is none: it was not given, it is
    not the authority-free synthetic journey of the pinned bytes, or those cannot be read."""

    def unavailable(why: str) -> tuple[None, list[JourneyProblem]]:
        return None, [JourneyProblem("import:source", "/imports", f"unavailable: {why}")]

    if journey is None:
        return unavailable("no review journey was given")
    try:
        synthetic = journey.realm == REALM and journey.runtime_authority is False
        source = journey.parsed.source
        pinned = (source.path, source.sha256) == (C202.path, C202.sha256)
        registry = journey.registry
    except Exception as exc:  # whatever the caller gave: an attribute may do anything
        return unavailable(f"not a review journey: {type(exc).__name__}: {exc}")
    if not (synthetic and pinned):
        return unavailable("not the synthetic review journey of the pinned bytes")
    try:
        document = load_document(C202, read_document(C202, root)).plain
    except SchemaSourceError as exc:
        return unavailable(str(exc))
    return Contracts(registry, document), []


def imported_bodies(
    rows: Any, contracts: Contracts | None
) -> tuple[list[HeldBody], list[JourneyProblem]]:
    """The rows are exactly ``IMPORT_ROWS``, each citing the pinned C202 file, one place in it
    and the exact identity of the body there."""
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
            isinstance(row, dict) and tuple(row) == IMPORT_MEMBERS, at,
            f"not exactly {IMPORT_MEMBERS}",
        ):  # fmt: skip
            continue
        if not require(i < len(IMPORT_ROWS), at, "not an import of the journey"):
            continue
        name, kind, place = IMPORT_ROWS[i]
        node = f"{JOURNEY_MEMBER}/artifacts/{place}/instance"
        ref = row["ref"]
        exact = isinstance(ref, dict) and (ref.get("id"), ref.get("kind")) == (name, kind)
        require(exact, f"{at}/ref", f"not {name} ({kind})")
        require(row["file"] == JOURNEY_FILE, f"{at}/file", f"not {JOURNEY_FILE}")
        require(row["file_sha256"] == C202.sha256, f"{at}/file_sha256", "not the pinned file")
        require(row["selector"] == node, f"{at}/selector", "not the body's place")
        require(row["schema_def"] == kind, f"{at}/schema_def", "not the body's kind")
        if contracts is None:
            require(False, f"{at}/ref", "the imported body is unavailable")
            continue
        body, differs = _located(ref, node, contracts)
        if require(not differs, f"{at}/ref", f"no exact body: {differs}"):
            held.append(HeldBody(f"{at}/body", ref, body))
    return held, problems


def _located(ref: Any, node: str, contracts: Contracts) -> tuple[Any, str]:
    """The committed body at ``node`` when the caller's registry answers ``ref`` with exactly it;
    otherwise what differs."""
    try:
        wanted = C202ArtifactRef(**ref)
        record = contracts.registry.resolve(wanted)
        identity, answered = record.identity, record.body()
    except Exception as exc:  # a registry that fails, or answers no record, located nothing
        return None, f"{type(exc).__name__}: {exc}"
    if type(identity) is not C202ArtifactRef or identity != wanted:
        return None, "the registry answered another identity"
    committed = resolve_pointer(contracts.document, node)
    differing: Sequence[str] = typed_problems(committed, answered)
    return committed, f"not the committed body: {differing[0]}" if differing else ""
