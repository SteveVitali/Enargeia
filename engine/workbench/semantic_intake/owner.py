"""The C201-UI14 semantic input and SEM-C01 evidence-view owner on the shared protocol.

``SemanticIntakeOwner`` installs the handlers of ``c201_ui14_5`` (redeliver one recorded packet
to its consumer), ``sem_c01_5`` (assemble one task-scoped evidence view) and ``sem_c01_6``
(validate a recorded view) on the shared command registry (``with_handler`` only), each under
the ``semantic intake`` purpose, so all three run after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. ``read_semantic_intake`` serves the seven reads
(``c201_ui14_1``-``4``, ``sem_c01_1``-``3``) after the same current-scope check.

Every read and command judges the packet's use again now (``SemanticIntake.use_state``): a list
omits a packet or view whose use is not current (``use_not_current``, a ``partial`` page), an
item read of one is 403, unknown current control is 503. A redelivery is judged too: its
precondition read of a packet whose use is not current is 403 like the item read, and the
library refuses the duplicate of an accepted packet whose use is withdrawn (403, nothing
recorded). A validation is the act that records a withdrawn use: it records ``blocked``
(SEAM-STALE-PERMISSION). A tenantless grant would act platform-wide: the owner refuses it 403
``platform_scope_required`` (D-OPS03-10; the shared scope check answers such a grant 404 before
the owner is reached). The redeliver and validate commands are item commands: their
``ControlInput.target_ref`` must be the exact packet or view (422 otherwise), and their If-Match
is the record's head (``target_head``). The library's refusals map
to absent 404, conflict 409, forbidden 403, invalid meaning 422, a ref no longer current 412,
unknown authority 503. ``StoredBatches`` is the production ``NativeBatches`` seam over native
acceptance's stored batch inspection (``read_native_batch``). Nothing is connected in the
shipped runtime (``Runtime.semantic_intake`` is ``None``): every route is a typed 503 (ADR-175).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from engine.native_acceptance import AcceptanceRefusal, read_native_batch
from engine.normalization import ReleaseHolds
from engine.security import DigestKey, SecurityContext
from engine.semantic_intake import (
    SECTIONS,
    AssembleRequest,
    EvidenceViews,
    IntakeRefusal,
    PacketState,
    SemanticIntake,
    ViewState,
)

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..held_records import held_records
from ..native_handles import NativeHandleStore
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection

SEMANTIC_INTAKE_PURPOSE: Final = "semantic intake"
READS: Final = (
    "c201_ui14_1",
    "c201_ui14_2",
    "c201_ui14_3",
    "c201_ui14_4",
    "sem_c01_1",
    "sem_c01_2",
    "sem_c01_3",
)
COMMANDS: Final = ("c201_ui14_5", "sem_c01_5", "sem_c01_6")
ASSEMBLE_MEMBERS: Final = (
    "source_packet_refs",
    "task_kind",
    "profile_ref",
    "knowledge_package_refs",
    "requested_sections",
    "max_bytes",
    "omit_unavailable",
)
_C201_REF: Final = ("kind", "id", "version", "digest")
_DIGEST: Final = ("algorithm", "hex", "subject")
_ARTIFACT_REF: Final = ("id", "version", "kind", "schema_version", "digest")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256
_MAX_BYTES: Final = 1_048_576


class StoredBatches:
    """The production ``NativeBatches`` seam: one fresh read-only snapshot of a stored batch of
    the tenant through native acceptance's own inspection (never a second batch reader). One that
    an open repair withholds is not there, as in native acceptance's own read."""

    def __init__(self, store: NativeHandleStore, holds: ReleaseHolds | None) -> None:
        self.store = store
        self.holds = holds  # the owner of open repairs; without one no batch is read

    def inspect(self, tenant_id: str, batch_id: str) -> Mapping[str, Any] | None:
        def told(conn: Any) -> Mapping[str, Any] | None:
            held = held_records(self.holds, conn, tenant_id)
            found = read_native_batch(conn, tenant_id, batch_id)
            if found is None or held.batch(found.document, found.scope_id):
                return None
            return found.document

        try:
            return self.store.read(tenant_id, told)
        except AcceptanceRefusal as refusal:
            raise IntakeRefusal("unavailable", refusal.code) from None


def _refused(refusal: IntakeRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _text(reader: Any, value: object, pointer: str) -> None:
    if type(value) is str and "\x00" in value:
        reader.fail(pointer, "nul_character")


def _c201_ref(reader: Any, value: object, pointer: str) -> dict[str, Any]:
    got = reader.members(value, pointer, _C201_REF)
    for name in ("kind", "id", "version"):
        if name in got:
            _text(reader, got[name], f"{pointer}/{name}")
            reader.text(got[name], f"{pointer}/{name}", 512)
    digest = reader.members(got.get("digest"), f"{pointer}/digest", _DIGEST)
    for name in _DIGEST:
        if name in digest:
            reader.text(digest[name], f"{pointer}/digest/{name}")
    return {**got, "digest": dict(digest)}


def decode_assemble(plain: object) -> AssembleRequest:
    """The closed E201 ``EvidenceAssembleRequest`` at ``/input`` (400 with every field error; a
    NUL in any text included). Its meaning (one packet, sections, profile) is the library's."""
    reader = FieldReader()
    got = reader.members(plain, "/input", ASSEMBLE_MEMBERS)
    refs = [
        _c201_ref(reader, item, f"/input/source_packet_refs/{i}")
        for i, item in enumerate(reader.items(got.get("source_packet_refs"),
                                              "/input/source_packet_refs", 16))
    ]  # fmt: skip
    if "source_packet_refs" in got and not refs:
        reader.fail("/input/source_packet_refs", "min_items")
    task = got.get("task_kind")
    _text(reader, task, "/input/task_kind")
    reader.text(task, "/input/task_kind")
    profile = got.get("profile_ref")
    if profile is not None:
        reader.members(profile, "/input/profile_ref", _ARTIFACT_REF)
    packages = reader.items(got.get("knowledge_package_refs"), "/input/knowledge_package_refs",
                            16)  # fmt: skip
    for i, item in enumerate(packages):
        reader.members(item, f"/input/knowledge_package_refs/{i}", _ARTIFACT_REF)
    sections = reader.items(got.get("requested_sections"), "/input/requested_sections", 8)
    for i, section in enumerate(sections):
        if section not in SECTIONS:
            reader.fail(f"/input/requested_sections/{i}", "enum")
    if "requested_sections" in got and not sections:
        reader.fail("/input/requested_sections", "min_items")
    size = got.get("max_bytes")
    if "max_bytes" in got and (type(size) is not int or not 1 <= size <= _MAX_BYTES):
        reader.fail("/input/max_bytes", "range")
    if "omit_unavailable" in got and got.get("omit_unavailable") is not True:
        reader.fail("/input/omit_unavailable", "const")
    reader.done("evidence_assemble_request_shape")
    return AssembleRequest(
        tuple(refs), str(task), None if profile is None else dict(profile),
        tuple(dict(p) for p in packages), tuple(str(s) for s in sections), int(str(size)),
    )  # fmt: skip


def _exact(target: Ref, expected: Ref, code: str) -> None:
    """A control's target must be exactly ``expected`` (kind, schema, ID, version, digest)."""
    if (target.schema_uri, target.kind) != (expected.schema_uri, expected.kind):
        raise CommandRefusal("invalid_semantics", 422, f"{code}_wrong_kind")
    if target != expected:
        raise CommandRefusal("invalid_semantics", 422, f"{code}_differs")


class SemanticIntakeOwner:
    """The owner of the C201-UI14 and SEM-C01 handlers and reads (module docstring)."""

    def __init__(
        self,
        intake: SemanticIntake,
        views: EvidenceViews,
        operations: Catalog,
        *,
        pseudonyms: DigestKey | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.intake = intake
        self.views = views
        self.operations = operations
        self.pseudonyms = pseudonyms or DigestKey.generate()
        # The precondition read judges current use at the runtime's own clock.
        self.clock = clock or (lambda: datetime.now(UTC))

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's three handlers under the semantic intake purpose."""
        handlers: dict[str, CommandHandler] = {
            "c201_ui14_5": self.redeliver,
            "sem_c01_5": self.assemble,
            "sem_c01_6": self.validate,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=SEMANTIC_INTAKE_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The packet's or view's current head for its item command (``sem_c01_5`` is a
        collection command: no item head). A packet whose use is not current is 403, as its item
        read is."""
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        tenant = scope.tenant_id
        if tenant is None:
            return None
        if operation_id == "c201_ui14_5":
            packet = self.intake.packet(scope.realm, identifier, tenant_id=tenant)
            if packet is None:
                return None
            if not self._current(scope.realm, tenant, packet, self.clock()):
                raise CommandRefusal("forbidden", 403, "use_not_current")
            return TargetHead(projection.packet_etag(packet), (projection.packet_ref(packet),))
        if operation_id == "sem_c01_6":
            view = self.views.view(scope.realm, identifier, tenant_id=tenant)
            if view is None:
                return None
            return TargetHead(projection.view_etag(view), (projection.view_ref(view),))
        return None

    def _packet(self, realm: str, tenant: str, identifier: str) -> PacketState:
        packet = self.intake.packet(realm, identifier, tenant_id=tenant)
        if packet is None:
            raise CommandRefusal("absent", 404, "packet_absent")
        return packet

    def redeliver(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui14_5``: consume one recorded packet again (``SemanticIntake.redeliver``)."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        packet = self._packet(invocation.realm, tenant, _identifier(invocation))
        _exact(control.target_ref, projection.packet_ref(packet), "packet_ref")
        try:
            state = self.intake.redeliver(
                invocation.realm, packet.packet_id, tenant_id=tenant,
                actor=invocation.principal_id, command_id=invocation.command_id,
                now=invocation.now,
            )  # fmt: skip
        except IntakeRefusal as refusal:
            raise _refused(refusal) from None
        receipt = state.receipts[-1]
        return OwnerResult(
            target_ref=projection.packet_ref(state),
            job_id=None,
            producer_state="blocked" if receipt.status == "blocked" else "succeeded",
            progress=Progress(1, 1, f"receipt {receipt.status}", None),
            result_refs=(projection.record_ref(receipt.ref),),
            audit_ref=_audit(invocation),
        )

    def assemble(self, invocation: Invocation) -> OwnerResult:
        """``sem_c01_5``: assemble one task-scoped evidence view (``EvidenceViews.assemble``)."""
        tenant = _tenant(invocation.tenant_id)
        request = decode_assemble(invocation.input)
        try:
            view = self.views.assemble(
                invocation.realm, request, tenant_id=tenant, actor=invocation.principal_id,
                command_id=invocation.command_id, now=invocation.now,
            )  # fmt: skip
        except IntakeRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.view_ref(view)
        needs = [projection.record_ref(r) for r in view.receipt.document["evidence_need_refs"]]
        return OwnerResult(
            target_ref=result,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "evidence view", None),
            result_refs=(result, projection.record_ref(view.receipt.ref), *needs),
            audit_ref=_audit(invocation),
        )

    def validate(self, invocation: Invocation) -> OwnerResult:
        """``sem_c01_6``: validate a recorded view now (``EvidenceViews.validate``)."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        view = self.views.view(invocation.realm, _identifier(invocation), tenant_id=tenant)
        if view is None:
            raise CommandRefusal("absent", 404, "view_absent")
        _exact(control.target_ref, projection.view_ref(view), "view_ref")
        try:
            state = self.views.validate(
                invocation.realm,
                view.view_id,
                tenant_id=tenant,
                actor=invocation.principal_id,
                now=invocation.now,
            )
        except IntakeRefusal as refusal:
            raise _refused(refusal) from None
        return OwnerResult(
            target_ref=projection.view_ref(state),
            job_id=None,
            producer_state="succeeded" if state.lifecycle == "valid" else "blocked",
            progress=Progress(1, 1, f"view {state.lifecycle}", None),
            result_refs=(projection.view_ref(state),),
            audit_ref=_audit(invocation),
        )

    # --- reads ------------------------------------------------------------------------------

    def _current(self, realm: str, tenant: str, packet: PacketState, now: datetime) -> bool:
        try:
            return self.intake.use_state(realm, tenant, packet.document(), now) == "permit"
        except IntakeRefusal as refusal:
            raise _refused(refusal) from None

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the seven reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        if operation_id in ("c201_ui14_1", "sem_c01_1"):
            return self._list(operation_id, grant, tenant, query, now)
        if operation_id in ("c201_ui14_2", "sem_c01_2") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        if operation_id.startswith("c201_ui14"):
            packet = self._packet(realm, tenant, identifier)
            if not self._current(realm, tenant, packet, now):
                raise CommandRefusal("forbidden", 403, "use_not_current")
            if operation_id == "c201_ui14_2":
                state = projection.packet_state(packet, grant, self.operations, now)
                return {"state": state, "document": packet.document()}
            cursor, limit, only = query_parameters(query)
            if operation_id == "c201_ui14_3":
                entries = projection.history(packet.events, grant, self.pseudonyms)
                return history_page(entries, cursor, limit, only, grant, "HistoryPage")
            receipts = [(r.receipt_id, dict(r.document)) for r in packet.receipts]
            return _paged(receipts, cursor, limit, only, grant, "ReceiptPage", [])
        view = self.views.view(realm, identifier, tenant_id=tenant)
        if view is None:
            raise CommandRefusal("absent", 404, "view_absent")
        parent = self._packet(realm, tenant, view.packet_id)
        if not self._current(realm, tenant, parent, now):
            raise CommandRefusal("forbidden", 403, "use_not_current")
        if operation_id == "sem_c01_2":
            state = projection.view_state(view, grant, self.operations, now)
            return {"state": state, "document": view.document()}
        cursor, limit, only = query_parameters(query)
        entries = projection.history(view.events, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "HistoryPage")

    def _list(
        self, operation_id: str, grant: GrantScope, tenant: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        cursor, limit, only = query_parameters(query)
        realm = grant.realm
        items: list[tuple[str, dict[str, Any]]] = []
        omitted = False
        packets = {p.packet_id: p for p in self.intake.packets(realm, tenant_id=tenant)}
        current = {k: self._current(realm, tenant, p, now) for k, p in packets.items()}
        if operation_id == "c201_ui14_1":
            for key, packet in packets.items():
                if current[key]:
                    items.append((key, packet.document()))
                omitted = omitted or not current[key]
            kind = "SemanticInputPage"
        else:
            views: Sequence[ViewState] = self.views.views(realm, tenant_id=tenant)
            for view in views:
                if current.get(view.packet_id, False):
                    items.append((view.view_id, view.document()))
                else:
                    omitted = True
            kind = "EvidenceViewPage"
        return _paged(items, cursor, limit, only, grant, kind,
                      ["use_not_current"] if omitted else [])  # fmt: skip


def _paged(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: list[str],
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
    return page([d for _, d in shown], more, omissions, grant, kind)


def read_semantic_intake(
    service: CommandService,
    owner: SemanticIntakeOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI14 or SEM-C01 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_INTAKE_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_intake_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
