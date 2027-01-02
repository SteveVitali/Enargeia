"""The C201-UI13 coverage and native acceptance owner on the shared protocol.

``NativeAcceptanceOwner`` installs the handlers of ``c201_ui13_7`` (propose the acceptance of a
staged native intake) and ``c201_ui13_8`` (record a ``RebaselineDraft`` proposal) on the shared
command registry (``with_handler`` only), each under the ``native acceptance`` purpose, so both
run after the shared protocol's admission, idempotency, scope, policy-epoch, control-generation
and budget-root checks and the browser and API clients reach the same handler; it installs the
closed ``RebaselineDraft`` kind (``with_kind``) for its immutable authoring read only.
``read_native_acceptance`` serves the six coverage and decision reads and
``e201_native_intake_inspect`` after the same current-scope check.

``c201_ui13_7`` decodes its closed E201 ``NativeAcceptanceRequest`` (the batch reference, the
``NativeAcceptancePolicyBinding`` sidecar, the expected native head and the extraction receipts:
400 with every field pointer, a NUL in any text included) and hands it, with the caller's realm
and server-derived principal and tenant, to ``NativeIntake.propose``, whose refusal comes before
any change: absent 404, forbidden 403, invalid meaning 422, a stale epoch 412, a batch no longer
staged 409, unknown current authority 503. The deciding job is admitted through the kernel bridge
(``AcceptanceJobs``; without one the command is 503 before anything is recorded); the receipt is
``ready`` with that job, never a success from queue acceptance: the decision is the job's, under
its fence (``engine.native_acceptance``). The native batch read is one fresh read-only snapshot
of the stored batch, its members, store sidecar and adapter records; another tenant's batch, or
an unknown one, is a uniform 404, and so is one that an open repair names, itself or by one of its
observations (``held_records``; ADR-356). Nothing is connected in the shipped runtime
(``Runtime.native_acceptance`` is ``None``): every UI13 route refuses with a typed 503 (ADR-170).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final, Protocol

from engine.codec import escape
from engine.native_acceptance import (
    BATCH_KIND,
    BATCH_OWNER,
    REBASELINE_KIND,
    SCHEMA_OF,
    AcceptanceRefusal,
    BatchInspection,
    NativeIntake,
    Proposal,
    read_native_batch,
    rebaseline_problems,
    store_binding_problems,
)
from engine.normalization import ReleaseHolds
from engine.security import DigestKey, SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
    AuthoredReader,
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    KindOwner,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
)
from ..held_records import BATCH, OBSERVATION, held_records
from ..native_handles import NativeHandleStore
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection

NATIVE_ACCEPTANCE_PURPOSE: Final = "native acceptance"
READS: Final = (
    "c201_ui13_1",
    "c201_ui13_2",
    "c201_ui13_3",
    "c201_ui13_4",
    "c201_ui13_5",
    "c201_ui13_6",
    "e201_native_intake_inspect",
)
COMMANDS: Final = ("c201_ui13_7", "c201_ui13_8")
REQUEST_MEMBERS: Final = (
    "batch_ref",
    "acceptance_policy_binding",
    "expected_native_head_ref",
    "extraction_receipt_refs",
)
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256


class AcceptanceJobs(Protocol):
    """The kernel bridge: admits the deciding job of a proposal (its job ID)."""

    def register(self, realm: str, proposal: Proposal, authority_ref: str) -> str: ...


def _refused(refusal: AcceptanceRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _nul_pointers(value: object, pointer: str) -> list[str]:
    if type(value) is str:
        return [pointer] if "\x00" in value else []
    found: list[str] = []
    if type(value) is dict:
        for name, item in value.items():
            if type(name) is str and "\x00" in name:
                found.append(pointer)
            found += _nul_pointers(item, f"{pointer}/{escape(str(name))}")
    elif type(value) is list:
        for index, item in enumerate(value):
            found += _nul_pointers(item, f"{pointer}/{index}")
    return found


def decode_request(
    plain: object,
) -> tuple[str, dict[str, Any], str | None, list[dict[str, Any]]]:
    """A closed E201 ``NativeAcceptanceRequest`` at ``/input``: ``(batch id, sidecar, expected
    head id, extraction receipts)`` (400 with every field error; a head reference that is not an
    unversioned C201 ``NativeAcceptedBatchV2`` is 422)."""
    reader = FieldReader()
    for at in _nul_pointers(plain, "/input"):
        reader.fail(at, "nul_character")
    got = reader.members(plain, "/input", REQUEST_MEMBERS)
    batch = reader.members(
        got.get("batch_ref", {}), "/input/batch_ref", ("contract_owner", "id", "evidence_locator")
    )
    if "batch_ref" in got and batch.get("contract_owner") != BATCH_OWNER:
        reader.fail("/input/batch_ref/contract_owner", "const")
    batch_id = reader.text(batch.get("id"), "/input/batch_ref/id") if "id" in batch else ""
    if "evidence_locator" in batch:
        reader.text(batch["evidence_locator"], "/input/batch_ref/evidence_locator", 4096)
    if "acceptance_policy_binding" in got:
        for pointer, code in store_binding_problems(
            got["acceptance_policy_binding"], "/input/acceptance_policy_binding"
        ):
            reader.fail(pointer, code)
    head = got.get("expected_native_head_ref")
    head_ref = None if head is None else reader.ref(head, "/input/expected_native_head_ref")
    receipts = reader.refs(got.get("extraction_receipt_refs", []), "/input/extraction_receipt_refs")
    reader.done("native_acceptance_request_shape")
    if head_ref is not None and (
        head_ref.kind != BATCH_KIND
        or head_ref.schema_uri != SCHEMA_OF[BATCH_KIND]
        or head_ref.version is not None
    ):
        raise CommandRefusal("invalid_semantics", 422, "expected_head_not_a_native_batch")
    return (
        batch_id,
        dict(got["acceptance_policy_binding"]),
        None if head_ref is None else head_ref.id,
        [r.wire() for r in receipts],
    )


def decode_rebaseline(plain: object) -> dict[str, Any]:
    """A closed E201 ``RebaselineDraft`` at ``/input`` (400 with every field error)."""
    reader = FieldReader()
    for at in _nul_pointers(plain, "/input"):
        reader.fail(at, "nul_character")
    for pointer, code in rebaseline_problems(plain, "/input"):
        reader.fail(pointer, code)
    reader.done("rebaseline_draft_shape")
    if type(plain) is not dict:  # the decoder refused anything else above; never reached
        raise CommandRefusal("invalid_request", 400, "rebaseline_draft_shape")
    return dict(plain)


class NativeAcceptanceOwner:
    """The owner of the C201-UI13 handlers and reads (module docstring)."""

    def __init__(
        self,
        intake: NativeIntake,
        operations: Catalog,
        *,
        jobs: AcceptanceJobs | None = None,
        store: NativeHandleStore | None = None,
        holds: ReleaseHolds | None = None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.intake = intake
        self.operations = operations
        self.jobs = jobs
        self.store = store
        self.holds = holds  # the owner of open repairs; without one no batch is read
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with this owner's two handlers under the native acceptance purpose and
        the ``RebaselineDraft`` kind's immutable read."""
        handlers: dict[str, CommandHandler] = {
            "c201_ui13_7": self.propose,
            "c201_ui13_8": self.rebaseline,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=NATIVE_ACCEPTANCE_PURPOSE
            )
        owner = KindOwner(author=self._author_generic, read=self._authored_reader())
        return registry.with_kind(REBASELINE_KIND, owner, stored_kinds or self.stored_kind)

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        kind = self.intake.draft_kind(realm, artifact_id, tenant_id=tenant_id)
        return None if kind is None else (kind, NATIVE_ACCEPTANCE_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """Both commands are collection commands (collection admission): no item head."""
        return None

    @staticmethod
    def _author_generic(invocation: Invocation) -> OwnerResult:
        """The generic authoring create never reaches here (its permission is the owning
        command's); refuse it if it ever does."""
        raise CommandRefusal("forbidden", 403, "owning_command_only")

    def propose(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui13_7``: propose the acceptance of an exact staged native intake."""
        tenant = _tenant(invocation)
        batch_id, binding, head, receipts = decode_request(invocation.input)
        jobs = self.jobs
        if jobs is None:
            raise CommandRefusal("dependency_unavailable", 503, "acceptance_jobs_unavailable")
        realm = invocation.realm

        def admit(proposal: Proposal) -> str:
            try:
                return jobs.register(realm, proposal, invocation.command_id)
            except AcceptanceRefusal:
                raise
            except Exception:  # the kernel's answer is unknown: nothing is recorded
                raise CommandRefusal("dependency_unavailable", 503, "acceptance_jobs") from None

        try:
            proposal = self.intake.propose(
                realm,
                batch_id,
                binding,
                head,
                receipts,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
                admit=admit,
            )
        except AcceptanceRefusal as refusal:
            raise _refused(refusal) from None
        staged = self.intake.staged(realm, batch_id, tenant_id=tenant)
        decision = Ref(
            SCHEMA_OF["AcceptanceDecision"],
            "AcceptanceDecision",
            staged.decision_id if staged else proposal.proposal_id,
        )
        return OwnerResult(
            target_ref=projection.batch_ref(batch_id),
            job_id=proposal.job_id,
            producer_state="ready",
            progress=Progress(0, 1, "acceptance decision", None),
            result_refs=(decision,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def rebaseline(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui13_8``: record an immutable ``RebaselineDraft`` proposal version."""
        tenant = _tenant(invocation)
        body = decode_rebaseline(invocation.input)
        try:
            draft = self.intake.author_rebaseline(
                invocation.realm,
                body,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except AcceptanceRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.draft_ref(draft)
        return OwnerResult(
            target_ref=result,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "rebaseline proposal", None),
            result_refs=(result,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    # --- reads ------------------------------------------------------------------------------

    def _authored_reader(self) -> AuthoredReader:
        def read(
            scope: GrantScope,
            artifact_id: str,
            version: str | None,
            now: datetime,
            invocation: ReadInvocation,
        ) -> tuple[dict[str, Any], dict[str, Any]] | None:
            if scope.tenant_id is None:
                return None
            versions = self.intake.drafts(scope.realm, artifact_id, tenant_id=scope.tenant_id)
            chosen = (
                versions[-1]
                if versions and version is None
                else next((d for d in versions if d.version == version), None)
            )
            if chosen is None:
                return None
            state = projection.draft_state(chosen, scope, now)
            return state, projection.authored_document(chosen, scope, self.pseudonyms)

        return read

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the seven reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if operation_id == "e201_native_intake_inspect":
            if query:
                raise CommandRefusal("invalid_request", 400, "query_parameters")
            return self._inspect(grant, tenant, identifier, now)
        if operation_id in ("c201_ui13_1", "c201_ui13_4"):
            return self._list(operation_id, grant, query)
        cursor, limit, only = (
            (None, 0, None)
            if operation_id in ("c201_ui13_2", "c201_ui13_5")
            else query_parameters(query)
        )
        if operation_id in ("c201_ui13_2", "c201_ui13_5") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if operation_id in ("c201_ui13_2", "c201_ui13_3"):
            staged = self.intake.by_coverage(realm, identifier, tenant_id=tenant)
            if staged is None:
                raise CommandRefusal("absent", 404, "coverage_absent")
            decision = self.intake.decision(realm, staged.decision_id, tenant_id=tenant)
            if operation_id == "c201_ui13_2":
                return {
                    "state": projection.coverage_state(
                        staged, decision, grant, self.operations, now
                    ),
                    "document": dict(staged.coverage),
                }
            entries = projection.history(staged.events, "c201_ui13_7", grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        found = self.intake.decision(realm, identifier, tenant_id=tenant)
        if found is None:
            raise CommandRefusal("absent", 404, "acceptance_decision_absent")
        if operation_id == "c201_ui13_5":
            staged = self.intake.staged(realm, found.batch_id, tenant_id=tenant)
            return {
                "state": projection.decision_state(found, staged, grant, now),
                "document": dict(found.document),
            }
        entries = projection.history(found.events, "c201_ui13_7", grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "HistoryPage")

    def _list(
        self, operation_id: str, grant: GrantScope, query: Mapping[str, str]
    ) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        realm, tenant = grant.realm, str(grant.tenant_id)
        items: list[tuple[str, dict[str, Any]]]
        if operation_id == "c201_ui13_1":
            items = [
                (str(s.coverage["envelope"]["id"]), dict(s.coverage))
                for s in self.intake.staged_list(realm, tenant_id=tenant)
            ]
            kind = "CoveragePage"
        else:
            items = [
                (d.decision_id, dict(d.document))
                for d in self.intake.decisions(realm, tenant_id=tenant)
            ]
            kind = "AcceptanceDecisionPage"
        return _paged(items, cursor, limit, only, grant, kind)

    def _told(self, conn: Any, tenant: str, identifier: str) -> BatchInspection | None:
        """The batch, unless an open repair names it or one of its observations."""
        held = held_records(self.holds, conn, tenant)
        found = read_native_batch(conn, tenant, identifier)
        if found is None:
            return None
        members = found.document["batch"]["observation_refs"]
        nodes = [(BATCH, identifier, ""), *((OBSERVATION, str(m), "") for m in members)]
        return None if held.any_of(nodes, [found.scope_id]) else found

    def _inspect(
        self, grant: GrantScope, tenant: str, identifier: str, now: datetime
    ) -> dict[str, Any]:
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        store = self.store
        if store is None:
            raise CommandRefusal("dependency_unavailable", 503, "native_batch_store")
        try:
            found = store.read(tenant, lambda conn: self._told(conn, tenant, identifier))
        except AcceptanceRefusal as refusal:
            raise _refused(refusal) from None
        if found is None:
            raise CommandRefusal("absent", 404, "native_batch_absent")
        document = found.document
        return {
            "state": projection.batch_state(
                document["batch"], document["completeness"], grant, now
            ),
            "document": document,
        }


def _paged(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
) -> dict[str, Any]:
    kept = [(k, d) for k, d in items if only is None or k == only]
    start = 0
    if cursor is not None:
        found = [i for i, (k, _) in enumerate(kept) if k == cursor]
        if not found:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = found[0] + 1
    shown = kept[start : start + limit]
    more = shown[-1][0] if shown and start + limit < len(kept) else None
    return page([d for _, d in shown], more, [], grant, kind)


def read_native_acceptance(
    service: CommandService,
    owner: NativeAcceptanceOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI13 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, NATIVE_ACCEPTANCE_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "native_acceptance_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
