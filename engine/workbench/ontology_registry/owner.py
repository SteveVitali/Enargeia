"""The ONT-REG owner: the module registry's command handlers and reads on the shared protocol.

``OntologyRegistryOwner`` installs the handlers of ``ont_reg_4`` (create a module), ``ont_reg_5``
(append a revision), ``ont_reg_6`` (review), ``ont_reg_7`` (activate), ``ont_reg_8`` (suspend)
and ``ont_reg_9`` (retire) on the shared command registry (``CommandRegistry.with_handler`` only),
each declared to run under the ``ontology registry`` purpose only (a precondition, command or
lookup naming another purpose is refused before any grant is consulted, ADR-124 §3), so each runs
after the shared protocol's admission, idempotency, scope, policy-epoch,
control-generation and budget-root checks and the browser and API clients reach the same handler.
``read_ontology`` serves ``ont_reg_1`` (every registered version, paged), ``ont_reg_2`` (a module's
state and head document) and ``ont_reg_3`` (its history) after the same current-scope check.

Each handler decodes its closed input (the E201 ``OntologyVersion`` or ``ReviewInput``), names the
caller's realm and server-derived principal and hands them to ``engine.ontology``'s registry, whose
refusal is made before any change: absent 404, state conflict 409, independence 403, invalid
meaning 422 (with the field pointers), malformed shape 400. ``target_head`` gives the shared
admission the module's current transport ETag and head reference, so a stale preview is 412.

Nothing is connected in the shipped runtime (``Runtime.ontology`` is ``None``): every ONT-REG route
refuses with a typed 503 (ADR-123).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.ontology import (
    ContractRef,
    ModuleVersion,
    OntologyRegistry,
    RegistryRefusal,
    ShapeError,
    decode_module_version,
)
from engine.security import DigestKey, SecurityContext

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
    decode_review_input,
)
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters
from . import projection
from .projection import contract, wire

MEANING_PURPOSE: Final = "ontology registry"
READS: Final = ("ont_reg_1", "ont_reg_2", "ont_reg_3")
COMMANDS: Final = ("ont_reg_4", "ont_reg_5", "ont_reg_6", "ont_reg_7", "ont_reg_8", "ont_reg_9")
_HEAD_OPERATIONS: Final = frozenset(COMMANDS[1:])
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
}


def _refused(refusal: RegistryRefusal, root: str = "/input") -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    errors = [FieldError(root + p.pointer.rstrip("/"), p.code) for p in refusal.problems]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _decode_version(raw: object) -> ModuleVersion:
    try:
        return decode_module_version(raw)
    except ShapeError as error:
        errors = [FieldError("/input" + p.pointer.rstrip("/"), p.code) for p in error.problems]
        raise CommandRefusal(
            "invalid_request", 400, "ontology_version_shape", field_errors=errors
        ) from None


def _module_id(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


class OntologyRegistryOwner:
    """The owner of the ONT-REG handlers and reads (module docstring)."""

    def __init__(
        self, registry: OntologyRegistry, catalog: Catalog, pseudonyms: DigestKey | None = None
    ) -> None:
        self.registry = registry
        self.catalog = catalog
        # The history pseudonym key: process-local, like the registry it describes (ADR-124 §6).
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's six command handlers installed, each declared to run
        under the registry's purpose only (another purpose is refused before any grant)."""
        handlers = {
            "ont_reg_4": self.create,
            "ont_reg_5": self.revise,
            "ont_reg_6": self.review,
            "ont_reg_7": self.activate,
            "ont_reg_8": self.suspend,
            "ont_reg_9": self.retire,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=MEANING_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The module's current transport head for a resource command (``None``: absent)."""
        if operation_id not in _HEAD_OPERATIONS:
            return None
        names = {p.name: p.value for p in path_parameters}
        state = self.registry.module(scope.realm, names.get("id", ""))
        if state is None:
            return None
        return TargetHead(state.etag, (wire(state.head.ref),))

    # --- command handlers -------------------------------------------------------------------

    def create(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_4``: register a new module's first version (draft)."""
        version = _decode_version(invocation.input)
        try:
            record = self.registry.create(
                invocation.realm, version, invocation.principal_id, invocation.command_id,
                invocation.now,
            )  # fmt: skip
        except RegistryRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, record.ref, (record.ref,), "module version")

    def revise(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_5``: append a version whose parent is exactly the current head."""
        version = _decode_version(invocation.input)
        try:
            record = self.registry.revise(
                invocation.realm, _module_id(invocation), version, invocation.principal_id,
                invocation.command_id, invocation.now,
            )  # fmt: skip
        except RegistryRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, record.ref, (record.ref,), "module version")

    def review(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_6``: one independent review of the exact head."""
        review = decode_review_input(invocation.input)
        evidence = (
            contract(review.rubric_ref),
            contract(review.impact_ref),
            tuple(contract(r) for r in review.readout_refs),
            tuple(contract(r) for r in review.remaining_obligation_refs),
        )
        try:
            record = self.registry.review(
                invocation.realm, _module_id(invocation), contract(review.candidate_ref),
                review.decision, invocation.principal_id, evidence, invocation.command_id,
                invocation.now,
            )  # fmt: skip
        except RegistryRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, record.candidate, (record.ref,), "module review")

    def activate(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_7``: activate the exact reviewed head or suspended version."""
        review = self._approved(invocation)
        evidence = (
            contract(review.rubric_ref),
            contract(review.impact_ref),
            tuple(contract(r) for r in review.readout_refs),
        )
        try:
            record = self.registry.activate(
                invocation.realm, _module_id(invocation), contract(review.candidate_ref),
                invocation.principal_id, evidence, invocation.command_id, invocation.now,
            )  # fmt: skip
        except RegistryRefusal as refusal:
            raise _refused(refusal) from None
        cited = tuple(contract(r) for r in review.readout_refs)
        return self._result(invocation, record.ref, (record.ref, *cited), "module activation")

    def suspend(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_8``: suspend the exact active version."""
        return self._ended(invocation, self.registry.suspend, "module suspension")

    def retire(self, invocation: Invocation) -> OwnerResult:
        """``ont_reg_9``: retire the module for good, naming its exact head."""
        return self._ended(invocation, self.registry.retire, "module retirement")

    def _approved(self, invocation: Invocation) -> Any:
        review = decode_review_input(invocation.input)
        if review.decision != "approve":
            raise CommandRefusal("invalid_semantics", 422, "decision_not_approve")
        return review

    def _ended(self, invocation: Invocation, act: Callable[..., Any], unit: str) -> OwnerResult:
        review = self._approved(invocation)
        evidence = (contract(review.rubric_ref), contract(review.impact_ref))
        try:
            record = act(
                invocation.realm, _module_id(invocation), contract(review.candidate_ref),
                invocation.principal_id, evidence, invocation.command_id, invocation.now,
            )  # fmt: skip
        except RegistryRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, record.ref, (record.ref,), unit)

    @staticmethod
    def _result(
        invocation: Invocation,
        target: ContractRef,
        results: tuple[ContractRef, ...],
        unit: str,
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
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        realm = grant.realm
        if operation_id == "ont_reg_1":
            records = [
                record
                for state in self.registry.modules(realm)
                if only is None or state.module_id == only
                for record in state.versions
            ]
            start = 0
            if cursor is not None:
                found = [i for i, r in enumerate(records) if r.digest == cursor]
                if not found:
                    raise CommandRefusal("invalid_request", 400, "cursor_parameter")
                start = found[0] + 1
            shown = records[start : start + limit]
            more = shown[-1].digest if start + limit < len(records) else None
            items = [projection.document(r) for r in shown]
            return page(items, more, [], grant, "OntologyVersionPage")
        state = self.registry.module(realm, identifier)
        if state is None:
            raise CommandRefusal("absent", 404, "module_absent")
        if operation_id == "ont_reg_2":
            return {
                "state": projection.module_state(
                    state, grant, self.catalog, now,
                    lambda ref: self.registry.is_active(realm, ref),
                    self.registry.dependents(realm, identifier),
                    lambda ref: self.registry.is_pinned(realm, ref),
                    lambda ref: self.registry.is_served(realm, ref),
                ),
                "document": projection.document(state.head),
            }  # fmt: skip
        entries = projection.history(state, receipt, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "OntologyHistory")


def read_ontology(
    service: CommandService,
    owner: OntologyRegistryOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one ONT-REG read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, MEANING_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "ontology_registry_unavailable")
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
