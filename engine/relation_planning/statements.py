"""The closed statement of a relation plan, as a caller makes it, and the edge assertion it may
hold.

The shape is the one schema validator's over D202 ``RelationPlan``. The caller's ``artifact``,
``checks`` and ``decision`` are read for their shape alone: the server states them. What the plan
says must be what its contract approves: the predicate, the cardinality and, in its ``effect``, one
new assertion of exactly this relation.

**No composition.** A relation that rests on other relations, or whose effect is an inference, needs
a registered inference rule, and none is registered: it is refused (``composition_unregistered``;
canonical §12.5, "Default is no rule"). A path of two hops is two plans, each with its own evidence.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.schemas import D202
from engine.semantic_proposals import ProposalRefusal
from engine.semantic_rules import RuleRefusal, plain, require_plain, same

from .records import CHECKS_MAX, EVIDENCE_MAX, OBSERVATION, PLAN, Doc

COMPOSED: Final = "composition_unregistered"
ENVELOPE: Final = "SourceRecordHandle"
# What another relation is recorded as: a plan that rests on one composes relations.
_RELATIONS: Final = frozenset({PLAN, "AssertionVersion", "AcceptedAssertion"})
_BOUNDED: Final = {"evidence_refs": EVIDENCE_MAX, "checks": CHECKS_MAX}


def _require(holds: bool, code: str, pointer: str) -> None:
    if not holds:
        raise ProposalRefusal("invalid", code, pointer)


def decode_plan(raw: Any) -> dict[str, Any]:
    """The closed statement. Its arrays are bounded before anything in them is read."""
    if isinstance(raw, Mapping):
        for member, most in _BOUNDED.items():
            held = raw.get(member)
            _require(not isinstance(held, list) or len(held) <= most, "too_many", f"/{member}")
    try:
        require_plain(raw)
    except RuleRefusal as refusal:
        raise ProposalRefusal("invalid", refusal.code, refusal.pointer) from None
    _require(type(raw) is dict and conforms(raw, D202, PLAN), "relation_plan_malformed", "/")
    body: dict[str, Any] = plain(raw)
    seen = set[str]()
    for i, ref in enumerate(body["evidence_refs"]):
        at = f"/evidence_refs/{i}"
        _require(ref["kind"] not in _RELATIONS, COMPOSED, at)
        _require(set(ref) == {"kind", "id"} and ref["kind"] == OBSERVATION,
                 "evidence_kind_unsupported", at)  # fmt: skip
        _require(ref["id"] not in seen, "evidence_repeated", at)
        seen.add(ref["id"])
    return body


def require_contract(body: Doc, contract: Doc) -> None:
    """Refuse a plan that is not about the one relation its contract approves."""
    relation, predicate = contract["relation_predicate_ref"], body["predicate"]
    same_one = (relation["id"], relation["version"]) == (predicate["id"], predicate["version"])
    _require(same_one, "predicate_not_of_the_contract", "/predicate")
    _require(body["cardinality"] == contract["cardinality"], "cardinality_not_of_the_contract",
             "/cardinality")  # fmt: skip
    _require(body["left"] != body["right"], "subject_related_to_itself", "/right")


def require_effect(body: Doc, contract: Doc) -> None:
    """Refuse an ``effect`` that is not the one new assertion of exactly this plan."""
    effect = body["effect"]
    if effect is None:
        return
    _require(effect["origin"] != "inference", COMPOSED, "/effect/origin")
    plain_edge = (effect["operation"], effect["polarity"], list(effect["replaces"]))
    _require(plain_edge == ("assert", "asserts", []), "effect_not_an_edge", "/effect/operation")
    for member, of_plan in (("subject", "left"), ("predicate", "predicate"),
                            ("valid_extent", "valid_extent")):  # fmt: skip
        _require(plain(effect[member]) == plain(body[of_plan]), "effect_differs_from_plan",
                 f"/effect/{member}")  # fmt: skip
    join = effect["approved_join_ref"]
    _require(join is not None and same(join, body["join_contract_ref"]),
             "effect_differs_from_plan", "/effect/approved_join_ref")  # fmt: skip
    _require_target(body, contract, effect)
    _require(bool(effect["support"]), "effect_without_support", "/effect/support")
    cited = {
        (located["observation_ref"]["kind"], located["observation_ref"]["id"])
        for member in ("support", "contrary")
        for located in effect[member]
    }
    named = {(ref["kind"], ref["id"]) for ref in body["evidence_refs"]}
    _require(cited == named, "effect_evidence_differs", "/effect/support")


def _require_target(body: Doc, contract: Doc, effect: Doc) -> None:
    """D202 x_required_semantic_checks/20: an entity is the object; a source record never is. It
    travels as the exact native link, or the plan is refused: nothing is made an entity of."""
    right, at = body["right"], "/effect/value"
    if right["kind"] == "entity":
        exact = effect["value"] is None and plain(effect["object"]) == plain(right)
        _require(exact, "incompatible_schema", "/effect/object")
        return
    _require(effect["object"] is None, "incompatible_schema", "/effect/object")
    value = effect["value"]
    link = value["value"] if value is not None and value["kind"] == "inherited_native" else {}
    exact = (
        link.get("kind") == "EntityLinkValue"
        and plain(link["target"]) == {"kind": right["kind"], "id": right["id"]}
        and link["target_type"] in {ENVELOPE, *contract["allowed_target_types"]}
    )
    _require(exact, "incompatible_schema", at)


__all__ = ["COMPOSED", "decode_plan", "require_contract", "require_effect"]
