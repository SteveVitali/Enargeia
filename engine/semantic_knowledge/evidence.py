"""The production ``EvidenceSource``: evidence views read through ``engine.semantic_intake``.

``IntakeEvidence`` answers a profile's ``packet_ref`` with the tenant's recorded C202
``SemanticEvidenceView`` named exactly by it (ID, version, kind, digest) and the view's
lifecycle, after the intake owner judges the parent packet's use again now; it never reads a
packet's content or contacts a source (ADR-178 §3).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from engine.semantic_intake import EvidenceViews, IntakeRefusal, SemanticIntake

from .documents import same_ref
from .records import KnowledgeRefusal


class IntakeEvidence:
    def __init__(self, intake: SemanticIntake, views: EvidenceViews) -> None:
        self.intake = intake
        self.views = views

    def view(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> tuple[Mapping[str, Any], str] | None:
        state = self.views.view(realm, str(ref["id"]), tenant_id=tenant_id)
        if state is None or not same_ref(state.ref, ref):
            return None
        packet = self.intake.packet(realm, state.packet_id, tenant_id=tenant_id)
        if packet is None:
            return None
        try:
            use = self.intake.use_state(realm, tenant_id, packet.document(), now)
        except IntakeRefusal as refusal:
            if refusal.kind == "unavailable":
                raise KnowledgeRefusal("unavailable", refusal.code) from None
            raise KnowledgeRefusal("forbidden", refusal.code) from None
        if use != "permit":
            raise KnowledgeRefusal("forbidden", "use_not_current")
        return state.document(), state.lifecycle
