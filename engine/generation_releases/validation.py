"""Validating one generation: whether its rows hold now what it recorded, and the one manifest
that may be published of it (``arch_c04_4``; ADR-324 §§2-4, ADR-330 §§1 and 7).

``validate`` reads every accepted assertion at the generation's own cut again and compares each
component. What was accepted later, in any scope, is outside. Then it pins what a release of it
says: the references of each scope, the stored validation of its vector, the uses it is to be
served under and the release it would follow. The record holds all of it, so publishing asks
nobody again what was pinned. Everything is read first. Then the control rows are locked in their
one order, and only then anything is written: a record of the publication scope holds its row too.

A generation that is behind the served release makes no candidate. It could not be published.

A validation is a fact about a generation at one moment. It approves nothing and publishes
nothing: every gate is asked again by ``publication``. A generation can be validated again, under
another root or after another release; its last validation is the one that counts.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, conforms, seal_artifact, validate_vector
from engine.canonical_projections import (
    CAPABILITIES,
    LIVE,
    PROJECTION_VERSION,
    ROW_QUERY,
    Bounds,
    Builder,
    Generation,
    Row,
    compare,
    epochs_at_build,
    read_rows,
)
from engine.codec import VersionRef, owner_digest
from engine.execution import scoped_ref
from engine.schemas import D201

from .gates import ReleaseGates, parts_of, scope_epochs, scopes_of
from .heads import Head, require_ahead
from .manifests import Cuts, Doc, GenerationFacts, candidate_problem, release_manifest
from .record_store import Connection, database_now, read_record, store_record
from .references import PublicationSources, asked, compiler_ref, scope_vector

VALIDATION: Final = "GenerationValidation"
VECTOR: Final = "KnowledgeVectorValidation"
BINDINGS_MAX: Final = 256  # the bound of D201 ``ParticipantAttempt``
# The capabilities of a generation are not in its manifest; only the row queries have one built.
REQUIRED: Final = frozenset().union(*(CAPABILITIES[c] for c in ROW_QUERY))


@dataclass(frozen=True, slots=True)
class Validation:
    """One recorded validation."""

    validation_id: str
    body: Doc = field(repr=False)

    @property
    def generation_ref(self) -> VersionRef:
        return VersionRef.from_json(self.body["generation_ref"])

    @property
    def candidate(self) -> dict[str, Any]:
        """The D201 ``EngineReleaseManifest`` that may be published."""
        return dict(self.body["release_candidate"])

    @property
    def ref(self) -> VersionRef:
        return VersionRef.from_json(self.body["artifact"])


def release_id_of(tenant_id: str, operation_id: str) -> str:
    """One validation has one release, whoever publishes it and however often it is tried."""
    return scoped_ref("release", tenant_id, operation_id).replace(":", "-")


def generation_facts(
    conn: Connection, tenant_id: str, held: Generation, proof: Doc, bounds: Bounds, beat: Any
) -> GenerationFacts:
    """What the stored rows give now for the generation."""
    if held.projection_version != PROJECTION_VERSION:
        raise CommitRefusal("projection_version_changed", "stale")
    now = compare(conn, tenant_id, held, bounds, beat)
    return GenerationFacts(
        held.generation_id, str(held.body()["storage_mode"]), held.vector, held.components,
        now.found, REQUIRED, proof,
    )  # fmt: skip


_GROUPS: Final = (
    b"SELECT DISTINCT a.digest, g.group_id FROM jsonb_each_text(%s::jsonb) cut"
    b" JOIN engine_p2.commit_group_member k ON k.scope_id = cut.key"
    b" AND k.knowledge_sequence = cut.value::bigint"
    b" JOIN engine_p2.commit_group g ON g.group_id = k.group_id"
    b" JOIN engine_p2.artifact_version a ON a.kind = g.receipt_kind"
    b" AND a.artifact_id = g.receipt_id AND a.version = g.receipt_version"
)


def vector_proof(conn: Connection, name: str, vector: Cuts, now: datetime) -> dict[str, Any]:
    """The sealed D201 ``KnowledgeVectorValidation`` of the vector (rules 1 and 33).

    D201 shows what ``group_membership_digest`` is over for a vector whose cuts are the members of
    one group: the receipt of that group. What it is for several groups is not stated anywhere
    (REC.2), so such a vector is refused, and with it the release."""
    found = validate_vector(conn, vector)
    if not found.coherent:
        raise CommitRefusal("vector_not_coherent", "unavailable", found.result)
    groups = conn.execute(_GROUPS, (json.dumps(dict(vector)),)).fetchall()
    if len(groups) != 1:
        raise CommitRefusal("group_membership_undefined", "unavailable", f"{len(groups)} groups")
    frontier: list[Any] = [{"scope_id": s, "sequence": n} for s, n in found.frontier]
    body = {
        "vector": [{"scope_id": s, "sequence": n} for s, n in vector],
        "frontier_digest": owner_digest("knowledge-vector/1", frontier).hex,
        "group_membership_digest": str(groups[0][0]),
        "validated_at": wire_time(now), "result": found.result,
        "missing_or_future_requirements": [],
    }  # fmt: skip
    sealed = seal_artifact(body, VECTOR, name)
    if not conforms(sealed, D201, VECTOR):
        raise CommitRefusal("vector_validation_malformed", "unavailable")
    return sealed


def serve_bindings(
    conn: Connection, tenant_id: str, sources: PublicationSources
) -> list[dict[str, Any]]:
    """The uses a release is to be served under, as their owner states them."""

    def ask() -> object:
        said = sources.serving(conn, tenant_id)
        return None if said is None else [dict(one) for one in said[: BINDINGS_MAX + 1]]

    found: list[dict[str, Any]] = asked(ask, list, "serve_use_unstated")
    if not 0 < len(found) <= BINDINGS_MAX or any(b.get("gate_act") != "serve" for b in found):
        raise CommitRefusal("serve_use_unstated", "unavailable")
    return found


def require_covered(rows: Sequence[Row], bindings: Sequence[Doc]) -> None:
    """Refuse uses that leave out a resource or a field policy of anything that was accepted. The
    use of an assertion names them; whether they may be served now is judged by the gate."""
    served = {part for binding in bindings for part in parts_of(binding)}
    for row in rows:
        if parts_of(row.body["current_policy_binding"]) - served:
            raise CommitRefusal("use_not_covering", "forbidden")


def validate(
    conn: Connection, tenant_id: str, held: Generation, publisher: Builder,
    sources: PublicationSources, gates: ReleaseGates, *, validation_id: str, root_id: str,
    attempt: Mapping[str, Any], head: Head, bounds: Bounds, beat: Any = lambda: None,
) -> Validation:  # fmt: skip
    """Validate ``held`` in the caller's transaction, which holds the tenant's lock, so nobody moves
    ``head`` meanwhile. ``attempt``: the publication scope's participant without its bindings.
    Refused: ``generation_superseded`` behind the head, ``components_differ`` when the rows are not
    the generation's, and by its name whatever nobody states."""
    if held.state not in LIVE:
        raise CommitRefusal("generation_not_live", "conflict", held.state)
    require_ahead(held.vector, head)
    now, epochs = database_now(conn), epochs_at_build(conn, held.ref)
    proof = vector_proof(conn, validation_id, held.vector, now)
    facts = generation_facts(conn, tenant_id, held, proof, bounds, beat)
    if any(facts.found.get(c["kind"]) != c["digest"] for c in held.components):
        raise CommitRefusal("components_differ", "conflict")
    rows = read_rows(conn, tenant_id, held.vector, bounds, beat)
    scopes = scope_vector(conn, tenant_id, held.vector, rows, epochs, sources)
    bindings = serve_bindings(conn, tenant_id, sources)
    require_covered(rows, bindings)
    release_id = release_id_of(tenant_id, validation_id)
    candidate = release_manifest(
        facts, scopes, compiler_ref(sources, str(held.body()["query_compiler"])),
        release_id=release_id, effect_key=f"{release_id}:publish", prior=head.release_id,
        root_id=root_id, attempt=attempted(attempt, bindings, now),
    )  # fmt: skip
    if (problem := candidate_problem(facts, candidate)) is not None:
        raise CommitRefusal(problem, "unavailable")
    body = {
        "tenant_id": tenant_id, "generation_id": held.generation_id,
        "generation_ref": held.ref.to_json(), "release_candidate": candidate,
        "knowledge_vector": proof["vector"],
        "component_receipts": [c["validation_receipt"] for c in candidate["components"]],
    }  # fmt: skip
    home = publisher.scope_id
    scope_epochs(conn, gates, tenant_id, scopes_of(home, held.vector), owned=home)
    store_record(conn, publisher, proof, VECTOR, validation_id, now)
    store_record(conn, publisher, body, VALIDATION, validation_id, now)
    moved = conn.execute(
        b"UPDATE engine_p2.generation SET state = 'validated', validation_receipt_id = %s"
        b" WHERE generation_id = %s AND state = ANY(%s::text[])",
        (validation_id, held.generation_id, list(LIVE)),
    ).rowcount
    found = read_validation(conn, tenant_id, validation_id)
    if moved != 1 or found is None:
        raise CommitRefusal("validation_unrecorded", "unavailable", validation_id)
    return found


def attempted(own: Mapping[str, Any], bindings: Sequence[Doc], now: datetime) -> dict[str, Any]:
    """The D201 ``ChangeAttempt`` of one job's attempt, under ``bindings``. It names them twice, and
    each time they are its own: to the one validator a container with two places is no JSON."""
    participant = {k: v for k, v in own.items() if k != "attempt_id"}
    return {
        "attempt_id": own["attempt_id"], "submitted_at": wire_time(now),
        "participants": [participant | {"current_policy_bindings": copy.deepcopy([*bindings])}],
        "read_policy_bindings": copy.deepcopy([*bindings]),
    }  # fmt: skip


def read_validation(conn: Connection, tenant_id: str, name: str) -> Validation | None:
    """``None``: absent, or another tenant's."""
    body = read_record(conn, VALIDATION, name)
    return None if body is None or body["tenant_id"] != tenant_id else Validation(name, body)


_LAST: Final = b"SELECT validation_receipt_id FROM engine_p2.generation WHERE generation_id = %s"


def last_validation(conn: Connection, tenant_id: str, held: Generation) -> Validation | None:
    """The validation by which the generation is validated (``None``: it is not)."""
    row = conn.execute(_LAST, (held.generation_id,)).fetchone()
    if row is None or row[0] is None or held.state != "validated":
        return None
    found = read_validation(conn, tenant_id, str(row[0]))
    if found is None or found.generation_ref != held.ref:
        raise CommitRefusal("release_records_differ", "unavailable", held.generation_id)
    return found


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


__all__ = [
    "REQUIRED",
    "VALIDATION",
    "VECTOR",
    "Validation",
    "attempted",
    "generation_facts",
    "last_validation",
    "read_validation",
    "release_id_of",
    "require_covered",
    "serve_bindings",
    "validate",
    "vector_proof",
    "wire_time",
]
