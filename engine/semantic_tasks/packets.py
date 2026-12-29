"""``IntakePackets``: the ``Packets`` seam over the one semantic packet intake.

A task's ``packet_ref`` names a packet the C202 consumer (``engine.semantic_intake``) recorded:
exactly its kind, envelope ID, packet schema version and fingerprint. The packet is served only
with its latest intake ``ConsumerReceipt`` when that receipt is ``accepted`` and the packet's
recorded use is permitted now (``SemanticIntake.use_state``); otherwise the reason. Nothing here
reads a packet's content for meaning: the broker hands sections to a method as data only.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from engine.semantic_intake import IntakeRefusal, SemanticIntake

from .records import PacketView, TaskRefusal


class IntakePackets:
    """The ``Packets`` seam over ``SemanticIntake`` (module docstring)."""

    def __init__(self, intake: SemanticIntake) -> None:
        self.intake = intake

    def packet(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> PacketView | str:
        state = self.intake.packet(realm, str(ref.get("id")), tenant_id=tenant_id)
        if state is None:
            return "absent"
        document = state.document()
        recorded = state.ref
        if (
            ref.get("kind") != recorded["kind"]
            or ref.get("version") != recorded["version"]
            or ref.get("digest") != recorded["digest"]["hex"]
        ):
            return "not_exact"
        latest = next((r for r in reversed(state.intake_receipts) if r.status != "duplicate"), None)
        if latest is None or latest.status != "accepted":
            return "receipt_not_accepted"
        try:
            use = self.intake.use_state(realm, tenant_id, document, now)
        except IntakeRefusal as refusal:
            if refusal.kind == "unavailable":
                raise TaskRefusal("unavailable", refusal.code) from None
            return f"use_{refusal.code}"
        if use != "permit":
            return f"use_{use}"
        receipt: dict[str, Any] = dict(latest.document)
        return PacketView(document, receipt)
