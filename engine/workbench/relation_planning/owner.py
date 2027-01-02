"""The relation plan owner: RES-C07's three reads and two commands over
``engine.relation_planning``.

A plan is told only while it may be (``PlanRelease``): one that may not be, another tenant's and one
that never was are the same 404. What is found is judged once more before the answer is built, the
grant is judged again after it, and one whose policy epoch moved meanwhile is 412 and releases
nothing. The list judges the latest ``JUDGE_MAX`` plans of the tenant and then takes the first
``READ_MAX`` that may be told, and says so whatever it holds (``COVERS``), so that a withheld plan
takes no place of another; ``filter_ref`` takes the ID of a plan, a subject, a predicate or a
contract.

* ``res_c07_4`` records a plan. Its checks and its decision are the server's: a receipt that says
  ``succeeded`` says that a plan was recorded, whatever it decided. A record that is withheld and
  one nobody can say anything of are the same 503.
* ``res_c07_5`` applies one: it hands the change that somebody staged to the one acceptance act
  (``PlanApplication``) and its receipt names the accepted group. A change whose COMMIT did not
  answer leaves the command's outcome unknown, and the plan says so until an ``apply`` settles it.

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.relation_planning`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.relation_planning import SUPERSEDED, ApplyRequest, Plan, PlanApplication, PlanRelease
from engine.schemas import C202, D201, D202
from engine.security import DigestKey, SecurityContext
from engine.semantic_proposals import ProposalRefusal

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_apply_input,
)
from ..jobs import Frame, ListQuery, PageCursors, serve_page
from ..registration import GrantScope
from ..released_reads import COMMITTED, Connect, Connection, ReleasedReads, ended
from ..resources import E201, query_parameters
from .projection import (
    ALWAYS,
    APPLY,
    COVERS,
    CREATE,
    HISTORY,
    INSPECT,
    JUDGE_MAX,
    LATER,
    LIST,
    READ_MAX,
    etag,
    exact_ref,
    history,
    names,
    plan_ref,
    state,
)

RELATION_PLANNING_PURPOSE: Final = "relation planning"
READS: Final = (LIST, INSPECT, HISTORY)
COMMANDS: Final = (CREATE, APPLY)
UNREAD: Final = "relation_plan_unknown"
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("dependency_unavailable", 503),
}
Clock = Callable[[Connection], datetime]


def refused(refusal: ProposalRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        errors = [FieldError(f"/input{refusal.pointer.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _not_accepted(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem of the act's refusal, without what a deeper owner said of a record."""
    code, status = _STATUS.get(refusal.disposition, _STATUS["unavailable"])
    return CommandRefusal(code, status, refusal.code)


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _absent() -> CommandRefusal:
    return CommandRefusal("absent", 404, "plan_absent")


class PlanStore(ReleasedReads):
    """The connections, judge and clock of the owner."""

    def __init__(self, connect: Connect, release: PlanRelease, clock: Clock) -> None:
        super().__init__(connect, "relation_plan_store")
        self.release, self.clock = release, clock

    def now(self, conn: Connection) -> datetime:
        try:
            return self.clock(conn)
        except Exception:
            raise CommandRefusal("dependency_unavailable", 503, "relation_plan_clock") from None

    def act[Answer](self, tenant_id: str, act: Callable[[Connection], Answer]) -> Answer:
        """One act on a fresh, idle connection of the tenant."""
        conn = self.open(COMMITTED, tenant_id)
        try:
            conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
            conn.execute(b"SET lock_timeout = '5s'")
            conn.commit()
            return act(conn)
        except psycopg.Error:
            raise self.unavailable() from None
        finally:
            ended(conn)


class RelationPlansOwner:
    """The owner of the three reads and the two commands (module docstring)."""

    def __init__(
        self, store: PlanStore, application: PlanApplication, catalog: Catalog, *,
        pseudonyms: DigestKey | None = None,
    ) -> None:  # fmt: skip
        self.store, self.application, self.catalog = store, application, catalog
        self.plans = application.plans
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id, handler in ((CREATE, self.create), (APPLY, self.apply)):
            registry = registry.with_handler(
                operation_id, handler, purpose=RELATION_PLANNING_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The plan's current head (``None``: absent), as its inspection gives it."""
        if operation_id != APPLY:
            return None
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        try:
            plan, _ = self._told(scope.realm, _tenant(scope.tenant_id), identifier)
        except CommandRefusal as refusal:
            if refusal.status == 404:
                return None
            raise
        unsettled = self.application.outcome_unknown(scope.realm, plan)
        return TargetHead(etag(plan, unsettled), (plan_ref(plan),))

    # --- commands -------------------------------------------------------------------------------

    def create(self, invocation: Invocation) -> OwnerResult:
        """``res_c07_4``: record one plan and what its checks decided."""
        tenant, release = _tenant(invocation.tenant_id), self.store.release

        def act(conn: Connection) -> Plan:
            return self.plans.create(
                invocation.realm, invocation.input, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
                may_use=lambda uses, nodes: release.may_use(
                    conn, tenant, uses, nodes, self.store.now
                ),
            )  # fmt: skip

        try:
            plan = self.store.act(tenant, act)
        except ProposalRefusal as refusal:
            raise refused(refusal) from None
        unit = f"relation plan recorded as {plan.body()['decision']}"
        return _result(invocation, plan, unit)

    def apply(self, invocation: Invocation) -> OwnerResult:
        """``res_c07_5``: accept the effect of exactly the plan of the path."""
        tenant = _tenant(invocation.tenant_id)
        asked = decode_apply_input(invocation.input)
        identifier = {p.name: p.value for p in invocation.path_parameters}.get("id", "")
        plan_schema = (asked.plan_ref.schema_uri, asked.plan_ref.id)
        for holds, member, code in (
            (plan_schema == (D202.uri, identifier), "plan_ref", "plan_ref_is_another"),
            (asked.activation_binding_ref.schema_uri == C202.uri, "activation_binding_ref",
             "activation_schema_is_another"),
        ):  # fmt: skip
            if not holds:
                errors = [FieldError(f"/input/{member}", code)]
                raise CommandRefusal("invalid_semantics", 422, code, field_errors=errors)
        request = ApplyRequest(
            _plain(asked.plan_ref), _plain(asked.validation_ref),
            tuple(map(_plain, asked.review_refs)), tuple(map(_plain, asked.evaluation_refs)),
            _plain(asked.impact_ref), asked.expected_heads, _plain(asked.activation_binding_ref),
        )  # fmt: skip
        try:
            plan, receipt = self.store.act(tenant, lambda conn: self.application.apply(
                conn, invocation.realm, request, tenant_id=tenant, actor=invocation.principal_id
            ))  # fmt: skip
        except ProposalRefusal as refusal:
            raise refused(refusal) from None
        except CommitRefusal as refusal:
            raise _not_accepted(refusal) from None
        return _result(invocation, plan, "relation plan applied", exact_ref(D201.uri, receipt))

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id == INSPECT and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if operation_id == LIST:
            return self._list(tenant, grant, query)
        if operation_id == HISTORY:
            return self._history(tenant, grant, identifier, query)
        plan, now = self._told(grant.realm, tenant, identifier)
        unsettled = self.application.outcome_unknown(grant.realm, plan)
        blocked = self.application.blocked(grant.realm, plan)
        shown = state(plan, unsettled, blocked, grant, now, self.catalog)
        return {"state": shown, "document": plan.body()}

    def _told(self, realm: str, tenant: str, identifier: str) -> tuple[Plan, datetime]:
        """The plan, judged twice, and the moment of the second judgement."""
        store = self.store

        def find(conn: Connection) -> Plan:
            plan = self.plans.plan(realm, identifier, tenant_id=tenant)
            if plan is None:
                raise _absent()
            _require_told(store.release.seen(conn, realm, tenant, [plan], store.now(conn)), plan)
            return plan

        def release(conn: Connection, plan: Plan) -> tuple[Plan, datetime]:
            verdicts, now = store.release.released(conn, realm, tenant, [plan], store.now)
            _require_told(verdicts, plan)
            return plan, now

        return store.read(tenant, find, release)

    def _may_tell(self, realm: str, tenant: str, identifier: str) -> bool:
        try:
            self._told(realm, tenant, identifier)
        except CommandRefusal:
            return False
        return True

    def _list(self, tenant: str, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(LIST, grant, "", only, cursor, limit)
        self.cursors.verify(asked)
        store, realm = self.store, grant.realm

        def find(conn: Connection) -> tuple[Frame, list[Plan], bool]:
            latest = self.plans.plans(realm, tenant_id=tenant)[:JUDGE_MAX]
            said = store.release.seen(conn, realm, tenant, latest, store.now(conn))
            found = [p for p in latest if said[p.plan_id] and (only is None or only in names(p))]
            told = {p.plan_id: p for p in found[:READ_MAX]}
            frame = self.cursors.frame(asked, list(told))
            return frame, [told[name] for name in frame.window], None in said.values()

        def release(
            conn: Connection, found: tuple[Frame, list[Plan], bool]
        ) -> tuple[Frame, list[Plan], bool, dict[str, bool | None]]:
            verdicts, _ = store.release.released(conn, realm, tenant, found[1], store.now)
            return *found, verdicts

        frame, window, unknown, last = store.read(tenant, find, release)
        unknown = unknown or None in last.values()
        codes = [COVERS, *ALWAYS, *([UNREAD] if unknown else ())]
        rows = [p.body() if last[p.plan_id] else None for p in window]
        page = serve_page(frame, rows, sorted(codes), "RelationPlanPage")
        return page | {"completeness": _completeness(page)}

    def _history(
        self, tenant: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """``filter_ref`` keeps the entries that name this ID."""
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(HISTORY, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        plan, _ = self._told(grant.realm, tenant, identifier)
        entries = {}
        later = all(self._may_tell(grant.realm, tenant, str(event.after["id"]))
                    for event in plan.state.events
                    if event.action == SUPERSEDED and event.after is not None)  # fmt: skip
        for entry in history(plan, grant, self.pseudonyms, later=later):
            refs = [entry["before_ref"], entry["after_ref"], *entry["evidence_refs"]]
            if only is None or only in {r["id"] for r in refs if r is not None}:
                entries[str(entry["sequence"])] = entry
        frame = self.cursors.frame(asked, list(entries), append_only=True)
        rows = [entries[key] for key in frame.window]
        page = serve_page(frame, rows, [*ALWAYS, LATER], "RelationPlanHistory")
        return page | {"completeness": _completeness(page)}


def _require_told(verdicts: Mapping[str, bool | None], plan: Plan) -> None:
    verdict = verdicts.get(plan.plan_id)
    if verdict is None:
        raise CommandRefusal("current_authority_unknown", 503, UNREAD)
    if verdict is not True:
        raise _absent()


def _completeness(page: Mapping[str, Any]) -> str:
    """A page that says only what every page does is complete in its frame; one that says that
    something is unknown may lack anything."""
    said = set(page["omission_codes"])
    if UNREAD in said:
        return "unknown"
    whole = said <= {COVERS, LATER, *ALWAYS}
    return "complete_in_frame" if whole else str(page["completeness"])


def _result(invocation: Invocation, plan: Plan, unit: str, *results: Ref) -> OwnerResult:
    target = plan_ref(plan)
    return OwnerResult(
        target_ref=target, job_id=None, producer_state="succeeded",
        progress=Progress(1, 1, unit, None), result_refs=(target, *results),
        audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
    )  # fmt: skip


def _plain(ref: Ref) -> dict[str, Any]:
    """With the schema it was stated under: its owner compares that."""
    return {
        "schema_uri": ref.schema_uri,
        "kind": ref.kind,
        "id": ref.id,
        "version": ref.version,
        "digest": ref.digest,
    }


def read_relation_plans(
    service: CommandService,
    owner: RelationPlansOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one relation plan read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, RELATION_PLANNING_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "relation_planning_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, RELATION_PLANNING_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "COMMANDS",
    "READS",
    "RELATION_PLANNING_PURPOSE",
    "PlanStore",
    "RelationPlansOwner",
    "read_relation_plans",
]
