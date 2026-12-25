"""Pinned C202 ``DependencyManifest`` versions: the exact closure a compile resolves against.

``DependencyManifests.pin`` records one immutable manifest under a server-assigned identity after
the one schema validator and the manifest's own invariants (C202 ``x_digest_contract.closure``):
each ``(kind, id)`` is pinned once (an exact reference names one version: never "latest"), no
entry is the program, compile, evaluation, replay, promotion or activation that later binds the
manifest (no self-reference), every local ``ArtifactRef`` an entry ``requires`` is itself an exact
entry (``closure_complete``), and the ``requires`` graph has no cycle (``cycles_allowed`` false).
A C201 ``Ref`` in ``requires`` is the producing owner's citation, kept by shape and never coerced
to a local entry. Whether each entry still resolves is judged at every compile and run, never
here. In process (D-SEM02B-1); E201 has no manifest route, so pinning is library-only
(D-SEM02B-3).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from engine.semantic_rules import RuleRefusal, decode_c202, freeze, same, scoped_id, seal

from .closure import exact_key, is_artifact_ref
from .records import ProgramRefusal, Recorded
from .vocabulary import LATER_KINDS, MANIFEST_KIND


def check_manifest(body: Mapping[str, Any]) -> None:
    """The manifest invariants of the module docstring (``ProgramRefusal`` ``invalid``)."""
    entries = body["entries"]
    keys: dict[tuple[str, str, str, str, str], int] = {}
    located: set[tuple[str, str]] = set()
    for i, entry in enumerate(entries):
        ref = entry["ref"]
        if ref["kind"] in LATER_KINDS:
            raise ProgramRefusal("invalid", "manifest_names_later_artifact", f"/entries/{i}/ref")
        if (ref["kind"], ref["id"]) in located:
            raise ProgramRefusal("invalid", "manifest_entry_repeated", f"/entries/{i}/ref")
        located.add((ref["kind"], ref["id"]))
        keys[exact_key(ref)] = i
    edges: list[list[int]] = []
    for i, entry in enumerate(entries):
        targets: list[int] = []
        for j, required in enumerate(entry["requires"]):
            if not is_artifact_ref(required):
                continue  # a C201 Ref: the producing owner's citation (module docstring)
            target = keys.get(exact_key(required))
            if target is None:
                raise ProgramRefusal("invalid", "manifest_not_closed", f"/entries/{i}/requires/{j}")
            targets.append(target)
        edges.append(targets)
    _acyclic(edges)


def _acyclic(edges: list[list[int]]) -> None:
    """Refuse the first cycle of the ``requires`` graph (iterative three-colour search)."""
    state = [0] * len(edges)  # 0 unvisited, 1 on the path, 2 done
    for start in range(len(edges)):
        if state[start]:
            continue
        stack: list[tuple[int, int]] = [(start, 0)]
        state[start] = 1
        while stack:
            node, at = stack[-1]
            if at < len(edges[node]):
                stack[-1] = (node, at + 1)
                child = edges[node][at]
                if state[child] == 1:
                    raise ProgramRefusal("invalid", "manifest_cycle", f"/entries/{child}/requires")
                if state[child] == 0:
                    state[child] = 1
                    stack.append((child, 0))
            else:
                state[node] = 2
                stack.pop()


class DependencyManifests:
    """The in-process registry of a tenant's pinned manifests (module docstring)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str, str], Recorded] = {}

    def pin(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> Recorded:
        """Record one immutable manifest version (the client's ``artifact`` is replaced)."""
        try:
            body = decode_c202(raw, MANIFEST_KIND, "manifest_schema_invalid")
        except RuleRefusal as refusal:
            raise ProgramRefusal(refusal.kind, refusal.code, refusal.pointer) from None
        check_manifest(body)
        record_id = scoped_id("manifest", realm, tenant_id, command_id)
        sealed = seal(body, record_id, "1", MANIFEST_KIND)
        recorded = Recorded(
            MANIFEST_KIND, record_id, tenant_id, freeze(sealed["artifact"]), actor, command_id,
            now, freeze(sealed),
        )  # fmt: skip
        with self._lock:
            key = (realm, tenant_id, record_id)
            if key in self._records:
                raise ProgramRefusal("conflict", "identifier_exhausted")
            self._records[key] = recorded
        return recorded

    def record(self, realm: str, record_id: str, *, tenant_id: str) -> Recorded | None:
        with self._lock:
            return self._records.get((realm, tenant_id, record_id))

    def resolve(self, realm: str, ref: Mapping[str, Any], *, tenant_id: str) -> Recorded | None:
        if ref.get("kind") != MANIFEST_KIND:
            return None
        found = self.record(realm, str(ref.get("id")), tenant_id=tenant_id)
        return found if found is not None and same(found.ref, ref) else None
