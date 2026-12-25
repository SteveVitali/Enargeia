"""``ProposalProfileReferences``: the production answer for a profile's proposal references.

A C202 ``SemanticMappingProfile`` cites ``mapping_proposal_refs`` and
``joinability_proposal_refs`` that SEM01B resolves through its ``ProfileReferences`` seam
(D-SEM01B-7). This adapter answers exactly those two members from the recorded proposals of the
tenant (exact kind, ID, version and digest: never another version), and only while that version
is its record's head and reviewable or approved (``proposed`` or ``reviewed``: never a draft, a
rejected or needs-evidence version, a superseded version or an ``opportunity_only`` join, ADR-189
§5), and passes every other member to the reference seam it wraps (``None``: nothing else
resolves). It closes the proposal legs of D-SEM01B-7; the assurance policy and workload binding
legs stay with their owners.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from engine.semantic_knowledge import ProfileReferences
from engine.semantic_rules import same

from .joins import JoinabilityProposals
from .mappings import MappingProposals
from .records import RecordState

# The head lifecycles a profile may cite: reviewable or approved.
CITABLE: frozenset[str] = frozenset({"proposed", "reviewed"})


def _citable(state: RecordState | None, value: Mapping[str, Any]) -> bool:
    return state is not None and state.lifecycle in CITABLE and same(state.head.ref, value)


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
            return _citable(self.mappings.proposal(realm, identifier, tenant_id=tenant_id), value)
        if member == "joinability_proposal_refs":
            if self.joins.resolve(realm, value, tenant_id=tenant_id) is None:
                return False
            return _citable(self.joins.proposal(realm, identifier, tenant_id=tenant_id), value)
        if self.others is None:
            return False
        return self.others.resolves(realm, tenant_id, member, value)
