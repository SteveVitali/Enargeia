"""Support attachments of the journey's accepted status assertion, and the observations, native
bindings and change a database needs for them. Synthetic only.

Written as the installation owner, for owners whose writer these tests do not run: the native
observations and batches (as ``NativeWorld`` does) and the registration that attached each to the
permit's handle."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from engine.canonical_commits import ChangeProposal
from engine.canonical_content import ContentHandlers, effect_key
from engine.codec import VersionRef
from engine.reconciliation.attachment_rows import SupportRows
from engine.reconciliation.attachments import CATEGORY, SupportHandler, SupportReferences
from engine.semantic_acceptance import (
    AcceptedAssertion,
    AssertionIdentity,
    SemanticAcceptance,
    StoredAssertions,
    StoredHandles,
)
from engine.semantic_rules import freeze

from .canonical_commits import (
    D202_SCHEMA_ID,
    TENANT,
    CommitWorld,
    _staged,
    d201_example,
    decoded,
    gates,
    refingerprint,
    single_owner_proposal,
)
from .canonical_content import (
    content_validator,
    partition_of,
    partitioned_of,
    sealed,
    staged_manifest,
)
from .change_cases import Staging
from .native_handles import NativeWorld, journey
from .semantic_acceptance import PERMIT, UNTIL
from .semantic_eligibility import ACTIVATION, STATUS, AssertionWorld

Doc = dict[str, Any]
FIRST: Final = "native-v2-1"  # the observation the status assertion cites
PRODUCED: Final = "2026-11-12T12:17:00Z"
HANDLER: Final = VersionRef("ContentHandler", "support-attachments", "1", "d" * 64)
RESOLVER: Final = VersionRef("NativeResolver", "support-references", "1", "e" * 64)
BESIDE: Final = ("B", 2)  # the first change was one group over A and B: A:2 requires B:2 for ever


def accepted_status(change: Callable[[dict[str, Any]], None] = lambda _: None) -> AcceptedAssertion:
    """The status assertion as D201 states it once accepted, its proposal ``change``d."""
    envelope = d201_example(10)["instance"]
    change(envelope["proposal"])
    name = AssertionIdentity(envelope["assertion_id"], envelope["version"])
    cut = envelope["knowledge_commit"]
    return AcceptedAssertion(name, "expected-status", cut["scope_id"], cut["sequence"],
                             "native_only", freeze(envelope))  # fmt: skip


def observation(name: str, **changes: Any) -> Doc:
    """The permit row observed again, in a capture of its own."""
    body = journey("primary_native_observation")
    body |= {"id": name, "origin_observation_id": f"capture-{name}", "run_id": f"run-{name}"}
    return body | changes


def with_status(name: str, value: str) -> Doc:
    body = observation(name)
    body["fields"]["status"] |= {"native_value": value, "representation_value": value}
    return body


def record_observation(world: CommitWorld, body: Doc, record: str | None = PERMIT) -> None:
    """``body`` accepted in a batch of its own and, at A:2, attached to ``record``'s handle."""
    native, name = NativeWorld(world.conn), body["id"]
    batch = journey("primary_native_batch")
    batch |= {"id": f"batch-{name}", "observation_refs": [name],
              "publication_idempotency_key": f"native-intake:{name}"}  # fmt: skip
    native.observation(body, "A")
    native.native_batch(batch, "A")
    if record is not None:
        ref = world.stage_sealed("NativeHandleAttachment", f"bound-{name}", {"to": record})
        world.x(
            "INSERT INTO engine_p2.native_handle_attachment VALUES ('A', %s, %s, %s, %s, %s, %s,"
            " 2)",
            ref["kind"], ref["id"], ref["version"], record, name, batch["id"],
        )  # fmt: skip


def attachment(
    assertion: Mapping[str, Any], names: Sequence[str], lineage: Mapping[str, Any],
    name: str = "attachment-1", **changes: Any,
) -> Doc:  # fmt: skip
    body = {
        "contract_type": "SupportAttachment", "assertion_ref": dict(assertion),
        "observation_refs": [{"kind": "C201.NativeObservationV2", "id": n} for n in names],
        "dependency_manifest_ref": dict(lineage), "produced_at": PRODUCED,
        "knowledge_commit": None,
    }  # fmt: skip
    return sealed("SupportAttachment", name, body | changes)


def support_act(assertions: AssertionWorld, restatements: Any = None) -> SemanticAcceptance:
    """The one act with the attachments' handler, rows and reference owners installed."""
    handlers = ContentHandlers().with_handler(assertions.handler())
    validator = content_validator(
        handlers.with_handler(SupportHandler(HANDLER, restatements)),
        native_references=SupportReferences(RESOLVER, StoredHandles(RESOLVER)),
        record_references=StoredAssertions(),
    )
    return SemanticAcceptance(validator, gates(), (SupportRows(),))


def attach(
    conn: Any, assertions: AssertionWorld, assertion: AcceptedAssertion,
    *names: str, base: int = 2, name: str = "attach",
    items: Callable[[Doc], Sequence[Doc]] | None = None, lineage: Doc | None = None,
) -> ChangeProposal:  # fmt: skip
    """A change that owns scope A and attaches the observations ``names`` to ``assertion``.
    ``items`` makes its attachments of the lineage reference instead. ``lineage``: members of its
    lineage manifest that differ from the journey's."""

    def attached(lineage: Doc) -> Sequence[Doc]:
        return [attachment(assertion.ref.to_json(), names, lineage, f"attachment-{name}")]

    return later_change(conn, assertions, CATEGORY, items or attached, base, name, lineage)


def native_status(value: str) -> Doc:
    """The status assertion's value where the source says ``value`` instead."""
    body: Doc = copy.deepcopy(STATUS["value"])
    body["value"]["cell"] |= {"native_value": value, "representation_value": value}
    return body


def later_status(
    conn: Any, assertions: AssertionWorld, name: str, base: int = 2,
    **members: Any,
) -> ChangeProposal:  # fmt: skip
    """A change that owns scope A, with one more assertion about the permit's status, its effect
    ``effect-<name>``."""
    body = assertions.standing_assertion(STATUS, UNTIL) | {"effect_id": f"effect-{name}"} | members
    return later_change(conn, assertions, "assertion_effects", lambda _: [body], base, name)


def accept_later(conn: Any, assertions: AssertionWorld) -> None:
    """One more assertion, ``later`` 1, accepted alone in a group of its own (A:3)."""
    proposal = later_status(conn, assertions, "later", 2)
    support_act(assertions).commit(
        conn, proposal, {"effect-later": AssertionIdentity("later", "1")}, tenant_id=TENANT
    )


def _inline(world: Any, body: Doc, artifact_id: str) -> Doc:
    record = sealed("ContentManifest", artifact_id, body)
    world.stage(record, "A", D202_SCHEMA_ID)
    return record


def in_partitions(world: Any, body: Doc, artifact_id: str) -> Doc:
    """``body`` staged as one partition, ``<artifact_id>-<n>``, for each of its assertions."""
    effects = sorted(body["assertion_effects"], key=lambda e: str(e["effect_id"]))
    parts = [partition_of(body, e, str(n), f"{artifact_id}-{n}") for n, e in enumerate(effects)]
    record = partitioned_of(body, parts, artifact_id)
    for one in (*parts, record):
        world.stage(one, "A", D202_SCHEMA_ID)
    return record


def later_change(
    conn: Any, assertions: AssertionWorld, category: str,
    items: Callable[[Doc], Sequence[Doc]], base: int, name: str, lineage: Doc | None = None,
    staged: Callable[[Any, Doc, str], Doc] | None = None,
    beside: Mapping[str, Sequence[Doc]] | None = None,
) -> ChangeProposal:  # fmt: skip
    """A change that owns scope A and reads B, at A:``base`` and all it requires, that holds
    ``items`` of one content category, and what is ``beside`` them of others. ``conn`` may be a
    world that only stages. ``staged`` stages the manifest of the content otherwise than as one
    inline body."""
    world: Any = conn if isinstance(conn, Staging) else CommitWorld(conn)
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    vector = [{"scope_id": s, "sequence": n} for s, n in (("A", base), BESIDE)]
    body |= {"assertion_effects": [], "base_snapshot": vector}
    if lineage is not None:
        stated = dict(_staged()["lineage_manifest"][0]) | lineage
        body["dependency_manifest_ref"] = world.stage_sealed(
            "DependencyManifest", f"lineage-{name}", stated
        )
    held = {category: list(items(body["dependency_manifest_ref"])), **(beside or {})}
    body |= held
    record = (staged or _inline)(world, copy.deepcopy(body), f"content-{name}")
    keys = sorted(effect_key(of, item) for of, its in held.items() for item in its)
    allocation = {
        "form": "inline", "complete": True,
        "allocations": [{"effect_key": k, "owning_scope_id": "A"} for k in keys],
    }  # fmt: skip
    proposal = single_owner_proposal(world, [BESIDE[0]])
    effect = proposal["effect"]
    effect |= {
        "group_id": f"group-{name}", "effect_key": f"accept-{name}",
        "proposed_content_manifest": record["artifact"],
        "lineage_manifest": body["dependency_manifest_ref"],
        "allocation_manifest_ref": world.stage_sealed(
            "EffectAllocationManifest", f"allocation-{name}", allocation
        ),
        "activation_refs": [assertions.chain.ref(ACTIVATION)], "input_vector": vector,
    }  # fmt: skip
    for participant in proposal["attempt"]["participants"]:  # a reader judges them by its clock
        for binding in participant["current_policy_bindings"]:
            evaluation = binding["f1_evaluation"]
            evaluation["valid_until"] = evaluation["request_scope"]["valid_until"] = UNTIL
    head = effect["expected_heads"][0]
    head["version"], head["revision"] = world.head("A")
    world.conn.commit()
    return decoded(refingerprint(proposal))
