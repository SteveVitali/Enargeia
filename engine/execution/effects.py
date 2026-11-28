"""Logical effect identity: one effect key, one immutable fingerprint, one current result.

The effect key and the full immutable logical-request fingerprint survive every retry and
restart. Under the same key the fingerprint is compared first: a different fingerprint is a
conflict even when the earlier effect was accepted; an identical accepted effect returns its
prior result and is never rebound; only an unaccepted identical effect may be rebound, after
full current revalidation, as the next recovery revision of the same staging row (G4 persistence
bridge ``stage_recovery``). A genuinely different correction is a new logical effect with its own
key, parent lineage and newly authorized budget, never a new key to escape a retry.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .refusals import ExecutionRefusal

StagingState = Literal["staged", "accepted", "rejected", "quarantined"]
Resolution = Literal["new", "prior_result", "rebind"]


@dataclass(frozen=True, slots=True)
class EffectRecord:
    """The current row of one logical effect: its key, fingerprint, state and revision."""

    effect_key: str
    fingerprint: str
    state: StagingState
    recovery_revision: int = 0
    result_ref: str | None = None


def resolve_effect(existing: EffectRecord | None, effect_key: str, fingerprint: str) -> Resolution:
    """Decide what a request under ``effect_key`` with ``fingerprint`` may do."""
    if existing is None:
        return "new"
    if existing.effect_key != effect_key:
        raise ExecutionRefusal("effect_mismatch", "the record belongs to another effect key")
    if existing.fingerprint != fingerprint:
        raise ExecutionRefusal("effect_conflict", "same effect key, different logical request")
    if existing.state == "accepted":
        return "prior_result"
    return "rebind"


def next_recovery_revision(
    existing: EffectRecord, fingerprint: str, *, revalidated: bool, revalidated_fingerprint: str
) -> int:
    """The recovery revision of a permitted rebind of an unaccepted identical effect.

    ``revalidated`` is the outcome of the complete current head, lineage, impact and policy
    revalidation; ``revalidated_fingerprint`` is the logical request it produced. A changed
    request stops with a conflict.
    """
    if existing.state == "accepted":
        raise ExecutionRefusal("accepted_never_rebound", "an accepted effect keeps its binding")
    if existing.fingerprint != fingerprint or revalidated_fingerprint != fingerprint:
        raise ExecutionRefusal("effect_conflict", "revalidation changed the logical request")
    if not revalidated:
        raise ExecutionRefusal("revalidation_required", "rebind needs full current revalidation")
    return existing.recovery_revision + 1
