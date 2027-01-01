"""Accepted content in memory, as ``engine.content_inspection`` reads it, for the reader's tests,
its routes and the browser server. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.canonical_content import (
    ContentInspection,
    ContentLimits,
    PartitionInspection,
    Resolved,
    assemble,
    effect_key,
)
from engine.codec import VersionRef, encode
from engine.content_inspection import (
    AcceptedContent,
    Attached,
    Change,
    Node,
    Stored,
    Under,
)
from engine.semantic_eligibility import StoredControls

from .canonical_commits import FixtureUse, available_witness
from .canonical_content import d202_example, sealed
from .normalization import AT, Asked
from .release_holds import NO_HOLDS
from .semantic_eligibility import TENANT, FakeConnection
from .semantic_proposals import unshared

Doc = dict[str, Any]
# The schema examples of D202-fixtures.json that are an oracle: an inline content, and the same in
# partitions, in the order that their manifest pins them.
INLINE, PARTITIONED, PARTITIONS = 10, 11, (16, 15)
SCOPE: Final = "A"
LINEAGE: Final = d202_example(INLINE)["instance"]["dependency_manifest_ref"]
_PROFILE: Final = "logical-artifact/1"
_COUNTS: Final = ("assertions", "memberships", "relations", "closures", "publication_obligations",
                  "support_attachments")  # fmt: skip


def node_of(body: Mapping[str, Any]) -> Node:
    ref = body["artifact"]
    return ref["kind"], ref["id"], ref["version"]


def effect(name: str, **members: Any) -> Doc:
    """An assertion effect of the fixture, under a use of its own (``use-<name>``)."""
    body: Doc = d202_example(INLINE)["instance"]["assertion_effects"][0] | {"effect_id": name}
    body["current_policy_binding"]["f1_evaluation"]["id"] = f"use-{name}"
    return body | members


def use(name: str) -> Doc:
    body: Doc = effect(name)["current_policy_binding"]
    return body


def support(name: str, assertion: str) -> Doc:
    """An attachment of a later observation to ``assertion``, which another change accepted."""
    return sealed("SupportAttachment", name, {
        "contract_type": "SupportAttachment",
        "assertion_ref": {"kind": "AssertionVersion", "id": assertion, "version": "1",
                          "digest": "a" * 64},
        "observation_refs": [{"kind": "C201.NativeObservationV2", "id": f"observation-{name}"}],
        "dependency_manifest_ref": LINEAGE, "produced_at": "2026-11-12T12:17:00Z",
        "knowledge_commit": None,
    })  # fmt: skip


def plan(name: str, edge: Doc) -> Doc:
    """A supported relation plan whose effect is ``edge``, in D202's shape. What it relates is not
    judged here."""
    seen = {"kind": "C201.NativeObservationV2", "id": f"observation-{name}"}
    check = {"code": "key_equality", "verdict": "pass", "evidence_refs": [seen], "reason": "same"}
    return sealed("RelationPlan", name, unshared({
        "contract_type": "RelationPlan", "join_contract_ref": edge["activation_ref"],
        "predicate": edge["predicate"], "left": edge["subject"],
        "right": {"kind": "source_record", "id": f"record-{name}"},
        "valid_extent": edge["valid_extent"], "cardinality": "one_one", "evidence_refs": [seen],
        "checks": [check], "effect": edge, "decision": "supported", "identity_claim": False,
    }))  # fmt: skip


def content(
    kind: str,
    name: str,
    effects: Sequence[Doc] = (),
    attachments: Sequence[Doc] = (),
    **members: Any,
) -> Doc:
    """A sealed inline body: a manifest, or a partition with its ``partition_id``."""
    body = {k: v for k, v in d202_example(INLINE)["instance"].items() if k != "artifact"}
    own = {"contract_type": kind, "assertion_effects": list(effects),
           "support_attachments": list(attachments)}  # fmt: skip
    return sealed(kind, name, body | own | members)


def pinning(name: str, partitions: Sequence[Doc]) -> Doc:
    """The sealed manifest that pins ``partitions`` in order."""
    entries, total = [], dict.fromkeys(_COUNTS, 0)
    for ordinal, body in enumerate(partitions):
        held = {"assertions": len(body["assertion_effects"]),
                "relations": len(body["relation_plans"]),
                "support_attachments": len(body["support_attachments"])}  # fmt: skip
        keys = sorted(
            (effect_key(c, item)
             for c in ("assertion_effects", "relation_plans", "support_attachments")
             for item in body[c]),
            key=str.encode,
        )  # fmt: skip
        entries.append({
            "partition_ref": dict(body["artifact"]), "ordinal": ordinal,
            "first_effect_key": keys[0], "last_effect_key": keys[-1],
            "counts": dict.fromkeys(_COUNTS, 0) | held, "byte_count": len(encode(body)),
            "dependency_manifest_ref": body["dependency_manifest_ref"],
        })  # fmt: skip
        total = {k: n + entries[-1]["counts"][k] for k, n in total.items()}
    return sealed("ContentManifest", name, {
        "contract_type": "ContentManifest", "storage_form": "partitioned",
        "base_snapshot": d202_example(INLINE)["instance"]["base_snapshot"], "partitions": entries,
        "total_counts": total, "partition_count": len(entries), "dependency_manifest_ref": LINEAGE,
        "complete": True,
    })  # fmt: skip


@dataclass
class Contents(Asked):
    """``ContentRecords`` in memory. The change that the group ``g`` accepted has the use
    ``change-g`` in its scope."""

    changes: dict[tuple[str, str], Change] = field(default_factory=dict)
    artifacts: dict[Node, Stored] = field(default_factory=dict)
    groups: dict[Node, str] = field(default_factory=dict)
    limits: ContentLimits = field(default_factory=ContentLimits)

    def accept(
        self, group: str, manifest: Doc, *partitions: Doc, tenant: str = TENANT,
        attached_use: str | None = None,
    ) -> None:  # fmt: skip
        """Accept ``manifest`` with the ``partitions`` it pins. An attachment's assertion ``a`` has
        the use ``use-a``."""
        bodies = [manifest, *partitions]
        effects = [e for b in bodies for e in b.get("assertion_effects", ())]
        attachments = [a for b in bodies for a in b.get("support_attachments", ())]
        plans = [p for b in bodies for p in b.get("relation_plans", ())]
        for body in (*bodies, *attachments, *plans):
            self.keep(body)
            self.groups[node_of(body)] = group
        assertions = [
            Under(SCOPE, e["current_policy_binding"],
                  (("AssertionVersion", f"assertion-{e['effect_id']}", "1"),))
            for e in effects
        ]  # fmt: skip
        supported = [a["assertion_ref"]["id"] for a in attachments]
        beside = [Under(SCOPE, use(a), (("AssertionVersion", a, "1"),)) for a in supported]
        own = tuple(node_of(a) for a in attachments)
        under = (
            Under(SCOPE, _change_use(group), own),
            *assertions,
            *beside,
        )
        pairs = frozenset(
            Attached(a["artifact"]["id"], "1", a["assertion_ref"]["id"], "1") for a in attachments
        )
        sequence = 1 + len(self.changes)
        self.changes[tenant, group] = Change(
            group, AT, {SCOPE: sequence}, VersionRef("CommitGroupReceipt", f"receipt:{group}", "1",
                                                     "c" * 64),
            node_of(manifest), SCOPE, under,
            {node_of(body): (SCOPE, sequence) for body in (*bodies, *plans)},
            frozenset(e["effect_id"] for e in effects), pairs,
        )  # fmt: skip

    def alter(self, group: str, **members: Any) -> None:
        """The change that ``group`` accepted, as rows with other ``members`` would say it."""
        (key,) = (k for k in self.changes if k[1] == group)
        self.changes[key] = replace(self.changes[key], **members)

    def keep(self, body: Doc | None, node: Node | None = None, **changes: Any) -> None:
        """Keep ``body`` under its own reference, or ``node``'s as it is now."""
        if body is not None and node is None:
            ref = VersionRef.from_json(body["artifact"])
            self.artifacts[node_of(body)] = Stored(ref, _PROFILE, copy.deepcopy(body))
        elif node is not None:
            self.artifacts[node] = replace(self.artifacts[node], body=body, **changes)

    # --- what the reader asks -------------------------------------------------------------------

    def change(self, conn: Any, tenant_id: str, group_id: str) -> Any:
        return self.ask("change", lambda: self.changes.get((tenant_id, group_id)))

    def accepting(self, conn: Any, node: Node) -> Any:
        return self.ask("accepting", lambda: self.groups.get(node))

    def artifact(self, conn: Any, node: Node, scopes: Sequence[str]) -> Any:
        return self.ask("artifact", lambda: self.artifacts.get(node) if SCOPE in scopes else None)

    def inspected(self, conn: Any, tenant_id: str, manifest: VersionRef) -> Any:
        return self.ask("inspected", lambda: self._inspected(tenant_id, manifest))

    def _inspected(self, tenant_id: str, ref: VersionRef) -> ContentInspection:
        """What ``inspect_content`` answers over these bodies."""
        node = ref.kind, ref.id, ref.version
        change = self.changes[tenant_id, self.groups[node]]
        body: Any = self.artifacts[node].body
        sequence = change.members[SCOPE]

        def found(of: VersionRef) -> Resolved | None:
            held = self.artifacts.get((of.kind, of.id, of.version))
            return None if held is None or held.ref != of else Resolved(SCOPE, held.body)

        code, parts, counts = "verified", tuple[PartitionInspection, ...](), None
        try:
            union = assemble(body, found, self.limits)
            counts = union.counts
            parts = tuple(
                PartitionInspection(p.ref, p.scope_id, p.ordinal, p.partition_id,
                                    p.first_effect_key, p.last_effect_key, p.counts, p.byte_count,
                                    sequence)
                for p in union.partitions
            )  # fmt: skip
        except CommitRefusal as refusal:
            code = refusal.code
        return ContentInspection(ref, SCOPE, "accepted", change.group_id, sequence, True, code,
                                 body["storage_form"], counts, parts)  # fmt: skip


def _change_use(group: str) -> Doc:
    found = use(group)
    found["f1_evaluation"]["id"] = f"change-{group}"
    return found


@dataclass
class ContentWorld:
    """The reader over ``records``, with the fixture's use gate and control."""

    records: Contents = field(default_factory=Contents)
    use: FixtureUse = field(default_factory=FixtureUse)
    witness: Any = available_witness
    holds: Any = NO_HOLDS
    conn: Any = field(default_factory=FakeConnection)

    def reader(self) -> AcceptedContent:
        generations: Any = SimpleNamespace()
        controls = StoredControls(self.witness, generations)
        return AcceptedContent(self.records, self.use, controls, self.holds)

    def accept_example(self, tenant: str = TENANT) -> None:
        """The oracle's inline manifest, and its partitioned one with the two that it pins."""
        self.records.accept("inline", d202_example(INLINE)["instance"], tenant=tenant)
        parts = [d202_example(i)["instance"] for i in PARTITIONS]
        self.records.accept("parts", d202_example(PARTITIONED)["instance"], *parts, tenant=tenant)


__all__ = [
    "INLINE",
    "LINEAGE",
    "PARTITIONED",
    "PARTITIONS",
    "SCOPE",
    "ContentWorld",
    "Contents",
    "content",
    "effect",
    "node_of",
    "pinning",
    "plan",
    "support",
    "use",
]
