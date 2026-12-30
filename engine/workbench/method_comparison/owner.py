"""The baseline comparison owner (E201-EVAL and C201-UI18 rows).

``c201_ui18_2`` lists the tenant's comparisons and ``e201_comparison_inspect`` serves one with its
state; both judge it now (``MethodComparisons``), by one judgement and one document. A comparison
an owner cannot answer for is named by the list (``comparison_unknown:<id>``), which still serves
the others, and is 503 on its own read; a run whose results are pending or withheld is named and
never served as a comparison.

``c201_ui18_4`` appends one immutable promotion proposal: a closed E201 ``ReviewInput`` (its
reference members admit no locator, so nothing is ever fetched) through the shared command protocol
(admission, idempotency, scope, policy epoch, control generation and the original budget root), then
``MethodComparisons.propose``. It promotes and activates nothing. Refusals map as the evaluation run
owner's do. A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected
in the shipped runtime (``Runtime.method_comparison`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.evaluation_runs import RunRefusal, RunState
from engine.method_comparison import (
    Comparison,
    MethodComparisons,
    PromotionProposal,
    comparison_id_of,
)
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
)
from ..evaluation_runs import refused, review_body, tenant_of, wire_ref
from ..registration import GrantScope
from ..resources import E201, page, page_window, query_parameters, servable
from . import projection

METHOD_COMPARISON_PURPOSE: Final = "method comparison"
PROPOSE: Final = "c201_ui18_4"
LIST: Final = "c201_ui18_2"
INSPECT: Final = "e201_comparison_inspect"
COMMANDS: Final = (PROPOSE,)
READS: Final = (LIST, INSPECT)
_ID_MAX: Final = 256


class MethodComparisonOwner:
    """The owner of the promotion proposal handler and the two reads (module docstring)."""

    def __init__(self, comparisons: MethodComparisons, operations: Catalog) -> None:
        self.comparisons = comparisons
        self.operations = operations

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        return registry.with_handler(PROPOSE, self._propose, purpose=METHOD_COMPARISON_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """A proposal is admitted against the collection: it has no head of its own."""
        return None

    # --- the command ----------------------------------------------------------------------------

    def _propose(self, invocation: Invocation) -> OwnerResult:
        tenant = tenant_of(invocation.tenant_id)
        review = review_body(invocation.input, "/input")
        try:
            proposal = self._recorded(invocation, tenant, review)
        except RunRefusal as refusal:
            raise refused(refusal) from None
        target = wire_ref(proposal.review.ref)
        return OwnerResult(
            target, None, "succeeded", Progress(1, 1, "promotion proposal", None),
            (target, wire_ref(proposal.comparison_ref)),
            Ref(E201, "AuditRecord", invocation.command_id),
        )  # fmt: skip

    def _recorded(
        self, invocation: Invocation, tenant: str, review: Mapping[str, Any]
    ) -> PromotionProposal:
        """One proposal. An untyped failure that recorded nothing had no effect: it is a typed 503,
        which releases the key; one after the record stays unknown until its lookup."""
        realm, command = invocation.realm, invocation.command_id
        try:
            return self.comparisons.propose(
                realm, review, tenant_id=tenant, actor=invocation.principal_id,
                command_id=command, now=invocation.now, reason=invocation.context.reason,
                admitted_root=str(invocation.context.guard.budget_root_id),
            )  # fmt: skip
        except RunRefusal:
            raise
        except Exception:
            if self.comparisons.recorded(realm, tenant_id=tenant, command_id=command):
                raise
            raise RunRefusal("unavailable", "comparison_authority_unknown") from None

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        realm, tenant = grant.realm, tenant_of(grant.tenant_id)
        if operation_id == INSPECT:
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
                raise CommandRefusal("invalid_request", 400, "identifier")
        try:
            # A staged result is compared only once the kernel committed its attempt.
            self.comparisons.runs.settle_pending(realm, tenant, now=now)
            if operation_id == LIST:
                body = self._list(realm, tenant, grant, query, now)
            else:
                body = self._inspect(realm, tenant, grant, identifier, now)
        except RunRefusal as refusal:
            raise refused(refusal) from None
        served: dict[str, Any] = servable(body)
        return served

    def _judged(
        self, run: RunState, grant: GrantScope, now: datetime
    ) -> tuple[Comparison, list[str]]:
        """One comparison judged now and everything its state must name."""
        comparison = self.comparisons.compared(grant.realm, run, actor=grant.principal_id, now=now)
        held = (grant.realm, comparison.comparison_id)
        return comparison, projection.comparison_omissions(
            comparison,
            self.comparisons.proposals(*held, tenant_id=run.tenant_id),
            self.comparisons.investigations(*held, tenant_id=run.tenant_id),
        )

    def _list(
        self, realm: str, tenant: str, grant: GrantScope, query: Mapping[str, str], now: datetime
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        runs = {comparison_id_of(run.run_id): run
                for run in self.comparisons.comparable_runs(realm, tenant_id=tenant)}  # fmt: skip
        named = [
            f"comparison_{'pending' if run.state == 'admitted' else 'withheld'}:{run.run_id}"
            for run in self.comparisons.runs.runs(realm, tenant_id=tenant)
            if comparison_id_of(run.run_id) not in runs
        ]
        shown, more = page_window(list(runs), cursor, limit, only)
        items = []
        for key in shown:
            try:
                comparison, _ = self._judged(runs[key], grant, now)
                items.append(servable(dict(comparison.document)))
            except CommandRefusal:
                # A number no JSON float equals: that row's state, never the list's.
                named.append(f"comparison_unservable:{key}")
                continue
            except RunRefusal as refusal:
                # A row nobody can judge now, or whose arms are not one frame: named, never served.
                known = refusal.kind != "unavailable"
                named.append(
                    f"{refusal.code.split(':')[0] if known else 'comparison_unknown'}:{key}"
                )
                continue
            if comparison.eligibility != "eligible_scoped":
                named.append(f"{comparison.eligibility}:{key}")
        return page(items, more, named, grant, "EvaluationComparisonPage")

    def _inspect(
        self, realm: str, tenant: str, grant: GrantScope, identifier: str, now: datetime
    ) -> dict[str, Any]:
        for run in self.comparisons.comparable_runs(realm, tenant_id=tenant):
            if comparison_id_of(run.run_id) == identifier:
                comparison, omissions = self._judged(run, grant, now)
                blocked = self.comparisons.reviewer_blocker(
                    realm, comparison, actor=grant.principal_id, now=now
                )
                state = projection.comparison_state(
                    comparison, omissions, grant, now, self.operations, blocked
                )
                return {"state": state, "document": dict(comparison.document)}
        raise CommandRefusal("absent", 404, "comparison_absent")


def read_method_comparison(
    service: CommandService,
    owner: MethodComparisonOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one baseline comparison read under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, METHOD_COMPARISON_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "method_comparison_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
