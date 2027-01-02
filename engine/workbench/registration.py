"""Current disclosure of designed capability metadata. No operation dispatch or data access.

``read_registration`` checks current authority, selects the capabilities and operations the
current grant may see and encodes them once; the returned ``RegistrationRead`` rechecks the same
authority at each release point (``release``: before a buffered body, and before every chunk of a
longer one). The view turns the released body into the HTTP response. This module builds no HTTP
response and imports no Django.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING, Protocol

from engine.security import (
    LIMITS,
    OWNING_COMMAND,
    CurrentAuthority,
    SecurityContext,
    authoring_permission,
    context_problem,
)

from .capability_catalog import Operation, catalog

if TYPE_CHECKING:  # the identity names resolve lazily at run time (engine.security)
    from engine.security import IdentityAuthority

_MISSING = object()
_DEPENDENCY_ERRORS = (TimeoutError, ConnectionError)


class ReadFailure(Exception):
    def __init__(self, code: str, status: int, guard: str) -> None:
        super().__init__(code)
        self.code, self.status, self.guard = code, status, guard


@dataclass(frozen=True, slots=True)
class GrantScope:
    principal_id: str
    tenant_id: str
    principal_scope_ref: str
    realm: str
    purpose: str
    operations: frozenset[str]
    permissions: frozenset[str]
    policy_epoch: str
    expires_at: datetime
    policy_permits: bool
    lineage_complete: bool
    retention_permits: bool


@dataclass(frozen=True, slots=True)
class Subject:
    """Only the registered owner supplies stored subject and disclosure evidence."""

    actor: str | None = None
    selected_operation: str | None = None
    kind: str | None = None
    selected_scope: tuple[str, str, str, str] | None = None


@dataclass(frozen=True, slots=True)
class Evidence:
    capability_id: str
    stage: str
    version: str
    designed: bool
    implemented: bool | None
    bound: bool | None
    fixture_tested: bool | None
    runtime_verified: bool | None
    quality_demonstrated: bool | None


class DiscoveryProvider(Protocol):
    """Dependency reads may signal unavailability with a timeout or connection failure."""

    def current(self, context: SecurityContext, realm: str, now: datetime) -> GrantScope | None: ...
    def visible_capabilities(self, scope: GrantScope) -> frozenset[str]: ...
    def subject(self, scope: GrantScope, operation_id: str) -> Subject: ...
    def evidence(self, scope: GrantScope, capability: str) -> Evidence | None: ...


def _read_dependency[T, **P](lookup: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> T:
    try:
        return lookup(*args, **kwargs)
    except _DEPENDENCY_ERRORS as error:
        raise ReadFailure("current_authority_unknown", 503, "dependency") from error


def _wire_id(value: object) -> bool:
    # SecurityContext IDs and E201's wire policy epoch are 1-256 Unicode characters.
    return (
        type(value) is str
        and 1 <= len(value) <= 256
        and not any(0xD800 <= ord(char) <= 0xDFFF for char in value)
    )


def _string_set(value: object) -> bool:
    return type(value) is frozenset and all(type(item) is str and item for item in value)


def require_operation(
    scope: GrantScope, op: Operation, stored: Subject | Callable[[], Subject]
) -> None:
    if op.id not in scope.operations or op.permission not in scope.permissions:
        raise ReadFailure("forbidden", 403, "exact_permission_denied")
    subject = stored() if callable(stored) else stored
    if type(subject) is not Subject:
        raise ReadFailure("forbidden", 403, "missing_subject")
    if op.id == "sem_c07_6" and (
        not _wire_id(getattr(subject, "actor", None)) or subject.actor == scope.principal_id
    ):
        raise ReadFailure("forbidden", 403, "independent_actor_required")
    if op.id in ("e201_ops_2", "e201_precondition_read"):
        selected = getattr(subject, "selected_operation", None)
        selected_scope = getattr(subject, "selected_scope", None)
        if (
            type(selected_scope) is not tuple
            or not all(type(part) is str for part in selected_scope)
            or selected_scope
            != (
                scope.principal_id,
                scope.tenant_id,
                scope.realm,
                scope.purpose,
            )
        ):
            raise ReadFailure("forbidden", 403, "original_subject_scope_denied")
        if (
            type(selected) is not str
            or selected not in catalog().operation_ids
            or selected not in scope.operations
            or catalog().operation(selected).permission not in scope.permissions
        ):
            raise ReadFailure("forbidden", 403, "original_operation_current_permission_denied")
    if op.id in ("e201_authoring_create", "e201_authoring_read"):
        action = "author" if op.id == "e201_authoring_create" else "read"
        kind = getattr(subject, "kind", None)
        if type(kind) is not str:
            raise ReadFailure("forbidden", 403, "kind_permission_denied")
        try:
            required = authoring_permission(kind, action)
        except KeyError:
            raise ReadFailure("forbidden", 403, "kind_permission_denied") from None
        documentary = catalog().kind_permissions().get(kind, {}).get(action)
        if required == OWNING_COMMAND or required != documentary:
            raise ReadFailure("forbidden", 403, "kind_permission_denied")
        wire_required = op.http()["operation"].get("x-kind-permissions", {}).get(kind)
        # O207 adds its milestone kind to the owner contract and protocol binding;
        # the original HTTP x-kind map alone omits this additive kind.
        milestone = catalog().manifest()["milestone_protocol_binding"]
        if required != wire_required and kind != milestone["authorable_kind"]:
            raise ReadFailure("forbidden", 403, "kind_permission_denied")
        if not required or required not in scope.permissions:
            raise ReadFailure("forbidden", 403, "kind_permission_denied")


def _current(
    identity: IdentityAuthority,
    context: SecurityContext,
    realm: str,
    provider: DiscoveryProvider | None,
    now: datetime,
) -> GrantScope:
    current = getattr(provider, "current", None)
    lookup = partial(current, context, realm, now) if callable(current) else None
    return current_scope(identity, context, realm, now, lookup)


def current_scope(
    identity: IdentityAuthority,
    context: SecurityContext,
    realm: str,
    now: datetime,
    lookup: Callable[[], object] | None,
    purpose: str = "workbench_registration",
    operation_id: str = "arch_c01_4",
    subject: Subject | Callable[[], Subject] | None = None,
) -> GrantScope:
    """The current checked grant scope of ``context`` for ``purpose``, in order: the identity's
    current authority (401/503), the current-control witness and a provider ``lookup`` (503),
    then the scope ``lookup`` returns (``_checked_scope``) and the exact permission of
    ``operation_id`` for ``subject`` (403). Shared by every workbench read and command."""
    cause = None
    try:
        snapshot = identity.current_authority(context)
    except _DEPENDENCY_ERRORS as error:
        snapshot = CurrentAuthority(readable=False)
        cause = error
    problem = context_problem(context, snapshot, now)
    if problem is not None:
        if problem[0] == "unavailable":
            raise ReadFailure("current_authority_unknown", 503, "identity") from cause
        raise ReadFailure("unauthenticated", 401, "identity") from cause
    available = getattr(identity.control, "available", None)
    if (
        not callable(available)
        or _read_dependency(available, context.tenant_id, now) is not True
        or lookup is None
    ):
        raise ReadFailure("current_authority_unknown", 503, "control")
    scope = _read_dependency(lookup)
    return _checked_scope(scope, context, realm, now, purpose, operation_id, subject)


def _checked_scope(
    scope: object,
    context: SecurityContext,
    realm: str,
    now: datetime,
    purpose: str = "workbench_registration",
    operation_id: str = "arch_c01_4",
    subject: Subject | Callable[[], Subject] | None = None,
) -> GrantScope:
    if (
        type(scope) is not GrantScope
        or not _string_set(getattr(scope, "operations", None))
        or not _string_set(getattr(scope, "permissions", None))
    ):
        raise ReadFailure("current_authority_unknown", 503, "scope")
    expiry = getattr(scope, "expires_at", None)
    if type(expiry) is not datetime:
        raise ReadFailure("current_authority_unknown", 503, "scope")
    try:
        if expiry.utcoffset() is None:
            raise ValueError("missing timezone")
        elapsed = now >= expiry
    except (TypeError, ValueError, OverflowError):
        raise ReadFailure("current_authority_unknown", 503, "scope") from None
    expected = {
        "principal_id": context.principal_id,
        "tenant_id": context.tenant_id,
        "principal_scope_ref": context.principal_scope_ref,
        "realm": realm,
        "purpose": purpose,
    }
    incomplete = False
    for name, required in expected.items():
        value = getattr(scope, name, _MISSING)
        if value is _MISSING:
            incomplete = True
        elif type(value) is not str or value != required:
            raise ReadFailure("absent", 404, "scope")
    if elapsed:
        raise ReadFailure("absent", 404, "scope")
    if incomplete:
        raise ReadFailure("current_authority_unknown", 503, "scope")
    if not _wire_id(getattr(scope, "policy_epoch", None)) or any(
        getattr(scope, field_name, None) is not True
        for field_name in ("policy_permits", "lineage_complete", "retention_permits")
    ):
        raise ReadFailure("current_authority_unknown", 503, "policy")
    require_operation(scope, catalog().operation(operation_id), subject or Subject())
    return scope


@dataclass(frozen=True, slots=True)
class RegistrationRead:
    """One prepared registration body and the recheck that guards each of its release points."""

    _encoded: bytes = field(repr=False)
    _recheck: Callable[[], None] = field(repr=False)

    def release(self) -> bytes | Iterator[bytes]:
        """Recheck current authority, then the whole body when it fits one release chunk, else
        an iterator that rechecks again before every chunk and stops at the first refusal.

        A refusal here raises ``ReadFailure``; inside the iterator it ends the body early."""
        self._recheck()
        if len(self._encoded) <= LIMITS.release_chunk_bytes:
            return self._encoded
        return self._chunks()

    def _chunks(self) -> Iterator[bytes]:
        size = LIMITS.release_chunk_bytes
        for offset in range(0, len(self._encoded), size):
            try:
                self._recheck()
            except ReadFailure:
                return
            yield self._encoded[offset : offset + size]


def read_registration(
    identity: IdentityAuthority,
    context: SecurityContext,
    realm: str,
    provider: DiscoveryProvider | None,
    clock: Callable[[], datetime],
    installed: Callable[[], tuple[IdentityAuthority, str, DiscoveryProvider | None]],
) -> RegistrationRead:
    scope = _current(identity, context, realm, provider, clock())
    if provider is None:  # _current refuses a missing provider; an explicit check, not an assert
        raise ReadFailure("current_authority_unknown", 503, "control")
    prepared = replace(scope)
    visible = _read_dependency(provider.visible_capabilities, scope)
    if not _string_set(visible):
        raise ReadFailure("current_authority_unknown", 503, "visibility")
    current = catalog()
    included: dict[str, Operation] = {}
    items = []
    for descriptor in current.manifest()["capabilities"]:
        cap = descriptor["id"]
        if cap not in visible:
            continue
        ops = []
        for key in descriptor["operation_ids"]:
            op = current.operation(key)
            try:
                require_operation(
                    scope, op, partial(_read_dependency, provider.subject, scope, key)
                )
            except ReadFailure as failure:
                if failure.status != 403:
                    raise
                continue
            included[key] = op
            ops.append(
                {
                    "operation_id": key,
                    "handler_owner": op.handler,
                    "state": "unsupported",
                    "reason_code": "handler_unavailable",
                }
            )
        if ops:
            proof = _read_dependency(provider.evidence, scope, cap)
            if proof is None:
                proof = Evidence(
                    cap, current.stage, current.version, True, None, None, None, None, None
                )
            if (
                type(proof) is not Evidence
                or any(
                    getattr(proof, name, _MISSING) is _MISSING
                    for name in Evidence.__dataclass_fields__
                )
                or (proof.capability_id, proof.stage, proof.version)
                != (cap, current.stage, current.version)
                or type(proof.designed) is not bool
                or any(
                    v is not None and type(v) is not bool
                    for v in (
                        proof.implemented,
                        proof.bound,
                        proof.fixture_tested,
                        proof.runtime_verified,
                        proof.quality_demonstrated,
                    )
                )
            ):
                raise ReadFailure("current_authority_unknown", 503, "evidence_binding")
            items.append(
                {
                    "capability_id": cap,
                    "ui_route": descriptor["ui_route"],
                    "operations": ops,
                    "evidence": asdict(proof),
                }
            )

    def recheck() -> None:
        live_identity, live_realm, live_provider = installed()
        if live_identity is not identity or live_realm != realm or live_provider is not provider:
            raise ReadFailure("current_authority_unknown", 503, "installation")
        now = clock()
        live_scope = _current(identity, context, realm, provider, now)
        _checked_scope(scope, context, realm, now)
        if scope != prepared or live_scope != prepared:
            raise ReadFailure("current_authority_unknown", 503, "release")
        live_visible = _read_dependency(provider.visible_capabilities, live_scope)
        if not _string_set(live_visible) or live_visible != visible:
            raise ReadFailure("current_authority_unknown", 503, "release")
        for key, operation in included.items():
            require_operation(
                live_scope, operation, partial(_read_dependency, provider.subject, live_scope, key)
            )

    recheck()
    encoded = json.dumps(
        {
            "stage": current.stage,
            "version": current.version,
            "policy_epoch": scope.policy_epoch,
            "items": items,
        },
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return RegistrationRead(encoded, recheck)
