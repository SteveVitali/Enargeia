"""What a search is declared to do: the blocking policy with its passes, the population it searches
and the D202 ``ResolutionTask`` that asks for it (ADR-343, ADR-344).

A **blocking policy** is a union of passes (09 §5.1). Each names the one registered predicate whose
value is its key, which qualifiers of an identifier are part of the key, into how many partitions
its keys go, how many records one key may have and how many pairs the pass may make. A null is never
a key and joins nothing. The pass over native cross-references finds the entities that link to the
same record, and not two that link to each other. Of the six families of 09 §5.1 two can be run on
what has landed (``RUNNABLE``); the others are ``UNAVAILABLE``, each with its reason. A policy may
declare one of those: it then stands in every account as unavailable.

A document is decoded whole or refused; nothing is added to it.
"""

from __future__ import annotations

import contextlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

from engine.canonical_commits import CommitRefusal, conforms, plain_copy
from engine.codec import VersionRef
from engine.schemas import D202

Doc = Mapping[str, Any]
Named = tuple[str, str]  # the ID and the version of a registered type or predicate

IDENTIFIER: Final = "scoped_identifier"
SAME_TARGET: Final = "native_cross_reference_same_target"
NAME: Final = "normalized_name_in_scope"
ADDRESS: Final = "address_and_time"
LEXICAL: Final = "lexical_or_embedding"
SPATIAL: Final = "spatial_neighbourhood"
FAMILIES: Final = (IDENTIFIER, SAME_TARGET, NAME, ADDRESS, LEXICAL, SPATIAL)
# The value kind of the predicate that gives a family its keys.
RUNNABLE: Final[Mapping[str, str]] = MappingProxyType(
    {IDENTIFIER: "identifier", SAME_TARGET: "source_link"}
)
UNAVAILABLE: Final[Mapping[str, str]] = MappingProxyType({
    NAME: "no_name_normalization_is_registered",
    ADDRESS: "no_address_components_are_registered",
    LEXICAL: "no_text_configuration_and_no_embedding_model_is_registered",
    SPATIAL: "no_rule_that_normalizes_a_geometry_is_registered",
})  # fmt: skip
QUALIFIERS: Final = ("program", "epoch")
PASSES_MAX: Final = 16
PARTITIONS_MAX: Final = 64
ROWS_MAX: Final = 256  # what all passes together may put into one account
KEY_RECORDS_MAX: Final = 1_000
PAIRS_MAX: Final = 100_000  # what the closed CandidateRun can hold
TEXT_MAX: Final = 256
_LIMITS: Final = (
    "max_input_records", "max_output_assertions", "max_candidate_pairs", "max_group_members",
    "max_group_pair_checks", "max_dependency_nodes", "max_dependency_edges", "max_bytes",
    "max_elapsed_ms", "max_review_tasks", "max_review_seconds",
)  # fmt: skip
_TASK: Final = (
    "contract_type", "task_id", "effect_key", "base_snapshot", "relation",
    "eligible_population_manifest", "valid_scope", "policy_ref", "feature_program_ref",
    "blocking_policy_ref", "limits", "root_budget_id",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class BlockingPass:
    pass_id: str
    family: str
    predicate: Named | None  # ``None`` only for a family that cannot be run
    qualifiers: tuple[str, ...]
    partitions: int
    max_key_records: int
    max_pairs: int

    @property
    def unavailable(self) -> str | None:
        return UNAVAILABLE.get(self.family)


@dataclass(frozen=True, slots=True)
class BlockingPolicy:
    ref: VersionRef
    relation: Named
    passes: tuple[BlockingPass, ...]


@dataclass(frozen=True, slots=True)
class Side:
    """One population: every registered entity of exactly this type and identity scope."""

    type: Named
    identity_scope: str

    def to_json(self) -> dict[str, Any]:
        return {"type": named_json(self.type), "identity_scope": self.identity_scope}


@dataclass(frozen=True, slots=True)
class Task:
    """A decoded ``ResolutionTask``."""

    task_id: str
    effect_key: str
    relation: Named
    vector: tuple[tuple[str, int], ...]
    population: VersionRef
    blocking_policy: VersionRef
    root_id: str
    max_input_records: int
    max_pairs: int
    max_octets: int
    max_elapsed_ms: int
    expires_at: datetime
    _body: Doc = field(repr=False)

    def body(self) -> dict[str, Any]:
        return plain_copy(self._body, "task_shape")


def named_json(named: Named) -> dict[str, str]:
    return {"id": named[0], "version": named[1]}


def refuse(code: str, kind: Any, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, kind, detail)


class _Shape:
    """Reads one closed document; ``code`` is the refusal of whatever is not its shape and the
    detail is the JSON pointer of it."""

    def __init__(self, code: str) -> None:
        self.code = code

    def need(self, holds: bool, pointer: str) -> None:
        if not holds:
            raise refuse(self.code, "invalid", pointer)

    def closed(self, value: Any, names: tuple[str, ...], pointer: str) -> Doc:
        self.need(type(value) is dict and set(value) == set(names), pointer or "/")
        found: Doc = value
        return found

    def text(self, value: Any, pointer: str, most: int = TEXT_MAX) -> str:
        self.need(type(value) is str and 1 <= len(value) <= most and "\x00" not in value, pointer)
        return str(value)

    def count(self, value: Any, pointer: str, low: int = 0, high: int = 2**53 - 1) -> int:
        self.need(type(value) is int and low <= value <= high, pointer)
        return int(value)

    def named(self, value: Any, pointer: str) -> Named:
        found = self.closed(value, ("id", "version"), pointer)
        return self.text(found["id"], f"{pointer}/id"), self.text(
            found["version"], f"{pointer}/version"
        )

    def ref(self, value: Any, pointer: str) -> VersionRef:
        names = ("kind", "id", "version", "digest")
        self.need(conforms(value, D202, "VersionRef"), pointer)
        found = self.closed(value, names, pointer)
        for name in names:
            self.text(found[name], f"{pointer}/{name}")
        return VersionRef(*(found[name] for name in names))


def decode_passes(value: Any) -> tuple[BlockingPass, ...]:
    """The passes of a blocking policy, in their declared order. Their IDs are distinct."""
    shape = _Shape("blocking_policy_shape")
    shape.need(type(value) is list and 1 <= len(value) <= PASSES_MAX, "/passes")
    names = ("pass_id", "family", "predicate", "qualifiers", "partitions", "max_key_records",
             "max_pairs")  # fmt: skip
    found: list[BlockingPass] = []
    for at, item in enumerate(value):
        here = f"/passes/{at}"
        one = shape.closed(item, names, here)
        family, qualifiers = one["family"], one["qualifiers"]
        shape.need(family in FAMILIES, f"{here}/family")
        shape.need(type(qualifiers) is list and all(q in QUALIFIERS for q in qualifiers)
                   and len(set(qualifiers)) == len(qualifiers), f"{here}/qualifiers")  # fmt: skip
        shape.need(not qualifiers or family == IDENTIFIER, f"{here}/qualifiers")
        predicate = one["predicate"]
        shape.need(predicate is not None or family in UNAVAILABLE, f"{here}/predicate")
        found.append(BlockingPass(
            shape.text(one["pass_id"], f"{here}/pass_id", 64), family,
            None if predicate is None else shape.named(predicate, f"{here}/predicate"),
            tuple(q for q in QUALIFIERS if q in qualifiers),
            shape.count(one["partitions"], f"{here}/partitions", 1, PARTITIONS_MAX),
            shape.count(one["max_key_records"], f"{here}/max_key_records", 2, KEY_RECORDS_MAX),
            shape.count(one["max_pairs"], f"{here}/max_pairs", 1, PAIRS_MAX),
        ))  # fmt: skip
    shape.need(len({p.pass_id for p in found}) == len(found), "/passes")
    shape.need(sum(p.partitions + 1 for p in found) <= ROWS_MAX, "/passes")
    return tuple(found)


def decode_side(value: Any, pointer: str) -> Side:
    shape = _Shape("population_shape")
    found = shape.closed(value, ("type", "identity_scope"), pointer)
    return Side(shape.named(found["type"], f"{pointer}/type"),
                shape.text(found["identity_scope"], f"{pointer}/identity_scope"))  # fmt: skip


def decode_task(value: Any) -> Task:
    """The task as D202 states it. ``valid_scope`` has to be the whole time: nothing that has landed
    compares two extents, so a narrower one would be promised and not kept (D-RES02A-3)."""
    shape = _Shape("task_shape")
    body = shape.closed(plain_copy(value, "task_shape"), _TASK, "")
    shape.need(body["contract_type"] == "ResolutionTask", "/contract_type")
    shape.need(conforms(body["base_snapshot"], D202, "KnowledgeVector"), "/base_snapshot")
    vector = tuple(sorted((str(c["scope_id"]), int(c["sequence"])) for c in body["base_snapshot"]))
    shape.need(len({scope for scope, _ in vector}) == len(vector), "/base_snapshot")
    shape.need(conforms(body["valid_scope"], D202, "Extent"), "/valid_scope")
    feature = shape.closed(
        body["feature_program_ref"], ("id", "version", "kind", "schema_version", "digest"),
        "/feature_program_ref",
    )  # fmt: skip
    shape.ref({k: v for k, v in feature.items() if k != "schema_version"}, "/feature_program_ref")
    shape.text(feature["schema_version"], "/feature_program_ref/schema_version")
    shape.ref(body["policy_ref"], "/policy_ref")
    limits = shape.closed(body["limits"], ("binding_ref", *_LIMITS, "expires_at"), "/limits")
    shape.ref(limits["binding_ref"], "/limits/binding_ref")
    counts = {name: shape.count(limits[name], f"/limits/{name}") for name in _LIMITS}
    extent = body["valid_scope"]
    whole = {"shape": "state_interval", "lower_state": "unbounded", "upper_state": "unbounded",
             "lower": None, "upper": None, "uncertainty_reason": None}  # fmt: skip
    if {name: extent[name] for name in whole} != whole:
        raise refuse("valid_scope_unsupported", "invalid", "/valid_scope")
    return Task(
        shape.text(body["task_id"], "/task_id"), shape.text(body["effect_key"], "/effect_key"),
        shape.named(body["relation"], "/relation"), vector,
        shape.ref(body["eligible_population_manifest"], "/eligible_population_manifest"),
        shape.ref(body["blocking_policy_ref"], "/blocking_policy_ref"),
        shape.text(body["root_budget_id"], "/root_budget_id"),
        counts["max_input_records"], counts["max_candidate_pairs"], counts["max_bytes"],
        counts["max_elapsed_ms"], _instant(shape, limits["expires_at"]), body,
    )  # fmt: skip


def _instant(shape: _Shape, value: Any) -> datetime:
    """``date-time`` is no assertion of the one validator, so it is read here."""
    found = None
    with contextlib.suppress(ValueError):
        found = datetime.fromisoformat(shape.text(value, "/limits/expires_at", 64))
    shape.need(found is not None and found.utcoffset() is not None, "/limits/expires_at")
    assert found is not None
    return found


__all__ = [
    "ADDRESS",
    "FAMILIES",
    "IDENTIFIER",
    "LEXICAL",
    "NAME",
    "PAIRS_MAX",
    "RUNNABLE",
    "SAME_TARGET",
    "SPATIAL",
    "UNAVAILABLE",
    "BlockingPass",
    "BlockingPolicy",
    "Side",
    "Task",
    "decode_passes",
    "decode_side",
    "decode_task",
    "named_json",
]
