"""The profile admission boundary: the guard order a source profile passes before its owners may
activate it (D203 §2; the ``profile_cases`` oracle of ``D203-fixtures.json``).

``admission_outcome`` asks the owners in the fixed order of ``ADMISSION_GUARDS``: current
authority, exact schema/metadata/epoch compatibility, every required field binding, the
grain/key contract, the profile review and the exact program evaluation. Each guard is answered
only by its owner (``AdmissionOwners``) with the exact receipt that proves it (a versioned
``ContractRef``) or ``None``. The first missing receipt is the outcome ``blocked:<guard>``, so
current authority always wins. Only when every owner answers is the outcome
``eligible_for_owner_activation``, carrying the receipts in guard order: eligibility for the
owners' own activation acts, never an activation, a profile registration or a source admission.

There are no client-supplied facts: a Boolean or any value that is not an exact receipt from the
owner is refused (``receipt_not_exact``), and an owner that fails leaves the outcome unknown (its
error propagates). With no owners connected (``owners=None``, the shipped runtime) the outcome is
``unavailable:admission_owners_not_connected``, never a guard verdict. The later guards of the
D203 order (population/temporal coverage, dependency closure, replay and impact) belong to their
owners and are not evaluated here (ADR-234 §6, D-PROOF01A-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from engine.ontology import ContractRef

from .registry_rows import WorkloadError
from .vocabulary import ADMISSION_GUARDS, ELIGIBLE, UNAVAILABLE


class AdmissionOwners(Protocol):
    """The owners of each guard; ``receipt`` answers one guard for one exact profile version."""

    def receipt(
        self, guard: str, realm: str, tenant_id: str, profile_ref: ContractRef, now: datetime
    ) -> ContractRef | None: ...


class AdmissionRefusal(WorkloadError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class AdmissionOutcome:
    outcome: str
    receipts: tuple[tuple[str, ContractRef], ...]

    @property
    def eligible(self) -> bool:
        return self.outcome == ELIGIBLE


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
    if type(now) is not datetime or now.utcoffset() is None:
        raise AdmissionRefusal("naive_time")
    if owners is None:
        return AdmissionOutcome(UNAVAILABLE, ())
    receipts: list[tuple[str, ContractRef]] = []
    for guard in ADMISSION_GUARDS:
        answer = owners.receipt(guard, realm, tenant_id, profile_ref, now)
        if answer is None:
            return AdmissionOutcome(f"blocked:{guard}", tuple(receipts))
        if type(answer) is not ContractRef or not answer.versioned:
            raise AdmissionRefusal("receipt_not_exact")
        receipts.append((guard, answer))
    return AdmissionOutcome(ELIGIBLE, tuple(receipts))
