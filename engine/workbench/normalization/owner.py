"""The normalization owner: RES-C01's list, inspection, history and preview, and SEM-C05's
semantic execution, over the one kernel ``engine.normalization``.

``res_c01_5`` (preview) and ``e201_semantic_execute`` (execute) take the same D202
``NormalizeRequest`` through the shared command protocol (admission, idempotency, scope, policy
epoch, control generation, original budget root) and run the kernel once each, in one transaction
of their own. Neither accepts anything: the result is typed proposals. A preview leaves one
immutable preview record. An execution leaves the run effect of its effect key, once. A preview
never spends the effect and is never served as an execution.

The request names a job its caller already holds a claim of; neither command admits, claims or
finishes one (``engine.normalization.job_plan`` says what such a job is). The root the command
guard names must be the request's own (422 ``budget_root_differs``).

A read tells of a run only while the use it ran under stands now (``KeptRuns``): a withdrawn run,
another tenant's and one that never was are the same 404. The grant is judged again when the answer
is complete; one whose policy epoch moved meanwhile is 412 and releases nothing.

A refusal names the member of the request that failed only by a pointer that is in the request, and
a reason without what a deeper owner appended to it: no ID of a record the caller did not name.
A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.normalization`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import PointerError, resolve_pointer
from engine.normalization import Mode, NormalizationRefusal, decode_request, result_digest
from engine.security import DigestKey, SecurityContext
from engine.semantic_rules import plain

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
)
from ..jobs import ListQuery, PageCursors, serve_page
from ..registration import GrantScope
from ..resources import E201, history_page, query_parameters, servable
from .projection import EXECUTE, HISTORY, INSPECT, LIST, PREVIEW, history, result_ref, shown, state
from .store import NormalizationStore

NORMALIZATION_PURPOSE: Final = "native normalization"
COMMANDS: Final = (PREVIEW, EXECUTE)
READS: Final = (LIST, INSPECT, HISTORY)
USE_UNKNOWN: Final = "current_use_unknown"
RUN_UNKNOWN: Final = "run_record_unknown"
OLDER: Final = "older_runs_not_listed"
_ID_MAX: Final = 256
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "exhausted": ("budget_exhausted", 429),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("conflict", 409),
    "unavailable": ("current_authority_unknown", 503),
}
_SPECIFIC: Final = {
    "request_malformed": ("invalid_request", 400),
    "policy_epoch_changed": ("stale_version", 412),
    "control_generation_changed": ("stale_version", 412),
    "mode_unavailable": ("dependency_unavailable", 503),
    "model_execution_unavailable": ("dependency_unavailable", 503),
    "aggregate_unavailable": ("dependency_unavailable", 503),
}


def refused(refusal: NormalizationRefusal, request: Any = None) -> CommandRefusal:
    """The closed Problem of a kernel refusal (module docstring)."""
    code, status = _SPECIFIC.get(refusal.code) or _STATUS[refusal.kind]
    reason = refusal.code.partition(":")[0]
    named = [] if request is None else [FieldError(_named(request, refusal.pointer), reason)]
    return CommandRefusal(code, status, reason, field_errors=named)


def _named(request: Any, pointer: str) -> str:
    """The deepest part of ``pointer`` that is in the submitted request, under ``/input``."""
    while pointer.startswith("/") and pointer != "/":
        try:
            resolve_pointer(request, pointer)
            return "/input" + pointer
        except PointerError:
            pointer = pointer.rpartition("/")[0]
    return "/input"


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _invalid(pointer: str, code: str) -> CommandRefusal:
    return CommandRefusal(
        "invalid_semantics", 422, code, field_errors=[FieldError("/input" + pointer, code)]
    )


class NormalizationOwner:
    """The owner of the two commands and the three reads (module docstring)."""

    def __init__(self, store: NormalizationStore, pseudonyms: DigestKey | None = None) -> None:
        self.store = store
        self.pseudonyms = pseudonyms or DigestKey.generate()
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        registry = registry.with_handler(PREVIEW, self.preview, purpose=NORMALIZATION_PURPOSE)
        return registry.with_handler(EXECUTE, self.execute, purpose=NORMALIZATION_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """Both commands are admitted against the collection, which has no head of its own."""
        return None

    # --- the commands ---------------------------------------------------------------------------

    def preview(self, invocation: Invocation) -> OwnerResult:
        """``res_c01_5``: run the request and keep one immutable preview; spend no effect."""
        return self._run(invocation, "preview")

    def execute(self, invocation: Invocation) -> OwnerResult:
        """``e201_semantic_execute``: run the request's effect, once."""
        return self._run(invocation, "execution")

    def _run(self, invocation: Invocation, mode: Mode) -> OwnerResult:
        tenant, request = _tenant(invocation.tenant_id), invocation.input
        try:
            stated = decode_request(request)
        except NormalizationRefusal as refusal:
            raise refused(refusal, request) from None
        if stated["root_budget_id"] != invocation.context.guard.budget_root_id:
            raise _invalid("/root_budget_id", "budget_root_differs")
        for member in ("run_id", "job_id"):
            if len(stated[member]) > _ID_MAX:  # no E201 reference could name it
                raise _invalid(f"/{member}", "identifier_too_long")
        try:
            done = self.store.run(
                request, job_id=stated["job_id"],
                scope_ids=tuple(cut["scope_id"] for cut in stated["base_snapshot"]),
                tenant_id=tenant, mode=mode, actor_id=invocation.principal_id,
            )  # fmt: skip
        except NormalizationRefusal as refusal:
            raise refused(refusal, request) from None
        target = result_ref(stated["run_id"], mode, result_digest(plain(done.result)))
        inputs = done.result["input_count"]
        return OwnerResult(
            target_ref=target,
            job_id=stated["job_id"],
            producer_state="succeeded",  # a replay reports the same completed effect
            progress=Progress(inputs, inputs, "native observation", None),
            result_refs=(target,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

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
        if operation_id != LIST and not 1 <= len(identifier) <= _ID_MAX:
            raise CommandRefusal("invalid_request", 400, "identifier")
        try:
            if operation_id == LIST:
                body = self.store.read(tenant, lambda conn: self._list(conn, tenant, grant, query))
            else:
                body = self.store.read(
                    tenant, lambda conn: self._one(conn, operation_id, tenant, grant, identifier,
                                                   query))  # fmt: skip
        except NormalizationRefusal as refusal:
            raise refused(refusal) from None
        served: dict[str, Any] = servable(body)
        return served

    def _list(
        self, conn: Any, tenant: str, grant: GrantScope, query: Mapping[str, str]
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        found = self.store.reader.listing(conn, tenant, self._now(conn))
        ids = [i for i in found.run_ids if only is None or i == only]
        frame = self.cursors.frame(ListQuery(LIST, grant, "", only, cursor, limit), ids)
        codes = {USE_UNKNOWN: found.unknown, OLDER: found.more}
        rows: list[dict[str, Any] | None] = []
        for run_id in frame.window:
            try:
                kept = self.store.reader.read(conn, tenant, run_id, self._now(conn))
                rows.append(servable(plain(shown(kept).run.result)))
            except NormalizationRefusal as refusal:
                if refusal.kind != "absent":  # its use ended since it was listed: say nothing
                    codes[RUN_UNKNOWN] = True
                rows.append(None)
        omissions = [code for code, holds in codes.items() if holds]
        page = serve_page(frame, rows, omissions, "NormalizationPage")
        if codes[USE_UNKNOWN] or codes.get(RUN_UNKNOWN):
            page["completeness"] = "unknown"  # what is missing may be anything, also everything
        return page

    def _one(
        self, conn: Any, operation_id: str, tenant: str, grant: GrantScope, run_id: str,
        query: Mapping[str, str],
    ) -> dict[str, Any]:  # fmt: skip
        now = self._now(conn)
        kept = self.store.reader.read(conn, tenant, run_id, now)
        if operation_id == INSPECT:
            return {"state": state(kept, grant, now), "document": plain(shown(kept).run.result)}
        cursor, limit, only = query_parameters(query)
        entries = history(kept, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "NormalizationHistory")

    def _now(self, conn: Any) -> datetime:
        try:
            return self.store.kernel.clock(conn)
        except ConnectionError:
            raise CommandRefusal("dependency_unavailable", 503, "normalization_clock") from None


def read_normalizations(
    service: CommandService,
    owner: NormalizationOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one normalization read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, NORMALIZATION_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "normalization_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, NORMALIZATION_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body
