"""``ProposalProfileReferences``: the production answer for a profile's proposal references.

A C202 ``SemanticMappingProfile`` cites ``mapping_proposal_refs`` and
``joinability_proposal_refs`` that SEM01B resolves through its ``ProfileReferences`` seam
(D-SEM01B-7). This adapter answers exactly those two members from the recorded proposals of the
tenant (exact kind, ID, version and digest: never another version) and passes every other member
to the reference seam it wraps (``None``: nothing else resolves). It closes the proposal legs of
D-SEM01B-7; the assurance policy and workload binding legs stay with their owners.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from engine.semantic_knowledge import ProfileReferences

from .joins import JoinabilityProposals
from .mappings import MappingProposals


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
        if member == "mapping_proposal_refs":
            return self.mappings.resolve(realm, value, tenant_id=tenant_id) is not None
        if member == "joinability_proposal_refs":
            return self.joins.resolve(realm, value, tenant_id=tenant_id) is not None
        if self.others is None:
            return False
        return self.others.resolves(realm, tenant_id, member, value)
