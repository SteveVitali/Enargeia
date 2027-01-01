"""Accepted assertions with their index rows in memory, as one reading of PostgreSQL gives them, for
the tests of ``engine.canonical_projections``. The rows are written by the real writer on a scripted
registry. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

from engine.canonical_projections import Builder, Generation, Operation
from engine.canonical_projections.stored import Row, _row
from engine.causal_lineage import Edge
from engine.codec import VersionRef
from engine.schemas import D201
from engine.semantic_acceptance import ASSERTION, AssertionIdentity
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion

from .accepted_group import written_row
from .change_cases import decimal, link, literal, proposal
from .paths import REPO_ROOT
from .scripted_registry import ScriptedRegistry
from .semantic_acceptance import standing_world

Doc = dict[str, Any]
AT = datetime(2026, 1, 1, tzinfo=UTC)
TENANT = "t1"
BUILDER = Builder("A", VersionRef("CanonicalProjector", "projector", "1", "a" * 64), "keep")


@cache
def inspection_schema() -> Doc:
    """E201's ``IndexInspection``; the registry has no selection of it."""
    path = REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json"
    return dict(json.loads(path.read_text())["$defs"]["IndexInspection"]["properties"])


def body(kind: str = "text", value: Any = None, **changes: Any) -> Doc:
    """A proposal of ``kind`` under the scripted predicate of that kind."""
    given = value if value is not None else {
        "text": literal("text", value="Issued"), "decimal": decimal("7"), "source_link": link(),
    }[kind]  # fmt: skip
    return proposal(standing_world(), kind, given, **changes)


def read_row(name: str, found: Doc, *, sequence: int = 1, **changes: Any) -> Row:
    """What a reading at the cut gives of ``found``, accepted as ``name``, after ``changes`` to the
    stored row."""
    registry, identity = ScriptedRegistry(), AssertionIdentity(name, "1")
    connection: Any = registry
    write_assertion(connection, identity, found, ("A", sequence), Provenance("a" * 64, "keep", "l"))
    own = {"assertion_id": name, "version": "1", "scope_id": "A", "known_from": sequence,
           "semantic_digest": registry.inserted["assertion_version"]["semantic_digest"],
           "proposal_body": copy.deepcopy(found), "group_id": f"group-{name}", "known_to": None,
           "cause": None, "lineage_id": "l",
           "index_lineage": registry.inserted["assertion_index"]["lineage_ref"],
           "registered_kind": registry.predicates[found["predicate"]["id"]][0]}  # fmt: skip
    return _row(written_row(registry.inserted, found) | own | changes)


def edge_of(row: Row, parent: str = "observation-1") -> Edge:
    one = row.accepted.identity
    return Edge((ASSERTION, one.assertion_id, one.version), ("Observation", parent, "1"),
                "value", "observed", "/value")  # fmt: skip


def generation(
    kinds: Mapping[str, str], vector: Sequence[tuple[str, int]] = (("A", 1),), *,
    name: str = "generation:1", at: datetime = AT, version: str = "assertion-index/2",
) -> Generation:  # fmt: skip
    """A recorded generation whose components have these digests."""
    schema = {"kind": "Schema", "id": D201.uri, "version": D201.version, "digest": D201.sha256}
    components = [
        {"component_id": k, "kind": k, "required": True, "snapshot_id": "s", "digest": d,
         "schema_ref": schema, "safe_locator_ref": f"engine_p2:{k}",
         "validation_receipt": {"kind": "ComponentReceipt", "id": f"{name}:{k}", "version": "1",
                                "digest": "c" * 64}}
        for k, d in sorted(kinds.items())
    ]  # fmt: skip
    cuts = [{"scope_id": s, "sequence": n} for s, n in vector]
    found = {"vector": cuts, "components": components, "projection_version": version}
    return Generation(name, "d" * 64, "building", at, found)


def operation(
    action: str = "rebuild", state: str = "completed", *, job: str = "succeeded",
    after: int = 1, code: str | None = None, name: str = "index-operation:1",
    held: Generation | None = None, place: int = 1, index: str = "key", actor: str = "someone",
) -> Operation:  # fmt: skip
    """An operation that ended ``after`` minutes after ``AT``, or is ``planned``."""
    at = AT + timedelta(minutes=after)
    ended, expected = state in ("completed", "failed"), None if held is None else held.ref
    result = expected.to_json() if ended and expected is not None else None
    outcome = {"state": state, "code": code, "generation_ref": result} if ended else None
    plan = {"action": action, "index": index, "actor_ref": actor,
            "expected_ref": None if expected is None else expected.to_json()}  # fmt: skip
    ref = VersionRef("IndexOperationPlan", name, "1", "e" * 64)
    told = VersionRef("IndexOperationOutcome", name, "1", "f" * 64) if ended else None
    return Operation(place, name, name, job, state, at, plan, ref, None, outcome, told,
                     at if ended else None)  # fmt: skip
