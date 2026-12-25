"""The C202 ``EmissionRule`` owner: immutable, server-identified emission rule versions.

An emission rule is the logical emission ABI an edge names (C202 §15): an ``emit_assertion``, an
``emit_native_relation`` or an ``abstain``. ``EmissionRuleRegistry`` records each version once
under a server-assigned identity and digest (the rule owner's ``seal``), after the
one schema validator (``decode_c202``) and the rule owner's own judgment of every rule it cites
(the valid-extent rule and the support and contrary selectors, each a current recorded
``SemanticRule`` of the tenant) and of every expression citation (``judge_citations``). It is the
``EmissionRules`` seam of the mapping proposal owner (D-SEM01C-2): ``rule`` answers exactly the
version a ref names, never a newer one of the same ID. A changed emission is a new record. In
process (D-SEM02B-1); E201 has no emission-rule route, so the act is library-only (D-SEM02B-3).
"""

from __future__ import annotations

import threading
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from engine.semantic_rules import (
    RULE_KIND,
    CurrentnessWalk,
    RuleRefusal,
    SemanticRules,
    decode_c202,
    freeze,
    plain,
    same,
    scoped_id,
    seal,
    value_citations,
)

from .records import ProgramRefusal, Recorded
from .vocabulary import EMISSION_KIND

_RULE_MEMBERS = ("support_selector_refs", "contrary_selector_refs")
_EXPRESSIONS = {
    "emit_assertion": ("subject_expression", "value_expression"),
    "emit_native_relation": ("subject_expression", "target_expression"),
}


def _refusal(refusal: RuleRefusal) -> ProgramRefusal:
    return ProgramRefusal(refusal.kind, refusal.code, refusal.pointer)


class EmissionRuleRegistry:
    """The in-process registry of a tenant's emission rules (module docstring)."""

    def __init__(self, rules: SemanticRules) -> None:
        self._rules = rules
        self._lock = threading.Lock()
        self._records: dict[tuple[str, str, str], Recorded] = {}

    def _rule(
        self, realm: str, tenant_id: str, ref: Any, pointer: str, walk: CurrentnessWalk | None
    ) -> None:
        found = None
        if isinstance(ref, Mapping) and ref.get("kind") == RULE_KIND:
            found = self._rules.resolve(realm, ref, tenant_id=tenant_id)
        if found is None:
            raise ProgramRefusal("invalid", "emission_rule_ref_unresolved", pointer)
        try:
            judged = (
                self._rules.currentness(realm, found) if walk is None else walk.currentness(found)
            )
        except RuleRefusal as refusal:
            raise _refusal(refusal) from None
        if judged.unknown:
            raise ProgramRefusal("unavailable", "current_authority_unknown", pointer)
        if judged.omissions:
            raise ProgramRefusal("invalid", "emission_rule_ref_stale", pointer)

    def check(
        self,
        realm: str,
        tenant_id: str,
        body: Mapping[str, Any],
        *,
        walk: CurrentnessWalk | None = None,
    ) -> None:
        """Every rule and expression citation of a decoded emission body holds now (``walk``:
        the caller's one currentness walk of a compile, else a fresh judgment per rule)."""
        action = body["action"]
        if action["op"] == "abstain":
            return
        self._rule(realm, tenant_id, action["valid_extent_rule_ref"],
                   "/action/valid_extent_rule_ref", walk)  # fmt: skip
        for member in _RULE_MEMBERS:
            for i, ref in enumerate(action[member]):
                self._rule(realm, tenant_id, ref, f"/action/{member}/{i}", walk)
        try:
            for member in _EXPRESSIONS[action["op"]]:
                citations = value_citations(action[member], f"/action/{member}")
                self._rules.judge_citations(realm, citations, tenant_id=tenant_id)
        except RuleRefusal as refusal:
            raise _refusal(refusal) from None

    def create(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> Recorded:
        """Record one immutable emission rule version under a server-assigned identity (the
        client's ``artifact`` member is replaced)."""
        try:
            body = decode_c202(raw, EMISSION_KIND, "emission_schema_invalid")
        except RuleRefusal as refusal:
            raise _refusal(refusal) from None
        self.check(realm, tenant_id, body)
        record_id = scoped_id("emission", realm, tenant_id, command_id)
        sealed = seal(body, record_id, "1", EMISSION_KIND)
        recorded = Recorded(
            EMISSION_KIND, record_id, tenant_id, freeze(sealed["artifact"]), actor, command_id,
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
        """The tenant's emission rule ``ref`` names exactly, else ``None``."""
        if ref.get("kind") != EMISSION_KIND:
            return None
        found = self.record(realm, str(ref.get("id")), tenant_id=tenant_id)
        return found if found is not None and same(found.ref, ref) else None

    def rule(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any] | None:
        """The ``EmissionRules`` seam of ``engine.semantic_proposals`` (module docstring)."""
        found = self.resolve(realm, plain(ref), tenant_id=tenant_id)
        return None if found is None else found.document()
