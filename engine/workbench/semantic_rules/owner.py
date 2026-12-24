"""The SEM-C05 typed rule, transform and operator-registry owner on the shared protocol.

``SemanticRulesOwner`` installs the handlers of ``e201_semantic_rules_post``,
``e201_semantic_transforms_post`` and ``e201_semantic_operator_registries_post`` on the shared
command registry (``with_handler`` only: these are catalog mutations with the
``collection_admission`` precondition, not authoring kinds), each under the ``semantic rules``
purpose, so every one runs after the shared protocol's admission, idempotency, scope,
policy-epoch, control-generation and budget-root checks and the browser and API clients reach the
same handler. ``read_semantic_rules`` serves the three item reads (``e201_semantic_rules_get``,
``e201_semantic_transforms_get``, ``e201_semantic_operator_registries_get``) after the same
current-scope check.

A create takes the whole C202 body at ``/input`` (the library decodes it: a closed schema
failure or a semantic refusal is 422 with its pointer; a client's ``artifact`` is replaced by the
server's identity). The library's refusals map to absent 404, conflict 409, forbidden 403,
invalid meaning 422, stale 412 and unknown authority 503. A read names the record's exact ref
and, as omissions, what it cites that no longer holds now (``partial``; unknown authority is
``partial`` with ``current_authority_unknown``, never ``available``; a record that can no longer
be bound is ``unavailable``). An exact decimal is served as the JSON float equal to it, or refused
503 ``exact_number_unservable``; the library records only a decimal that is that float's shortest
form, so the served document re-hashes to its digest (ADR-186 §3). A tenantless grant
would act platform-wide: 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.semantic_rules`` is ``None``): every route is a typed 503 (ADR-185).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.security import SecurityContext
from engine.semantic_rules import (
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
    RuleRefusal,
    SemanticRules,
)

from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    Progress,
    Ref,
)
from ..registration import GrantScope
from ..resources import E201, servable
from . import projection

SEMANTIC_RULES_PURPOSE: Final = "semantic rules"
_READS: Final = {
    "e201_semantic_rules_get": RULE_KIND,
    "e201_semantic_transforms_get": TRANSFORM_KIND,
    "e201_semantic_operator_registries_get": REGISTRY_KIND,
}
_COMMANDS: Final = {
    "e201_semantic_rules_post": RULE_KIND,
    "e201_semantic_transforms_post": TRANSFORM_KIND,
    "e201_semantic_operator_registries_post": REGISTRY_KIND,
}
READS: Final = tuple(_READS)
COMMANDS: Final = tuple(_COMMANDS)
_UNIT: Final = {
    RULE_KIND: "semantic rule",
    TRANSFORM_KIND: "transform rule",
    REGISTRY_KIND: "operator registry version",
}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256


def _refused(refusal: RuleRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        here = f"/input{refusal.pointer.rstrip('/')}"
        errors = [FieldError(here, refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


class SemanticRulesOwner:
    """The owner of the SEM-C05 handlers and reads (module docstring)."""

    def __init__(self, rules: SemanticRules) -> None:
        self.rules = rules

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's three handlers under the semantic rules purpose."""
        for operation_id in COMMANDS:
            handler: CommandHandler = self._handler(operation_id)
            registry = registry.with_handler(operation_id, handler, purpose=SEMANTIC_RULES_PURPOSE)
        return registry

    def _handler(self, operation_id: str) -> CommandHandler:
        kind = _COMMANDS[operation_id]

        def handle(invocation: Invocation) -> OwnerResult:
            tenant = _tenant(invocation.tenant_id)
            try:
                recorded = self.rules.create(
                    invocation.realm,
                    kind,
                    invocation.input,
                    tenant_id=tenant,
                    actor=invocation.principal_id,
                    command_id=invocation.command_id,
                    operation_id=operation_id,
                    now=invocation.now,
                )
            except RuleRefusal as refusal:
                raise _refused(refusal) from None
            target = projection.wire_ref(recorded.ref)
            return OwnerResult(
                target_ref=target,
                job_id=None,
                producer_state="succeeded",
                progress=Progress(1, 1, _UNIT[kind], None),
                result_refs=(target,),
                audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
            )

        return handle

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the three item reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        kind = _READS[operation_id]
        try:
            recorded = self.rules.require(grant.realm, kind, identifier, tenant_id=tenant)
            judged = self.rules.currentness(grant.realm, recorded)
        except RuleRefusal as refusal:
            raise _refused(refusal) from None
        state = projection.resource_state(
            recorded,
            grant,
            now,
            omissions=judged.omissions,
            unknown=judged.unknown,
            disabled=judged.disabled,
        )
        served: dict[str, Any] = servable({"state": state, "document": recorded.document()})
        return served


def read_semantic_rules(
    service: CommandService,
    owner: SemanticRulesOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C05 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_RULES_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_rules_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
