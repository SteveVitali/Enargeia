"""Bounded package retrieval over the permitted version manifest (07 §3, §3.1 step 4).

``retrieve_entries`` is pure: given the package's decoded manifest, the package member each
entry's artifact is declared in, the queried typed concepts and the full bodies, it returns a
``RetrievalTrace`` that keeps the whole searched and unsearched space:

* every manifest entry considered is ``searched``; an entry matches when it names a queried
  concept;
* a hit carries its exact artifact ref, origin, use restriction (``use_scope_ref``) and full
  body, and is never instruction authority; its precedence is where the package declares it
  (domain definition, scoped source overlay, rule, example, counterexample, rubric), never its
  rank; a counterexample hit is ``contrary``; two hits defining one concept differently are both
  returned;
* contrary hits are always returned (``include_contrary`` is a constant of the contract): the
  bounds ``max_entries`` and ``max_bytes`` admit every matching counterexample (by priority)
  before any supporting entry, so a bound never drops a counterexample while a supporting entry
  is kept (ADR-179 §1);
* entries past a bound are ``truncated`` (named, never silently dropped); a truncated
  counterexample is also named in ``truncated_contrary``, and the trace then says its contrary
  space is incomplete (``contrary_complete`` false, omission ``contrary_incomplete``);
* a declared counterexample the manifest does not index for a searched concept it is about (no
  tagged entry, or none tagged with a concept a definition citing it defines: ``unbound``) is
  named in ``unindexed_contrary`` and the contrary space is incomplete (ADR-180 §1);
* an entry whose ``use_scope_ref`` is not permitted now (``uses[i]``: ``permit`` or the reason)
  is ``withheld`` with that reason, its body never returned (a withheld counterexample also
  makes the contrary space incomplete);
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
    truncated_contrary: tuple[Mapping[str, Any], ...] = field(repr=False, default=())
    # ``(artifact_ref, reason, contrary)`` of every matching entry whose use is not permitted.
    withheld: tuple[tuple[Mapping[str, Any], str, bool], ...] = field(repr=False, default=())
    # Declared counterexamples the manifest does not index for a searched concept.
    unindexed_contrary: tuple[Mapping[str, Any], ...] = field(repr=False, default=())

    @property
    def contrary(self) -> tuple[Hit, ...]:
        return tuple(h for h in self.hits if h.contrary)

    @property
    def contrary_complete(self) -> bool:
        """Whether every matching counterexample is returned (none truncated, withheld or
        unindexed)."""
        return (
            not self.truncated_contrary
            and not self.unindexed_contrary
            and not any(c for _, _, c in self.withheld)
        )

    @property
    def contrary_missing(self) -> int:
        """How many matching counterexamples are not returned (truncated, withheld or
        unindexed)."""
        withheld = sum(1 for _, _, c in self.withheld if c)
        return len(self.truncated_contrary) + withheld + len(self.unindexed_contrary)

    def omissions(self) -> list[str]:
        """Every searched-space limit, as ResourceState omission codes."""
        return [
            *(f"unsearched:{c}:{why}" for c, why in self.unsearched),
            *(f"no_candidate:{c}" for c in self.no_candidate),
            *(f"truncated:{r['id']}@{r.get('version')}" for r in self.truncated),
            *(f"truncated_contrary:{r['id']}@{r.get('version')}" for r in self.truncated_contrary),
            *(f"withheld:{r['id']}@{r.get('version')}:{why}" for r, why, _ in self.withheld),
            *(f"unindexed_contrary:{r['id']}@{r.get('version')}" for r in self.unindexed_contrary),
            *([] if self.contrary_complete else ["contrary_incomplete"]),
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
            "truncated_contrary_entries": [plain(r) for r in self.truncated_contrary],
            "withheld_entries": [
                {"artifact_ref": plain(r), "reason": why, "contrary": contrary}
                for r, why, contrary in self.withheld
            ],
            "unindexed_contrary_entries": [plain(r) for r in self.unindexed_contrary],
            "contrary_complete": self.contrary_complete,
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
    uses: Sequence[str] | None = None,
    unbound: Sequence[tuple[Mapping[str, Any], frozenset[str] | None]] = (),
) -> RetrievalTrace:
    """The trace (module docstring). ``declared[i]``, ``bodies[i]``, ``uses[i]``: entry ``i``'s
    precedence name, full body and current use (``permit`` or the reason; all permitted when
    ``None``); ``in_scope[j]``: whether concept ``j`` is in the package's modules; ``unbound``:
    each declared counterexample the manifest does not index, with the concepts it is not
    indexed for (``None``: unknown, so any)."""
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
    # Counterexamples are charged to the bounds first, so a supporting entry never displaces one.
    ordered = sorted(matches)
    admission = [m for m in ordered if m[4] == "counterexample"]
    admission += [m for m in ordered if m[4] != "counterexample"]
    admitted: list[tuple[int, int, int, tuple[str, ...], str]] = []
    truncated: list[Mapping[str, Any]] = []
    truncated_contrary: list[Mapping[str, Any]] = []
    withheld: list[tuple[Mapping[str, Any], str, bool]] = []
    spent = 0
    for match in admission:
        index, precedence = match[2], match[4]
        entry = manifest.entries[index]
        contrary = precedence == "counterexample"
        use = "permit" if uses is None else uses[index]
        if use != "permit":
            withheld.append((entry.artifact_ref, use, contrary))
            continue
        cost = size_of(bodies[index])
        if len(admitted) >= manifest.max_entries or spent + cost > manifest.max_bytes:
            truncated.append(entry.artifact_ref)
            if contrary:
                truncated_contrary.append(entry.artifact_ref)
            continue
        spent += cost
        admitted.append(match)
    hits = [
        Hit(
            manifest.entries[index].artifact_ref,
            named,
            precedence,
            precedence == "counterexample",
            manifest.entries[index].use_scope_ref,
            manifest.entries[index].priority,
            bodies[index],
        )
        for _, _, index, named, precedence in sorted(admitted)
    ]
    unindexed = tuple(
        ref
        for ref, missing in unbound
        if searchable and (missing is None or not missing.isdisjoint(searchable))
    )
    found = {c for _, _, _, named, _ in matches for c in named}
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
        tuple(truncated_contrary),
        tuple(withheld),
        unindexed,
    )
