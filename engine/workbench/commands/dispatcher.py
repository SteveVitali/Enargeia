"""The closed operation and authoring-kind dispatcher: trusted phase selection and installed
owner handlers only.

``CommandRegistry`` is built from the versioned E201 capability catalog. Its operation domain is
exactly the catalog's admitted mutations (every operation with an ``x-precondition`` bootstrap);
its authoring-kind domain is exactly the closed E201 authoring kind table. Nothing else can be
installed or dispatched: no arbitrary operation, JSON kind, schema URI, private server rendering
or command-line bypass. Each owner installs its own handler (``with_handler``,
``with_kind``); the registry is immutable, so an installation is a new registry. An owner may
declare the one purpose its operation runs under (``with_handler(..., purpose=...)``): a
precondition, command or outcome lookup naming another purpose is then refused (403
``purpose_differs``) before any grant scope or permission is consulted, so a grant under another
purpose never reaches the handler (ADR-124 §3). An operation installed without a declared
purpose keeps the protocol's original reading (any purpose the caller's grant names). An owner
may also declare that its operation accepts a recorded but exhausted budget root
(``with_handler(..., accepts_exhausted_root=True)``; ADR-128 §1): the shared admission then lets
``exhausted`` through to that owner, while ``absent`` and an unanswerable root keep their
refusals; every operation not so declared, and every authoring kind, refuses an exhausted root
(429). Every
operation or kind without an installed owner refuses with a typed 503 ``dependency_unavailable``
(the honest disabled state), at every dispatch, including a same-key replay of a completed
command: no generic, legacy or idempotent shortcut bypasses an uninstalled owner.

The phase of a milestone-bound operation (E201/O208 ``BR-PROOF``) is selected here from the
authenticated operation ID and the owner's *stored* claim purpose, never from a client field.
``complete_claim`` additionally needs the complete-readiness provider; while none is installed
that branch refuses with a typed 503, and every other branch keeps its own original guards. The
provider's readiness owner is the only one: the shared protocol hands the very object it checked
to the handler (``Invocation.complete_readiness``), so no owner connects a second one (ADR-239).
A BR-PROOF read is a GET, so it never reaches the command path: ``CommandRegistry.read_invocation``
selects its phase from the same table and mints the ``ReadInvocation`` the read owner receives
(the authoring read passes it to every kind owner's ``AuthoredReader``); no caller builds a read
phase.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..registration import GrantScope
from .status import Progress
from .wire import CommandContext, CommandRefusal, PathParameter, Ref

# The BR-PROOF branches whose phase depends on the stored claim purpose.
CLAIM_PHASES: Final = ("complete_claim", "ordinary_constituent")


@dataclass(frozen=True, slots=True)
class Invocation:
    """What an owner handler receives: only server-derived identity, scope and phase."""

    operation_id: str
    command_id: str
    phase: str | None
    principal_id: str
    tenant_id: str | None
    realm: str
    purpose: str
    path_parameters: tuple[PathParameter, ...]
    context: CommandContext
    input: Any = field(repr=False)
    scope: GrantScope = field(repr=False)
    now: datetime = field(repr=False)
    # The minted context the command was authenticated under, for an owner that must re-check
    # current authority inside its own act (the bulk owner, ADR-212 §3; the grant issuer's
    # step-up); never a claim. Only an owner installed with ``reads_security=True`` receives
    # it (ADR-216 §R6); every other owner gets ``None``.
    security: SecurityContext | None = field(default=None, repr=False)
    # The complete-readiness owner the shared protocol checked when it selected
    # ``complete_claim`` (the provider's ``complete_readiness``; ``None`` on every other phase):
    # the one readiness seam, never connected twice (ADR-239).
    complete_readiness: object | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ReadInvocation:
    """What a read owner receives for a GET: the trusted BR-PROOF phase the shared protocol
    selected from the operation ID (``CommandRegistry.read_invocation``; ``None``: not
    milestone-bound) and only server-derived identity and scope."""

    operation_id: str
    phase: str | None
    principal_id: str
    tenant_id: str | None
    realm: str
    purpose: str
    scope: GrantScope = field(repr=False)
    now: datetime = field(repr=False)


@dataclass(frozen=True, slots=True)
class OwnerResult:
    """An owner's report of its durable effect: the receipt fields only the owner can supply."""

    target_ref: Ref | None
    job_id: str | None
    producer_state: str
    progress: Progress
    result_refs: tuple[Ref, ...]
    audit_ref: Ref


class CommandHandler(Protocol):
    def __call__(self, invocation: Invocation) -> OwnerResult: ...


class StoredSubject(Protocol):
    """An owner's stored word on who made the record an operation judges: its recorded author's
    principal ID (``None``: none is recorded). A record that is absent in the tenant is the
    owner's own 404; nothing here comes from the request."""

    def __call__(
        self, realm: str, tenant_id: str | None, path_parameters: tuple[PathParameter, ...]
    ) -> str | None: ...


class AuthoredReader(Protocol):
    """A kind owner's immutable read: ``(state, document)`` or ``None`` when absent;
    ``invocation`` is the trusted read the shared protocol minted (its BR-PROOF ``read`` phase)."""

    def __call__(
        self,
        scope: GrantScope,
        artifact_id: str,
        version: str | None,
        now: datetime,
        invocation: ReadInvocation,
    ) -> tuple[dict[str, Any], dict[str, Any]] | None: ...


class AuthoredKinds(Protocol):
    """The stored ``(kind, purpose)`` of an authored artifact in the caller's tenant and realm,
    from its owner's storage (``None``: absent or not in that scope)."""

    def __call__(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None: ...


@dataclass(frozen=True, slots=True)
class StoredKinds:
    """One ``AuthoredKinds`` answering for several in-process kind owners' stores: the first
    owner that holds the artifact answers (artifact identifiers are opaque and unique per owner).
    A runtime that connects more than one kind owner builds one and installs every owner with it,
    so the registry keeps exactly one authored-artifact lookup (D-ADMIN01B-4)."""

    lookups: tuple[AuthoredKinds, ...]

    def __call__(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        for lookup in self.lookups:
            found = lookup(tenant_id, realm, artifact_id)
            if found is not None:
                return found
        return None


@dataclass(frozen=True, slots=True)
class KindOwner:
    author: CommandHandler
    read: AuthoredReader


def proof_phases(catalog: Catalog) -> Mapping[str, tuple[str, ...]]:
    """Operation ID -> its BR-PROOF phases, from the stored O208 handler guard (the one reading:
    the registry selects a phase from it, a milestone guard checks a phase against it)."""
    phases: dict[str, tuple[str, ...]] = {}
    for guard in catalog.guard_definitions().get("O208", []):
        if guard["id"] != "BR-PROOF":
            continue
        for phase, branch in guard["phase_preconditions"].items():
            for operation_id in branch["operations"]:
                phases[operation_id] = (*phases.get(operation_id, ()), phase)
    return MappingProxyType(phases)


class CommandRegistry:
    """The immutable closed registry of installed owner handlers."""

    __slots__ = (
        "_catalog",
        "_exhausted_root",
        "_handlers",
        "_kinds",
        "_mutations",
        "_phases",
        "_purposes",
        "_reads_security",
        "_stored_kinds",
        "_stored_subjects",
    )

    def __init__(
        self,
        catalog: Catalog,
        handlers: Mapping[str, CommandHandler] | None = None,
        kinds: Mapping[str, KindOwner] | None = None,
        stored_kinds: AuthoredKinds | None = None,
        purposes: Mapping[str, str] | None = None,
        exhausted_root: frozenset[str] = frozenset(),
        reads_security: frozenset[str] = frozenset(),
        stored_subjects: Mapping[str, StoredSubject] | None = None,
    ) -> None:
        self._catalog = catalog
        self._mutations = frozenset(
            op
            for op in catalog.operation_ids
            if "x-precondition" in catalog.operation(op).http()["operation"]
        )
        self._phases = proof_phases(catalog)
        self._handlers = MappingProxyType(dict(handlers or {}))
        self._kinds = MappingProxyType(dict(kinds or {}))
        self._stored_kinds = stored_kinds
        self._purposes = MappingProxyType(dict(purposes or {}))
        self._exhausted_root = frozenset(exhausted_root)
        self._reads_security = frozenset(reads_security)
        self._stored_subjects = MappingProxyType(dict(stored_subjects or {}))

    @property
    def catalog(self) -> Catalog:
        return self._catalog

    @property
    def mutations(self) -> frozenset[str]:
        return self._mutations

    @property
    def kinds(self) -> tuple[str, ...]:
        return tuple(self._catalog.kind_permissions())

    def with_handler(
        self,
        operation_id: str,
        handler: CommandHandler,
        *,
        purpose: str | None = None,
        accepts_exhausted_root: bool = False,
        reads_security: bool = False,
        stored_subject: StoredSubject | None = None,
    ) -> CommandRegistry:
        """A registry with ``handler`` installed as the owner of ``operation_id`` (and, when
        given, ``purpose`` the only purpose it runs under). ``accepts_exhausted_root``: the
        owner declares that the operation spends nothing the limit bounds or records its own
        spending past it, so a recorded but exhausted budget root reaches the handler instead of
        the protocol's 429 (an absent or unanswerable root is still refused).
        ``reads_security``: the owner must re-check current authority inside its own act, so its
        ``Invocation.security`` carries the minted context; every other owner receives ``None``
        (ADR-216 §R6; the declaring owners are pinned by ``tests/architecture``).
        ``stored_subject``: who made the record the operation judges, for the shared
        independent-actor check (``require_operation``); an owner that declares none leaves that
        check nothing to compare, so it refuses (ADR-255)."""
        if purpose is not None and (type(purpose) is not str or not purpose):
            raise ValueError("a declared purpose is a non-empty string")
        if type(accepts_exhausted_root) is not bool:
            raise ValueError("accepts_exhausted_root is a bool")
        if type(reads_security) is not bool:
            raise ValueError("reads_security is a bool")
        if operation_id not in self._mutations:
            raise ValueError(f"{operation_id!r} is not an admitted catalog mutation")
        if operation_id == "e201_authoring_create":
            raise ValueError("authoring kinds install through with_kind")
        if operation_id in self._handlers:
            raise ValueError(f"{operation_id!r} already has an owner")
        purposes = dict(self._purposes)
        if purpose is not None:
            purposes[operation_id] = purpose
        exhausted = self._exhausted_root | ({operation_id} if accepts_exhausted_root else set())
        reading = self._reads_security | ({operation_id} if reads_security else set())
        subjects = dict(self._stored_subjects)
        if stored_subject is not None:
            subjects[operation_id] = stored_subject
        return CommandRegistry(
            self._catalog,
            {**self._handlers, operation_id: handler},
            self._kinds,
            self._stored_kinds,
            purposes,
            exhausted,
            reading,
            subjects,
        )

    def with_kind(
        self, kind: str, owner: KindOwner, stored_kinds: AuthoredKinds
    ) -> CommandRegistry:
        """A registry with ``owner`` installed for the closed authoring ``kind``."""
        if kind not in self._catalog.kind_permissions():
            raise ValueError(f"{kind!r} is not a closed authoring kind")
        if kind in self._kinds:
            raise ValueError(f"{kind!r} already has an owner")
        if self._stored_kinds is not None and stored_kinds is not self._stored_kinds:
            raise ValueError("one authored-artifact store owns every stored kind")
        kinds = {**self._kinds, kind: owner}
        return CommandRegistry(
            self._catalog,
            self._handlers,
            kinds,
            stored_kinds,
            self._purposes,
            self._exhausted_root,
            self._reads_security,
            self._stored_subjects,
        )

    def require_mutation(self, operation_id: str) -> None:
        """Refuse (404) an operation that is not an admitted catalog mutation."""
        if operation_id not in self._mutations:
            raise CommandRefusal("absent", 404, "unknown_operation")

    def declared_purpose(self, operation_id: str) -> str | None:
        """The one purpose ``operation_id``'s installed owner runs it under (``None``: none
        declared)."""
        return self._purposes.get(operation_id)

    def accepts_exhausted_root(self, operation_id: str) -> bool:
        """Whether ``operation_id``'s installed owner declared that it accepts a recorded but
        exhausted budget root (``False`` for every operation not so declared)."""
        return operation_id in self._exhausted_root and operation_id in self._handlers

    def reads_security(self, operation_id: str) -> bool:
        """Whether ``operation_id``'s installed owner declared that it reads the minted context
        (``Invocation.security``; ``False`` for every operation not so declared)."""
        return operation_id in self._reads_security and operation_id in self._handlers

    def stored_actor(
        self,
        operation_id: str,
        realm: str,
        tenant_id: str | None,
        path_parameters: tuple[PathParameter, ...],
    ) -> str | None:
        """Who made the record ``operation_id`` judges, by its installed owner's stored word
        (``None``: no such word, so an independent-actor check refuses)."""
        lookup = self._stored_subjects.get(operation_id)
        return None if lookup is None else lookup(realm, tenant_id, path_parameters)

    def require_purpose(self, operation_id: str, purpose: str) -> None:
        """Refuse (403) a purpose other than the one ``operation_id``'s owner declared."""
        declared = self._purposes.get(operation_id)
        if declared is not None and purpose != declared:
            raise CommandRefusal("forbidden", 403, "purpose_differs")

    def handler(self, operation_id: str) -> CommandHandler:
        """The installed owner of ``operation_id``, else the typed unavailable refusal."""
        self.require_mutation(operation_id)
        handler = self._handlers.get(operation_id)
        if handler is None:
            raise CommandRefusal(
                "dependency_unavailable", 503, "handler_unavailable", operation_id=operation_id
            )
        return handler

    def kind_owner(self, kind: object) -> KindOwner:
        """The installed owner of an authoring ``kind`` (400 outside the closed table, 503
        while uninstalled)."""
        if type(kind) is not str or kind not in self._catalog.kind_permissions():
            raise CommandRefusal("invalid_request", 400, "kind_not_closed")
        owner = self._kinds.get(kind)
        if owner is None:
            raise CommandRefusal("dependency_unavailable", 503, "kind_handler_unavailable")
        return owner

    def stored_kind(self, tenant_id: str, realm: str, artifact_id: str) -> tuple[str, str] | None:
        """The stored ``(kind, purpose)`` of an authored artifact (503 while no store or no
        owner of that kind is installed)."""
        if self._stored_kinds is None:
            raise CommandRefusal("dependency_unavailable", 503, "authored_store_unavailable")
        stored = self._stored_kinds(tenant_id, realm, artifact_id)
        if stored is None:
            return None
        if (
            type(stored) is not tuple
            or len(stored) != 2
            or not all(type(part) is str and part for part in stored)
            or stored[0] not in self._kinds
        ):
            raise CommandRefusal("dependency_unavailable", 503, "kind_handler_unavailable")
        return stored

    def phase(
        self,
        operation_id: str,
        stored_claim_reliance: Callable[[], bool | None],
        complete_readiness: object | None,
    ) -> str | None:
        """The trusted BR-PROOF phase of ``operation_id`` (``None``: not milestone-bound).

        A promotion, activation or publication reads its owner's stored claim purpose: relying
        on first-complete readiness selects ``complete_claim`` (refused while the
        complete-readiness provider is absent), otherwise ``ordinary_constituent``. An unknown
        stored purpose refuses; nothing in the request can choose or demote the phase."""
        phases = self._phases.get(operation_id, ())
        if not phases:
            return None
        if set(phases) <= set(CLAIM_PHASES):
            relies = stored_claim_reliance()
            if relies is None or type(relies) is not bool:
                raise CommandRefusal("current_authority_unknown", 503, "stored_purpose_unknown")
            if not relies:
                return "ordinary_constituent"
            if complete_readiness is None:
                raise CommandRefusal(
                    "dependency_unavailable", 503, "complete_readiness_unavailable"
                )
            return "complete_claim"
        if len(phases) != 1:
            raise ValueError(f"{operation_id} has ambiguous phases {phases}")
        return phases[0]

    def read_invocation(
        self,
        operation_id: str,
        *,
        principal_id: str,
        tenant_id: str | None,
        realm: str,
        purpose: str,
        scope: GrantScope,
        now: datetime,
    ) -> ReadInvocation:
        """The trusted ``ReadInvocation`` of the GET ``operation_id``: its phase is selected here
        from the same BR-PROOF table as a command's (``read`` for a milestone-bound read,
        ``None`` otherwise), never by the read owner or a request field. Only a catalog GET
        has one (``ValueError`` otherwise: a mutation's phase is the submission's)."""
        if self._catalog.operation(operation_id).http()["method"] != "get":
            raise ValueError(f"{operation_id} is not a read")
        phase = self.phase(operation_id, lambda: None, None)
        return ReadInvocation(operation_id, phase, principal_id, tenant_id, realm, purpose,
                              scope, now)  # fmt: skip
