"""The E201 ``ResourceState`` of a baseline comparison.

It names the exact comparison judged now, everything that stands between it and a scoped claim, each
recorded promotion proposal with how it stands now, its reviewer's reason, the impact it cites and
what the comparison named then and no longer does, and the bounded investigation of an unresolved
method: its next action and whether that still stands, and which of the evidence it holds is no
longer current, or ``investigation_unrecorded``. Each owed
duty is named once, by ``obligation_name``. The validator covers all of it, so a recorded proposal,
a lock or a lapsed standing changes it. Its one action is a promotion proposal, blocked for this
caller by whatever would refuse any proposal of theirs now.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import bounded_omission, obligation_name
from engine.method_comparison import Comparison, MethodComparisons

from ..capability_catalog import Catalog
from ..evaluation_runs import wire_ref
from ..registration import GrantScope
from ..resources import action, digest_of, wire_time

PROPOSAL_ROLE: Final = "independent evaluation reviewer"
_ELIGIBLE: Final = "eligible_scoped"


def recorded_results(
    comparisons: MethodComparisons, realm: str, tenant_id: str, comparison_id: str
) -> list[str]:
    """The proposals and investigations recorded on a comparison nobody can judge now: an owner's
    outage hides how each stands (``unjudged``), never that it was recorded or that it fell."""
    named = [
        f"proposal:{p.decision}:{p.fallen or 'unjudged'}:{p.arm_id}:{p.review.ref['id']}"
        for p in comparisons.proposals(realm, comparison_id, tenant_id=tenant_id)
    ]
    named += [
        f"investigation:{s.head.body['action']}:{s.investigation_id}"
        for s in comparisons.investigations(realm, comparison_id, tenant_id=tenant_id)
    ]
    return [bounded_omission(text) for text in named]


def comparison_omissions(
    comparisons: MethodComparisons, realm: str, comparison: Comparison, now: datetime
) -> list[str]:
    """What the read must keep naming (module docstring), each within the wire's 256 characters."""
    held, tenant = comparison.comparison_id, comparison.run.tenant_id
    named = list(comparison.omissions)
    for proposal in comparisons.proposals(realm, held, tenant_id=tenant):
        standing = comparisons.standing(realm, proposal, comparison, now)
        identifier, impact = proposal.review.ref["id"], proposal.review.body["impact_ref"]
        named += [
            f"proposal:{proposal.decision}:{standing}:{proposal.arm_id}:{identifier}",
            f"proposal_reason:{identifier}:{proposal.reason}",
            f"proposal_impact:{identifier}:{impact['kind']}:{impact['id']}@{impact['version']}",
        ]
        named += [
            f"proposal_omission:{identifier}:{text}"
            for text in proposal.omissions
            if text not in comparison.omissions
        ]
        named += [obligation_name(ref) for ref in proposal.obligations]
    investigations = comparisons.investigations(realm, held, tenant_id=tenant)
    for state in investigations:
        named.append(f"investigation:{state.head.body['action']}:{state.investigation_id}")
        study = state.head.body["next_study_ref"]
        if study is not None:
            named.append(f"next_study:{study['id']}:{study['version']}")
        blocker = comparisons.next_action_blocker(realm, state, comparison, now)
        if blocker is not None:
            named.append(f"{blocker}:{state.investigation_id}")
        named += [
            f"investigation_not_current:{state.investigation_id}:{text}"
            for text in comparisons.basis_changes(realm, state, comparison)
        ]
    if not investigations and comparison.eligibility != _ELIGIBLE:
        named.append("investigation_unrecorded")
    return list(dict.fromkeys(bounded_omission(text) for text in named))


def comparison_state(
    comparison: Comparison,
    omissions: Sequence[str],
    grant: GrantScope,
    now: datetime,
    operations: Catalog,
    blocked: str | None,
) -> dict[str, Any]:
    heads = tuple(wire_ref(ref) for arm in comparison.arms
                  for ref in (arm.outcome.binding.ref, arm.readout_ref))  # fmt: skip
    served = digest_of([dict(comparison.ref), list(omissions)])[:32]
    return {
        "ref": wire_ref(comparison.ref).wire(),
        "etag": f'"{served}-{comparison.ref["version"]}"',
        "lifecycle": comparison.eligibility,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": [
            action(
                operations,
                grant,
                "c201_ui18_4",
                None if blocked is None else bounded_omission(blocked),
                PROPOSAL_ROLE,
                tuple(dict.fromkeys(heads)),
            )
        ],
        "links": [
            {
                "rel": "evaluation",
                "operation_id": "sem_c07_2",
                "resource_id": str(arm.outcome.binding.ref["id"]),
            }
            for arm in comparison.arms
        ],
    }
