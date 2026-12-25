"""``RecordedRules``: the ``RuleSource`` over the one recorded rule registry.

Every read resolves exactly through ``engine.semantic_rules.SemanticRules`` (kind, ID, version,
digest and schema version; never by ID alone, never a newer version) for one realm and tenant, and
is judged current at the moment of the read with that registry's own currentness: a record whose
cited artifacts, cited records or operator binding no longer hold is ``stale``; unknown authority
is ``unavailable``. The runtime never keeps a second registry, compiler or currentness rule.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from engine.semantic_rules import (
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
    Citation,
    RuleRefusal,
    SemanticRules,
)

from .records import RuntimeRefusal


class RecordedRules:
    """The recorded rules, transforms and registry versions of one tenant in one realm."""

    def __init__(self, rules: SemanticRules, realm: str, tenant_id: str) -> None:
        self._rules = rules
        self._realm = realm
        self._tenant = tenant_id

    def _current(self, ref: Mapping[str, Any], kind: str, pointer: str) -> dict[str, Any]:
        if ref.get("kind") != kind:
            raise RuntimeRefusal("invalid", "reference_kind_mismatch", pointer)
        recorded = self._rules.resolve(self._realm, ref, tenant_id=self._tenant)
        if recorded is None:
            raise RuntimeRefusal("absent", "reference_not_recorded", pointer)
        try:
            standing = self._rules.currentness(self._realm, recorded)
        except RuleRefusal:
            raise RuntimeRefusal("unavailable", "currentness_unavailable", pointer) from None
        if standing.unknown:
            raise RuntimeRefusal("unavailable", "currentness_unavailable", pointer)
        if standing.disabled or standing.omissions:
            raise RuntimeRefusal("stale", "reference_not_current", pointer)
        return recorded.document()

    def transform(self, ref: Mapping[str, Any], operator: str, pointer: str) -> Mapping[str, Any]:
        body = self._current(ref, TRANSFORM_KIND, pointer)
        if body["operator"] != operator:
            raise RuntimeRefusal("invalid", "transform_operator_mismatch", pointer)
        return body

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        body = self._current(ref, RULE_KIND, pointer)
        if body["body"]["kind"] != "condition":
            raise RuntimeRefusal("invalid", "not_a_condition_rule", pointer)
        return body

    def registry(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        return self._current(ref, REGISTRY_KIND, pointer)

    def judge(self, citations: Sequence[Citation]) -> None:
        try:
            self._rules.judge_citations(self._realm, citations, tenant_id=self._tenant)
        except RuleRefusal as error:
            if error.kind == "unavailable":
                raise RuntimeRefusal("unavailable", error.code, error.pointer) from None
            raise RuntimeRefusal("invalid", error.code, error.pointer) from None
