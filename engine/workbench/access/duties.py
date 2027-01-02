"""The inherited H5 manual-duty register: all 28 duties, M01-M28, exactly as H5 §4 states them.

Each row is the duty's identifier and title (E201 ``/inherited_manual_duties``), its trigger and
accountable owner (the first cell of its H5 §4 table row: the text before its last ``"; "`` and
the text after it, without the closing period) and whether E201 lands it on the later customer
service (``Access & obligations / Later customer service``): those duties stay visible and
gated, their handlers retained and their prerequisites missing; no commercial execution follows
(H5 §4, E201 §5 "Access & obligations").
``tests/engine/workbench/operator_surfaces/test_duty_register.py`` checks every value
against the SHA-256-pinned H5 and E201 bytes, so this table cannot drift.

The denominator is fixed: a duty never leaves the register, whatever its work items (E201
``/fixed_denominator_rule``).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Duty:
    duty_id: str
    title: str
    trigger: str
    owner_role: str
    later_customer_service: bool


# The pinned sources this table is checked against.
H5_PATH: Final = "docs/design/H5_operator-workflows-and-bounded-maintenance.md"
H5_SHA256: Final = "cf46041c88c59dcffb081b9b5cc3e7574f2de3222caf4d7cbaa4906219686d58"
CAPABILITIES_PATH: Final = "docs/design/engine-phase2/E201-capabilities.json"
CAPABILITIES_SHA256: Final = "e905a74714e54d9823a496b396f30a81bbd01fd0bc240a399ad886f8b23ca453"

_ROWS: Final = (
    (
        "M01",
        "Source/use admission",
        "New source, use, recipient, processor, field or expiry",
        "F1 source assessor, founder only for reserved transaction/scope decisions",
        False,
    ),
    (
        "M02",
        "Terms/policy drift",
        "Contrary terms, withdrawal, expiry or changed purpose",
        "F1/F6 policy owner",
        False,
    ),
    (
        "M03",
        "Schema/representation or meaning drift",
        "Invalid field/type/key/enum",
        "F2 parser owner with F4 semantic reviewer",
        False,
    ),
    (
        "M04",
        "Coverage, fetch and source epoch",
        "Partial/failed run, stale cadence, key/count shift, replacement/fiscal boundary",
        "F2 operations owner",
        False,
    ),
    (
        "M05",
        "Ambiguity/native identity adjudication",
        "Conflicting supported references, histories or proposed link",
        "F4 semantic owner",
        False,
    ),
    (
        "M06",
        "Correction, split, reversal and reassignment",
        "Verified mapping/identity/event mistake",
        "F3/F4/F5 semantic owner with G2 writer",
        False,
    ),
    (
        "M07",
        "Private feedback/current evidence support",
        "Customer disputes result or private attention save",
        "H5 scoped support, F4 only for independent factual review",
        True,
    ),
    (
        "M08",
        "Labels, sampling and quality review",
        "Scheduled evaluation, disagreement or corrected source/label",
        "I1/F4 owner",
        False,
    ),
    (
        "M09",
        "Retention, suppression and no-tombstone cleanup",
        "Exact deadline/directive or privacy request",
        "F6 custodian with G3/G5 layer owners",
        False,
    ),
    (
        "M10",
        "Copy repair, required notices and failed reach",
        "Correction/withdrawal/security/billing duty or transport failure",
        "F6/H2 notice owner",
        False,
    ),
    (
        "M11",
        "Tenant access/credential/privacy administration",
        "Owner security request, closure or unauthorized access",
        "G3 account/security owner",
        False,
    ),
    (
        "M12",
        "Recovery and incident break-glass",
        "Lost factor/compromised mailbox, host/controller/key",
        "G3 security owner and G5 offline custodian",
        False,
    ),
    (
        "M13",
        "Purchase/payment/provider reconciliation",
        "Pending/unknown/conflicting receipt or activation failure",
        "H2 billing owner",
        True,
    ),
    (
        "M14",
        "Refund, dispute or source-withdrawal remedy",
        "Customer review request, duplicate charge, permanent scope loss or verified dispute",
        "authorized H2 billing decision owner",
        True,
    ),
    (
        "M15",
        "Cancellation versus closure",
        "Owner cancel request, unknown renewal-boundary effect",
        "H2 billing owner",
        True,
    ),
    (
        "M16",
        "Offer, coverage and standard-service change",
        "Price/support/terms/coverage change or repeated mismatch",
        "H2/G6 product owner with F1/G7",
        True,
    ),
    (
        "M17",
        "Analytics and evidence collection",
        "New funnel metric/participant observation, consent/retention change",
        "H2/I3 with G3/F1",
        False,
    ),
    (
        "M18",
        "Usage/cost/invoice anomaly",
        "Customer quota conflict, meter mismatch, bill surprise or missing telemetry",
        "G6/G2 accounting owner",
        False,
    ),
    (
        "M19",
        "Budget/workload revision",
        "Warning, hard safety limit, growing tail or emergency reserve exhausted",
        "G6 authorized budget owner",
        False,
    ),
    (
        "M20",
        "Support intake, failed notice channel and repeat rescue",
        "Help request/intake failure/owner absence",
        "H5 support owner",
        True,
    ),
    (
        "M21",
        "Recurring rights/dependency/security upkeep",
        "Each run current checks; proposed monthly review and immediate material advisory/expiry",
        "F1/G3/G5/G7 owners",
        False,
    ),
    (
        "M22",
        "Bounded deterministic or agent repair",
        "Scoped reproducible failure",
        "G4 engineering author, H5 repair coordinator, independent semantic reviewer",
        False,
    ),
    (
        "M23",
        "Private deployment/canary/rollback",
        "Approved release/config/patch",
        "G5 release owner/deployer",
        False,
    ),
    (
        "M24",
        "Migration, backfill and irreversible contract",
        "Schema/runtime/storage upgrade",
        "G2/G5 custodian",
        False,
    ),
    (
        "M25",
        "Restore/replay/readmission",
        "Data loss, stale snapshot, missing effect/intent or control distrust",
        "G5 recovery custodian with F1/F6/G3",
        False,
    ),
    (
        "M26",
        "Public docs/release/stewardship",
        "Initial docs artifact or later expressly selected kit/update/advisory",
        "G7 publication owner with G3/F1",
        True,
    ),
    (
        "M27",
        "Weekly triage, incident review and backlog",
        "Attended work window, incident transition or oldest obligation",
        "H5 incident owner with row owners",
        False,
    ),
    (
        "M28",
        "Feature/source addition and standard-product fit",
        "Repeated cohort request or maintenance burden threatens value",
        "G6/E2/H2 product owner",
        False,
    ),
)

DUTIES: Final = tuple(Duty(*row) for row in _ROWS)
DUTY_IDS: Final = tuple(d.duty_id for d in DUTIES)

__all__ = [
    "CAPABILITIES_PATH",
    "CAPABILITIES_SHA256",
    "DUTIES",
    "DUTY_IDS",
    "H5_PATH",
    "H5_SHA256",
    "Duty",
]
