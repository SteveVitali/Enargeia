"""The profile admission boundary: the guard order a source profile passes before its owners may
activate it (D203 §2; the ``profile_cases`` oracle of ``D203-fixtures.json``).

``admission_outcome`` asks the owners in the fixed order of ``ADMISSION_GUARDS``: current
authority, exact schema/metadata/epoch compatibility, every required field binding, the
grain/key contract, the profile review and the exact program evaluation. Each guard is answered
only by its owner (``AdmissionOwners``) with the exact receipt that proves it or ``None``. The
first missing receipt is the outcome ``blocked:<guard>``, so current authority always wins. Only
when every owner answers is the outcome ``eligible_for_owner_activation``, carrying the receipts
in guard order: eligibility for the owners' own activation acts, never an activation, a profile
registration or a source admission.

A receipt is bound to what it proves (ADR-235 §6): an ``AdmissionReceipt`` names its guard, the
realm, the tenant and the exact profile version, and cites one exact versioned receipt ref that is
neither the profile itself nor the receipt of another guard, and never of the profile's own kind
(``SemanticMappingProfile``: any version, any id; ADR-236 §1). Anything else is refused
(``receipt_not_exact``, ``receipt_guard_differs``, ``receipt_scope_differs``,
``receipt_profile_differs``, ``receipt_is_the_profile``, ``receipt_is_a_profile``,
``receipt_reused``): one ref can never stand for every guard. The packet pins no receipt kind per
guard, so any other kind is the owner's word: owners are trusted on it (D-PROOF01A-3). The
profile is an exact versioned ``SemanticMappingProfile`` ref (``profile_ref_not_exact``,
``profile_ref_kind``) and the realm and tenant are named (``scope_missing``). There are no
client-supplied facts: a Boolean is refused, and an owner that fails leaves the outcome unknown
(its error propagates). With no owners connected (``owners=None``, the shipped runtime) the
outcome is ``unavailable:admission_owners_not_connected``, never a guard verdict.

The eight D203 activation steps are not all asked here: ``AdmissionOutcome.unchecked_steps``
names those no guard answers (population and temporal coverage, the complete dependency closure,
and evaluation, replay, impact and the final current-activation-authority re-check), so a positive
outcome never reads as complete activation readiness (D-PROOF01A-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from engine.ontology import ContractRef

from .registry_rows import WorkloadError
from .vocabulary import ADMISSION_GUARDS, ELIGIBLE, PROFILE_KIND, UNAVAILABLE, UNCHECKED_STEPS


@dataclass(frozen=True, slots=True)
class AdmissionReceipt:
    """One owner's answer to one guard for one exact profile version in one realm and tenant."""

    guard: str
    realm: str
    tenant_id: str
    profile_ref: ContractRef
    receipt_ref: ContractRef


class AdmissionOwners(Protocol):
    """The owners of each guard; ``receipt`` answers one guard for one exact profile version."""

    def receipt(
        self, guard: str, realm: str, tenant_id: str, profile_ref: ContractRef, now: datetime
    ) -> AdmissionReceipt | None: ...


class AdmissionRefusal(WorkloadError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class AdmissionOutcome:
    outcome: str
    receipts: tuple[tuple[str, ContractRef], ...]
    unchecked_steps: tuple[str, ...] = UNCHECKED_STEPS

    @property
    def eligible(self) -> bool:
        return self.outcome == ELIGIBLE


def _checked(
    answer: object, guard: str, realm: str, tenant_id: str, profile_ref: ContractRef
) -> ContractRef:
    if type(answer) is not AdmissionReceipt:
        raise AdmissionRefusal("receipt_not_exact")
    receipt = answer.receipt_ref
    if type(receipt) is not ContractRef or not receipt.versioned:
        raise AdmissionRefusal("receipt_not_exact")
    if answer.guard != guard:
        raise AdmissionRefusal("receipt_guard_differs")
    if (answer.realm, answer.tenant_id) != (realm, tenant_id):
        raise AdmissionRefusal("receipt_scope_differs")
    if answer.profile_ref != profile_ref:
        raise AdmissionRefusal("receipt_profile_differs")
    if receipt == profile_ref:
        raise AdmissionRefusal("receipt_is_the_profile")
    if receipt.kind == PROFILE_KIND:
        # Another version, or another profile: a profile never proves a guard (ADR-236 §1).
        raise AdmissionRefusal("receipt_is_a_profile")
    return receipt


def admission_outcome(
    owners: AdmissionOwners | None,
    realm: str,
    tenant_id: str,
    profile_ref: ContractRef,
    now: datetime,
) -> AdmissionOutcome:
    """The guard-ordered outcome for ``profile_ref`` (module docstring)."""
    if type(profile_ref) is not ContractRef or not profile_ref.versioned:
        raise AdmissionRefusal("profile_ref_not_exact")
    if profile_ref.kind != PROFILE_KIND:
        raise AdmissionRefusal("profile_ref_kind")
    if type(realm) is not str or not realm or type(tenant_id) is not str or not tenant_id:
        raise AdmissionRefusal("scope_missing")
    if type(now) is not datetime or now.utcoffset() is None:
        raise AdmissionRefusal("naive_time")
    if owners is None:
        return AdmissionOutcome(UNAVAILABLE, ())
    receipts: list[tuple[str, ContractRef]] = []
    for guard in ADMISSION_GUARDS:
        answer = owners.receipt(guard, realm, tenant_id, profile_ref, now)
        if answer is None:
            return AdmissionOutcome(f"blocked:{guard}", tuple(receipts))
        receipt = _checked(answer, guard, realm, tenant_id, profile_ref)
        if any(receipt == seen for _, seen in receipts):
            raise AdmissionRefusal("receipt_reused")
        receipts.append((guard, receipt))
    return AdmissionOutcome(ELIGIBLE, tuple(receipts))
