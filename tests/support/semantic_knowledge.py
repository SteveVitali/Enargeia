"""Shared builders of the source profile and knowledge package tests.

``FixtureEvidence`` is an ``EvidenceSource`` of synthetic evidence views (each with its
evidence items, lifecycle and whether its use is current); ``FixtureArtifacts`` a
``KnowledgeArtifacts`` store of synthetic authored E201 bodies keyed by their exact identity.
``FixtureReferences`` a ``ProfileReferences`` of the exact references each tenant may cite and
``FixtureUse`` an ``EntryUse`` (every entry permitted unless denied). ``knowledge_world``
composes them with a real ontology registry holding one active module (``permits``), the one
review-decision book with the profile kind's target registered, and the two registries; the
pinned profile's assurance policy and workload binding resolve for both tenants.
``profile_body`` starts from the pinned C202 ``SEAM-PROFILE-POS`` instance.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.codec import encode
from engine.ontology import (
    REVIEW_RUBRIC,
    OntologyRegistry,
    activation_target,
    decode_module_version,
    impact,
)
from engine.review_decisions import Locator, ReviewDecisionBook, ReviewRequest, ReviewTargets
from engine.semantic_knowledge import (
    C202_SCHEMA,
    DEFINITION_KIND,
    E201_SCHEMA,
    MANIFEST_KIND,
    PROFILE_SCHEMA_URI,
    REVIEW_PERMISSION,
    KnowledgePackages,
    KnowledgeRefusal,
    ProfileReviewTarget,
    ProfileState,
    SourceProfiles,
    claim_obligation,
)
from engine.workbench.capability_catalog import catalog
from engine.workbench.semantic_knowledge import COMMANDS, READS, SEMANTIC_KNOWLEDGE_PURPOSE

from .ontology import permits
from .paths import REPO_ROOT
from .source_catalog import CatalogProvider, grant

Doc = dict[str, Any]
REALM = "synthetic"
TENANT = "tenant-a"
OTHER = "tenant-b"
AUTHOR, REVIEWER = "principal-author", "principal-reviewer"
T0 = datetime(2026, 1, 1, tzinfo=UTC)
VIEW_KIND = "SemanticEvidenceView"


def artifact_ref(kind: str, identifier: str, version: str = "1", digest: str = "a" * 64) -> Doc:
    return {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": "1",
        "digest": digest,
    }


def e201(ref: Mapping[str, Any]) -> Doc:
    """The E201 ``Ref`` of a C202 ``ArtifactRef`` of an E201 authored kind."""
    return {
        "schema_uri": E201_SCHEMA,
        "kind": ref["kind"],
        "id": ref["id"],
        "version": ref["version"],
        "digest": ref["digest"],
    }


def unshared(value: Any) -> Any:
    """A copy sharing no container (the one validator refuses a container on two paths)."""
    return json.loads(json.dumps(value))


def evidence_item(locator: str, evidence_class: str = "publisher_documentation") -> Doc:
    return {
        "capture_ref": artifact_ref("Capture", "capture-1"),
        "representation_ref": artifact_ref("Representation", "representation-1"),
        "locator": locator,
        "coordinate_system": "metadata_field",
        "extraction_version": "fixture-1",
        "evidence_class": evidence_class,
        "uncertainties": [],
        "current_use_ref": artifact_ref("UseEvaluation", "use-1"),
    }


@dataclass
class FixtureEvidence:
    """Synthetic evidence views: ``(tenant, id)`` -> [document, lifecycle, current]."""

    views: dict[tuple[str, str], list[Any]] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)
    unavailable: bool = False

    def add(
        self,
        items: Sequence[Doc] = (),
        *,
        tenant: str = TENANT,
        lifecycle: str = "valid",
        identifier: str | None = None,
        scope: Mapping[str, Any] | None = None,
        workload_binding: Mapping[str, Any] | None = None,
    ) -> Doc:
        """A view of ``items``; its ``scope`` and ``workload_binding`` are the pinned profile's
        unless given (a profile is scoped within its view's, ADR-180 §4)."""
        identifier = identifier or f"view-{len(self.views) + 1}"
        digest = hashlib.sha256(encode([identifier, *map(json.dumps, items)])).hexdigest()
        ref = artifact_ref(VIEW_KIND, identifier, "1", digest)
        pinned = _seam_profile()
        self.views[(tenant, identifier)] = [
            {
                "artifact": ref,
                "scope": copy.deepcopy(dict(scope or pinned["scope"])),
                "evidence": list(items),
                "workload_binding": copy.deepcopy(
                    dict(workload_binding or pinned["workload_binding"])
                ),
            },
            lifecycle,
            True,
        ]
        return copy.deepcopy(ref)

    def set(self, ref: Mapping[str, Any], *, tenant: str = TENANT, **changes: Any) -> None:
        entry = self.views[(tenant, ref["id"])]
        if "lifecycle" in changes:
            entry[1] = changes["lifecycle"]
        if "current" in changes:
            entry[2] = changes["current"]

    def view(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> tuple[Mapping[str, Any], str] | None:
        self.asked.append(str(ref["id"]))
        if self.unavailable:
            raise KnowledgeRefusal("unavailable", "current_control_unknown")
        entry = self.views.get((tenant_id, str(ref["id"])))
        if entry is None or entry[0]["artifact"] != dict(ref):
            return None
        if not entry[2]:
            raise KnowledgeRefusal("forbidden", "use_not_current")
        return copy.deepcopy(entry[0]), entry[1]


@dataclass
class FixtureArtifacts:
    """Synthetic authored E201 artifacts keyed by ``(tenant, kind, id, version, digest)``."""

    bodies: dict[tuple[str, str, str, str, str], Doc] = field(default_factory=dict)

    def add(
        self,
        kind: str,
        body: Mapping[str, Any],
        *,
        tenant: str = TENANT,
        identifier: str | None = None,
    ) -> Doc:
        identifier = identifier or f"{kind.lower()}-{len(self.bodies) + 1}"
        digest = hashlib.sha256(encode(json.loads(json.dumps(body)))).hexdigest()
        ref = artifact_ref(kind, identifier, "1", digest)
        self.bodies[(tenant, kind, identifier, "1", digest)] = copy.deepcopy(dict(body))
        return ref

    def drop(self, ref: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        del self.bodies[(tenant, ref["kind"], ref["id"], ref["version"], ref["digest"])]

    def artifact(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> Mapping[str, Any] | None:
        key = (
            tenant_id,
            str(ref.get("kind")),
            str(ref.get("id")),
            str(ref.get("version")),
            str(ref.get("digest")),
        )
        found = self.bodies.get(key)
        return None if found is None else copy.deepcopy(found)


@dataclass
class FixtureReferences:
    """The exact references each tenant may cite: ``(tenant, member, canonical value)``."""

    known: set[tuple[str, str, str]] = field(default_factory=set)

    @staticmethod
    def _key(tenant: str, member: str, value: Mapping[str, Any]) -> tuple[str, str, str]:
        return tenant, member, json.dumps(value, sort_keys=True)

    def add(self, member: str, value: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.known.add(self._key(tenant, member, value))

    def drop(self, member: str, value: Mapping[str, Any], *, tenant: str = TENANT) -> None:
        self.known.discard(self._key(tenant, member, value))

    def resolves(self, realm: str, tenant_id: str, member: str, value: Mapping[str, Any]) -> bool:
        return self._key(tenant_id, member, value) in self.known


@dataclass
class FixtureUse:
    """Each entry's use: ``permit`` unless its use scope ID is denied (``id`` -> reason)."""

    denied: dict[str, str] = field(default_factory=dict)
    asked: list[str] = field(default_factory=list)
    unavailable: bool = False

    def use(self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime) -> str:
        self.asked.append(str(ref["id"]))
        if self.unavailable:
            raise KnowledgeRefusal("unavailable", "policy_service_unavailable")
        return self.denied.get(str(ref["id"]), "permit")


def definition(concept: str, text: str, *, jurisdictions: Sequence[str] = ()) -> Doc:
    return {
        "name": f"definition of {concept}",
        "version": "1",
        "expected_previous": None,
        "concept_id": concept,
        "definition": text,
        "identity_criteria": ["issuer and number"],
        "temporal_meaning": "valid from issue",
        "roles": ["subject"],
        "jurisdiction_scope": list(jurisdictions),
        "prohibited_inferences": [],
        "codebook_entries": [],
        "evidence_refs": [],
        "counterexample_refs": [],
    }


def manifest_entry(
    ref: Mapping[str, Any], concepts: Sequence[str], priority: int = 0, *, scope: str = "scope-1"
) -> Doc:
    return {
        "artifact_ref": e201(ref),
        "concept_ids": list(concepts),
        "roles": ["subject"],
        "use_scope_ref": {"schema_uri": E201_SCHEMA, "kind": "UseScope", "id": scope},
        "priority": priority,
    }


def manifest(
    entries: Sequence[Doc],
    *,
    method: str = "typed_concepts",
    max_entries: int = 50,
    max_bytes: int = 1_000_000,
) -> Doc:
    return {
        "name": "fixture manifest",
        "version": "1",
        "expected_previous": None,
        "entries": list(entries),
        "search_method": method,
        "embedding_model_ref": None,
        "max_entries": max_entries,
        "max_bytes": max_bytes,
        "include_contrary": True,
        "precedence_rule": "explicit_ontology_scope_not_retrieval_rank",
    }


def _seam_profile() -> Doc:
    document = json.loads(
        (REPO_ROOT / "docs/design/engine-phase2/C202-contracts.json").read_text(encoding="utf-8")
    )
    case = next(c for c in document["schema_instance_checks"] if c["id"] == "SEAM-PROFILE-POS")
    instance: Doc = case["instance"]
    return instance


def claim(
    claim_id: str,
    basis: str = "unresolved",
    dimension: str = "grain",
    *,
    support: Sequence[Doc] = (),
    contrary: Sequence[Doc] = (),
) -> Doc:
    base: Doc = copy.deepcopy(_seam_profile()["claims"][0])
    return base | {
        "claim_id": claim_id,
        "basis": basis,
        "dimension": dimension,
        "support": list(support),
        "contrary": list(contrary),
    }


def profile_body(view: Mapping[str, Any], **changes: Any) -> Doc:
    """The pinned SEAM-PROFILE-POS profile citing ``view`` (unresolved grain, needs_evidence);
    replaced ``claims`` drop the pinned required unresolved claim unless it is given."""
    body = copy.deepcopy(_seam_profile())
    body["packet_ref"] = copy.deepcopy(dict(view))
    if "claims" in changes:
        body["required_unresolved_claims"] = []
    return body | changes


def active_module(registry: OntologyRegistry, now: datetime) -> Doc:
    """Register, independently review and activate the ``permits`` module; its exact
    ``OntologyVersion`` as a C202 ``ArtifactRef``."""
    version = decode_module_version(permits())
    registry.create(REALM, version, "ontology-author", "ont-create", now)
    state = registry.module(REALM, version.module_id)
    assert state is not None
    impact_ref, _ = impact(state, state.head, "activate")
    registry.review(
        REALM,
        version.module_id,
        state.head.ref,
        "approve",
        "ontology-reviewer",
        (REVIEW_RUBRIC, impact_ref, (), ()),
        "ont-review",
        now,
    )
    state = registry.module(REALM, version.module_id)
    assert state is not None
    target = activation_target(state)
    approval = state.approval(target)
    readouts = () if approval is None else (approval.ref,)
    impact_ref, _ = impact(state, target, "activate")
    record = registry.activate(
        REALM,
        version.module_id,
        target.ref,
        "ontology-operator",
        (REVIEW_RUBRIC, impact_ref, readouts),
        "ont-activate",
        now,
    )
    ref = record.ref
    return artifact_ref("OntologyVersion", ref.id, str(ref.version), str(ref.digest))


@dataclass
class KnowledgeWorld:
    evidence: FixtureEvidence
    artifacts: FixtureArtifacts
    references: FixtureReferences
    use: FixtureUse
    ontology: OntologyRegistry
    module: Doc
    book: ReviewDecisionBook
    targets: ReviewTargets
    profiles: SourceProfiles
    packages: KnowledgePackages
    clock: datetime
    commands: int = 0
    tenant: str = TENANT  # the tenant ``package_body`` authors its artifacts in

    def tick(self) -> datetime:
        self.clock += timedelta(seconds=1)
        return self.clock

    def command(self) -> str:
        self.commands += 1
        return f"cmd-{self.commands}"

    def create_profile(
        self, body: Mapping[str, Any], *, tenant: str = TENANT, actor: str = AUTHOR
    ) -> ProfileState:
        return self.profiles.create(
            REALM,
            unshared(body),
            tenant_id=tenant,
            actor=actor,
            command_id=self.command(),
            now=self.tick(),
        )

    def propose(self, state: ProfileState, *, tenant: str = TENANT) -> ProfileState:
        return self.profiles.propose(
            REALM, state.profile_id, state.head.ref, tenant_id=tenant, actor=AUTHOR, now=self.tick()
        )

    def review(
        self,
        state: ProfileState,
        decision: str = "approve",
        *,
        reviewer: str = REVIEWER,
        readouts: Sequence[Mapping[str, Any]] | None = None,
        impact_ref: Mapping[str, Any] | None = None,
        remaining: Sequence[Locator] | None = None,
    ) -> Any:
        head = state.head
        body = head.document()
        rubric = body["assurance_policy_ref"]
        views = [body["packet_ref"]] if readouts is None else list(readouts)
        target = dict(head.ref) if impact_ref is None else dict(impact_ref)
        if remaining is None:  # an approval names every required unresolved claim it leaves
            claims = body["required_unresolved_claims"] if decision == "approve" else []
            remaining = [claim_obligation(head.ref, c) for c in claims]
        request = ReviewRequest(
            locator(PROFILE_SCHEMA_URI, head.ref),
            decision,
            locator(C202_SCHEMA, rubric),
            tuple(locator(C202_SCHEMA, v) for v in views),
            locator(PROFILE_SCHEMA_URI, target),
            tuple(remaining),
        )
        authority = artifact_ref("GrantAuthority", f"grant-{reviewer}")
        return self.book.record(
            self.targets,
            REALM,
            TENANT,
            request,
            reviewer_id=reviewer,
            permissions=frozenset({REVIEW_PERMISSION}),
            authority=authority,
            command_id=self.command(),
            now=self.tick(),
        )

    def package_body(self, **changes: Any) -> Doc:
        """A package over the active module: one definition, one counterexample, one rubric and
        a manifest listing the definition and the counterexample."""
        defined = self.artifacts.add(
            DEFINITION_KIND, definition("permits/permit", "A permit."), tenant=self.tenant
        )
        counter = self.artifacts.add(
            "CounterExample", {"text": "a permit application"}, tenant=self.tenant
        )
        rubric = self.artifacts.add("EvaluationRubric", {"text": "rubric"}, tenant=self.tenant)
        listed = self.artifacts.add(
            MANIFEST_KIND,
            manifest(
                [
                    manifest_entry(defined, ["permits/permit"]),
                    manifest_entry(counter, ["permits/permit"]),
                ]
            ),
            tenant=self.tenant,
        )
        body: Doc = {
            "artifact": artifact_ref("DomainKnowledgePackage", "client-proposed"),
            "ontology_refs": [copy.deepcopy(self.module)],
            "definition_refs": [defined],
            "source_overlay_refs": [],
            "rule_refs": [],
            "positive_example_refs": [],
            "counterexample_refs": [counter],
            "rubric_refs": [rubric],
            "prohibited_inferences": ["an application is not a permit"],
            "incompatibilities": [],
            "retrieval_manifest_ref": listed,
        }
        return body | changes


def locator(schema_uri: str, ref: Mapping[str, Any]) -> Locator:
    return Locator(
        schema_uri, str(ref["kind"]), str(ref["id"]), str(ref["version"]), str(ref["digest"])
    )


def admit_pinned_references(references: FixtureReferences, tenant: str) -> None:
    """Let ``tenant`` cite the pinned profile's assurance policy and workload binding."""
    pinned = _seam_profile()
    for member in ("assurance_policy_ref", "workload_binding"):
        references.add(member, pinned[member], tenant=tenant)


def knowledge_world(now: datetime | None = None) -> KnowledgeWorld:
    start = now or T0
    evidence, artifacts, ontology = FixtureEvidence(), FixtureArtifacts(), OntologyRegistry()
    references, use = FixtureReferences(), FixtureUse()
    for tenant in (TENANT, OTHER):
        admit_pinned_references(references, tenant)
    module = active_module(ontology, start)
    book = ReviewDecisionBook()
    profiles = SourceProfiles(
        evidence, book, references=references, clock=lambda: start + timedelta(days=1)
    )
    targets = ReviewTargets().with_target("SemanticMappingProfile", ProfileReviewTarget(profiles))
    packages = KnowledgePackages(artifacts, ontology, use)
    return KnowledgeWorld(
        evidence,
        artifacts,
        references,
        use,
        ontology,
        module,
        book,
        targets,
        profiles,
        packages,
        start,
    )


def knowledge_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the semantic knowledge purpose's own operations and permissions (any
    other purpose is the catalog provider's grant, the review purpose included)."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_KNOWLEDGE_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class KnowledgeProvider(CatalogProvider):
    """The fixture provider of the knowledge route tests: the catalog provider with the semantic
    knowledge purpose's own operations and permissions and the owner's item heads."""

    knowledge_owner: Any = None

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = knowledge_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)

    def target_head(self, operation_id: str, path_parameters: Any, scope: Any) -> Any:
        if self.knowledge_owner is None:
            return None
        return self.knowledge_owner.target_head(operation_id, path_parameters, scope)
