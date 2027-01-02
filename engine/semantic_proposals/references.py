"""``ProposalProfileReferences``: the production answer for a profile's proposal references.

A C202 ``SemanticMappingProfile`` cites ``mapping_proposal_refs`` and
``joinability_proposal_refs`` that SEM01B resolves through its ``ProfileReferences`` seam
(D-SEM01B-7). This adapter answers exactly those two members from the recorded proposals of the
tenant (exact kind, ID, version and digest: never another version), and only while that version
is its record's head, reviewable or approved (``proposed`` or ``reviewed``: never a draft, a
rejected or needs-evidence version, a superseded version or an ``opportunity_only`` join,
ADR-189 §5) and servable now (its ``current_use`` at its registry's clock: what a read of it
would serve, ADR-190 §1). A proposal cites its profile and the profile may list the proposal in
turn: a profile version that only lists proposals never supersedes the version they cite
(``checks.PROFILE_LISTING_MEMBERS``), so listing a servable proposal never withdraws it. Unknown
control is ``unavailable`` (503), never a silent ``False``. Every other member goes to the
reference seam it wraps (``None``: nothing else resolves). It closes the proposal legs of
D-SEM01B-7; the assurance policy and workload binding legs stay with their owners.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from engine.semantic_knowledge import KnowledgeRefusal, ProfileReferences
from engine.semantic_rules import same

from .joins import JoinabilityProposals
from .mappings import MappingProposals
from .records import ProposalRefusal, RecordState

# The head lifecycles a profile may cite: reviewable or approved.
CITABLE: frozenset[str] = frozenset({"proposed", "reviewed"})


def _citable(
    state: RecordState | None,
    value: Mapping[str, Any],
    servable: Callable[[RecordState], None],
) -> bool:
    if state is None or state.lifecycle not in CITABLE or not same(state.head.ref, value):
        return False
    try:
        servable(state)
    except ProposalRefusal as refusal:
        if refusal.kind == "unavailable":
            raise KnowledgeRefusal("unavailable", refusal.code) from None
        return False
    return True


class ProposalProfileReferences:
    def __init__(
        self,
        mappings: MappingProposals,
        joins: JoinabilityProposals,
        others: ProfileReferences | None = None,
    ) -> None:
        self.mappings = mappings
        self.joins = joins
        self.others = others

    def resolves(self, realm: str, tenant_id: str, member: str, value: Mapping[str, Any]) -> bool:
        identifier = str(value.get("id"))
        if member == "mapping_proposal_refs":
            if self.mappings.resolve(realm, value, tenant_id=tenant_id) is None:
                return False
            now: datetime = self.mappings.clock()
            return _citable(
                self.mappings.proposal(realm, identifier, tenant_id=tenant_id),
                value,
                lambda s: self.mappings.current_use(realm, tenant_id, s, now),
            )
        if member == "joinability_proposal_refs":
            if self.joins.resolve(realm, value, tenant_id=tenant_id) is None:
                return False
            when: datetime = self.joins.clock()
            return _citable(
                self.joins.proposal(realm, identifier, tenant_id=tenant_id),
                value,
                lambda s: self.joins.current_use(realm, tenant_id, s.head.document(), when),
            )
        if self.others is None:
            return False
        return self.others.resolves(realm, tenant_id, member, value)
