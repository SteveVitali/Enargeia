"""Content-subtype test support: the pinned D202 schema examples, an independent schema oracle,
fixture category handlers and partitioned-content builders over the D201 two-scope world.

The handlers are fixture stand-ins for the semantic owners (SEM04E assertion eligibility, the
resolution owners): ``RuleOwners`` registers each assertion effect's owner by its predicate, as
the D201 two-scope trace's ``scope_ownership_rule``; ``RegisteredOwners`` answers a fixed owner
per key (the retained registry of the D202 two-scope closure). They judge no meaning: everything
here is synthetic fixture state, never source, runtime, human or production evidence.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Any

from engine.canonical_commits import CommitRefusal, HeadChange
from engine.canonical_content import (
    ContentContext,
    ContentHandlers,
    ContentItem,
    ContentValidator,
    Judgement,
    Resolved,
    install_validator,
)
from engine.codec import VersionRef, encode, load_pinned_views, owner_digest
from engine.schemas import D201, D202, SchemaValidator, Selection, schema_registry

from .canonical_commits import (
    D202_FIXTURES,
    D202_FIXTURES_SHA256,
    D202_SCHEMA_ID,
    CommitWorld,
    accepted_proposal,
    d201_registry,
    refingerprint,
    two_scope_trace,
    validator_ref,
)
from .paths import REPO_ROOT

NOT_REGISTERED = (
    (D201, "EffectAllocationManifest"),
    (D201, "EffectAllocation"),
    (D201, "AllocationPartition"),
    (D202, "PartitionContent"),
)


@cache
def _d202() -> Any:
    return load_pinned_views(
        (REPO_ROOT / D202_FIXTURES).read_bytes(), D202_FIXTURES_SHA256, D202_FIXTURES
    ).plain


def d202_example(index: int) -> dict[str, Any]:
    """A deep copy of ``D202-fixtures.json#/schema_examples/<index>``."""
    return copy.deepcopy(_d202()["schema_examples"][index])


def d202_oracle_rules() -> list[str]:
    return list(_d202()["oracle_rules"])


@cache
def oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the original definitions the
    production registry does not hold: an independent check, never a production validator."""
    selections = [Selection(document, f"/$defs/{name}") for document, name in NOT_REGISTERED]
    return SchemaValidator(schema_registry().extend("CANONICAL-CONTENT-TEST-ORACLE", selections))


def oracle_valid(instance: Any, document: Any, definition: str) -> bool:
    return (
        oracle()
        .validate(
            instance,
            document.uri,
            f"/$defs/{definition}",
            version=document.version,
            digest=document.sha256,
        )
        .valid
    )


def sealed(kind: str, artifact_id: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """``body`` as a sealed logical artifact (its digest by the one codec)."""
    record = copy.deepcopy(dict(body))
    record["artifact"] = {"kind": kind, "id": artifact_id, "version": "1", "digest": "0" * 64}
    record["artifact"]["digest"] = owner_digest("logical-artifact/1", record).hex
    return record


def resolving(*bodies: Mapping[str, Any], scope: str = "A") -> Any:
    """A union ``Resolve`` over exactly ``bodies`` (by their exact artifact reference)."""
    held = {VersionRef.from_json(b["artifact"]): b for b in bodies}

    def found(ref: VersionRef) -> Resolved | None:
        body = held.get(ref)
        return None if body is None else Resolved(scope, copy.deepcopy(dict(body)))

    return found


@dataclass
class RuleOwners:
    """The fixture assertion handler: each effect's owner by its predicate id (``rule``)."""

    rule: Mapping[str, str]
    category: str = "assertion_effects"
    handler: VersionRef = field(
        default_factory=lambda: VersionRef("ContentHandler", "fixture-assertions", "1", "a" * 64)
    )
    refusal: CommitRefusal | None = None
    heads: tuple[HeadChange, ...] = ()
    seen: list[tuple[str, ...]] = field(default_factory=list)

    def judge(
        self, conn: Any, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        self.seen.append(tuple(i.key for i in items))
        if self.refusal is not None:
            raise self.refusal
        owners = {i.key: self.rule[str(i.body["predicate"]["id"])] for i in items}
        return Judgement(owners, self.heads)


@dataclass
class RegisteredOwners:
    """A fixture handler answering a fixed registered owner per key."""

    category: str
    owners: Mapping[str, str]
    handler: VersionRef = field(
        default_factory=lambda: VersionRef("ContentHandler", "fixture-registry", "1", "b" * 64)
    )

    def judge(
        self, conn: Any, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        return Judgement({i.key: self.owners[i.key] for i in items})


def trace_rule() -> dict[str, str]:
    return dict(two_scope_trace()["scope_ownership_rule"])


def assertion_handlers(rule: Mapping[str, str] | None = None) -> ContentHandlers:
    return ContentHandlers().with_handler(RuleOwners(rule or trace_rule()))


def content_validator(handlers: ContentHandlers | None = None, **options: Any) -> ContentValidator:
    return ContentValidator(
        validator_ref(), assertion_handlers() if handlers is None else handlers, **options
    )


def content_validators(validator: ContentValidator | None = None) -> Any:
    from engine.canonical_commits import SubtypeValidators

    return install_validator(SubtypeValidators(), validator or content_validator())


def staged_manifest(world: CommitWorld) -> dict[str, Any]:
    """The two-scope proposal's staged content manifest body."""
    body = world.value(
        "SELECT body FROM engine_p2.artifact_version WHERE kind = 'ContentManifest'"
        " AND artifact_id = 'dcore-two-scope-content'"
    )
    return copy.deepcopy(dict(body))


def with_manifest(ref: Mapping[str, Any]) -> dict[str, Any]:
    """The accepted proposal naming another content manifest, refingerprinted."""
    body = accepted_proposal()
    body["effect"]["proposed_content_manifest"] = dict(ref)
    return refingerprint(body)


def partition_of(
    manifest: Mapping[str, Any], effect: Mapping[str, Any], partition_id: str, artifact_id: str
) -> dict[str, Any]:
    """A sealed ``PartitionContent`` holding exactly ``effect``, sharing ``manifest``'s context."""
    body = {
        "contract_type": "PartitionContent",
        "artifact": {},
        "base_snapshot": copy.deepcopy(manifest["base_snapshot"]),
        "assertion_effects": [copy.deepcopy(dict(effect))],
        "membership_plans": [],
        "relation_plans": [],
        "closure_refs": [],
        "publication_reset_obligations": [],
        "dependency_manifest_ref": copy.deepcopy(manifest["dependency_manifest_ref"]),
        "complete": True,
        "support_attachments": [],
        "storage_form": "inline",
        "partition_id": partition_id,
    }
    return sealed("PartitionContent", artifact_id, body)


def counts(assertions: int) -> dict[str, int]:
    return {
        "assertions": assertions, "memberships": 0, "relations": 0, "closures": 0,
        "publication_obligations": 0, "support_attachments": 0,
    }  # fmt: skip


def partitioned_of(
    inline: Mapping[str, Any], partitions: list[dict[str, Any]], artifact_id: str
) -> dict[str, Any]:
    """A sealed partitioned ``ContentManifest`` pinning ``partitions`` in order."""
    entries = []
    for ordinal, partition in enumerate(partitions):
        key = encode(["assertion_effects", partition["assertion_effects"][0]["effect_id"]])
        entries.append(
            {
                "partition_ref": dict(partition["artifact"]),
                "ordinal": ordinal,
                "first_effect_key": key.decode("utf-8"),
                "last_effect_key": key.decode("utf-8"),
                "counts": counts(1),
                "byte_count": len(encode(partition)),
                "dependency_manifest_ref": copy.deepcopy(inline["dependency_manifest_ref"]),
            }
        )
    body = {
        "contract_type": "ContentManifest",
        "artifact": {},
        "storage_form": "partitioned",
        "base_snapshot": copy.deepcopy(inline["base_snapshot"]),
        "partitions": entries,
        "total_counts": counts(len(partitions)),
        "partition_count": len(partitions),
        "dependency_manifest_ref": copy.deepcopy(inline["dependency_manifest_ref"]),
        "complete": True,
    }
    return sealed("ContentManifest", artifact_id, body)


def two_partitions(world: CommitWorld) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The two-scope content as two partitions in key order (``expected-scoped-relation`` first,
    staged in B, its owner; ``expected-status`` in A) and their partitioned manifest (staged in
    A): the same exact effects as the inline manifest."""
    inline = staged_manifest(world)
    by_id = {e["effect_id"]: e for e in inline["assertion_effects"]}
    parts = [
        partition_of(inline, by_id["expected-scoped-relation"], "p-relation", "partition-rel"),
        partition_of(inline, by_id["expected-status"], "p-status", "partition-status"),
    ]
    world.stage(parts[0], "B", D202_SCHEMA_ID)
    world.stage(parts[1], "A", D202_SCHEMA_ID)
    manifest = partitioned_of(inline, parts, "dcore-two-scope-partitioned")
    world.stage(manifest, "A", D202_SCHEMA_ID)
    return manifest, parts


def allocation_ab() -> dict[str, Any]:
    return d201_registry(2)
