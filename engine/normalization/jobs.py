"""The payload of a normalization job: exactly one D202 ``NormalizeRequest`` (D-RES01B-8).

A normalization job is a G4 job of the existing kind ``normalize`` whose payload reference starts
with ``normalization:`` and whose payload digest is the request's own ``normalize-effect/1``
fingerprint. The fingerprint covers what the run does (run, program, activation, inputs, base,
limits with their ``binding_ref``, root) and none of what only a claim can state (fence,
cancellation generation, inference clock, current use), so the job is admitted from the request
before it is claimed and stays bound to it through every later claim. The kernel refuses a job
admitted for another payload (``job_of_another_payload``).

Whether these jobs need a kind of their own is the operator's (D-SEM03B-5, D-EVAL02A-2): the
prefix tells them from the other owners' ``normalize`` jobs until then. Nothing here registers,
claims or finishes a job: the execution kernel does, under its caller's authority.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import CodecError, owner_digest
from engine.execution import JobPlan, Limits
from engine.schemas import D202

from .documents import FINGERPRINT_PROFILE
from .records import NormalizationRefusal

JOB_KIND: Final = "normalize"
PAYLOAD_PREFIX: Final = "normalization:"


def payload_of(request: Mapping[str, Any]) -> tuple[str, str]:
    """``(payload_ref, payload_digest)`` of the job that runs exactly ``request``. The digest is
    computed, never read from the request's own ``request_fingerprint``."""
    try:
        digest = owner_digest(FINGERPRINT_PROFILE, request).hex
    except (CodecError, ValueError, TypeError, KeyError):
        raise NormalizationRefusal("invalid", "request_malformed") from None
    return PAYLOAD_PREFIX + digest, digest


def job_plan(
    request: Mapping[str, Any],
    *,
    tenant_id: str,
    scope_id: str,
    authority_ref: str,
    limits: Limits,
    created_at: datetime,
    not_before: datetime,
    deadline_at: datetime,
    lease_key: str,
    parent_job_id: str | None,
) -> JobPlan:
    """The plan of the job that runs ``request`` in ``scope_id``. What the request states of its
    job (ID, effect key, root, cancellation scope) is taken from it; everything else is the
    admitting caller's. ``limits`` are the job's approved limits: the run's own are inside the
    payload, so the authority that admits the job admits exactly those."""
    payload_ref, payload_digest = payload_of(request)
    return JobPlan(
        job_id=request["job_id"],
        kind=JOB_KIND,
        scope_id=scope_id,
        tenant_id=tenant_id,
        effect_key=request["execution_request"]["effect_key"],
        payload_ref=payload_ref,
        payload_digest=payload_digest,
        contract_refs=(D202.uri,),
        dependencies=(),
        authority_ref=authority_ref,
        budget_ledger_id=request["root_budget_id"],
        limits=limits,
        created_at=created_at,
        not_before=not_before,
        deadline_at=deadline_at,
        lease_key=lease_key,
        parent_job_id=parent_job_id,
        cancellation_scope_id=request["cancellation_scope_id"],
    )
