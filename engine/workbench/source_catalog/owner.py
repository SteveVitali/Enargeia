"""The C201-UI01 catalog inventory and C201-UI04 source group owner on the shared protocol.

``SourceCatalogOwner`` installs the handlers of ``c201_ui01_4`` (create a catalog object),
``c201_ui01_5`` (append a revision), ``c201_ui01_6`` (retire), ``c201_ui04_4`` (create a source
group), ``c201_ui04_5`` (append a frozen revision), ``c201_ui04_6`` (retire) and ``c201_ui04_7``
(freeze the members again with their eligibility) on the shared command registry
(``with_handler`` only), each under the ``source catalog`` purpose only, so each runs after the
shared protocol's admission, idempotency, scope, policy-epoch, control-generation and budget-root
checks and the browser and API clients reach the same handler. ``read_source_catalog`` serves the
six reads (``c201_ui01_1``-``3``, ``c201_ui04_1``-``3``) after the same current-scope check.

A create or revision decodes the closed C201 document (malformed: 400 with every field pointer)
and hands it, with the caller's realm and server-derived principal, to ``engine.source_catalog``,
whose refusal comes before any change: absent 404, stale head or retired record 409, invalid
meaning 422 (with the field pointers). A retirement or member resolution takes the E201
``ControlInput``: its ``target_ref`` must be the record's exact head (409 otherwise), a
retirement needs at least one ``basis_refs`` entry, and no checkpoint applies (422).
``target_head`` gives the shared admission the record's transport ETag and head reference, so a
stale preview is 412.

Tenant scope (ADR-139 §1, the ADR-133 §5 precedent): a record keeps the tenant that created it. A
change is accepted only from that tenant's grant: a shared (tenantless) record needs a
platform-scope authority no grant carries (403 ``platform_scope_required``, D-OPS03-10), and
another tenant's record is 403 ``record_of_another_tenant``; both refuse before any change. A
source group is read only by its own tenant (another tenant's group is absent, 404); a catalog
object is read by every tenant with its provenance withheld from the others (``projection``).

Nothing is connected in the shipped runtime (``Runtime.source_catalog`` is ``None``): every
UI01/UI04 route refuses with a typed 503 (ADR-137).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey, SecurityContext
from engine.source_catalog import (
    GROUP_KIND,
    CatalogRef,
    CatalogRefusal,
    CatalogVersion,
    ShapeError,
    SourceCatalog,
)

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
    decode_control_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection
from .projection import wire

CATALOG_PURPOSE: Final = "source catalog"
OBJECT_READS: Final = ("c201_ui01_1", "c201_ui01_2", "c201_ui01_3")
GROUP_READS: Final = ("c201_ui04_1", "c201_ui04_2", "c201_ui04_3")
READS: Final = (*OBJECT_READS, *GROUP_READS)
COMMANDS: Final = (
    "c201_ui01_4",
    "c201_ui01_5",
    "c201_ui01_6",
    "c201_ui04_4",
    "c201_ui04_5",
    "c201_ui04_6",
    "c201_ui04_7",
)
_GROUP_OPERATIONS: Final = frozenset({*GROUP_READS, "c201_ui04_4", "c201_ui04_5", "c201_ui04_6",
                                      "c201_ui04_7"})  # fmt: skip
_HEAD_OPERATIONS: Final = frozenset(COMMANDS) - {"c201_ui01_4", "c201_ui04_4"}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
}


def _refused(refusal: CatalogRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = [FieldError("/input" + p.pointer, p.code) for p in refusal.problems]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _record_id(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _exact(ref: Ref, kind_group: bool) -> CatalogRef:
    """The catalog ref a cited E201 ``Ref`` names: exact, of the record's own schema (422)."""
    group = ref.kind == GROUP_KIND
    if ref.version is None or ref.digest is None or group != kind_group:
        raise CommandRefusal("invalid_semantics", 422, "target_ref_not_exact")
    exact = CatalogRef(ref.kind, ref.id, ref.version, ref.digest)
    if ref.schema_uri != exact.schema_uri:
        raise CommandRefusal("invalid_semantics", 422, "target_ref_not_exact")
    return exact


class SourceCatalogOwner:
    """The owner of the C201-UI01 and C201-UI04 handlers and reads (module docstring)."""

    def __init__(
        self, catalog: SourceCatalog, operations: Catalog, pseudonyms: DigestKey | None = None
    ) -> None:
        self.catalog = catalog
        self.operations = operations
        # The history pseudonym key: process-local, like the catalog it describes (ADR-124 §6).
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's seven command handlers, each under the catalog's
        purpose only (another purpose is refused before any grant is consulted)."""
        handlers = {
            "c201_ui01_4": self.create_object,
            "c201_ui01_5": self.revise_object,
            "c201_ui01_6": self.retire_object,
            "c201_ui04_4": self.create_group,
            "c201_ui04_5": self.revise_group,
            "c201_ui04_6": self.retire_group,
            "c201_ui04_7": self.resolve_members,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=CATALOG_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The record's current transport head for a resource command (``None``: absent)."""
        if operation_id not in _HEAD_OPERATIONS:
            return None
        names = {p.name: p.value for p in path_parameters}
        state = self.catalog.record(scope.realm, names.get("id", ""))
        if state is None or (state.kind == GROUP_KIND) != (operation_id in _GROUP_OPERATIONS):
            return None
        if not state.visible_to(scope.tenant_id):
            return None
        return TargetHead(state.etag, (wire(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def create_object(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui01_4``: record a new catalog object under a new opaque identifier."""
        return self._version(
            invocation,
            lambda: self.catalog.create_object(
                invocation.realm,
                invocation.input,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "catalog object version",
        )

    def revise_object(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui01_5``: append a revision naming exactly the current head."""
        return self._version(
            invocation,
            lambda: self.catalog.revise_object(
                invocation.realm,
                self._visible_id(invocation),
                invocation.input,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "catalog object version",
        )

    def retire_object(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui01_6``: retire the object at its exact head."""
        target, basis = self._control(invocation, group=False)
        return self._version(
            invocation,
            lambda: self.catalog.retire_object(
                invocation.realm,
                self._visible_id(invocation),
                target,
                basis,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "catalog object retirement",
        )

    def create_group(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui04_4``: record a new source group over exact current members."""
        return self._version(
            invocation,
            lambda: self.catalog.create_group(
                invocation.realm,
                invocation.input,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "source group manifest",
        )

    def revise_group(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui04_5``: append a frozen group revision naming exactly the current head."""
        return self._version(
            invocation,
            lambda: self.catalog.revise_group(
                invocation.realm,
                self._visible_id(invocation),
                invocation.input,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "source group manifest",
        )

    def resolve_members(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui04_7``: freeze the head's exact members again with their eligibility."""
        target, basis = self._control(invocation, group=True)
        return self._version(
            invocation,
            lambda: self.catalog.resolve_group(
                invocation.realm,
                self._visible_id(invocation),
                target,
                basis,
                invocation.principal_id,
                invocation.command_id,
                invocation.now,
                tenant_id=_tenant(invocation),
            ),
            "source group manifest",
        )

    def retire_group(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui04_6``: retire the group at its exact head; its manifests stay."""
        target, basis = self._control(invocation, group=True)
        try:
            self.catalog.retire_group(
                invocation.realm, self._visible_id(invocation), target, basis,
                invocation.principal_id, invocation.command_id, invocation.now,
                tenant_id=_tenant(invocation),
            )  # fmt: skip
        except CatalogRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, target, (target,), "source group retirement")

    def _visible_id(self, invocation: Invocation) -> str:
        """The path's record id when the caller may read it; another tenant's source group is
        absent to the caller, exactly as an unknown one (404)."""
        record_id = _record_id(invocation)
        state = self.catalog.record(invocation.realm, record_id)
        if state is not None and not state.visible_to(invocation.tenant_id):
            raise _refused(
                CatalogRefusal(
                    "absent",
                    "source_group_absent" if state.kind == GROUP_KIND else "catalog_object_absent",
                )
            )
        return record_id

    @staticmethod
    def _control(
        invocation: Invocation, *, group: bool
    ) -> tuple[CatalogRef, tuple[dict[str, str], ...]]:
        control = decode_control_input(invocation.input)
        if control.checkpoint_ref is not None:
            raise CommandRefusal(
                "invalid_semantics", 422, "checkpoint_unsupported",
                field_errors=[FieldError("/input/checkpoint_ref", "checkpoint_unsupported")],
            )  # fmt: skip
        return _exact(control.target_ref, group), tuple(r.wire() for r in control.basis_refs)

    def _version(
        self, invocation: Invocation, act: Callable[[], CatalogVersion], unit: str
    ) -> OwnerResult:
        try:
            version = act()
        except ShapeError as error:
            errors = [FieldError("/input" + p.pointer, p.code) for p in error.problems]
            raise CommandRefusal(
                "invalid_request", 400, "catalog_document_shape", field_errors=errors
            ) from None
        except CatalogRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, version.ref, (version.ref,), unit)

    @staticmethod
    def _result(
        invocation: Invocation, target: CatalogRef, results: tuple[CatalogRef, ...], unit: str
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=wire(target),
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=tuple(wire(r) for r in results),
            audit_ref=_audit(invocation),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the six reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        realm = grant.realm
        group = operation_id in _GROUP_OPERATIONS
        if operation_id in ("c201_ui01_1", "c201_ui04_1"):
            states = (
                self.catalog.groups(realm, tenant_id=grant.tenant_id)
                if group
                else self.catalog.objects(realm)
            )
            # The inventory lists each record's head; ``filter_ref`` lists one record's versions.
            versions = [
                (state, version)
                for state in states
                if only is None or state.record_id == only
                for version in (state.versions if only is not None else [state.head])
            ]
            start = 0
            if cursor is not None:
                found = [i for i, (_, v) in enumerate(versions) if v.ref.digest == cursor]
                if not found and re.fullmatch(r"[0-9a-f]{64}", cursor):
                    # A well-formed cursor whose version is no longer listed (the record was
                    # revised between pages): start the list again.
                    raise CommandRefusal("expired", 410, "cursor_expired")
                if not found:
                    raise CommandRefusal("invalid_request", 400, "cursor_parameter")
                start = found[0] + 1
            shown = versions[start : start + limit]
            more = shown[-1][1].ref.digest if start + limit < len(versions) else None
            kind = "SourceGroupPage" if group else "CatalogObjectPage"
            items = [projection.document(s, v, grant, self.pseudonyms) for s, v in shown]
            return page(items, more, [], grant, kind)
        state = self.catalog.record(realm, identifier)
        if (
            state is None
            or (state.kind == GROUP_KIND) != group
            or not state.visible_to(grant.tenant_id)
        ):
            raise CommandRefusal(
                "absent", 404, "source_group_absent" if group else "catalog_object_absent"
            )
        if operation_id in ("c201_ui01_2", "c201_ui04_2"):
            dependents = self.catalog.dependents(realm, state.record_id, tenant_id=grant.tenant_id)
            return {
                "state": projection.record_state(state, grant, self.operations, now, dependents),
                "document": projection.document(state, state.head, grant, self.pseudonyms),
            }
        entries = projection.history(state, receipt, grant, self.pseudonyms)
        kind = "SourceGroupHistory" if group else "CatalogObjectHistory"
        return history_page(entries, cursor, limit, only, grant, kind)


def read_source_catalog(
    service: CommandService,
    owner: SourceCatalogOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI01/UI04 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, CATALOG_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "source_catalog_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> str | None:
        # Only the caller's own retained receipt, as the receipt read itself answers it.
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        return entry.operation.operation_id

    return owner.read(operation_id, grant, identifier, query, receipt, now)
