"""Lineage manifests: the computation actually performed, its completeness and its bounded impact.

A ``LineageManifest`` records one output version, its actual value *and* control inputs
(selection, join, membership, inference, feature, label, model and contrary evidence count, F6
§2), the resources, field policies and decisions they rest on, its tenant scope and whether it is
complete. ``manifest_problems`` states the invariants the schema cannot: a native root names its
admitted resources, field policies and governing decisions and has no parent; a tenant-private
root names its tenant; a derived manifest names a parent manifest for every input; an accepted
manifest is complete; nothing depends on itself.

``LineageBook`` keeps accepted manifests immutably (one body per exact ref). ``completeness``
walks every parent path: a missing parent, a cycle, a staged/restricted/unavailable or declared
incomplete ancestor, or a private parent of another tenant withholds the output (F6: missing
material lineage withholds; a staged manifest cannot authorize). ``impact`` is the bounded
traversal of the lineage graph from given roots; any bound reached, or an unknown root, makes it
incomplete, never a claim of zero affected outputs. With ``visible`` it runs over one caller's
view: a manifest the view hides is absent (never a root, never expanded, no edge and no omission),
so a hidden manifest cannot be told from one that does not exist (ADR-133 §4). A book may be
given an ``admit`` check that is asked about every manifest not yet recorded (the F6 authority
refuses a new manifest that claims an erased, withdrawn or superseded output again, ADR-134 §1).
In-process store (a durable F6 store is owed).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from threading import Lock
from typing import Any, Final

from engine.use_policy import RecordVersion

from .records import (
    LINEAGE_MANIFEST,
    ArtifactKey,
    RecordRejected,
    accepted,
    artifact_key,
    version_of,
)

ROOT_ORIGINS: Final = ("source_native", "tenant_private", "service_metadata")
DIRECTIONS: Final = ("inbound", "outbound", "both")


def manifest_problems(record: Mapping[str, Any]) -> list[str]:
    """The F6 semantic invariants of one ``LineageManifest`` (empty: none violated)."""
    problems = []
    origin = record["origin"]
    own = version_of(record["ref"])
    parents = [i["parent_lineage_ref"] for i in record["inputs"]]
    if origin == "derived":
        if not record["inputs"]:
            problems.append("derived_needs_inputs")
        if any(p is None for p in parents):
            problems.append("derived_input_needs_parent_manifest")
    elif any(p is not None for p in parents):
        problems.append("root_input_has_no_parent_manifest")
    if origin == "source_native":
        for name in ("source_resource_refs", "field_policy_refs", "governing_decision_refs"):
            if not record[name]:
                problems.append(f"source_native_needs_{name}")
    if origin == "tenant_private" and record["tenant_id"] is None:
        problems.append("tenant_private_needs_tenant")
    if record["state"] == "accepted" and record["lineage_complete"] is not True:
        problems.append("accepted_manifest_must_be_complete")
    if any(p is not None and version_of(p) == own for p in parents):
        problems.append("manifest_depends_on_itself")
    output = artifact_key(record["output"])
    if any(artifact_key(i["artifact"]) == output for i in record["inputs"]):
        problems.append("output_is_its_own_input")
    return problems


@dataclass(frozen=True, slots=True)
class Manifest:
    """One accepted ``LineageManifest`` (read-only record)."""

    record: Mapping[str, Any]

    @property
    def ref(self) -> RecordVersion:
        return version_of(self.record["ref"])

    @property
    def tenant_id(self) -> str | None:
        tenant = self.record["tenant_id"]
        return None if tenant is None else str(tenant)

    @property
    def parents(self) -> tuple[RecordVersion, ...]:
        return tuple(
            version_of(i["parent_lineage_ref"])
            for i in self.record["inputs"]
            if i["parent_lineage_ref"] is not None
        )

    @property
    def output(self) -> ArtifactKey:
        return artifact_key(self.record["output"])

    @property
    def artifacts(self) -> frozenset[ArtifactKey]:
        """The output and every input this manifest names."""
        inputs = (artifact_key(i["artifact"]) for i in self.record["inputs"])
        return frozenset((artifact_key(self.record["output"]), *inputs))

    @property
    def resources(self) -> frozenset[RecordVersion]:
        return frozenset(version_of(r) for r in self.record["source_resource_refs"])

    @property
    def retention_ref(self) -> RecordVersion:
        return version_of(self.record["retention_disposition_ref"])


@dataclass(frozen=True, slots=True)
class Completeness:
    """Whether every parent path of a manifest reaches admitted roots, and what it closes over."""

    complete: bool
    reasons: tuple[str, ...]
    closure: tuple[Manifest, ...]

    @property
    def artifacts(self) -> frozenset[ArtifactKey]:
        return frozenset(a for m in self.closure for a in m.artifacts)

    @property
    def resources(self) -> frozenset[RecordVersion]:
        return frozenset(r for m in self.closure for r in m.resources)


@dataclass(frozen=True, slots=True)
class Impact:
    """A bounded lineage traversal: the manifests reached, the edges and what was not covered."""

    nodes: tuple[RecordVersion, ...]
    edges: tuple[tuple[RecordVersion, RecordVersion], ...]
    artifacts: frozenset[ArtifactKey]
    omissions: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return not self.omissions


class LineageBook:
    """The accepted lineage manifests, by exact ref (module docstring)."""

    def __init__(self, admit: Callable[[Manifest], str | None] | None = None) -> None:
        self._admit: Final = admit
        self._lock = Lock()
        self._manifests: dict[RecordVersion, Manifest] = {}
        self._children: dict[RecordVersion, set[RecordVersion]] = {}
        self._by_artifact: dict[ArtifactKey, set[RecordVersion]] = {}

    def record(self, raw: object) -> Manifest:
        """Accept one manifest; the same ref with another body is refused (immutable), and a new
        manifest the book's ``admit`` check refuses is not recorded."""
        manifest = Manifest(accepted(LINEAGE_MANIFEST, raw, manifest_problems))
        with self._lock:
            known = self._manifests.get(manifest.ref)
        if known is None and self._admit is not None:
            # Asked outside the lock: the check reads this book.
            refusal = self._admit(manifest)
            if refusal is not None:
                raise RecordRejected(refusal, [f"manifest {manifest.ref}"])
        with self._lock:
            known = self._manifests.get(manifest.ref)
            if known is not None:
                if known.record != manifest.record:
                    raise RecordRejected("immutable", [f"manifest {manifest.ref} is recorded"])
                return known
            self._manifests[manifest.ref] = manifest
            for parent in manifest.parents:
                self._children.setdefault(parent, set()).add(manifest.ref)
            for artifact in manifest.artifacts:
                self._by_artifact.setdefault(artifact, set()).add(manifest.ref)
        return manifest

    def get(self, ref: RecordVersion) -> Manifest | None:
        with self._lock:
            return self._manifests.get(ref)

    def manifests(self) -> tuple[Manifest, ...]:
        with self._lock:
            return tuple(self._manifests.values())

    def naming(self, artifact: ArtifactKey) -> tuple[RecordVersion, ...]:
        """The manifests whose output or inputs name ``artifact``."""
        with self._lock:
            return tuple(sorted(self._by_artifact.get(artifact, ())))

    def completeness(self, ref: RecordVersion) -> Completeness:
        """Walk every parent path of ``ref`` (module docstring)."""
        with self._lock:
            manifests = dict(self._manifests)
        reasons: set[str] = set()
        seen: dict[RecordVersion, Manifest] = {}
        on_path: set[RecordVersion] = set()

        def walk(current: RecordVersion, child_tenant: str | None) -> None:
            if current in on_path:
                reasons.add("cycle")
                return
            manifest = manifests.get(current)
            if manifest is None:
                reasons.add("parent_missing")
                return
            if manifest.tenant_id is not None and manifest.tenant_id != child_tenant:
                reasons.add("private_parent_outside_tenant")
            if current in seen:
                return
            seen[current] = manifest
            if manifest.record["state"] != "accepted":
                reasons.add(f"ancestor_{manifest.record['state']}")
            if manifest.record["lineage_complete"] is not True:
                reasons.add("declared_incomplete")
            on_path.add(current)
            for parent in manifest.parents:
                walk(parent, manifest.tenant_id)
            on_path.discard(current)

        root = manifests.get(ref)
        walk(ref, None if root is None else root.tenant_id)
        return Completeness(not reasons, tuple(sorted(reasons)), tuple(seen.values()))

    def impact(
        self,
        roots: Iterable[RecordVersion | ArtifactKey],
        direction: str,
        max_depth: int,
        max_nodes: int,
        max_edges: int,
        visible: Callable[[Manifest], bool] | None = None,
    ) -> Impact:
        """The bounded traversal from ``roots`` over the ``visible`` view (module docstring)."""
        if direction not in DIRECTIONS:
            raise ValueError(f"unknown direction {direction!r}")
        with self._lock:
            manifests = dict(self._manifests)
            children = {k: set(v) for k, v in self._children.items()}
            by_artifact = {k: set(v) for k, v in self._by_artifact.items()}
        hidden: set[RecordVersion] = set()
        if visible is not None:
            hidden = {ref for ref, m in manifests.items() if not visible(m)}
            manifests = {ref: m for ref, m in manifests.items() if ref not in hidden}
            children = {k: v - hidden for k, v in children.items() if k not in hidden}
            by_artifact = {k: v - hidden for k, v in by_artifact.items()}
        omissions: set[str] = set()
        start: set[RecordVersion] = set()
        for root in roots:
            if isinstance(root, RecordVersion):
                found = {root} if root in manifests else set()
            else:
                found = by_artifact.get(root, set())
            if not found:
                omissions.add("root_unknown")
            start |= found
        nodes: dict[RecordVersion, int] = {}
        edges: set[tuple[RecordVersion, RecordVersion]] = set()
        queue = deque(sorted(start))
        for ref in queue:
            nodes.setdefault(ref, 0)
        if len(nodes) > max_nodes:
            omissions.add("node_bound")
            nodes = dict(sorted(nodes.items())[:max_nodes])
            queue = deque(nodes)
        while queue:
            current = queue.popleft()
            depth = nodes[current]
            neighbours: list[tuple[RecordVersion, tuple[RecordVersion, RecordVersion]]] = []
            if direction in ("outbound", "both"):
                neighbours += [(c, (current, c)) for c in sorted(children.get(current, ()))]
            if direction in ("inbound", "both"):
                manifest = manifests[current]
                for parent in manifest.parents:
                    if parent in hidden:
                        continue  # absent from this view: no edge, no omission
                    if parent not in manifests:
                        omissions.add("parent_missing")
                        continue
                    neighbours.append((parent, (parent, current)))
            for neighbour, edge in neighbours:
                if edge in edges:
                    continue
                if depth >= max_depth:
                    omissions.add("depth_bound")
                    continue
                if len(edges) >= max_edges:
                    omissions.add("edge_bound")
                    continue
                if neighbour not in nodes and len(nodes) >= max_nodes:
                    omissions.add("node_bound")
                    continue
                edges.add(edge)
                if neighbour not in nodes:
                    nodes[neighbour] = depth + 1
                    queue.append(neighbour)
        reached = tuple(sorted(nodes))
        artifacts = frozenset(a for ref in reached for a in manifests[ref].artifacts)
        return Impact(reached, tuple(sorted(edges)), artifacts, tuple(sorted(omissions)))


__all__ = [
    "DIRECTIONS",
    "ROOT_ORIGINS",
    "Completeness",
    "Impact",
    "LineageBook",
    "Manifest",
    "manifest_problems",
]
