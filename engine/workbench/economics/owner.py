"""The E201 scenario and cost readout owner: ``e201_economicscenario_propose``, its inspection and
``e201_cost_inspect``.

``EconomicsOwner`` installs the one handler of ``e201_economicscenario_propose`` on the shared
command registry (``with_handler`` only) under the ``cost accounting`` purpose, so it runs after the
shared protocol's admission (collection ``If-Match``), idempotency, scope, policy-epoch,
control-generation and budget-root checks, and the browser and API clients reach the same handler.
The handler records one complete ``EconomicScenario`` version in the one ``ScenarioBook`` (the
owner's exact head check is ``expected_previous``: 412 stale, 404 absent, 409 conflict) together
with its scenario ``CostReadout``; it reserves, charges and authorizes nothing.

``read_economics`` serves ``e201_economicscenario_inspect`` (the scenario's head) and
``e201_cost_inspect`` (one readout) after the same current-scope check. A readout id is either a
scenario version's readout, or an actual readout of the ``ActualCostReadouts`` seam (the job
owner's root readouts; nothing is connected, D-EVAL03-2), which is served only when it is an
``actual`` readout that passes every accounting rule of ``engine.economics``
(``decode_cost_readout``: a line of unknown cost and an unreceipted amount are disclosed and never
in a subtotal); otherwise it is withheld 503 ``cost_readout_inconsistent``, never
repaired. Its JSON floats are read as the decimals their shortest form states, which is how the
job owner writes minor-unit amounts, and are served as they were written: the numbers checked and
the numbers in the response text are the same (``stated_decimals``, ADR-252 §4). The seam's word is
never a verified count or a verified whole: a readout naming a correct-useful count or a cost per
correct useful result is withheld 503 ``denominator_unverified``, and one claiming
``whole_cost_known`` is withheld 503 ``whole_cost_unverified``, until producers that verify them
exist (D-EVAL03-2); no actual readout is therefore served as complete. Its receipt references are
decoded, never resolved. The seam answers a document with the omissions its producer disclosed
beside it, as the job owner does: ``cost_lines_restricted`` (lines hidden from the caller) is
served in the readout's state, any other omission beside a document is
``cost_readout_inconsistent``, and a readout its producer withheld whole is 503
``cost_readout_withheld``, never an absent one (ADR-253 §3). A seam that raises is 503
``cost_readout_unavailable``.
Each of these 503s, and ``exact_number_unservable``, carries its own fixed detail through the
shared Problem path, never the "not connected" copy of an unconnected owner (ADR-251 §7). A
proposal whose scenario readout could never be served (an exact decimal no JSON float equals) is
refused 422 ``exact_number_unservable`` before anything is recorded. Refusals map to absent 404,
conflict 409, forbidden 403, invalid meaning 422 and stale 412. A tenantless grant is 403
``platform_scope_required`` (D-OPS03-10). Nothing is connected in the shipped runtime
(``Runtime.economics`` is ``None``): every route is a typed 503 (ADR-250).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Protocol

from engine.economics import (
    EconomicsRefusal,
    ScenarioBook,
    decode_cost_readout,
    stated_decimals,
)
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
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
from ..registration import GrantScope
from ..resources import E201, servable
from . import projection

ECONOMICS_PURPOSE: Final = "cost accounting"
PROPOSE: Final = "e201_economicscenario_propose"
INSPECT: Final = "e201_economicscenario_inspect"
COST: Final = "e201_cost_inspect"
COMMANDS: Final = (PROPOSE,)
READS: Final = (INSPECT, COST)
INCONSISTENT: Final = "cost_readout_inconsistent"
UNVERIFIED: Final = "denominator_unverified"
UNVERIFIED_WHOLE: Final = "whole_cost_unverified"
UNAVAILABLE: Final = "cost_readout_unavailable"
WITHHELD: Final = "cost_readout_withheld"
UNSERVABLE: Final = "exact_number_unservable"
# The one omission a producer may disclose beside a document: lines hidden from this caller. It is
# the job owner's own code (a test compares the two).
RESTRICTED: Final = "cost_lines_restricted"
# The fixed safe copy of each owner 503 (no caller data): the owner is connected, so the shared
# "not connected" detail would be false (ADR-251 §7).
DETAILS: Final = {
    INCONSISTENT: "The cost readout breaks an accounting rule; it is withheld, never repaired.",
    UNVERIFIED: "The cost readout names a correct-useful count that no verified-count producer "
    "has checked; it is withheld.",
    UNVERIFIED_WHOLE: "The cost readout claims a complete whole cost that no producer has "
    "verified; it is withheld.",
    UNAVAILABLE: "The actual cost readout source did not answer; nothing was served.",
    WITHHELD: "The actual cost readout source withheld this readout whole; nothing was served.",
    UNSERVABLE: "The readout holds an exact number the JSON transport cannot carry exactly; it "
    "is withheld rather than served as another number.",
}
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
}
_SPECIFIC: Final = {"nul_character": ("invalid_request", 400)}
_ID_MAX: Final = 256


class ActualCostReadouts(Protocol):
    """The actual readouts seam: one ``CostReadout`` of the caller's tenant by its id with the
    omissions that qualify it, the shape of the job owner's ``cost_readouts.readout``. ``None``
    with no omission is absent; ``None`` with one was withheld by its producer. Its answer is
    never trusted: the owner re-checks it."""

    def readout(
        self, realm: str, tenant_id: str, readout_id: str, now: datetime
    ) -> tuple[Mapping[str, Any] | None, Collection[str]]: ...


def _refused(refusal: EconomicsRefusal) -> CommandRefusal:
    code, status = _SPECIFIC.get(refusal.code) or _STATUS[refusal.kind]
    errors = []
    if refusal.pointer is not None:
        errors = [FieldError(f"/input{refusal.pointer.rstrip('/')}", refusal.code)]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _withheld(guard: str) -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, guard, detail=DETAILS[guard])


def _answer(found: Any) -> tuple[Any, list[str]]:
    """A seam answer's document and its omissions, or 503 when it is not such an answer. An
    omission this owner cannot state beside a document is never dropped (ADR-253 §3)."""
    if type(found) is not tuple or len(found) != 2:
        raise _withheld(INCONSISTENT)
    document, omissions = found
    if not isinstance(omissions, set | frozenset | list | tuple):
        raise _withheld(INCONSISTENT)
    if document is None:
        if omissions:
            raise _withheld(WITHHELD)
        return None, []
    if any(type(omission) is not str or omission != RESTRICTED for omission in omissions):
        raise _withheld(INCONSISTENT)
    return document, [RESTRICTED] if omissions else []


def _admit(document: Mapping[str, Any]) -> None:
    """Refuse, before it is recorded, a scenario readout the transport could never serve."""
    try:
        servable(document)
    except CommandRefusal:
        raise EconomicsRefusal("invalid", UNSERVABLE) from None


def _as_written(value: Any) -> Any:
    """A decoded readout with each decimal as the JSON float whose text states it exactly (the
    inverse of ``stated_decimals``); any other decimal is left for ``servable`` to refuse."""
    if type(value) is Decimal:
        written = float(value)
        return written if Decimal(repr(written)) == value else value
    if type(value) is dict:
        return {name: _as_written(member) for name, member in value.items()}
    if type(value) is list:
        return [_as_written(member) for member in value]
    return value


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


class EconomicsOwner:
    """The scenario and cost readout owner (module docstring)."""

    def __init__(
        self,
        book: ScenarioBook,
        operations: Catalog,
        actual: ActualCostReadouts | None = None,
    ) -> None:
        self.book = book
        self.operations = operations
        self.actual = actual

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        handler: CommandHandler = self._propose
        return registry.with_handler(PROPOSE, handler, purpose=ECONOMICS_PURPOSE)

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """A proposal is a collection admission: no target head (the owner's exact head check
        is the body's ``expected_previous``)."""
        return None

    def _propose(self, invocation: Invocation) -> OwnerResult:
        tenant = _tenant(invocation.tenant_id)
        try:
            version = self.book.propose(
                invocation.realm,
                invocation.input,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
                admit=_admit,
            )
        except EconomicsRefusal as refusal:
            raise _refused(refusal) from None
        target = projection.wire_ref(version.ref)
        readout = projection.wire_ref(version.readout_ref)
        audit = Ref(E201, "AuditRecord", invocation.command_id)
        progress = Progress(1, 1, "scenario version", None)
        return OwnerResult(target, None, "succeeded", progress, (target, readout), audit)

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        if query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        if operation_id == INSPECT:
            state = self.book.scenario(realm, identifier, tenant_id=tenant)
            if state is None:
                raise CommandRefusal("absent", 404, "scenario_absent")
            body = {
                "state": projection.scenario_state(state, grant, self.operations, now),
                "document": dict(state.head.body),
            }
        else:
            body = self._readout(realm, tenant, identifier, grant, now)
        try:
            served: dict[str, Any] = servable(body)
        except CommandRefusal:
            raise _withheld(UNSERVABLE) from None
        return served

    def _readout(
        self, realm: str, tenant: str, identifier: str, grant: GrantScope, now: datetime
    ) -> dict[str, Any]:
        version = self.book.readout(realm, identifier, tenant_id=tenant)
        if version is not None:
            document = dict(version.readout)
            state = projection.readout_state(
                version.readout_ref, document, grant, now, scenario_id=str(version.ref["id"])
            )
            return {"state": state, "document": document}
        try:
            answer = (
                (None, ())
                if self.actual is None
                else self.actual.readout(realm, tenant, identifier, now)
            )
        except Exception:  # a lost or failed answer is a typed 503, never a 500
            raise _withheld(UNAVAILABLE) from None
        found, omissions = _answer(answer)
        if found is None:
            raise CommandRefusal("absent", 404, "cost_readout_absent")
        try:
            document = decode_cost_readout(stated_decimals(found))
        except EconomicsRefusal:
            raise _withheld(INCONSISTENT) from None
        if document["basis"] != "actual":
            raise _withheld(INCONSISTENT)
        if document["correct_useful_count"] is not None or (
            document["cost_per_correct_useful"] is not None
        ):
            # The seam's own count is self-reported: never served until verified (D-EVAL03-2).
            raise _withheld(UNVERIFIED)
        if document["whole_cost_known"]:
            # The seam's own word again: nobody has checked its lines against every required
            # category or resolved their receipts (D-EVAL03-2).
            raise _withheld(UNVERIFIED_WHOLE)
        document = _as_written(document)
        ref = {"schema_uri": E201, "kind": "CostReadout", "id": identifier}
        state = projection.readout_state(
            ref, document, grant, now, scenario_id=None, omissions=omissions
        )
        return {"state": state, "document": document}


def read_economics(
    service: CommandService,
    owner: EconomicsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one scenario or cost readout read under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, ECONOMICS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "economics_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
