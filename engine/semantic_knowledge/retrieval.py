"""Bounded package retrieval over the permitted version manifest (07 §3, §3.1 step 4).

``retrieve_entries`` is pure: given the package's decoded manifest, the package member each
entry's artifact is declared in, the queried typed concepts and the full bodies, it returns a
``RetrievalTrace`` that keeps the whole searched and unsearched space:

* every manifest entry considered is ``searched``; an entry matches when it names a queried
  concept;
* a hit carries its exact artifact ref, origin, use restriction (``use_scope_ref``) and full
  body, and is never instruction authority; its precedence is where the package declares it
  (domain definition, scoped source overlay, rule, example, counterexample, rubric), never its
  rank; a counterexample hit is ``contrary`` and contrary hits are always returned
  (``include_contrary``); two hits defining one concept differently are both returned;
* hits past ``max_entries`` or ``max_bytes`` are ``truncated`` (named, never silently dropped);
* a queried concept outside the package's ontology modules is ``unsearched`` (``out_of_scope``);
  an ``approved_embedding`` manifest is never executed here (no model call): every concept is
  ``unsearched`` (``embedding_not_executed``);
* a searched concept with no hit is ``no_candidate``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from .documents import Manifest, plain, size_of
from .vocabulary import EXECUTED_METHODS, PRECEDENCE

_RANK: Final = {name: i for i, (_, name) in enumerate(PRECEDENCE)}


@dataclass(frozen=True, slots=True)
class Hit:
    """One retrieved entry: exact ref, the concepts it matched, its declared precedence."""

    artifact_ref: Mapping[str, Any] = field(repr=False)
    concept_ids: tuple[str, ...]
    precedence: str
    contrary: bool
    use_scope_ref: Mapping[str, Any] = field(repr=False)
    priority: int
    _body: Mapping[str, Any] = field(repr=False)

    def body(self) -> dict[str, Any]:
        copied: dict[str, Any] = plain(self._body)
        return copied

    def document(self) -> dict[str, Any]:
        return {
            "artifact_ref": plain(self.artifact_ref),
            "origin_ref": plain(self.artifact_ref),
            "concept_ids": list(self.concept_ids),
            "precedence": self.precedence,
            "contrary": self.contrary,
            "use_scope_ref": plain(self.use_scope_ref),
            "retrieval_priority": self.priority,
            "instruction_authority": False,
            "body": self.body(),
        }


@dataclass(frozen=True, slots=True)
class RetrievalTrace:
    """One recorded retrieval over an exact package version (``document()`` is its full,
    inspectable content)."""

    trace_id: str
    package_ref: Mapping[str, Any] = field(repr=False)
    manifest_ref: Mapping[str, Any] = field(repr=False)
    ontology_refs: tuple[Mapping[str, Any], ...] = field(repr=False)
    search_method: str
    executed: bool
    concepts: tuple[str, ...]
    searched: tuple[Mapping[str, Any], ...] = field(repr=False)
    hits: tuple[Hit, ...] = field(repr=False)
    truncated: tuple[Mapping[str, Any], ...] = field(repr=False)
    unsearched: tuple[tuple[str, str], ...]
    no_candidate: tuple[str, ...]

    @property
    def contrary(self) -> tuple[Hit, ...]:
        return tuple(h for h in self.hits if h.contrary)

    def omissions(self) -> list[str]:
        """Every searched-space limit, as ResourceState omission codes."""
        return [
            *(f"unsearched:{c}:{why}" for c, why in self.unsearched),
            *(f"no_candidate:{c}" for c in self.no_candidate),
            *(f"truncated:{r['id']}@{r.get('version')}" for r in self.truncated),
        ]

    def document(self) -> dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "package_ref": plain(self.package_ref),
            "retrieval_manifest_ref": plain(self.manifest_ref),
            "ontology_refs": [plain(r) for r in self.ontology_refs],
            "search_method": self.search_method,
            "search_executed": self.executed,
            "precedence_rule": "explicit_ontology_scope_not_retrieval_rank",
            "concepts": list(self.concepts),
            "searched_entries": [plain(r) for r in self.searched],
            "hits": [h.document() for h in self.hits],
            "contrary_hits": [plain(h.artifact_ref) for h in self.contrary],
            "truncated_entries": [plain(r) for r in self.truncated],
            "unsearched": [{"concept_id": c, "reason": why} for c, why in self.unsearched],
            "no_candidate": list(self.no_candidate),
        }


def retrieve_entries(
    trace_id: str,
    package_ref: Mapping[str, Any],
    manifest_ref: Mapping[str, Any],
    ontology_refs: Sequence[Mapping[str, Any]],
    manifest: Manifest,
    declared: Sequence[str | None],
    bodies: Sequence[Mapping[str, Any]],
    concepts: Sequence[str],
    in_scope: Sequence[bool],
) -> RetrievalTrace:
    """The trace (module docstring). ``declared[i]``, ``bodies[i]``: entry ``i``'s precedence
    name and full body; ``in_scope[j]``: whether concept ``j`` is in the package's modules."""
    executed = manifest.search_method in EXECUTED_METHODS
    unsearched: list[tuple[str, str]] = []
    searchable: list[str] = []
    for concept, scoped in zip(concepts, in_scope, strict=True):
        if not scoped:
            unsearched.append((concept, "out_of_scope"))
        elif not executed:
            unsearched.append((concept, "embedding_not_executed"))
        else:
            searchable.append(concept)
    searched = tuple(e.artifact_ref for e in manifest.entries) if executed and searchable else ()
    matches = []
    for index, entry in enumerate(manifest.entries if searched else ()):
        named = tuple(c for c in entry.concept_ids if c in searchable)
        precedence = declared[index]
        if named and precedence is not None:
            matches.append((_RANK[precedence], -entry.priority, index, named, precedence))
    hits: list[Hit] = []
    truncated: list[Mapping[str, Any]] = []
    spent = 0
    for _, _, index, named, precedence in sorted(matches):
        entry = manifest.entries[index]
        cost = size_of(bodies[index])
        if len(hits) >= manifest.max_entries or spent + cost > manifest.max_bytes:
            truncated.append(entry.artifact_ref)
            continue
        spent += cost
        hits.append(
            Hit(
                entry.artifact_ref,
                named,
                precedence,
                precedence == "counterexample",
                entry.use_scope_ref,
                entry.priority,
                bodies[index],
            )
        )
    found = {c for h in hits for c in h.concept_ids} | {
        c
        for _, _, i, named, _ in matches
        for c in named
        if manifest.entries[i].artifact_ref in truncated
    }
    no_candidate = tuple(c for c in searchable if c not in found)
    return RetrievalTrace(
        trace_id,
        package_ref,
        manifest_ref,
        tuple(ontology_refs),
        manifest.search_method,
        executed,
        tuple(concepts),
        searched,
        tuple(hits),
        tuple(truncated),
        tuple(unsearched),
        no_candidate,
    )
