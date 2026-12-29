"""The C201-UI05 discovery campaign and C201-UI07 metadata freshness owner on the shared protocol.

``DiscoveryOwner`` installs the handlers of ``c201_ui05_4`` (create a campaign), ``c201_ui05_5``
(revise it at its exact head), ``c201_ui05_6`` (start an iteration), ``c201_ui05_7``/``8``/``9``
(pause, resume, cancel), ``c201_ui05_11`` (record an admitted seed) and ``c201_ui07_2`` (author a
metadata check draft) on the shared command registry (``with_handler`` only), each under the
``source discovery`` purpose, so every one runs after the shared protocol's admission,
idempotency, scope, policy-epoch, control-generation and budget-root checks and the browser and
API clients reach the same handler. It installs the closed authoring kind ``MetadataCheckDraft``
(``with_kind``) for its immutable read only: its author permission is "use existing owning command
permission", which the generic authoring create never grants (403). ``read_discovery`` serves the
five reads (``c201_ui05_1``/``2``/``3``/``10`` and ``c201_ui07_1``) after the same current-scope
check.

Each handler decodes its closed E201 input (malformed: 400 with every field pointer) and hands it,
with the caller's realm and server-derived principal and tenant, to ``engine.discovery``, whose
refusal comes before any change: absent 404 (another tenant's campaign is absent), forbidden 403,
stale head 409, invalid meaning 422, a refused budget root 429, unknown current authority 503. A
campaign's budget root must be the guard's (the root the shared protocol checked), for every
campaign command; a pause or cancellation (``EXHAUSTED_ROOT_COMMANDS``) is admitted when that root
is recorded but exhausted (ADR-143 §7). An iteration's
attempt is admitted as a kernel job through ``iterations`` (the kernel bridge); without one the
iteration and resume commands are a typed 503.

Nothing is connected in the shipped runtime (``Runtime.discovery`` is ``None``): every UI05/UI07
route refuses with a typed 503 (ADR-142).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.admission import EVALUATION_KIND, EVALUATION_SCHEMA
from engine.discovery import (
    CAMPAIGN_KIND,
    CAMPAIGN_SCHEMA,
    CHECK_KIND,
    OBSERVATION_SCHEMA,
    SEED_KINDS,
    DiscoveryCampaigns,
    DiscoveryRefusal,
    IterationStart,
    SeedInput,
)
from engine.security import DigestKey, SecurityContext
from engine.source_catalog import CATALOG_OBJECT_SCHEMA, OBJECT_KINDS, ShapeError

from ..capability_catalog import Catalog
from ..commands import (
    AuthoredKinds,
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

DISCOVERY_PURPOSE: Final = "source discovery"
READS: Final = ("c201_ui05_1", "c201_ui05_2", "c201_ui05_3", "c201_ui05_10", "c201_ui07_1")
COMMANDS: Final = (
    "c201_ui05_4", "c201_ui05_5", "c201_ui05_6", "c201_ui05_7", "c201_ui05_8", "c201_ui05_9",
    "c201_ui05_11", "c201_ui07_2",
)  # fmt: skip
_HEAD_OPERATIONS: Final = frozenset(
    {"c201_ui05_5", "c201_ui05_6", "c201_ui05_7", "c201_ui05_8", "c201_ui05_9"}
)
_CONTROLS: Final = {"c201_ui05_7": "pause", "c201_ui05_8": "resume", "c201_ui05_9": "cancel"}
# The controls that stop spending and charge nothing: admitted under the campaign's own root when
# that root is recorded but exhausted (ADR-128 §1, read for discovery by ADR-143 §7, as the
# operator's B70 admits the jobs owner's cancel); every other command keeps the 429.
EXHAUSTED_ROOT_COMMANDS: Final = ("c201_ui05_7", "c201_ui05_9")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
    "exhausted": ("budget_exhausted", 429),
}
_CHECK_MEMBERS: Final = (
    "name", "version", "expected_previous", "catalog_object_ref", "connector_ref",
    "metadata_fields", "comparison_observation_ref", "max_requests", "max_bytes",
    "max_elapsed_ms", "metadata_only", "use_evaluation_ref",
)  # fmt: skip


def _refused(refusal: DiscoveryRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    return CommandRefusal(code, status, refusal.code)


def _tenant(invocation: Invocation) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if invocation.tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return invocation.tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _shape(error: ShapeError) -> CommandRefusal:
    errors = [FieldError("/input" + p.pointer, p.code) for p in error.problems]
    return CommandRefusal("invalid_request", 400, "campaign_document_shape", field_errors=errors)


def _campaign_target(value: Ref, identifier: str) -> dict[str, Any]:
    """The exact campaign head a control names, as its C201 ``Ref`` document (422 otherwise)."""
    if (
        value.version is None
        or value.digest is None
        or value.kind != CAMPAIGN_KIND
        or value.schema_uri != CAMPAIGN_SCHEMA
    ):
        raise CommandRefusal("invalid_semantics", 422, "campaign_ref_not_exact")
    if value.id != identifier:
        raise CommandRefusal("invalid_semantics", 422, "campaign_ref_differs")
    return {
        "kind": value.kind,
        "id": value.id,
        "version": value.version,
        "digest": {"algorithm": "sha256", "hex": value.digest, "subject": "selected_projection"},
    }


class DiscoveryOwner:
    """The owner of the C201-UI05/UI07 handlers, reads and check-draft kind (module docstring)."""

    def __init__(
        self,
        campaigns: DiscoveryCampaigns,
        operations: Catalog,
        iterations: Callable[[IterationStart], str] | None = None,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.campaigns = campaigns
        self.operations = operations
        self.iterations = iterations
        # The history pseudonym key: process-local, like the registry it describes (ADR-124 §6).
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(
        self, registry: CommandRegistry, stored_kinds: AuthoredKinds | None = None
    ) -> CommandRegistry:
        """``registry`` with this owner's command handlers, each under the discovery purpose
        only, and the ``MetadataCheckDraft`` kind's immutable read. A runtime with several kind
        owners passes the one ``StoredKinds`` they share (default: this owner's own lookup)."""
        handlers = {
            "c201_ui05_4": self.create,
            "c201_ui05_5": self.revise,
            "c201_ui05_6": self.iterate,
            "c201_ui05_7": self.control,
            "c201_ui05_8": self.control,
            "c201_ui05_9": self.control,
            "c201_ui05_11": self.seed,
            "c201_ui07_2": self.author_check,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=DISCOVERY_PURPOSE,
                accepts_exhausted_root=operation_id in EXHAUSTED_ROOT_COMMANDS,
            )  # fmt: skip
        kind = KindOwner(author=self._author_generic, read=self.read_check)
        return registry.with_kind(CHECK_KIND, kind, stored_kinds or self.stored_kind)

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """``(kind, purpose)`` of the caller's tenant's check draft (``None``: absent to it)."""
        versions = self.campaigns.freshness.check(realm, artifact_id)
        if not versions or versions[0].tenant_id != tenant_id:
            return None
        return CHECK_KIND, DISCOVERY_PURPOSE

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The campaign's current transport head for an item command (``None``: absent)."""
        if operation_id not in _HEAD_OPERATIONS:
            return None
        names = {p.name: p.value for p in path_parameters}
        state = self.campaigns.campaign(scope.realm, names.get("id", ""))
        if state is None or state.tenant_id != scope.tenant_id:
            return None
        return TargetHead(projection.etag(state), (projection.campaign_ref(state.head),))

    # --- command handlers -------------------------------------------------------------------

    def create(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui05_4``: a new campaign from a closed C201 ``Campaign`` proposal."""
        tenant = _tenant(invocation)
        self._same_root(invocation)
        try:
            version = self.campaigns.create(
                invocation.realm, invocation.input, invocation.principal_id,
                invocation.command_id, invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except ShapeError as error:
            raise _shape(error) from None
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.campaign_ref(version)
        return self._result(invocation, result, (result,), "campaign version")

    def revise(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui05_5``: a revision whose ``ref`` is the exact current head."""
        tenant = _tenant(invocation)
        self._same_root(invocation)
        try:
            version = self.campaigns.revise(
                invocation.realm, _identifier(invocation), invocation.input,
                invocation.principal_id, invocation.command_id, invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except ShapeError as error:
            raise _shape(error) from None
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.campaign_ref(version)
        return self._result(invocation, result, (result,), "campaign version")

    def iterate(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui05_6``: start an iteration, its first attempt admitted as a kernel job."""
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        identifier = _identifier(invocation)
        target = _campaign_target(control.target_ref, identifier)
        self._campaign_root(invocation, identifier)
        register = self._register()
        try:
            iteration = self.campaigns.start_iteration(
                invocation.realm, identifier, target, invocation.principal_id,
                invocation.command_id, invocation.now, tenant_id=tenant, register=register,
                basis=tuple(r.wire() for r in control.basis_refs),
            )  # fmt: skip
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        state = self.campaigns.campaign(invocation.realm, identifier)
        if state is None:  # just recorded under the same tenant: never absent
            raise CommandRefusal("outcome_unknown", 503, "campaign_unreadable")
        head = projection.campaign_ref(state.head)
        return OwnerResult(
            target_ref=head,
            job_id=iteration.job_ids[-1],
            producer_state="ready",
            progress=Progress(0, None, "frontier steps", None),
            result_refs=(head,),
            audit_ref=_audit(invocation),
        )

    def control(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui05_7``/``8``/``9``: pause, resume or cancel at the exact head."""
        tenant = _tenant(invocation)
        control = decode_control_input(invocation.input)
        identifier = _identifier(invocation)
        target = _campaign_target(control.target_ref, identifier)
        action = _CONTROLS[invocation.operation_id]
        # Every control names the campaign's own root (a pause or cancel charges nothing, but is
        # admitted under an exhausted root only when it is the campaign's, ADR-143 §7).
        self._campaign_root(invocation, identifier)
        register = self._register() if action == "resume" else None
        try:
            version = self.campaigns.control(
                invocation.realm, identifier, action, target, invocation.principal_id,
                invocation.command_id, invocation.now, tenant_id=tenant,
                basis=tuple(r.wire() for r in control.basis_refs), register=register,
            )  # fmt: skip
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.campaign_ref(version)
        return self._result(invocation, result, (result,), f"campaign {action}")

    def seed(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui05_11``: record an admitted seed from a closed E201 ``SeedDraft``."""
        tenant = _tenant(invocation)
        given = _decode_seed(invocation.input)
        try:
            seed = self.campaigns.add_seed(
                invocation.realm, given, invocation.principal_id, invocation.command_id,
                invocation.now, tenant_id=tenant,
            )  # fmt: skip
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        result = Ref(E201 + "#/$defs/SeedDraft", "DiscoverySeed", seed.seed_id)
        return self._result(invocation, result, (result,), "seed")

    def author_check(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui07_2``: append a ``MetadataCheckDraft`` version (expected_previous CAS)."""
        tenant = _tenant(invocation)
        body, previous, catalog_object, use, comparison = _decode_check(invocation.input)
        try:
            version = self.campaigns.author_check(
                invocation.realm, body, previous, invocation.principal_id, invocation.now,
                tenant_id=tenant, object_version=catalog_object[:3], object_kind=catalog_object[3],
                use_review_id=use,
                comparison_observation_id=comparison,
            )  # fmt: skip
        except DiscoveryRefusal as refusal:
            raise _refused(refusal) from None
        result = projection.check_ref(version)
        return self._result(invocation, result, (result,), "metadata check draft version")

    def _register(self) -> Callable[[IterationStart], str]:
        if self.iterations is None:
            raise CommandRefusal("dependency_unavailable", 503, "iteration_jobs_unavailable")
        return self.iterations

    @staticmethod
    def _same_root(invocation: Invocation) -> None:
        """The campaign's budget root is the root the shared protocol checked (422 otherwise)."""
        body = invocation.input
        budget = body.get("budget") if type(body) is dict else None
        root = budget.get("root_id") if type(budget) is dict else None
        if root is not None and root != invocation.context.guard.budget_root_id:
            raise CommandRefusal("invalid_semantics", 422, "budget_root_differs")

    def _campaign_root(self, invocation: Invocation, identifier: str) -> None:
        """An iteration or control is charged to the campaign's root: it must be the root the
        shared protocol checked (422 otherwise; an absent campaign is the registry's 404)."""
        state = self.campaigns.campaign(invocation.realm, identifier)
        if state is None or state.tenant_id != invocation.tenant_id:
            return
        root = state.head.document["budget"]["root_id"]
        if root != invocation.context.guard.budget_root_id:
            raise CommandRefusal("invalid_semantics", 422, "budget_root_differs")

    @staticmethod
    def _author_generic(invocation: Invocation) -> OwnerResult:
        """The generic authoring create never reaches here (its permission is the owning
        command's, which grants nothing by itself); refuse it if it ever does."""
        raise CommandRefusal("forbidden", 403, "owning_command_only")

    @staticmethod
    def _result(
        invocation: Invocation, target: Ref, results: tuple[Ref, ...], unit: str
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=results,
            audit_ref=_audit(invocation),
        )

    # --- reads ------------------------------------------------------------------------------

    def read_check(
        self,
        scope: GrantScope,
        artifact_id: str,
        version: str | None,
        now: datetime,
        invocation: ReadInvocation,
    ) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """The authoring read of one metadata check draft (``None``: absent to the caller)."""
        versions = self.campaigns.freshness.check(scope.realm, artifact_id)
        if not versions or versions[0].tenant_id != scope.tenant_id:
            return None
        index = len(versions) - 1 if version is None else next(
            (i for i, v in enumerate(versions) if v.number == version), None
        )  # fmt: skip
        if index is None:
            return None
        chosen = versions[index]
        previous = versions[index - 1] if index > 0 else None
        state = projection.check_state(versions, scope, self.operations, now)
        return state, projection.check_document(chosen, previous, scope, self.pseudonyms)

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        receipt: Callable[[str], str | None],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the five reads for ``grant`` (already checked for ``operation_id``)."""
        cursor, limit, only = query_parameters(query)
        realm, tenant = grant.realm, grant.tenant_id
        if tenant is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if operation_id == "c201_ui05_1":
            states = [s for s in self.campaigns.campaigns(realm, tenant)
                      if only is None or s.campaign_id == only]  # fmt: skip
            start = 0
            if cursor is not None:
                found = [i for i, s in enumerate(states) if s.campaign_id == cursor]
                if not found:
                    raise CommandRefusal("expired", 410, "cursor_expired")
                start = found[0] + 1
            shown = states[start : start + limit]
            more = shown[-1].campaign_id if start + limit < len(states) else None
            items = [projection.campaign_document(s.head) for s in shown]
            return page(items, more, [], grant, "CampaignPage")
        if operation_id == "c201_ui07_1":
            return self._freshness(grant, identifier, now)
        state = self.campaigns.campaign(realm, identifier)
        if state is None or state.tenant_id != tenant:
            raise CommandRefusal("absent", 404, "campaign_absent")
        if operation_id == "c201_ui05_2":
            candidates = self._candidates(realm, state)
            return {
                "state": projection.campaign_state(state, grant, self.operations, now, candidates),
                "document": projection.campaign_document(state.head),
            }
        if operation_id == "c201_ui05_3":
            entries = projection.history(state, receipt, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, None, grant, "CampaignHistory")
        return self._frontier(grant, state, cursor, limit, only)

    def _candidates(self, realm: str, state: Any) -> tuple[str, ...]:
        """The catalog objects the campaign's iterations recorded (their entries' links)."""
        found: list[str] = []
        for iteration in state.iterations:
            frontier = self.campaigns.frontier(realm, iteration.iteration_id)
            if frontier is None:
                continue
            views = self.campaigns.read(frontier.views)
            found += [v.catalog_id for v in views if v.catalog_id and v.depth > 0]
        return tuple(dict.fromkeys(found))

    def _frontier(
        self, grant: GrantScope, state: Any, cursor: str | None, limit: int, only: str | None
    ) -> dict[str, Any]:
        """``c201_ui05_10``: the entries of one iteration (``filter_ref``; default the latest)."""
        iterations = {i.iteration_id: i for i in state.iterations}
        if not iterations:
            return page([], None, [], grant, "FrontierPage")
        chosen = iterations.get(only) if only is not None else state.iterations[-1]
        if chosen is None:
            raise CommandRefusal("absent", 404, "iteration_absent")
        frontier = self.campaigns.frontier(grant.realm, chosen.iteration_id)
        if frontier is None:  # recorded with the iteration: never absent
            raise CommandRefusal("absent", 404, "iteration_absent")
        views = self.campaigns.read(frontier.views)
        if cursor is not None and not cursor.isdecimal():
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        kept = [v for v in views if cursor is None or v.sequence > int(cursor)]
        shown = kept[:limit]
        more = str(shown[-1].sequence) if len(kept) > limit else None
        version = next(
            (v for v in state.versions if v.number == chosen.campaign_version), state.head
        )
        document = version.document
        items = [
            frontier.document(v, document["ref"], document["ranking_policy_ref"],
                              document["envelope"]["retention_ref"], "discovery frontier")
            for v in shown
        ]  # fmt: skip
        omissions = []
        if chosen.state != "stopped":
            omissions.append("iteration_running")
        if chosen.summary is not None and chosen.summary.unexpanded:
            omissions.append("unexpanded_entries")
        return page(items, more, omissions, grant, "FrontierPage")

    def _freshness(self, grant: GrantScope, identifier: str, now: datetime) -> dict[str, Any]:
        """``c201_ui07_1``: the caller's latest metadata observation of a catalog object."""
        tenant = grant.tenant_id or ""
        catalog = self.campaigns.catalog.record(grant.realm, identifier)
        chain = self.campaigns.freshness.chain(grant.realm, tenant, identifier)
        if catalog is None or catalog.kind not in OBJECT_KINDS or not chain:
            raise CommandRefusal("absent", 404, "metadata_observation_absent")
        latest = chain[-1]
        return {
            "state": projection.freshness_state(latest, len(chain), grant, self.operations, now),
            "document": projection.observation_document(latest),
        }


def _decode_seed(plain: object) -> SeedInput:
    """A closed E201 ``SeedDraft`` at ``/input`` (400 with every field error)."""
    reader = FieldReader()
    names = ("locator", "kind", "coverage_cell_ref", "metadata_use_ref", "reason")
    got = reader.members(plain, "/input", names)
    locator = reader.text(got.get("locator"), "/input/locator", 4096)
    kind = got.get("kind")
    if "kind" in got and kind not in SEED_KINDS:
        reader.fail("/input/kind", "enum")
    cell = reader.ref(got.get("coverage_cell_ref"), "/input/coverage_cell_ref")
    use = reader.ref(got.get("metadata_use_ref"), "/input/metadata_use_ref")
    reason = reader.text(got.get("reason"), "/input/reason", 4096)
    reader.done("seed_draft_shape")
    if cell.version is None or cell.digest is None:
        raise CommandRefusal("invalid_semantics", 422, "cell_ref_not_exact")
    if use.kind != EVALUATION_KIND or use.schema_uri != EVALUATION_SCHEMA:
        raise CommandRefusal("invalid_semantics", 422, "metadata_use_ref_not_an_evaluation")
    c201_cell = {
        "kind": cell.kind,
        "id": cell.id,
        "version": cell.version,
        "digest": {"algorithm": "sha256", "hex": cell.digest, "subject": "contract"},
    }
    return SeedInput(locator, str(kind), c201_cell, use.id, reason)


def _decode_check(
    plain: object,
) -> tuple[dict[str, Any], tuple[str, str, str] | None, tuple[str, str, str, str], str, str | None]:
    """A closed E201 ``MetadataCheckDraft`` at ``/input`` (400 with every field error): its plain
    body, the expected previous head, the exact catalog object version, the use review and the
    comparison observation (if any)."""
    reader = FieldReader()
    got = reader.members(plain, "/input", _CHECK_MEMBERS)
    reader.text(got.get("name"), "/input/name", 256)
    reader.text(got.get("version"), "/input/version", 256)
    previous_raw = got.get("expected_previous")
    previous = (
        None if previous_raw is None else reader.ref(previous_raw, "/input/expected_previous")
    )
    catalog_object = reader.ref(got.get("catalog_object_ref"), "/input/catalog_object_ref")
    reader.ref(got.get("connector_ref"), "/input/connector_ref")
    fields = reader.items(got.get("metadata_fields"), "/input/metadata_fields", 1000)
    for index, value in enumerate(fields):
        reader.text(value, f"/input/metadata_fields/{index}", 256)
    comparison_raw = got.get("comparison_observation_ref")
    comparison = None
    if comparison_raw is not None:
        comparison = reader.ref(comparison_raw, "/input/comparison_observation_ref")
    for name in ("max_requests", "max_bytes", "max_elapsed_ms"):
        value = got.get(name)
        if name in got and (type(value) is not int or value < 1):
            reader.fail(f"/input/{name}", "minimum")
    if "metadata_only" in got and got["metadata_only"] is not True:
        reader.fail("/input/metadata_only", "const")
    use = reader.ref(got.get("use_evaluation_ref"), "/input/use_evaluation_ref")
    reader.done("metadata_check_shape")
    if (
        catalog_object.version is None
        or catalog_object.digest is None
        or catalog_object.schema_uri != CATALOG_OBJECT_SCHEMA
    ):
        raise CommandRefusal("invalid_semantics", 422, "catalog_object_ref_not_exact")
    if use.kind != EVALUATION_KIND or use.schema_uri != EVALUATION_SCHEMA:
        raise CommandRefusal("invalid_semantics", 422, "use_evaluation_ref_not_an_evaluation")
    expected = None
    if previous is not None:
        if previous.version is None or previous.digest is None or previous.kind != CHECK_KIND:
            raise CommandRefusal("invalid_semantics", 422, "expected_previous_not_exact")
        expected = (previous.id, previous.version, previous.digest)
    if comparison is not None and comparison.schema_uri != OBSERVATION_SCHEMA:
        raise CommandRefusal("invalid_semantics", 422, "comparison_not_an_observation")
    body: dict[str, Any] = dict(plain)  # type: ignore[call-overload]
    target = (catalog_object.id, catalog_object.version, catalog_object.digest, catalog_object.kind)
    return body, expected, target, use.id, None if comparison is None else comparison.id


def read_discovery(
    service: CommandService,
    owner: DiscoveryOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one C201-UI05/UI07 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, DISCOVERY_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "source_discovery_unavailable")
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
