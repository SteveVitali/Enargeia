"""The sole shared ``sem_review_decisions_create`` handler on the shared command protocol.

``ReviewDecisionsOwner`` installs the one handler of ``POST /v1/engine/semantic/review-decisions``
(``CommandRegistry.with_handler`` only) under the ``semantic review`` purpose only, so it runs after
the shared protocol's admission (collection admission: there is no target head before a decision
exists), idempotency, scope, policy-epoch, control-generation and budget-root checks, and the
browser and API clients reach the same handler. It decodes the closed E201 ``ReviewInput`` and
hands it, with the server-derived reviewer, realm, tenant, current permissions and a reference to
the reviewer's current grant, to ``engine.review_decisions``, whose refusal comes before any
change: an unlanded kind 503, absent 404, changed candidate 409, self review or a missing kind
permission 403, anything else 422 (with the cited field's pointer).

Later domains register their exact kinds with ``with_target`` (one owner per kind); the shipped
runtime connects no owner, so the route refuses with a typed 503 (ADR-138).
"""

from __future__ import annotations

import hashlib
from typing import Final

from engine.codec import encode
from engine.review_decisions import (
    DECISION_KIND,
    DECISION_SCHEMA,
    Locator,
    ReviewDecisionBook,
    ReviewRefusal,
    ReviewRequest,
    ReviewTarget,
    ReviewTargets,
)

from ..capability_catalog import catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    FieldError,
    Invocation,
    OwnerResult,
    Progress,
    Ref,
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import E201

REVIEW_PURPOSE: Final = "semantic review"
COMMAND: Final = "sem_review_decisions_create"


def review_permission() -> str:
    """The command's own permission, as the one capability catalog states it."""
    return catalog().operation(COMMAND).permission


# The kind of the reference to a reviewer's current grant (``reviewer_authority_ref``).
GRANT_KIND: Final = "ReviewerGrant"
_STATUS: Final = {
    "unavailable": ("dependency_unavailable", 503),
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
}


def _locator(ref: Ref) -> Locator:
    return Locator(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def grant_authority(grant: GrantScope, permission: str) -> dict[str, str]:
    """The C202 ``ArtifactRef`` of the reviewer's current grant: its identity binds exactly the
    principal, tenant, realm, purpose, permission and policy epoch it was used under."""
    binding = {
        "principal_id": grant.principal_id,
        "tenant_id": grant.tenant_id,
        "realm": grant.realm,
        "purpose": grant.purpose,
        "permission": permission,
        "policy_epoch": grant.policy_epoch,
    }
    digest = hashlib.sha256(encode(binding)).hexdigest()
    return {
        "id": f"grant:{digest}",
        "version": grant.policy_epoch,
        "kind": GRANT_KIND,
        "schema_version": "1",
        "digest": digest,
    }


class ReviewDecisionsOwner:
    """The owner of the shared review-decision handler (module docstring)."""

    def __init__(self, book: ReviewDecisionBook, targets: ReviewTargets | None = None) -> None:
        self.book = book
        self.targets = targets or ReviewTargets()

    def with_target(self, kind: str, target: ReviewTarget) -> ReviewDecisionsOwner:
        """This owner with ``kind``'s review target registered (one owner per kind)."""
        return ReviewDecisionsOwner(self.book, self.targets.with_target(kind, target))

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with the review-decision handler, under the review purpose only."""
        return registry.with_handler(COMMAND, self.record, purpose=REVIEW_PURPOSE)

    def record(self, invocation: Invocation) -> OwnerResult:
        """``sem_review_decisions_create``: one independent decision over an exact candidate."""
        review = decode_review_input(invocation.input)
        request = ReviewRequest(
            _locator(review.candidate_ref),
            review.decision,
            _locator(review.rubric_ref),
            tuple(_locator(r) for r in review.readout_refs),
            _locator(review.impact_ref),
            tuple(_locator(r) for r in review.remaining_obligation_refs),
        )
        scope = invocation.scope
        try:
            record = self.book.record(
                self.targets, invocation.realm, invocation.tenant_id, request,
                reviewer_id=invocation.principal_id, permissions=scope.permissions,
                authority=grant_authority(scope, review_permission()),
                command_id=invocation.command_id, now=invocation.now,
            )  # fmt: skip
        except ReviewRefusal as refusal:
            code, status = _STATUS[refusal.kind]
            errors = [] if refusal.pointer is None else [FieldError(refusal.pointer, refusal.code)]
            raise CommandRefusal(code, status, refusal.code, field_errors=errors) from None
        decision = record.locator
        return OwnerResult(
            target_ref=review.candidate_ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "review decision", None),
            result_refs=(Ref(DECISION_SCHEMA, DECISION_KIND, decision.id, "1", decision.digest),),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )
