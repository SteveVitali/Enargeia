"""The E201 shapes of one index, of its history and of a generation's components (ADR-320).

An index is one of the six kinds of E201, for the tenant that asks. It is always there: one that
nobody can build says ``disabled``, why, and who is to build it. Its version is the generation it
is judged by, which is what a command on it acts on.

No answer tells how many assertions an index holds or misses. A digest over such a number would tell
it to whoever tries the small ones, so an operation's plan and outcome are named without theirs, and
a failure that depends on the assertions has one general code (``told``).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.canonical_projections import (
    INDEXES,
    UNBUILT,
    Generation,
    IndexState,
    Operation,
    Standing,
)
from engine.codec import VersionRef
from engine.schemas import D201
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import E201, action, actor_display, digest_of, wire_time

LIST: Final = "arch_c10_1"
INSPECT: Final = "arch_c10_2"
HISTORY: Final = "arch_c10_3"
REBUILD: Final = "arch_c10_4"
VALIDATE: Final = "arch_c10_5"
COMPONENTS: Final = "arch_c04_7"
JOB: Final = "arch_c11_2"
OWNER_ROLE: Final = "the canonical projections"
WORKER: Final = "the index operation worker"
# What every answer says whatever it holds, so that saying it tells nothing of the assertions.
ALWAYS: Final = (
    "a_valid_index_is_no_published_release",
    "how_far_an_index_covers_the_accepted_assertions_is_not_told",
)
_COMMANDS: Final = {"rebuild": REBUILD, "validate": VALIDATE}
# Failures whose code says nothing of what was accepted. Every other one is told as ``REFUSED``; the
# result of the job's attempt has the exact code (``arch_c11_2``, for the operator of the jobs).
OPEN_CODES: Final = frozenset({
    "components_differ", "generation_changed", "job_dead_letter", "job_quarantined",
    "job_succeeded", "projection_version_changed", "release_changed", "release_rests_on_rows",
})  # fmt: skip
REFUSED: Final = "refused"


def unbuilt(kind: str) -> str:
    """Why nobody can build ``kind``, in one code, with who is to."""
    why = UNBUILT[kind]
    return f"{kind}: {why.reason}; owner {why.owner}"


def exact(ref: VersionRef, uri: str = D201.uri) -> Ref:
    return Ref(uri, ref.kind, ref.id, ref.version, ref.digest)


def named(ref: VersionRef) -> Ref:
    """A record that holds withheld numbers, by its name alone."""
    return Ref(D201.uri, ref.kind, ref.id)


def told(code: str | None) -> str | None:
    """What the readers of the indexes are told of a failure."""
    return code if code is None or code in OPEN_CODES else REFUSED


def index_ref(index: str, generation: VersionRef | None) -> Ref:
    """The index at the generation it has. Without one it has no version."""
    if generation is None or INDEXES[index] in UNBUILT:
        return Ref(E201, "Index", index)
    return Ref(E201, "Index", index, generation.id, generation.digest)


def etag(index: str, at: Standing) -> str:
    """What a command on the index acts on: its generation and its last operation. A later commit
    makes the index stale and changes neither."""
    last = at.operations[0] if at.operations else None
    said = [index_ref(index, _generation(at)).wire(),
            None if last is None else [last.operation_id, last.state, last.open]]  # fmt: skip
    return f'"{digest_of(said)}"'


def _generation(at: Standing) -> VersionRef | None:
    return None if at.generation is None else at.generation.ref


def document(found: IndexState, at: Standing, scope_id: str) -> dict[str, Any]:
    """E201 ``IndexInspection``. An index without a generation has nothing by sequence 0 of the
    tenant's control scope, which is where its records would be kept."""
    held, component = found.generation, found.component
    vector = ((scope_id, 0),) if held is None else held.vector
    generation = Ref(D201.uri, "GenerationManifest", "none")
    schema = Ref(D201.uri, "Schema", D201.uri)
    checked = [
        named(one.outcome_ref) for one in at.operations
        if one.plan["action"] == "validate" and one.state == "completed"
        and one.outcome_ref is not None and held is not None and one.result == held.generation_id
    ]  # fmt: skip
    receipts = []
    if component is not None:
        schema = exact(VersionRef.from_json(component["schema_ref"]))
        receipts = [exact(VersionRef.from_json(component["validation_receipt"]))]
    return {
        "id": found.index,
        "kind": found.index,
        "generation_ref": (generation if held is None else exact(held.ref)).wire(),
        "schema_ref": schema.wire(),
        "model_ref": None,  # no index that rests on a model can be built
        "indexed_vector": [{"scope_id": s, "sequence": n} for s, n in vector],
        "state": found.state,
        "validation_refs": [ref.wire() for ref in (*receipts, *checked[:1])],
        "rebuild_operation_ref": None if found.rebuild is None
        else named(found.rebuild.plan_ref).wire(),
    }  # fmt: skip


def state(
    found: IndexState, at: Standing, grant: GrantScope, now: datetime, catalog: Catalog
) -> dict[str, Any]:
    """The E201 ``ResourceState``: what may be done with the index, and why not."""
    reason = told(found.reason) if found.state == "failed" else found.reason
    reasons = [] if reason is None else [reason]
    blocked = None
    if found.state == "disabled":
        reasons, blocked = [unbuilt(INDEXES[found.index])], "index_disabled"
    elif found.state == "staging":
        blocked = "index_operation_open"
    links = [{"rel": "history", "operation_id": HISTORY, "resource_id": found.index}]
    if found.generation is not None:
        links.append({"rel": "components", "operation_id": COMPONENTS,
                      "resource_id": found.generation.generation_id})  # fmt: skip
    if found.rebuild is not None:
        links.append({"rel": "job", "operation_id": JOB, "resource_id": found.rebuild.job_id})
    none = None if found.generation is not None else "generation_absent"
    return {
        "ref": index_ref(found.index, _generation(at)).wire(),
        "etag": etag(found.index, at),
        "lifecycle": found.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "unavailable" if found.state == "disabled" else "available",
        "omissions": [*reasons, *ALWAYS],
        "actions": [
            action(catalog, grant, REBUILD, blocked, OWNER_ROLE),
            action(catalog, grant, VALIDATE, blocked or none, OWNER_ROLE),
        ],
        "links": links,
    }


def history(
    index: str, operations: tuple[Operation, ...], grant: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:  # fmt: skip
    """What was asked of the index and what became of it, the oldest first. Every operation builds
    or compares a whole generation, so each index that can be built has them all. One whose job
    ended without an outcome ends here too, at the time of the kernel's last record of it."""
    entries: list[dict[str, Any]] = []
    if INDEXES[index] in UNBUILT:
        return entries
    for one in reversed(operations):
        verb, plan = str(one.plan["action"]), one.plan
        before = _index(index, plan["expected_ref"])
        asked = f"{verb} asked for the {plan['index']} index"
        entries.append(_entry(
            2 * one.position - 1, one.recorded_at, actor_display(plan["actor_ref"], grant, key),
            asked, before, before, _COMMANDS[verb], [named(one.plan_ref)],
        ))  # fmt: skip
        if one.ended_at is None:
            continue
        after, evidence = before, [named(one.plan_ref)]
        if one.outcome is None or one.outcome_ref is None:
            said = f"{verb} ended without an outcome: job_{one.job_state}"
        else:
            failure = told(one.failure)
            said = f"{verb} {one.state}" + (f": {failure}" if failure else "")
            after = _index(index, one.outcome["generation_ref"] or plan["expected_ref"])
            evidence.append(named(one.outcome_ref))
        entries.append(_entry(
            2 * one.position, one.ended_at, WORKER, said, before, after, _COMMANDS[verb], evidence,
        ))  # fmt: skip
    return entries


def _index(index: str, generation: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if generation is None:
        return None
    return index_ref(index, VersionRef.from_json(generation)).wire()


def _entry(
    sequence: int, at: datetime, actor: str, said: str, before: Any, after: Any,
    operation_id: str, evidence: list[Ref],
) -> dict[str, Any]:  # fmt: skip
    return {
        "sequence": sequence, "at": wire_time(at), "actor_display": actor, "action": said,
        "before_ref": before, "after_ref": after, "operation_id": operation_id,
        "evidence_refs": [ref.wire() for ref in evidence], "outstanding_obligation_refs": [],
    }  # fmt: skip


def components(found: Generation) -> dict[str, dict[str, Any]]:
    """The D201 ``Component`` records of the generation, by ID."""
    return {str(c["component_id"]): dict(c) for c in found.components}


__all__ = [
    "ALWAYS",
    "COMPONENTS",
    "HISTORY",
    "INSPECT",
    "LIST",
    "REBUILD",
    "VALIDATE",
    "components",
    "document",
    "etag",
    "history",
    "index_ref",
    "named",
    "state",
    "told",
    "unbuilt",
]
