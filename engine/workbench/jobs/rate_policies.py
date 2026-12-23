"""Rate-policy proposals (``c201_ui10_3``): append one immutable proposal for an origin.

The command decodes an E201 ``RatePolicyDraft`` (closed bounds; ``respect_retry_after`` is true),
resolves its origin (404), source-limit evidence and canary plan (422) exactly under the caller's
current scope through the connected ``RateReferences``, then appends the proposal with a
compare-and-set on ``expected_previous``: ``None`` only for the origin's first proposal, else
exactly its latest one (409). The origin is its stable identity (schema, kind and id): a new
version of it continues the same proposals, and each draft keeps the exact version it was resolved
at. A proposal grants nothing: no limit, policy, dispatch or budget reads
it, and an admitted tighter limit always wins.

Without ``RateReferences`` the command is not installed (a typed 503 before any append; the shipped
runtime). ``RatePolicyProposals`` is process-local and append-only per tenant, realm and origin: no
installed catalog row can hold this record type yet, so a restart loses the proposals (the durable
store is owed; the same standing as the ontology registry's, D-FUND05-1). The catalog has no read
route for a proposal, so the latest one is served as the prerequisite of the rate-state action.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Any, Final, Protocol

from ..commands import CommandRefusal, FieldReader, Invocation, OwnerResult, Progress, Ref
from ..registration import GrantScope
from ..resources import E201, digest_of

KIND: Final = "RatePolicyDraft"
# Field -> its E201 bounds (``None``: unbounded above).
_BOUNDS: Final = (
    ("max_concurrency", 1, 32),
    ("max_requests", 1, 10000),
    ("window_seconds", 1, 86400),
    ("minimum_delay_ms", 0, None),
)


class RateReferences(Protocol):
    """Whether an exact reference exists for the caller now (``None`` or any exception: unknown)."""

    def resolve(self, grant: GrantScope, role: str, ref: Ref) -> bool | None:
        """``role`` is ``origin``, ``source_limit_evidence`` or ``canary_plan``."""
        ...


@dataclass(frozen=True, slots=True)
class RatePolicyDraft:
    """An E201 ``RatePolicyDraft`` (closed decoding)."""

    origin_ref: Ref
    expected_previous: Ref | None
    max_concurrency: int
    max_requests: int
    window_seconds: int
    minimum_delay_ms: int
    source_limit_evidence_refs: tuple[Ref, ...]
    canary_plan_ref: Ref

    def wire(self) -> dict[str, Any]:
        previous = self.expected_previous
        return {
            "origin_ref": self.origin_ref.wire(),
            "expected_previous": None if previous is None else previous.wire(),
            "max_concurrency": self.max_concurrency,
            "max_requests": self.max_requests,
            "window_seconds": self.window_seconds,
            "minimum_delay_ms": self.minimum_delay_ms,
            "respect_retry_after": True,
            "source_limit_evidence_refs": [r.wire() for r in self.source_limit_evidence_refs],
            "canary_plan_ref": self.canary_plan_ref.wire(),
        }


def decode_rate_policy(plain: object, pointer: str = "/input") -> RatePolicyDraft:
    """The E201 ``RatePolicyDraft`` at ``pointer`` (400 with every field error otherwise)."""
    reader = FieldReader()
    names = ("origin_ref", "expected_previous", *(name for name, _, _ in _BOUNDS),
             "respect_retry_after", "source_limit_evidence_refs", "canary_plan_ref")  # fmt: skip
    got = reader.members(plain, pointer, names)
    origin = reader.ref(got.get("origin_ref"), f"{pointer}/origin_ref")
    previous = got.get("expected_previous")
    expected = None if previous is None else reader.ref(previous, f"{pointer}/expected_previous")
    counts: dict[str, int] = {}
    for name, minimum, maximum in _BOUNDS:
        value = got.get(name)
        if type(value) is not int:
            reader.fail(f"{pointer}/{name}", "type")
            continue
        if value < minimum or (maximum is not None and value > maximum):
            reader.fail(f"{pointer}/{name}", "range")
        counts[name] = value
    if got.get("respect_retry_after") is not True:
        reader.fail(f"{pointer}/respect_retry_after", "const")
    evidence = reader.refs(
        got.get("source_limit_evidence_refs"), f"{pointer}/source_limit_evidence_refs"
    )
    canary = reader.ref(got.get("canary_plan_ref"), f"{pointer}/canary_plan_ref")
    reader.done("rate_policy_shape")
    return RatePolicyDraft(
        origin_ref=origin,
        expected_previous=expected,
        source_limit_evidence_refs=evidence,
        canary_plan_ref=canary,
        **counts,
    )


@dataclass(frozen=True, slots=True)
class Proposal:
    """One immutable proposal: its exact reference and the draft it records."""

    ref: Ref
    draft: RatePolicyDraft


class RatePolicyProposals:
    """The append-only proposals of each tenant, realm and origin identity (one lock)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._proposals: dict[tuple[str, ...], tuple[Proposal, ...]] = {}

    @staticmethod
    def _key(grant: GrantScope, origin: Ref) -> tuple[str, ...]:
        return (grant.tenant_id, grant.realm, origin.schema_uri, origin.kind, origin.id)

    def latest(self, grant: GrantScope, origin: Ref) -> Proposal | None:
        with self._lock:
            found = self._proposals.get(self._key(grant, origin), ())
        return found[-1] if found else None

    def append(self, grant: GrantScope, draft: RatePolicyDraft, command_id: str) -> Proposal:
        """Append ``draft`` after exactly ``expected_previous`` (409 otherwise, nothing kept)."""
        key = self._key(grant, draft.origin_ref)
        with self._lock:
            found = self._proposals.get(key, ())
            latest = found[-1].ref if found else None
            if draft.expected_previous != latest:
                raise CommandRefusal("conflict", 409, "rate_policy_head_differs")
            version = str(len(found) + 1)
            body = {"draft": draft.wire(), "command_id": command_id, "version": version}
            ref = Ref(E201, KIND, f"rate-policy-proposal:{command_id}", version, digest_of(body))
            proposal = Proposal(ref, draft)
            self._proposals[key] = (*found, proposal)
        return proposal


def propose(
    proposals: RatePolicyProposals, references: RateReferences, invocation: Invocation
) -> OwnerResult:
    """Append one resolved proposal (module docstring)."""
    draft = decode_rate_policy(invocation.input)
    grant = invocation.scope
    if not _resolved(references, grant, "origin", draft.origin_ref):
        raise CommandRefusal("absent", 404, "origin_absent")
    for ref in draft.source_limit_evidence_refs:
        if not _resolved(references, grant, "source_limit_evidence", ref):
            raise CommandRefusal("invalid_semantics", 422, "source_limit_evidence_unresolved")
    if not _resolved(references, grant, "canary_plan", draft.canary_plan_ref):
        raise CommandRefusal("invalid_semantics", 422, "canary_plan_unresolved")
    proposal = proposals.append(grant, draft, invocation.command_id)
    return OwnerResult(
        target_ref=proposal.ref,
        job_id=None,
        producer_state="succeeded",
        progress=Progress(1, 1, "rate-policy proposal", None),
        result_refs=(proposal.ref,),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )


def _resolved(references: RateReferences, grant: GrantScope, role: str, ref: Ref) -> bool:
    try:
        held = references.resolve(grant, role, ref)
    except Exception:  # any fault of the resolver is no answer: 503 before anything is appended
        held = None
    if type(held) is not bool:
        raise CommandRefusal("dependency_unavailable", 503, "rate_references_unanswered")
    return held
