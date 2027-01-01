"""The changes and values the semantic acceptance tests use, on PostgreSQL and without it. Each
case is built here once, so the part that needs no database is shown to hold before one runs."""

from __future__ import annotations

import copy
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, Final

from .canonical_commits import _staged
from .semantic_acceptance import UNTIL
from .semantic_eligibility import RELATION, STATUS, AssertionWorld

Doc = dict[str, Any]
Edit = Callable[[Doc], None]


# --- whole proposals ------------------------------------------------------------------------
def fence(body: Doc) -> None:
    body["attempt"]["participants"][0]["fence"] = 9


def head(body: Doc) -> None:
    body["effect"]["expected_heads"][0]["revision"] = 7


def epoch(body: Doc) -> None:
    for participant in body["attempt"]["participants"]:
        for binding in participant["current_policy_bindings"]:
            binding["current_policy_epoch_at_gate"] = 2


def no_activation(body: Doc) -> None:
    body["effect"]["activation_refs"] = []


def another_activation(body: Doc) -> None:
    """One no assertion cites, beside the one they do."""
    ref = body["effect"]["activation_refs"][0]
    body["effect"]["activation_refs"].append(ref | {"id": "activation-2"})


def retention(body: Doc) -> None:
    for participant in body["attempt"]["participants"]:
        for binding in participant["current_policy_bindings"]:
            binding["retention_ref"]["version"] = "2"


def two_retentions(body: Doc) -> None:
    for binding in body["attempt"]["participants"][1]["current_policy_bindings"]:
        binding["retention_ref"]["id"] = "another-retention"


def other_effect(body: Doc) -> None:
    body["effect"].update(group_id="G3", effect_key="accept-other")


def on_heads(heads: dict[str, tuple[str, int]]) -> Edit:
    """Another effect, computed on what the first change left: its heads and commit 2."""

    def edit(body: Doc) -> None:
        other_effect(body)
        for cut in body["effect"]["input_vector"]:
            cut["sequence"] = 2
        for one in body["effect"]["expected_heads"]:
            one["version"], one["revision"] = heads[one["scope_id"]]

    return edit


def rebind(bound: dict[str, Doc], **changes: Any) -> Edit:
    """Every binding of the attempt, a read one included, replaced by the recorded one of its
    act. ``changes``: members that differ."""

    def edit(body: Doc) -> None:
        attempt = body["attempt"]
        for holder, member in [(attempt, "read_policy_bindings")] + [
            (p, "current_policy_bindings") for p in attempt["participants"]
        ]:
            holder[member] = [
                copy.deepcopy(bound[b["gate_act"]]) | copy.deepcopy(changes) for b in holder[member]
            ]

    return edit


def supersede(effects: list[Doc]) -> None:
    named = {"kind": "AssertionVersion", "id": "earlier", "version": "1", "digest": "a" * 64}
    effects[0].update(operation="supersede", cause="source_declared_correction", replaces=[named])


STALE_OR_INCOMPLETE: Final = [
    (fence, ("stale", "stale_fence")),
    (head, ("stale", "stale_head")),
    (epoch, ("stale", "policy_epoch_changed")),
    (no_activation, ("invalid", "activation_missing")),
    (retention, ("unavailable", "retention_unregistered")),
    (two_retentions, ("invalid", "retention_not_one")),
]


class Staging:
    """What ``semantic_acceptance.change`` needs of a world, without a database."""

    conn = SimpleNamespace(commit=lambda: None)

    def __init__(self) -> None:
        self.staged: list[Doc] = []

    def value(self, *_: Any) -> Any:
        return copy.deepcopy(_staged()["proposed_content_manifest"][0])

    def stage(self, record: Doc, *_: Any) -> None:
        self.staged.append(record)

    def x(self, *_: Any) -> None: ...


# --- one assertion and its value ------------------------------------------------------------
def proposal(assertions: AssertionWorld, kind: str, value: Any, **changes: Any) -> Doc:
    body = assertions.standing_assertion(STATUS, UNTIL)
    body["predicate"] = {"id": f"predicate.{kind}", "version": "1"}
    return body | {"value": value} | changes


def literal(kind: str, **members: Any) -> Doc:
    return {"kind": "literal", "literal": {"kind": kind, **members}}


def decimal(value: str = "12.50", **members: Any) -> Doc:
    plain = {"unit": None, "currency": None, "quantity_scope": None}
    return literal("decimal", value=value, **(plain | members))


def geometry(*coordinates: Any) -> Doc:
    return {"kind": "geometry", "geometry": {
        "encoding": "geojson", "crs": "EPSG:4326", "geometry_type": "Point",
        "coordinates": list(coordinates), "role": "site", "precision_basis": "publisher",
        "accuracy_m": None, "uncertainty_reason": None,
    }}  # fmt: skip


def identifier(**members: Any) -> Doc:
    stated = {"literal": "0007", "issuer": None, "namespace": "permits", "program": None,
              "epoch": None}  # fmt: skip
    return {"kind": "literal", "literal": {"kind": "identifier", **stated, **members}}


def link(target: Doc | None = None, **members: Any) -> Doc:
    """A native link, by default to the journey's licence record."""
    found = copy.deepcopy(RELATION["value"])
    found["value"].update({"target": target} if target else {}, **members)
    return dict(found)


def pointed(found: Any) -> Any:
    """Which table's row an index column points at. The digest behind it is its assertion's."""
    own = type(found) is str and found.startswith(("identifier-value:", "temporal-value:"))
    return found.partition(":")[0] if own else found


DAY: Final = {"domain": "date", "literal": "2026-11-01", "precision": "day",
              "timezone_basis": None}  # fmt: skip
KNOWN_EXTENT: Final[Doc] = {
    "shape": "state_interval", "lower": DAY, "upper": None, "lower_state": "known",
    "upper_state": "unknown", "bounds": "[)", "uncertainty_reason": None,
}  # fmt: skip

# (predicate, value, index column, (projection status, value state, the column))
VALUES: Final = [
    ("text", literal("text", value="Issued"), "text_value", ("lossless", "present", "Issued")),
    ("text", literal("text", value=""), "text_value", ("lossless", "empty_string", "")),
    ("boolean", literal("boolean", value=False), "boolean_value", ("lossless", "present", False)),
    ("decimal", decimal(), "decimal_value::text", ("lossless", "present", "12.50")),
    ("decimal", decimal("-0.10"), "decimal_value::text", ("lossless", "present", "-0.10")),
    ("decimal", decimal("0.00"), "decimal_value::text", ("lossless", "present", "0.00")),
    ("area", decimal(unit="m2"), "unit_id", ("lossless", "present", "m2")),
    ("price", decimal(currency="USD"), "currency_code", ("lossless", "present", "USD")),
    ("concept", literal("concept", id="active", version="1"), "concept_id",
     ("lossless", "present", "active")),
    # what the index cannot hold is said to be so, with no value beside it
    ("decimal", decimal("-0"), "decimal_value", ("native_only", "present", None)),
    ("decimal", decimal("-0.00"), "decimal_value", ("native_only", "present", None)),
    ("area", decimal(), "decimal_value", ("native_only", "present", None)),
    ("area", decimal(unit="kg"), "unit_id", ("native_only", "present", None)),
    ("area", decimal(unit="unknown-unit"), "unit_id", ("native_only", "present", None)),
    ("price", decimal(), "decimal_value", ("native_only", "present", None)),
    ("decimal", decimal("1" * 1001), "decimal_value", ("native_only", "present", None)),
    ("concept", literal("concept", id="active", version="9"), "concept_id",
     ("native_only", "present", None)),
    # a value with a row of its own, which the index row points at (``pointed``)
    ("temporal", literal("temporal", value=dict(STATUS["valid_extent"])), "temporal_value",
     ("lossless", "present", "temporal-value")),
    ("temporal", literal("temporal", value=KNOWN_EXTENT), "temporal_value",
     ("native_only", "present", None)),
    ("identifier", identifier(issuer="city"), "identifier_id",
     ("lossless", "present", "identifier-value")),
    ("identifier", identifier(issuer="city", program="p", epoch="2026"), "identifier_id",
     ("lossless", "present", "identifier-value")),
    ("identifier", identifier(), "identifier_id", ("native_only", "present", None)),
    ("identifier", identifier(issuer="city", namespace=None), "identifier_id",
     ("native_only", "present", None)),
    ("identifier", identifier(issuer="city", literal="0" * 2000), "identifier_id",
     ("native_only", "present", None)),
    ("geometry", geometry(-79, 43), "geometry_id", ("native_only", "present", None)),
]  # fmt: skip
