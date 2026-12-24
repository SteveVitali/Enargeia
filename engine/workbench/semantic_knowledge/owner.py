"""The SEM-C02 source profile and SEM-C03 knowledge package owner on the shared protocol.

``SemanticKnowledgeOwner`` installs the handlers of ``sem_c02_4``/``5``/``6`` (create, revise,
propose a profile) and ``sem_c03_4``-``8`` (create, revise, propose, retire, retrieve a package)
on the shared command registry (``with_handler`` only), each under the ``semantic knowledge``
purpose, so every one runs after the shared protocol's admission, idempotency, scope,
policy-epoch, control-generation and budget-root checks and the browser and API clients reach
the same handler. ``read_semantic_knowledge`` serves the six reads (``sem_c02_1``-``3``,
``sem_c03_1``-``3``) after the same current-scope check. A profile's review is the shared
``sem_review_decisions_create`` handler: the runtime registers ``ProfileReviewTarget`` for the
profile kind in the one review-decision owner (``with_target``), never a second handler.

A create or revision takes the whole C202 body at ``/input`` (the library decodes it: a closed
schema failure is 422 with its pointer). A transition (propose, retire) and a retrieval take the
E201 ``ControlInput``: ``target_ref`` must be the record's exact head (wrong kind or schema 422
``target_wrong_kind``, an older version 409, another ref 422), ``checkpoint_ref`` null; propose
takes no basis, retire at least one operator-entered disposition basis, retrieve one or more
typed concept refs (E201 ``OntologyType``, ``module/type``). The library's refusals map to absent
404, conflict 409, forbidden 403, invalid meaning 422, stale 412 and unknown authority 503.
``target_head`` gives the shared admission each record's transport ETag and head reference, so a
stale preview is 412. A profile read judges the head's evidence view's use again now (as
SEM01A's reads do): an item or history read of a profile whose use is not current is 403
``use_not_current``, and the list omits it (a ``partial`` page). A retrieval's unit names an
incomplete contrary space, never "0 contrary" when a counterexample was truncated or withheld.
A tenantless grant would act platform-wide: 403
``platform_scope_required`` (D-OPS03-10). Nothing is connected in the shipped runtime
(``Runtime.semantic_knowledge`` is ``None``): every route is a typed 503 (ADR-178).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.security import DigestKey, SecurityContext
from engine.semantic_knowledge import (
    E201_SCHEMA,
    PACKAGE_KIND,
    PACKAGE_SCHEMA_URI,
    PROFILE_KIND,
    PROFILE_SCHEMA_URI,
    KnowledgePackages,
    KnowledgeRefusal,
    PackageState,
    ProfileState,
    SourceProfiles,
)

from ..capability_catalog import Catalog
from ..commands import (
    CommandHandler,
    CommandRefusal,
    CommandRegistry,
    CommandService,
    ControlInput,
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

SEMANTIC_KNOWLEDGE_PURPOSE: Final = "semantic knowledge"
PROFILE_READS: Final = ("sem_c02_1", "sem_c02_2", "sem_c02_3")
PACKAGE_READS: Final = ("sem_c03_1", "sem_c03_2", "sem_c03_3")
READS: Final = (*PROFILE_READS, *PACKAGE_READS)
COMMANDS: Final = (
    "sem_c02_4",
    "sem_c02_5",
    "sem_c02_6",
    "sem_c03_4",
    "sem_c03_5",
    "sem_c03_6",
    "sem_c03_7",
    "sem_c03_8",
)
CONCEPT_KIND: Final = "OntologyType"
_PROFILE_ITEMS: Final = ("sem_c02_5", "sem_c02_6")
_PACKAGE_ITEMS: Final = ("sem_c03_5", "sem_c03_6", "sem_c03_7", "sem_c03_8")
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "forbidden": ("forbidden", 403),
    "invalid": ("invalid_semantics", 422),
    "stale": ("stale_version", 412),
    "unavailable": ("current_authority_unknown", 503),
}
_ID_MAX: Final = 256


def _refused(refusal: KnowledgeRefusal) -> CommandRefusal:
    code, status = _STATUS[refusal.kind]
    pointer = refusal.pointer
    errors = []
    if pointer is not None:
        errors = [
            FieldError(
                pointer if pointer.startswith("/input") else f"/input{pointer}", refusal.code
            )
        ]
    return CommandRefusal(code, status, refusal.code, field_errors=errors)


def _tenant(tenant_id: str | None) -> str:
    """The caller's tenant: a grant with none would act platform-wide, which no grant may."""
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


def _identifier(invocation: Invocation) -> str:
    return next(p.value for p in invocation.path_parameters if p.name == "id")


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _invalid(guard: str, pointer: str, reason: str | None = None) -> CommandRefusal:
    errors = [FieldError(pointer, reason or guard)]
    return CommandRefusal("invalid_semantics", 422, guard, field_errors=errors)


def _target(control: ControlInput, schema_uri: str, kind: str) -> dict[str, Any]:
    """The control's exact target as a C202 ``ArtifactRef``-shaped comparison value."""
    target = control.target_ref
    if (target.schema_uri, target.kind) != (schema_uri, kind) or target.version is None:
        raise _invalid("target_wrong_kind", "/input/target_ref")
    if control.checkpoint_ref is not None:
        raise _invalid("checkpoint_not_declared", "/input/checkpoint_ref", "not_null")
    return {
        "kind": target.kind,
        "id": target.id,
        "version": target.version,
        "digest": target.digest,
    }


def _no_basis(control: ControlInput) -> None:
    if control.basis_refs:
        raise _invalid("basis_not_declared", "/input/basis_refs", "max_items")


def _concepts(control: ControlInput) -> list[str]:
    """The typed concept IDs a retrieval queries (each basis ref an E201 ``OntologyType``)."""
    found = []
    for i, ref in enumerate(control.basis_refs):
        if (ref.schema_uri, ref.kind) != (E201_SCHEMA, CONCEPT_KIND):
            raise _invalid("query_not_typed_concept", f"/input/basis_refs/{i}")
        found.append(ref.id)
    return found


def profile_ref(state: ProfileState) -> Ref:
    return projection.wire_ref(state.head.ref)


def package_ref(state: PackageState) -> Ref:
    return projection.wire_ref(state.head.ref)


class SemanticKnowledgeOwner:
    """The owner of the SEM-C02 and SEM-C03 handlers and reads (module docstring)."""

    def __init__(
        self,
        profiles: SourceProfiles,
        packages: KnowledgePackages,
        operations: Catalog,
        *,
        pseudonyms: DigestKey | None = None,
    ) -> None:
        self.profiles = profiles
        self.packages = packages
        self.operations = operations
        self.pseudonyms = pseudonyms or DigestKey.generate()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with this owner's eight handlers under the semantic knowledge purpose."""
        handlers: dict[str, CommandHandler] = {
            "sem_c02_4": self.create_profile,
            "sem_c02_5": self.revise_profile,
            "sem_c02_6": self.propose_profile,
            "sem_c03_4": self.create_package,
            "sem_c03_5": self.revise_package,
            "sem_c03_6": self.propose_package,
            "sem_c03_7": self.retire_package,
            "sem_c03_8": self.retrieve,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=SEMANTIC_KNOWLEDGE_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The profile's or package's current transport head for an item command. A profile
        whose evidence view's use is not current is 403, as its item read is (ADR-180 §3)."""
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        tenant = scope.tenant_id
        if tenant is None:
            return None
        if operation_id in _PROFILE_ITEMS:
            profile = self.profiles.profile(scope.realm, identifier, tenant_id=tenant)
            if profile is None:
                return None
            try:
                self.profiles.current_use(scope.realm, tenant, profile, self.profiles.clock())
            except KnowledgeRefusal as refusal:
                raise _refused(refusal) from None
            return TargetHead(projection.profile_etag(profile), (profile_ref(profile),))
        if operation_id in _PACKAGE_ITEMS:
            package = self.packages.package(scope.realm, identifier, tenant_id=tenant)
            if package is None:
                return None
            return TargetHead(projection.package_etag(package), (package_ref(package),))
        return None

    # --- command handlers -------------------------------------------------------------------

    @staticmethod
    def _result(
        invocation: Invocation, target: Ref, unit: str, results: Sequence[Ref] = ()
    ) -> OwnerResult:
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, unit, None),
            result_refs=(target, *results),
            audit_ref=_audit(invocation),
        )

    def create_profile(self, invocation: Invocation) -> OwnerResult:
        """``sem_c02_4``: record a new profile's first version."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.profiles.create(
                invocation.realm,
                invocation.input,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, profile_ref(state), "profile version")

    def revise_profile(self, invocation: Invocation) -> OwnerResult:
        """``sem_c02_5``: a new immutable version of the path's profile."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.profiles.revise(
                invocation.realm,
                _identifier(invocation),
                invocation.input,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, profile_ref(state), "profile version")

    def propose_profile(self, invocation: Invocation) -> OwnerResult:
        """``sem_c02_6``: the declared transition ``draft`` -> ``proposed`` of the exact head."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control, PROFILE_SCHEMA_URI, PROFILE_KIND)
        _no_basis(control)
        try:
            state = self.profiles.propose(
                invocation.realm,
                _identifier(invocation),
                target,
                tenant_id=tenant,
                actor=invocation.principal_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, profile_ref(state), "profile proposed")

    def create_package(self, invocation: Invocation) -> OwnerResult:
        """``sem_c03_4``: record a new package's first version."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.packages.create(
                invocation.realm,
                invocation.input,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, package_ref(state), "package version")

    def revise_package(self, invocation: Invocation) -> OwnerResult:
        """``sem_c03_5``: a new immutable version of the path's package."""
        tenant = _tenant(invocation.tenant_id)
        try:
            state = self.packages.revise(
                invocation.realm,
                _identifier(invocation),
                invocation.input,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, package_ref(state), "package version")

    def propose_package(self, invocation: Invocation) -> OwnerResult:
        """``sem_c03_6``: the declared transition ``draft`` -> ``proposed`` of the exact head."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control, PACKAGE_SCHEMA_URI, PACKAGE_KIND)
        _no_basis(control)
        try:
            state = self.packages.propose(
                invocation.realm,
                _identifier(invocation),
                target,
                tenant_id=tenant,
                actor=invocation.principal_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, package_ref(state), "package proposed")

    def retire_package(self, invocation: Invocation) -> OwnerResult:
        """``sem_c03_7``: stop new use of the package, citing its disposition basis."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control, PACKAGE_SCHEMA_URI, PACKAGE_KIND)
        basis = [ref.wire() for ref in control.basis_refs]
        try:
            state = self.packages.retire(
                invocation.realm,
                _identifier(invocation),
                target,
                basis,
                tenant_id=tenant,
                actor=invocation.principal_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        return self._result(invocation, package_ref(state), "package retired")

    def retrieve(self, invocation: Invocation) -> OwnerResult:
        """``sem_c03_8``: one bounded retrieval over the exact head; the result refs are the
        package and every hit's exact artifact (supporting and contrary)."""
        tenant = _tenant(invocation.tenant_id)
        control = decode_control_input(invocation.input)
        target = _target(control, PACKAGE_SCHEMA_URI, PACKAGE_KIND)
        concepts = _concepts(control)
        try:
            trace = self.packages.retrieve(
                invocation.realm,
                _identifier(invocation),
                target,
                concepts,
                tenant_id=tenant,
                actor=invocation.principal_id,
                command_id=invocation.command_id,
                now=invocation.now,
            )
        except KnowledgeRefusal as refusal:
            raise _refused(refusal) from None
        hits = [projection.wire_ref(h.artifact_ref) for h in trace.hits]
        unit = f"retrieval {len(trace.hits)} hits, {len(trace.contrary)} contrary"
        if not trace.contrary_complete:
            unit += f", contrary incomplete: {trace.contrary_missing} not returned"
        return self._result(invocation, projection.wire_ref(trace.package_ref), unit, hits)

    # --- reads ------------------------------------------------------------------------------

    def read(
        self,
        operation_id: str,
        grant: GrantScope,
        identifier: str,
        query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:
        """One of the six reads for ``grant`` (already checked for ``operation_id``)."""
        realm, tenant = grant.realm, _tenant(grant.tenant_id)
        cursor, limit, only = query_parameters(query)
        if operation_id in ("sem_c02_1", "sem_c03_1"):
            if operation_id == "sem_c02_1":
                listed = self.profiles.profiles(realm, tenant_id=tenant)
                items = [
                    (p.profile_id, p.head.document())
                    for p in listed
                    if self._use_current(realm, tenant, p, now)
                ]
                omitted = ["use_not_current"] if len(items) < len(listed) else []
                return _paged(items, cursor, limit, only, grant, "SourceProfilePage", omitted)
            found = [
                (p.package_id, p.head.document())
                for p in self.packages.packages(realm, tenant_id=tenant)
            ]
            return _paged(found, cursor, limit, only, grant, "KnowledgePackagePage")
        if operation_id in ("sem_c02_2", "sem_c03_2") and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if not identifier or len(identifier) > _ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        if operation_id in PROFILE_READS:
            profile = self.profiles.profile(realm, identifier, tenant_id=tenant)
            if profile is None:
                raise CommandRefusal("absent", 404, "profile_absent")
            try:
                self.profiles.current_use(realm, tenant, profile, now)
            except KnowledgeRefusal as refusal:
                raise _refused(refusal) from None
            if operation_id == "sem_c02_2":
                state = projection.profile_state(profile, grant, self.operations, now)
                return {"state": state, "document": profile.head.document()}
            entries = projection.profile_history(profile, grant, self.pseudonyms)
            return history_page(entries, cursor, limit, only, grant, "HistoryPage")
        package = self.packages.package(realm, identifier, tenant_id=tenant)
        if package is None:
            raise CommandRefusal("absent", 404, "package_absent")
        if operation_id == "sem_c03_2":
            state = projection.package_state(package, grant, self.operations, now)
            return {"state": state, "document": package.head.document()}
        entries = projection.package_history(package, grant, self.pseudonyms)
        return history_page(entries, cursor, limit, only, grant, "HistoryPage")

    def _use_current(self, realm: str, tenant: str, profile: ProfileState, now: datetime) -> bool:
        try:
            self.profiles.current_use(realm, tenant, profile, now)
        except KnowledgeRefusal as refusal:
            if refusal.kind == "unavailable":
                raise _refused(refusal) from None
            return False
        return True


def _paged(
    items: Sequence[tuple[str, dict[str, Any]]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: Sequence[str] = (),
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
    return page([d for _, d in shown], more, list(omissions), grant, kind)


def read_semantic_knowledge(
    service: CommandService,
    owner: SemanticKnowledgeOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one SEM-C02 or SEM-C03 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, SEMANTIC_KNOWLEDGE_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "semantic_knowledge_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
