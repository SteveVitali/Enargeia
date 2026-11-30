"""Durable-execution test support: the pinned G4 contract, a test witness and plan builders.

``g4_contract()`` reads the committed G4 production-jobs contract through the codec's pinned
loader (the pin is the original file SHA-256 the J1 schema catalog records). ``AvailableWitness``
stands in for the current-control service in isolated fixtures only; production code has no such
witness. The builders return valid synthetic values a test varies with ``dataclasses.replace``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

from engine.codec import load_pinned_views
from engine.control import CONTROL_UNAVAILABLE
from engine.execution import (
    CurrentContext,
    Dependency,
    JobPlan,
    Limits,
    RecordAuthority,
    Usage,
)

from .paths import REPO_ROOT

G4_CONTRACT = "docs/design/G4_artifacts/P01_contract.json"
# The original file SHA-256 pinned by the J1 schema catalog for every G4 record type.
G4_CONTRACT_SHA256 = "40199ce9074a9c87e21dba32db9ba2e13d48343608778532c049685b59fd4b3e"
T0 = datetime(2026, 1, 1, tzinfo=UTC)  # future-ok: synthetic: fixture instant
DIGEST = "a" * 64


@cache
def g4_contract() -> Any:
    """The plain (stdlib) view of the pinned G4 contract."""
    data = (REPO_ROOT / G4_CONTRACT).read_bytes()
    return load_pinned_views(data, G4_CONTRACT_SHA256, G4_CONTRACT).plain


class AvailableWitness:
    """Isolated-fixture stand-in for the current-control witness: available for every tenant,
    and bound to whatever connection and scope asks (``engine.control.serves`` refuses an
    unbound witness other than the unavailable sentinel, ADR-113 §8)."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        return True

    def bound_to(self, connection: object, scope_id: str) -> bool:
        return True


class RaisingWitness:
    """A witness whose service fails: the kernel must treat it as unavailable."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        raise TimeoutError("current-control service timed out")


def limits(
    *,
    expires_at: datetime | None = None,
    cash_minor_units: int | None = None,
    cash_currency: str | None = None,
    **counts: int,
) -> Limits:
    """Approved limits: 5 attempts and 10 of every other counted dimension unless given."""
    base = {
        "attempts": 5,
        "requests": 10,
        "input_bytes": 10,
        "decoded_bytes": 10,
        "output_bytes": 10,
        "records": 10,
        "tool_calls": 10,
        "model_calls": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "child_jobs": 3,
        "effect_units": 10,
        "review_seconds": 10,
    }
    base.update(counts)
    return Limits(
        base,
        cash_minor_units,
        cash_currency,
        900,
        "adoption:fixture",
        expires_at or T0 + timedelta(days=3650),
    )


def attempt(**counts: int) -> Usage:
    """One attempt's worst-case usage: one attempt plus the given counts."""
    return Usage.of(attempts=1, **counts)


def plan(
    job_id: str = "job-a",
    *,
    scope_id: str = "s1",
    tenant_id: str | None = "t1",
    effect_key: str | None = None,
    ledger_id: str | None = None,
    parent: str | None = None,
    cancellation: str | None = None,
    lease_key: str = "lease-a",
    dependencies: tuple[Dependency, ...] = (),
    approved: Limits | None = None,
    created_at: datetime | None = None,
    deadline: timedelta = timedelta(days=3000),
    payload_digest: str = DIGEST,
) -> JobPlan:
    created = created_at or T0
    return JobPlan(
        job_id=job_id,
        kind="acquire",
        scope_id=scope_id,
        tenant_id=tenant_id,
        effect_key=effect_key or f"effect-{job_id}",
        payload_ref=f"payload-{job_id}",
        payload_digest=payload_digest,
        contract_refs=("urn:enargeia:schema:G4:1.0.0#/$defs/JobSpec",),
        dependencies=dependencies,
        authority_ref="authority:fixture",
        budget_ledger_id=ledger_id or f"ledger-{parent or job_id}",
        limits=approved or limits(),
        created_at=created,
        not_before=created,
        deadline_at=created + deadline,
        lease_key=lease_key,
        parent_job_id=parent,
        cancellation_scope_id=cancellation or f"cancel-{parent or job_id}",
    )


def context(
    scope_id: str = "s1", policy_epoch: int = 0, *, available: bool = True, tenant_id: str = "t1"
) -> CurrentContext:
    witness = AvailableWitness() if available else CONTROL_UNAVAILABLE
    return CurrentContext(witness, scope_id, policy_epoch, tenant_id)


AUTHORITY = RecordAuthority("vr-policy", "vr-retention")
