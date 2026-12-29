"""The C201-UI03 native schema and stream contract owner on the shared protocol.

``NativeContractsOwner`` installs the handlers of ``c201_ui03_4``/``5``/``6`` (create, revise,
retire a stream contract), ``c201_ui03_10``/``11`` (create, revise a native schema),
``c201_ui03_15``/``16`` (create, revise a connector profile) and ``c201_ui03_17`` (author a
capability probe plan) on the shared command registry (``with_handler`` only), each under the
``native contracts`` purpose, so every one runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. It installs the closed authoring kinds ``ConnectorDraft`` and
``CapabilityProbeDraft`` (``with_kind``) for their immutable reads only: their author permission
is "use existing owning command permission", which the generic authoring create never grants
(403). ``read_native_contracts`` serves the nine reads (``c201_ui03_1``-``3``, ``7``-``9``,
``12``-``14``) after the same current-scope check.

A C201 document (``StreamContract``, ``NativeSchemaRevision``) is decoded by
``engine.native_contracts`` and an E201 draft (``ConnectorDraft``, ``CapabilityProbeDraft``) here
(malformed: 400 with every field pointer); the registry's refusal comes before any change: absent
404 (another tenant's record is absent), stale head 409, invalid meaning 422 (with the pointers),
an unanswered observation owner 503. A retirement takes the E201 ``ControlInput``: its
``target_ref`` must be the stream's exact head, with no checkpoint and at least one operator-entered
``basis_refs`` entry, each of a kind E201 defines that can ground a retirement
(``RETIREMENT_BASIS_KINDS``, under its E201 definition URI; any other kind is 422
``retirement_basis_kind``). Text holding a NUL is 400 (the durable store cannot hold it).
``target_head`` gives the shared admission each record's transport ETag and head reference, so a
stale preview is 412. A grant with no tenant would act platform-wide, which no
grant may (403 ``platform_scope_required``, D-OPS03-10).

Nothing is connected in the shipped runtime (``Runtime.native_contracts`` is ``None``): every
UI03 route refuses with a typed 503 (ADR-150).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import EVALUATION_KIND, EVALUATION_SCHEMA
from engine.native_contracts import (
    CONNECTOR_KIND,
    CONNECTOR_SCHEMA,
    NATIVE_SCHEMA_KIND,
    PLATFORMS,
    PROBE_CLASSES,
    PROBE_KIND,
    PROBE_SCHEMA,
    STREAM_KIND,
    STREAM_SCHEMA,
    TEST_VERDICTS,
    ContractRecord,
    ContractRef,
    ContractRefusal,
    ContractShapeError,
    ContractVersion,
    NativeContracts,
    capability_problems,
)
from engine.security import DigestKey, SecurityContext
from engine.source_catalog import CATALOG_OBJECT_SCHEMA, OBJECT_KINDS, CatalogRef

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
    AuthoredReader,
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    FieldReader,
    Invocation,
    KindOwner,
    OwnerResult,
    PathParameter,
    Progress,
    ReadInvocation,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection
from .projection import wire

NATIVE_CONTRACTS_PURPOSE: Final = "native contracts"
STREAM_READS: Final = ("c201_ui03_1", "c201_ui03_2", "c201_ui03_3")
SCHEMA_READS: Final = ("c201_ui03_7", "c201_ui03_8", "c201_ui03_9")
CONNECTOR_READS: Final = ("c201_ui03_12", "c201_ui03_13", "c201_ui03_14")
READS: Final = (*STREAM_READS, *SCHEMA_READS, *CONNECTOR_READS)
COMMANDS: Final = (
    "c201_ui03_4", "c201_ui03_5", "c201_ui03_6", "c201_ui03_10", "c201_ui03_11",
    "c201_ui03_15", "c201_ui03_16", "c201_ui03_17",
)  # fmt: skip
_KIND_OF_READ: Final = {
    **dict.fromkeys(STREAM_READS, STREAM_KIND),
    **dict.fromkeys(SCHEMA_READS, NATIVE_SCHEMA_KIND),
    **dict.fromkeys(CONNECTOR_READS, CONNECTOR_KIND),
}
_HEADS: Final = {
    "c201_ui03_5": STREAM_KIND,
    "c201_ui03_6": STREAM_KIND,
    "c201_ui03_11": NATIVE_SCHEMA_KIND,
    "c201_ui03_16": CONNECTOR_KIND,
}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "unavailable": ("current_authority_unknown", 503),
}
CONNECTOR_MEMBERS: Final = (
    "name", "version", "implementation_ref", "platform", "representation_mime_types",
    "schema_ref", "parser_ref", "claimed_capabilities", "origin_policy_ref", "test_manifest_ref",
    "max_response_bytes", "max_page_count", "expected_previous",
)  # fmt: skip
PROBE_MEMBERS: Final = (
    "name", "version", "expected_previous", "catalog_object_ref", "connector_ref",
    "claimed_capabilities", "test_manifest", "max_requests", "max_bytes", "max_elapsed_ms",
    "use_evaluation_ref", "probe_class",
)  # fmt: skip
MANIFEST_MEMBERS: Final = ("cases", "preserve_failures")
CASE_MEMBERS: Final = (
    "case_id", "fixture_ref", "expected_schema_ref", "expected_verdict", "expected_codes",
)  # fmt: skip
# The E201 definitions a stream retirement may cite as its basis: a retention or legal
# disposition, a repair proposal, a drift inspection (each is an E201 ``$defs`` entry; the tests
# check it against the pinned contract). ADR-151 §9.
RETIREMENT_BASIS_KINDS: Final = ("DispositionRequest", "RepairProposalDraft", "DriftInspection")
_LIST_KIND: Final = {
    STREAM_KIND: "StreamContractPage",
    NATIVE_SCHEMA_KIND: "NativeSchemaPage",
    CONNECTOR_KIND: "ConnectorProfilePage",
}


def _refused(refusal: ContractRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = [FieldError("/input" + p.pointer, p.code) for p in refusal.problems]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _shape(error: ContractShapeError, guard: str) -> CommandRefusal:
    errors = [FieldError("/input" + p.pointer, p.code) for p in error.problems]
    return CommandRefusal("invalid_request", 400, guard, field_errors=errors)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _exact(value: Ref, kind: str, schema_uri: str, code: str) -> ContractRef:
    """The exact registry version an E201 ``Ref`` names (422 ``code`` otherwise)."""
    if (
        value.version is None
        or value.digest is None
        or value.kind != kind
        or value.schema_uri != schema_uri
    ):
        raise CommandRefusal("invalid_semantics", 422, code)
    return ContractRef(kind, value.id, value.version, value.digest)


def _positive(reader: FieldReader, got: Mapping[str, Any], names: tuple[str, ...]) -> None:
    for name in names:
        value = got.get(name)
        if name in got and (type(value) is not int or value < 1):
            reader.fail(f"/input/{name}", "minimum")


def _claims(reader: FieldReader, value: object, max_items: int | None = None) -> None:
    for problem in capability_problems(value, "/input/claimed_capabilities", max_items):
        reader.fail(problem.pointer, problem.code)


def _expected(reader: FieldReader, got: Mapping[str, Any]) -> Ref | None:
    raw = got.get("expected_previous")
    return None if raw is None else reader.ref(raw, "/input/expected_previous")


def decode_connector(plain: object) -> tuple[dict[str, Any], ContractRef | None]:
    """A closed E201 ``ConnectorDraft`` at ``/input`` (400 with every field error): its plain body
    and the exact profile version it names as ``expected_previous``."""
    reader = FieldReader()
    got = reader.members(plain, "/input", CONNECTOR_MEMBERS)
    for name in ("name", "version"):
        reader.text(got.get(name), f"/input/{name}", 256)
    for name in ("implementation_ref", "schema_ref", "parser_ref", "origin_policy_ref",
                 "test_manifest_ref"):  # fmt: skip
        reader.ref(got.get(name), f"/input/{name}")
    if "platform" in got and got["platform"] not in PLATFORMS:
        reader.fail("/input/platform", "enum")
    for index, item in enumerate(reader.items(got.get("representation_mime_types"),
                                              "/input/representation_mime_types")):  # fmt: skip
        reader.text(item, f"/input/representation_mime_types/{index}", 256)
    if "claimed_capabilities" in got:
        _claims(reader, got["claimed_capabilities"])
    _positive(reader, got, ("max_response_bytes", "max_page_count"))
    previous = _expected(reader, got)
    reader.done("connector_draft_shape")
    expected = None
    if previous is not None:
        expected = _exact(previous, CONNECTOR_KIND, CONNECTOR_SCHEMA, "expected_previous_not_exact")
    body: dict[str, Any] = dict(plain)  # type: ignore[call-overload]
    return body, expected


def decode_probe(
    plain: object,
) -> tuple[dict[str, Any], ContractRef | None, CatalogRef, ContractRef, str]:
    """A closed E201 ``CapabilityProbeDraft`` at ``/input`` (400 with every field error): its
    plain body, the expected previous plan version, the exact catalog object, the exact connector
    version and the use review it cites."""
    reader = FieldReader()
    got = reader.members(plain, "/input", PROBE_MEMBERS)
    for name in ("name", "version"):
        reader.text(got.get(name), f"/input/{name}", 256)
    previous = _expected(reader, got)
    target = reader.ref(got.get("catalog_object_ref"), "/input/catalog_object_ref")
    connector = reader.ref(got.get("connector_ref"), "/input/connector_ref")
    if "claimed_capabilities" in got:
        _claims(reader, got["claimed_capabilities"], 1000)
    manifest = reader.members(got.get("test_manifest"), "/input/test_manifest", MANIFEST_MEMBERS)
    cases = reader.items(manifest.get("cases"), "/input/test_manifest/cases", 1000)
    for index, case in enumerate(cases):
        at = f"/input/test_manifest/cases/{index}"
        item = reader.members(case, at, CASE_MEMBERS)
        reader.text(item.get("case_id"), f"{at}/case_id", 256)
        reader.ref(item.get("fixture_ref"), f"{at}/fixture_ref")
        reader.ref(item.get("expected_schema_ref"), f"{at}/expected_schema_ref")
        if "expected_verdict" in item and item["expected_verdict"] not in TEST_VERDICTS:
            reader.fail(f"{at}/expected_verdict", "enum")
        codes = reader.items(item.get("expected_codes"), f"{at}/expected_codes", 1000)
        for position, code in enumerate(codes):
            reader.text(code, f"{at}/expected_codes/{position}", 256)
    if "preserve_failures" in manifest and manifest["preserve_failures"] is not True:
        reader.fail("/input/test_manifest/preserve_failures", "const")
    _positive(reader, got, ("max_requests", "max_bytes", "max_elapsed_ms"))
    use = reader.ref(got.get("use_evaluation_ref"), "/input/use_evaluation_ref")
    if "probe_class" in got and got["probe_class"] not in PROBE_CLASSES:
        reader.fail("/input/probe_class", "enum")
    reader.done("capability_probe_shape")
    if (
        target.version is None
        or target.digest is None
        or target.kind not in OBJECT_KINDS
        or target.schema_uri != CATALOG_OBJECT_SCHEMA
    ):
        raise CommandRefusal("invalid_semantics", 422, "catalog_object_ref_not_exact")
    exact_connector = _exact(connector, CONNECTOR_KIND, CONNECTOR_SCHEMA, "connector_ref_not_exact")
    if use.kind != EVALUATION_KIND or use.schema_uri != EVALUATION_SCHEMA:
        raise CommandRefusal("invalid_semantics", 422, "use_evaluation_ref_not_an_evaluation")
    expected = None
    if previous is not None:
        expected = _exact(previous, PROBE_KIND, PROBE_SCHEMA, "expected_previous_not_exact")
    body: dict[str, Any] = dict(plain)  # type: ignore[call-overload]
    catalog_ref = CatalogRef(target.kind, target.id, target.version, target.digest)
    return body, expected, catalog_ref, exact_connector, use.id


class NativeContractsOwner:
    """The owner of the C201-UI03 handlers, reads and draft kinds (module docstring)."""

    def __init__(
        self, contracts: NativeContracts, operations: Catalog, pseudonyms: DigestKey | None = None
    ) -> None:
        self.contracts = contracts
        self.operations = operations
        # The history pseudonym key: process-local, like the registry it describes (ADR-124 §6).
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with this owner's eight command handlers, each under the native-contracts
        purpose only, and the two draft kinds' immutable reads. A runtime with several kind
        owners passes the one ``StoredKinds`` they share (default: this owner's own lookup)."""
        handlers: dict[str, CommandHandler] = {
            "c201_ui03_4": self.create_stream,
            "c201_ui03_5": self.revise_stream,
            "c201_ui03_6": self.retire_stream,
            "c201_ui03_10": self.create_schema,
            "c201_ui03_11": self.revise_schema,
            "c201_ui03_15": self.create_connector,
            "c201_ui03_16": self.revise_connector,
            "c201_ui03_17": self.author_probe,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=NATIVE_CONTRACTS_PURPOSE
            )
        lookup = stored_kinds or self.stored_kind
        for kind in (CONNECTOR_KIND, PROBE_KIND):
            owner = KindOwner(author=self._author_generic, read=self._authored_reader(kind))
            registry = registry.with_kind(kind, owner, lookup)
        return registry

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's connector profile or probe plan."""
        record = self.contracts.record(realm, artifact_id, tenant_id=tenant_id)
        if record is None or record.kind not in (CONNECTOR_KIND, PROBE_KIND):
            return None
        return record.kind, NATIVE_CONTRACTS_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The record's current transport head for an item command (``None``: absent)."""
        kind = _HEADS.get(operation_id)
        if kind is None or scope.tenant_id is None:
            return None
        names = {p.name: p.value for p in path_parameters}
        record = self.contracts.record(scope.realm, names.get("id", ""), tenant_id=scope.tenant_id)
        if record is None or record.kind != kind:
            return None
        return TargetHead(record.etag, (wire(record.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def create_stream(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_4``: record a new acquisition stream from a C201 ``StreamContract``."""
        tenant = _tenant(invocation)
        guard, contracts = "stream_contract_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.create_stream(
            invocation.realm, invocation.input, invocation.principal_id, invocation.command_id,
            invocation.now, tenant_id=tenant,
        ), "stream contract version")  # fmt: skip

    def revise_stream(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_5``: append a stream revision whose ``ref`` is the exact head."""
        tenant = _tenant(invocation)
        guard, contracts = "stream_contract_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.revise_stream(
            invocation.realm, _identifier(invocation), invocation.input, invocation.principal_id,
            invocation.command_id, invocation.now, tenant_id=tenant,
        ), "stream contract version")  # fmt: skip

    def retire_stream(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_6``: retire the stream at its exact head; its versions stay."""
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        if control.checkpoint_ref is not None:
            raise CommandRefusal(
                "invalid_semantics", 422, "checkpoint_unsupported",
                field_errors=[FieldError("/input/checkpoint_ref", "checkpoint_unsupported")],
            )  # fmt: skip
        target = _exact(control.target_ref, STREAM_KIND, STREAM_SCHEMA, "target_ref_not_exact")
        if target.id != _identifier(invocation):
            raise CommandRefusal("invalid_semantics", 422, "target_ref_differs")
        undefined = [
            FieldError(f"/input/basis_refs/{index}/kind", "retirement_basis_kind")
            for index, basis in enumerate(control.basis_refs)
            if basis.kind not in RETIREMENT_BASIS_KINDS
            or basis.schema_uri != f"{E201}#/$defs/{basis.kind}"
        ]
        if undefined:
            raise CommandRefusal(
                "invalid_semantics", 422, "retirement_basis_kind", field_errors=undefined
            )
        try:
            self.contracts.retire_stream(
                invocation.realm, target.id, target, tuple(r.wire() for r in control.basis_refs),
                invocation.principal_id, invocation.command_id, invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except ContractShapeError as error:
            raise _shape(error, "control_input_shape") from None
        except ContractRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, wire(target), "stream contract retirement")

    def create_schema(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_10``: record a new native schema of one of the tenant's streams."""
        tenant = _tenant(invocation)
        guard, contracts = "native_schema_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.create_native_schema(
            invocation.realm, invocation.input, invocation.principal_id, invocation.command_id,
            invocation.now, tenant_id=tenant,
        ), "native schema revision")  # fmt: skip

    def revise_schema(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_11``: append a native schema revision whose ``ref`` is the exact head."""
        tenant = _tenant(invocation)
        guard, contracts = "native_schema_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.revise_native_schema(
            invocation.realm, _identifier(invocation), invocation.input, invocation.principal_id,
            invocation.command_id, invocation.now, tenant_id=tenant,
        ), "native schema revision")  # fmt: skip

    def create_connector(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_15``: record a new connector profile (``expected_previous`` null)."""
        tenant = _tenant(invocation)
        body, expected = decode_connector(invocation.input)
        guard, contracts = "connector_draft_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.author_connector(
            invocation.realm, None, body, expected, invocation.principal_id,
            invocation.command_id, invocation.now, tenant_id=tenant,
        ), "connector profile version")  # fmt: skip

    def revise_connector(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_16``: a connector profile revision naming the exact head of the path's
        profile as ``expected_previous``."""
        tenant = _tenant(invocation)
        body, expected = decode_connector(invocation.input)
        identifier = _identifier(invocation)
        if expected is not None and expected.id != identifier:
            raise CommandRefusal("invalid_semantics", 422, "expected_previous_differs")
        guard, contracts = "connector_draft_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.author_connector(
            invocation.realm, identifier, body, expected, invocation.principal_id,
            invocation.command_id, invocation.now, tenant_id=tenant,
        ), "connector profile version")  # fmt: skip

    def author_probe(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui03_17``: a capability probe plan version (``expected_previous`` CAS). The
        plan is recorded only; it contacts no source (D-DISC03A-2)."""
        tenant = _tenant(invocation)
        body, expected, target, connector, use = decode_probe(invocation.input)
        guard, contracts = "capability_probe_shape", self.contracts
        return self._version(invocation, guard, lambda: contracts.author_probe(
            invocation.realm, body, expected, target, connector, use, invocation.principal_id,
            invocation.command_id, invocation.now, tenant_id=tenant,
        ), "capability probe plan version")  # fmt: skip

    def _version(
        self,
        invocation: Invocation,
        guard: str,
        act: Callable[[], ContractVersion],
        unit: str,
    ) -> OwnerResult:
        try:
            version = act()
        except ContractShapeError as error:
            raise _shape(error, guard) from None
        except ContractRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, wire(version.ref), unit)

    @staticmethod
    def _result(invocation: Invocation, target: Ref, unit: str) -> OwnerResult:
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=(target,),
            audit_ref=_audit(invocation),
        )

    @staticmethod
    def _author_generic(invocation: Invocation) -> OwnerResult:
        """The generic authoring create never reaches here (its permission is the owning
        command's, which grants nothing by itself); refuse it if it ever does."""
        raise CommandRefusal("forbidden", 403, "owning_command_only")

    # --- reads ------------------------------------------------------------------------------

    def _authored_reader(self, kind: str) -> AuthoredReader:
        def read(
            scope: GrantScope,
            artifact_id: str,
            version: str | None,
            now: datetime,
            invocation: ReadInvocation,
        ) -> tuple[dict[str, Any], dict[str, Any]] | None:
            """The authoring read of one connector profile or probe plan version."""
            if scope.tenant_id is None:
                return None
            record = self.contracts.record(scope.realm, artifact_id, tenant_id=scope.tenant_id)
            if record is None or record.kind != kind:
                return None
            chosen = record.head if version is None else record.version(version)
            if chosen is None:
                return None
            state = projection.record_state(record, scope, self.operations, now)
            return state, projection.authored_document(chosen, scope, self.pseudonyms)

        return read

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the nine reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        tenant = grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        kind = _KIND_OF_READ[operation_id]
        if operation_id in ("c201_ui03_1", "c201_ui03_7", "c201_ui03_12"):
            return self._list(grant, tenant, kind, cursor, limit, only)
        record = self.contracts.record(grant.realm, identifier, tenant_id=tenant)
        if record is None or record.kind != kind:
            raise CommandRefusal("absent", 404, f"{kind}_absent")
        if operation_id in ("c201_ui03_3", "c201_ui03_9", "c201_ui03_14"):
            entries = projection.history(record, receipt, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, None, grant, f"{_LIST_KIND[kind]}History")
        qualifications: tuple[tuple[str, str | None], ...] = ()
        if kind == STREAM_KIND:
            qualifications = self.contracts.qualification_states(
                grant.realm, record.record_id, now, tenant_id=tenant
            )
        return {
            "state": projection.record_state(record, grant, self.operations, now, qualifications),
            "document": record.head.body(),
        }

    def _list(
        self,
        grant: GrantScope,
        tenant: str,
        kind: str,
        cursor: str | None,
        limit: int,
        only: str | None,
    ) -> dict[str, Any]:
        """The tenant's records' heads in creation order; ``filter_ref`` lists one record's
        versions. A cursor is the digest of the last version shown."""
        records: list[ContractRecord] = [
            r for r in self.contracts.records(grant.realm, kind, tenant_id=tenant)
            if only is None or r.record_id == only
        ]  # fmt: skip
        versions = [v for r in records for v in (r.versions if only is not None else (r.head,))]
        start = 0
        if cursor is not None:
            found = [i for i, v in enumerate(versions) if v.ref.digest == cursor]
            if not found and re.fullmatch(r"[0-9a-f]{64}", cursor):
                # A well-formed cursor whose version is no longer listed (the record was
                # revised between pages): start the list again.
                raise CommandRefusal("expired", 410, "cursor_expired")
            if not found:
                raise CommandRefusal("invalid_request", 400, "cursor_parameter")
            start = found[0] + 1
        shown = versions[start : start + limit]
        more = shown[-1].ref.digest if start + limit < len(versions) else None
        return page([v.body() for v in shown], more, [], grant, _LIST_KIND[kind])


def read_native_contracts(
    service: CommandService,
    owner: NativeContractsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI03 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, NATIVE_CONTRACTS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "native_contracts_unavailable")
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
