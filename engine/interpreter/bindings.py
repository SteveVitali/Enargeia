"""``RecordedRules``: the ``RuleSource`` over the one recorded rule registry.

Every read resolves exactly through ``engine.semantic_rules.SemanticRules`` (kind, ID, version,
digest and schema version; never by ID alone, never a newer version) for one realm and tenant, and
is judged current at the moment of the read with that registry's own currentness: a record whose
cited artifacts, cited records or operator binding no longer hold is ``stale``; unknown authority
is ``unavailable``. The runtime never keeps a second registry, compiler or currentness rule.

``rejudge`` replays a binding's judgments in bind's order through one ``CurrentnessWalk`` of the
rule owner, so a record several judged records reach is judged once per call (ADR-198). A
bind-scoped source (``walk``: one walk the caller starts for one bind or compile) judges every read
through that walk, so the reads of one bind cost their combined closure, never one closure per
read (D-RES01A-1; SEM02B, ADR-204 §5); the caller starts a new walk for each bind, and after any
raise.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Final

from engine.semantic_rules import (
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
    Citation,
    CurrentnessWalk,
    RuleRefusal,
    SemanticRules,
)

from .records import Authority, RuntimeRefusal

_KIND_OF: Final = {"registry": REGISTRY_KIND, "transform": TRANSFORM_KIND, "condition": RULE_KIND}


class RecordedRules:
    """The recorded rules, transforms and registry versions of one tenant in one realm."""

    def __init__(
        self,
        rules: SemanticRules,
        realm: str,
        tenant_id: str,
        *,
        walk: CurrentnessWalk | None = None,
    ) -> None:
        self._rules = rules
        self._realm = realm
        self._tenant = tenant_id
        self._walk = walk

    def _current(
        self,
        ref: Mapping[str, Any],
        kind: str,
        pointer: str,
        walk: CurrentnessWalk | None = None,
    ) -> dict[str, Any]:
        if ref.get("kind") != kind:
            raise RuntimeRefusal("invalid", "reference_kind_mismatch", pointer)
        recorded = self._rules.resolve(self._realm, ref, tenant_id=self._tenant)
        if recorded is None:
            raise RuntimeRefusal("absent", "reference_not_recorded", pointer)
        try:
            if walk is None:
                standing = self._rules.currentness(self._realm, recorded)
            else:
                standing = walk.currentness(recorded)
        except RuleRefusal:
            raise RuntimeRefusal("unavailable", "currentness_unavailable", pointer) from None
        if standing.unknown:
            raise RuntimeRefusal("unavailable", "currentness_unavailable", pointer)
        if standing.disabled or standing.omissions:
            raise RuntimeRefusal("stale", "reference_not_current", pointer)
        return recorded.document()

    def transform(self, ref: Mapping[str, Any], operator: str, pointer: str) -> Mapping[str, Any]:
        return self._transform(ref, operator, pointer, self._walk)

    def _transform(
        self, ref: Mapping[str, Any], operator: str, pointer: str, walk: CurrentnessWalk | None
    ) -> Mapping[str, Any]:
        body = self._current(ref, TRANSFORM_KIND, pointer, walk)
        if body["operator"] != operator:
            raise RuntimeRefusal("invalid", "transform_operator_mismatch", pointer)
        return body

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        return self._condition(ref, pointer, self._walk)

    def rule(self, ref: Mapping[str, Any], kind: str, pointer: str) -> Mapping[str, Any]:
        """The current ``SemanticRule`` ``ref`` names, whose body is of ``kind`` (the evidence,
        extent, key and join policy rules an executor reads, ADR-270)."""
        body = self._current(ref, RULE_KIND, pointer, self._walk)
        if body["body"]["kind"] != kind:
            raise RuntimeRefusal("invalid", "rule_kind_mismatch", pointer)
        return body

    def _condition(
        self, ref: Mapping[str, Any], pointer: str, walk: CurrentnessWalk | None
    ) -> Mapping[str, Any]:
        body = self._current(ref, RULE_KIND, pointer, walk)
        if body["body"]["kind"] != "condition":
            raise RuntimeRefusal("invalid", "not_a_condition_rule", pointer)
        return body

    def registry(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        return self._current(ref, REGISTRY_KIND, pointer, self._walk)

    def rejudge(self, acts: Sequence[Authority], charge: Callable[[Authority, int], None]) -> None:
        """Every act judged again in order through one shared walk (module docstring)."""
        walk = self._rules.currentness_walk(self._realm, tenant_id=self._tenant)
        for act in acts:
            before = walk.judged
            if act.act == "citations":
                self.judge(act.citations)
                charge(act, len(act.citations))
                continue
            ref = act.ref if act.ref is not None else {}
            if act.act == "transform":
                self._transform(ref, str(act.operator), act.pointer, walk)
            elif act.act == "condition":
                self._condition(ref, act.pointer, walk)
            else:
                self._current(ref, _KIND_OF[act.act], act.pointer, walk)
            charge(act, walk.judged - before)

    def judge(self, citations: Sequence[Citation]) -> None:
        try:
            self._rules.judge_citations(self._realm, citations, tenant_id=self._tenant)
        except RuleRefusal as error:
            if error.kind == "unavailable":
                raise RuntimeRefusal("unavailable", error.code, error.pointer) from None
            raise RuntimeRefusal("invalid", error.code, error.pointer) from None
