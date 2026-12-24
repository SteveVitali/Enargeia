"""Domain knowledge packages: immutable C202 ``DomainKnowledgePackage`` versions, their
lifecycle and bounded retrieval (AC2).

``KnowledgePackages`` records a tenant's packages in process (D-SEM01B-1). A package is a
manifest of separate exact versions, never one "knowledge" version: before a version is
recorded every ``ontology_refs`` entry must be an exact ontology module version the one ontology
registry serves now, and every other cited ref (definitions, source overlays, rules, examples,
counterexamples, rubrics, the retrieval manifest) an exact authored artifact of the tenant
(``KnowledgeArtifacts``) of the declared kind; definitions and overlays are closed E201
``KnowledgeDefinition``s and the manifest a closed ``RetrievalManifest`` whose every entry names
a member of this package. Two domain definitions of one concept that differ are a conflict
(409 ``definition_conflict``: a declared refinement or module change is needed); a source
overlay of a defined concept must state its jurisdiction scope (``overlay_unscoped``).

Lifecycle: ``draft`` -> ``proposed`` (the declared ``propose`` transition), and ``retire`` from
either, with at least one operator-entered disposition basis (``disposition_missing``):
retirement stops new use (no revision, transition or retrieval) while every recorded version,
retrieval and history stays readable. ``retrieve`` re-reads the exact manifest and bodies and
records a ``RetrievalTrace`` (``engine.semantic_knowledge.retrieval``).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.ontology import ContractRef

from .documents import (
    Definition,
    Manifest,
    decode_definition,
    decode_manifest,
    decode_package,
    freeze,
    plain,
    same_ref,
    scoped_id,
    seal,
)
from .records import Event, KnowledgeArtifacts, KnowledgeRefusal, OntologyVersions
from .retrieval import RetrievalTrace, retrieve_entries
from .vocabulary import (
    DEFINITION_KIND,
    DEFINITION_MEMBERS,
    E201_SCHEMA,
    MANIFEST_KIND,
    ONTOLOGY_KIND,
    PACKAGE_KIND,
    PRECEDENCE,
)

TYPE_KIND = "OntologyType"
_CITED = tuple(name for name, _ in PRECEDENCE)


@dataclass(frozen=True, slots=True)
class PackageVersion:
    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)

    @property
    def version(self) -> str:
        return str(self.ref["version"])

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class PackageState:
    package_id: str
    tenant_id: str
    versions: tuple[PackageVersion, ...]
    lifecycle: str
    retirement_basis: tuple[Mapping[str, Any], ...] = field(repr=False)
    retrievals: tuple[RetrievalTrace, ...] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False)

    @property
    def head(self) -> PackageVersion:
        return self.versions[-1]

    def version(self, version: str) -> PackageVersion | None:
        return next((v for v in self.versions if v.version == version), None)


@dataclass
class _Package:
    versions: list[PackageVersion]
    lifecycle: str = "draft"
    basis: tuple[Mapping[str, Any], ...] = ()
    retrievals: list[RetrievalTrace] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)

    def event(
        self,
        at: datetime,
        actor: str,
        action: str,
        before: Any,
        after: Any,
        evidence: Sequence[Mapping[str, Any]] = (),
    ) -> None:
        self.events.append(
            Event(
                len(self.events) + 1,
                at,
                actor,
                action,
                before,
                after,
                tuple(freeze(e) for e in evidence),
            )
        )


def _ontology(ref: Mapping[str, Any]) -> ContractRef:
    return ContractRef(E201_SCHEMA, ONTOLOGY_KIND, ref["id"], ref["version"], ref["digest"])


class KnowledgePackages:
    """The in-process registry of a tenant's domain knowledge packages (module docstring)."""

    def __init__(self, artifacts: KnowledgeArtifacts, ontology: OntologyVersions) -> None:
        self.artifacts = artifacts
        self.ontology = ontology
        self._lock = threading.Lock()
        self._packages: dict[tuple[str, str, str], _Package] = {}

    # --- reads ----------------------------------------------------------------------------

    def package(self, realm: str, package_id: str, *, tenant_id: str) -> PackageState | None:
        with self._lock:
            entry = self._packages.get((realm, tenant_id, package_id))
            if entry is None:
                return None
            return PackageState(
                package_id,
                tenant_id,
                tuple(entry.versions),
                entry.lifecycle,
                entry.basis,
                tuple(entry.retrievals),
                tuple(entry.events),
            )

    def packages(self, realm: str, *, tenant_id: str) -> tuple[PackageState, ...]:
        with self._lock:
            keys = sorted(k[2] for k in self._packages if k[:2] == (realm, tenant_id))
        found = (self.package(realm, k, tenant_id=tenant_id) for k in keys)
        return tuple(s for s in found if s is not None)

    def retrieval(self, realm: str, trace_id: str, *, tenant_id: str) -> RetrievalTrace | None:
        for state in self.packages(realm, tenant_id=tenant_id):
            for trace in state.retrievals:
                if trace.trace_id == trace_id:
                    return trace
        return None

    # --- checks ---------------------------------------------------------------------------

    def _artifact(
        self,
        realm: str,
        tenant_id: str,
        ref: Mapping[str, Any],
        pointer: str,
        kind: str | None = None,
    ) -> Mapping[str, Any]:
        if kind is not None and ref["kind"] != kind:
            raise KnowledgeRefusal("invalid", "artifact_ref_wrong_kind", pointer)
        body = self.artifacts.artifact(realm, tenant_id, ref)
        if body is None:
            raise KnowledgeRefusal("invalid", "artifact_unresolved", pointer)
        return body

    def _manifest(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> Manifest:
        raw = self._artifact(
            realm,
            tenant_id,
            body["retrieval_manifest_ref"],
            "/retrieval_manifest_ref",
            MANIFEST_KIND,
        )
        try:
            return decode_manifest(plain(raw))
        except KnowledgeRefusal as refusal:
            raise KnowledgeRefusal("invalid", refusal.code, "/retrieval_manifest_ref") from None

    def _check(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        for i, ref in enumerate(body["ontology_refs"]):
            here = f"/ontology_refs/{i}"
            if ref["kind"] != ONTOLOGY_KIND:
                raise KnowledgeRefusal("invalid", "ontology_ref_wrong_kind", here)
            if self.ontology.resolve(realm, _ontology(ref)) is None:
                raise KnowledgeRefusal("invalid", "ontology_version_unresolved", here)
            if not self.ontology.is_served(realm, _ontology(ref)):
                raise KnowledgeRefusal("invalid", "ontology_version_not_current", here)
        definitions: dict[str, list[tuple[str, Definition, str]]] = {}
        for name in _CITED:
            for i, ref in enumerate(body[name]):
                here = f"/{name}/{i}"
                kind = DEFINITION_KIND if name in DEFINITION_MEMBERS else None
                raw = self._artifact(realm, tenant_id, ref, here, kind)
                if kind is not None:
                    try:
                        found = decode_definition(plain(raw))
                    except KnowledgeRefusal as refusal:
                        raise KnowledgeRefusal("invalid", refusal.code, here) from None
                    definitions.setdefault(found.concept_id, []).append((name, found, here))
        for entries in definitions.values():
            domain = [(d, here) for name, d, here in entries if name == "definition_refs"]
            if len({d.definition for d, _ in domain}) > 1:
                raise KnowledgeRefusal("conflict", "definition_conflict", domain[-1][1])
            for name, found, here in entries:
                if name == "source_overlay_refs" and domain and not found.jurisdiction_scope:
                    raise KnowledgeRefusal("invalid", "overlay_unscoped", here)
        manifest = self._manifest(realm, tenant_id, body)
        for i, entry in enumerate(manifest.entries):
            if self._declared(body, entry.artifact_ref) is None:
                raise KnowledgeRefusal(
                    "invalid",
                    "retrieval_entry_outside_package",
                    f"/retrieval_manifest_ref/entries/{i}",
                )

    @staticmethod
    def _declared(body: Mapping[str, Any], ref: Mapping[str, Any]) -> str | None:
        """The precedence name of the package member that declares ``ref`` (``None``: none)."""
        if "version" not in ref or "digest" not in ref:
            return None
        for name, precedence in PRECEDENCE:
            if any(same_ref(item, ref) for item in body[name]):
                return precedence
        return None

    # --- acts -----------------------------------------------------------------------------

    def create(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str, now: datetime
    ) -> PackageState:
        """Record a new package's first version (``sem_c03_4``)."""
        body = decode_package(raw)
        self._check(realm, tenant_id, body)
        package_id = scoped_id("package", realm, tenant_id, command_id)
        sealed = seal(body, package_id, "1", PACKAGE_KIND)
        version = PackageVersion(freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed))
        with self._lock:
            key = (realm, tenant_id, package_id)
            if key in self._packages:
                raise KnowledgeRefusal("conflict", "identifier_exhausted")
            entry = _Package([version])
            entry.event(now, actor, "created", None, version.ref)
            self._packages[key] = entry
        return self._require(realm, tenant_id, package_id)

    def revise(
        self,
        realm: str,
        package_id: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> PackageState:
        """Record a new immutable version of a package that is not retired (``sem_c03_5``)."""
        body = decode_package(raw)
        current = self._require(realm, tenant_id, package_id)
        if current.lifecycle == "retired":
            raise KnowledgeRefusal("conflict", "package_retired")
        self._check(realm, tenant_id, body)
        with self._lock:
            entry = self._packages[(realm, tenant_id, package_id)]
            if entry.versions[-1].ref != current.head.ref or entry.lifecycle == "retired":
                raise KnowledgeRefusal("conflict", "package_head_changed")
            sealed = seal(body, package_id, str(len(entry.versions) + 1), PACKAGE_KIND)
            version = PackageVersion(
                freeze(sealed["artifact"]), actor, command_id, now, freeze(sealed)
            )
            before = entry.versions[-1].ref
            entry.versions.append(version)
            entry.lifecycle = "draft"
            entry.event(now, actor, "revised", before, version.ref)
        return self._require(realm, tenant_id, package_id)

    def _target(self, current: PackageState, target: Mapping[str, Any]) -> None:
        if not same_ref(target, current.head.ref):
            older = any(same_ref(target, v.ref) for v in current.versions)
            raise KnowledgeRefusal(
                "conflict" if older else "invalid",
                "package_head_changed" if older else "target_differs",
            )
        if current.lifecycle == "retired":
            raise KnowledgeRefusal("conflict", "package_retired")

    def propose(
        self,
        realm: str,
        package_id: str,
        target: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        now: datetime,
    ) -> PackageState:
        """The declared transition ``draft`` -> ``proposed`` of exactly the head (``sem_c03_6``);
        its cited versions must still resolve and be current."""
        current = self._require(realm, tenant_id, package_id)
        self._target(current, target)
        if current.lifecycle != "draft":
            raise KnowledgeRefusal("conflict", "transition_not_declared")
        self._check(realm, tenant_id, current.head.document())
        return self._transition(realm, tenant_id, package_id, current, "proposed", actor, now, ())

    def retire(
        self,
        realm: str,
        package_id: str,
        target: Mapping[str, Any],
        basis: Sequence[Mapping[str, Any]],
        *,
        tenant_id: str,
        actor: str,
        now: datetime,
    ) -> PackageState:
        """Stop new use of the package (``sem_c03_7``): ``basis`` is the operator-entered
        disposition (at least one ref); recorded versions and retrievals stay readable."""
        current = self._require(realm, tenant_id, package_id)
        self._target(current, target)
        if not basis:
            raise KnowledgeRefusal("invalid", "disposition_missing", "/input/basis_refs")
        return self._transition(realm, tenant_id, package_id, current, "retired", actor, now, basis)

    def _transition(
        self,
        realm: str,
        tenant_id: str,
        package_id: str,
        current: PackageState,
        to: str,
        actor: str,
        now: datetime,
        basis: Sequence[Mapping[str, Any]],
    ) -> PackageState:
        with self._lock:
            entry = self._packages[(realm, tenant_id, package_id)]
            if entry.versions[-1].ref != current.head.ref or entry.lifecycle != current.lifecycle:
                raise KnowledgeRefusal("conflict", "package_head_changed")
            entry.lifecycle = to
            if to == "retired":
                entry.basis = tuple(freeze(b) for b in basis)
            entry.event(now, actor, to, current.head.ref, current.head.ref, basis)
        return self._require(realm, tenant_id, package_id)

    def retrieve(
        self,
        realm: str,
        package_id: str,
        target: Mapping[str, Any],
        concepts: Sequence[str],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> RetrievalTrace:
        """One bounded retrieval of ``concepts`` (typed ``module/type`` concept IDs) over the
        exact head's manifest (``sem_c03_8``); the trace is recorded with the package."""
        current = self._require(realm, tenant_id, package_id)
        self._target(current, target)
        if not concepts:
            raise KnowledgeRefusal("invalid", "retrieval_query_missing", "/input/basis_refs")
        body = current.head.document()
        try:
            manifest = self._manifest(realm, tenant_id, body)
        except KnowledgeRefusal as refusal:
            raise KnowledgeRefusal("unavailable", refusal.code) from None
        declared = [self._declared(body, e.artifact_ref) for e in manifest.entries]
        bodies = []
        for item in manifest.entries:
            found = self.artifacts.artifact(realm, tenant_id, item.artifact_ref)
            if found is None:
                raise KnowledgeRefusal("unavailable", "artifact_unavailable")
            bodies.append(plain(found))
        modules = {r["id"] for r in body["ontology_refs"]}
        in_scope = [c.split("/", 1)[0] in modules and c.count("/") == 1 for c in concepts]
        trace = retrieve_entries(
            scoped_id("retrieval", realm, tenant_id, command_id),
            current.head.ref,
            body["retrieval_manifest_ref"],
            body["ontology_refs"],
            manifest,
            declared,
            bodies,
            concepts,
            in_scope,
        )
        with self._lock:
            entry = self._packages[(realm, tenant_id, package_id)]
            if entry.versions[-1].ref != current.head.ref or entry.lifecycle == "retired":
                raise KnowledgeRefusal("conflict", "package_head_changed")
            if any(t.trace_id == trace.trace_id for t in entry.retrievals):
                raise KnowledgeRefusal("conflict", "identifier_exhausted")
            entry.retrievals.append(trace)
            entry.event(
                now,
                actor,
                f"retrieved:{trace.trace_id}",
                current.head.ref,
                current.head.ref,
                [h.artifact_ref for h in trace.hits],
            )
        return trace

    def _require(self, realm: str, tenant_id: str, package_id: str) -> PackageState:
        state = self.package(realm, package_id, tenant_id=tenant_id)
        if state is None:
            raise KnowledgeRefusal("absent", "package_absent")
        return state
