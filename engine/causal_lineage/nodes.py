"""Which records of the dependency graph end it, and how a record is named (ADR-298 §§3, 6).

A record that something rests on either says here what it rests on itself, or is of a kind of
``LEAVES``. One of any other kind that nobody read is ``parent_not_read``, and what rests on it is
held: a feature, label set, training set, model or candidate index is made of further records, and
nobody here knows which.

Two things read such a record. One is the change that accepted it, by its own lineage manifest. The
other is the closure of an activation that has it as an entry, which C202 calls complete
(``closure_complete``): an entry is taken to need what its ``requires`` lists, and one that lists
nothing to need nothing. So a model that the closure lists without its training set counts as read,
and a change of that training set does not reach it.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final

from .records import Node

_NATIVE: Final = "engine.native_acceptance: an accepted native record is never changed in place"
_POLICY: Final = "engine.use_policy: a recorded version of the policy authority, never changed"
_ONTOLOGY: Final = "engine.ontology: an active version of the registry, never changed"
_EVALUATED: Final = "the consumer domain evaluations, asked for what rests on what was changed"
_AUTHORED: Final = "its C202 owner: what it was made from is in the closure of the activation"
# Kind -> who says what it rests on, or why nothing here has to. Every kind that the bodies of D201
# examples 10 and 11 and the members of the journey's activation name is one of them, is read, or is
# an entry of the closure that is read with it.
LEAVES: Final[Mapping[str, str]] = MappingProxyType({
    "C201.NativeObservationV2": _NATIVE,
    "C201.NativeAcceptedBatchV2": _NATIVE,
    "F2.NativeObservation": _NATIVE,
    "F2.AcceptedBatch": _NATIVE,
    "F2.CoverageRecord": _NATIVE,
    "evidence_locator": _NATIVE,
    "extraction_run": "engine.extraction: one run, recorded once",
    "D201.SourceRecordHandleV2": "engine.native_handles: an identity, given once and never moved",
    "entity_anchor": "the consumer domain identity_resolution, which moves what stands under it",
    "F1.SourceResource": _POLICY,
    "F1.FieldPolicy": _POLICY,
    "F1.AdmissionDecision": _POLICY,
    "F1.UseEvaluation": _POLICY,
    "retention_policy": _POLICY,
    "projection": _POLICY,
    "F6.LineageManifest": "engine.provenance: F6's own lineage, which asks this graph (ADR-294 §5)",
    "predicate_revision": _ONTOLOGY,
    "type_revision": _ONTOLOGY,
    "concept_revision": _ONTOLOGY,
    "unit_definition": _ONTOLOGY,
    "F3.CodeMapping": "its F3 owner: a published version, never changed",
    "CompileRecord": _AUTHORED,
    "SemanticReviewDecision": _AUTHORED,
    "TaskPolicyVersion": _AUTHORED,
    "ArtifactDescriptor": _AUTHORED,
    "EvaluationBinding": _EVALUATED,
    "ReplayImpact": _EVALUATED,
    "PromotionDecision": _EVALUATED,
})  # fmt: skip
# The kinds whose records have no version: only these are named without one.
VERSIONLESS: Final = frozenset({
    "D201.SourceRecordHandleV2", "F3.SourceRecordHandle", "entity_anchor", "F1.UseEvaluation",
    "projection", "C201.NativeObservationV2", "C201.NativeAcceptedBatchV2", "F2.NativeObservation",
    "F2.AcceptedBatch", "F2.CoverageRecord", "unit_definition",
})  # fmt: skip


def exact_name(value: object) -> bool:
    """Whether ``value`` is text as an identity is written: no space around it, no control
    character and no line end, which nobody sees and which would name another record."""
    return (
        type(value) is str
        and value == value.strip() != ""
        and not any(unicodedata.category(c) in ("Cc", "Cs", "Zl", "Zp") for c in value)
    )


def named_exactly(node: Any) -> bool:
    """Whether ``node`` has the three parts of a record's name, each one as it is written."""
    return (
        type(node) is tuple
        and len(node) == 3
        and exact_name(node[0])
        and exact_name(node[1])
        and (node[2] == "" or exact_name(node[2]))
        and type(node[2]) is str
    )


def root_problem(node: Any) -> str | None:
    """Why nobody can be asked what rests on ``node``. Another version is another record, and so is
    another spelling of one (``01`` beside ``1``): it is asked for as it is named."""
    if not named_exactly(node):
        return "root_malformed"
    if (node[2] == "") != (node[0] in VERSIONLESS):
        return "root_version_missing" if node[2] == "" else "root_version_unknown"
    return None


def is_leaf(node: Node) -> bool:
    return node[0] in LEAVES


__all__ = ["LEAVES", "VERSIONLESS", "exact_name", "is_leaf", "named_exactly", "root_problem"]
