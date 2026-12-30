"""The semantic bodies as the current-eligibility owner reads a chain (synthetic realm only).

``ArtifactChain`` answers the ports of ``engine.semantic_eligibility`` from one selection's bodies.
It is the shared ``JourneyChain`` of the C202 journey, told which of these bodies is which."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from engine.semantic_eligibility import CompiledHeld, DecidedSubject, JoinHeld
from engine.synthetic.review_journey import PopulatedFixture
from tests.engine.synthetic.mutations import Selection
from tests.engine.synthetic.semantic_artifacts.support import bodies_of
from tests.support.semantic_eligibility import EFFECT, PROMOTER, RECORDED, JourneyChain

ACTIVATION, PROMOTION, MANIFEST = "nyc-activation", "nyc-promotion", "nyc-closure"
CHAIN = ("nyc-program", MANIFEST, "nyc-compile", "nyc-mapping")


class ArtifactChain(JourneyChain):
    def compiled(self, realm: str, tenant_id: str, program_ref: Mapping[str, Any]) -> Any:
        if self._exact(realm, tenant_id, program_ref) is None:
            return None
        return CompiledHeld(*(self.held(name) for name in CHAIN))

    def require_program_current(
        self, realm: str, tenant_id: str, program_ref: Mapping[str, Any], now: datetime
    ) -> None:
        """The closure is ``owner:closure``'s; here no pinned body has changed."""

    def profile_review(self, realm: str, tenant_id: str, profile_ref: Mapping[str, Any]) -> Any:
        found = self._exact(realm, tenant_id, profile_ref)
        return None if found is None else self._decided(found, "nyc-profile-review")

    def join(
        self, realm: str, tenant_id: str, contract_ref: Mapping[str, Any], now: datetime
    ) -> Any:
        found = self._exact(realm, tenant_id, contract_ref)
        if found is None:
            return None
        name = found.removeprefix("join-")
        decided: DecidedSubject = self._decided(f"proposal-{name}", f"review-{name}")
        return JoinHeld(self.held(found), decided)

    def may_promote(
        self, realm: str, tenant_id: str, promoter_id: str, authority_ref: Mapping[str, Any],
        scope: Mapping[str, Any], effect: str, now: datetime,
    ) -> Any:  # fmt: skip
        return (promoter_id, authority_ref["id"], effect) == (PROMOTER, "nyc-authority", EFFECT)

    def may_review(
        self, realm: str, tenant_id: str, reviewer_id: str, authority_ref: Mapping[str, Any],
        role: str, now: datetime,
    ) -> Any:  # fmt: skip
        held = (reviewer_id, authority_ref["id"], role)
        return held == ("scenario-reviewer", "nyc-review-authority", "semantic-reviewer")


def artifact_chain(selection: Selection, contracts: PopulatedFixture) -> ArtifactChain:
    records = {held.id: dict(held.body) for held in bodies_of(selection, contracts)}
    chain = ArtifactChain(records, authors={PROMOTION: PROMOTER})
    chain.recorded = {"nyc-replay": RECORDED, PROMOTION: RECORDED}
    chain.head = chain.ref(ACTIVATION)
    return chain
