"""The source catalog: distinct catalog identities, frozen source groups and source binding.

``SourceCatalog`` (in-process, per realm; D-DISC01A-1 owes the durable store) keeps,
append-only, each record with the tenant that created it (below):

* **catalog objects** (C201 ``CatalogObject``: publisher, publishing system, catalog, catalog entry,
  dataset, distribution, data service). Each has an opaque internal identifier the catalog
  assigns; it is never derived from a name, URL, native identifier or content digest, so equal
  names, URLs and bytes never collapse two objects (C201 I02, §4). A version's identity is the
  sole codec's digest of the recorded document without its own
  ``ref`` (``identity``). A revision names the exact head (``expected_prior_ref``, compare-and-
  set); the kind never changes; readiness and health are not set by a revision (a new object
  starts ``discovered``/``unknown``; health belongs to the operations owner); the admission owner
  advances readiness one metadata-review step at a time (``advance_readiness``, ADR-140); a
  retirement appends the ``retired`` version and keeps every earlier one.
* **source groups** (C201 ``SourceGroup``): a purpose and explicit members, each an exact
  version of a resolvable kind. Every recorded version is a frozen membership manifest: its
  ``membership_digest`` binds exactly the member refs and ``resolved_at`` when they were checked.
  ``resolve`` freezes the same members again with each member's current eligibility
  (``current``/``superseded``/``retired``/``absent``) without upgrading any member. A group holds
  no authority: ``authority_union`` is always false and nothing here records a grant, a policy or
  a snapshot (C201 I11). Members of a kind with no registered resolver (an acquisition stream
  before its owner lands) are refused, never accepted unchecked.
* **source binding** (``bind_source``): the catalog's decision that a policy resource id is a
  recording of one catalog object, recorded in the sole policy registry through
  ``SourceIdentityRecorder`` so a hold on any recording of the source binds every other
  (D-REPAIR01A-2). The catalog keeps no second hold or binding store.

**Who may change a record.** Every record keeps the tenant whose grant created it
(``tenant_id``; ``None`` for a shared, platform-wide record, which only a platform-scope caller
creates). A change (revise, retire, resolve) is accepted only from the record's own tenant: a
tenant caller is refused ``platform_scope_required`` on a shared record and
``record_of_another_tenant`` on another tenant's (ADR-139 §1; D-OPS03-10 owes the platform scope).
Catalog objects describe shared institutional sources and are read across tenants; a source group
is its creating tenant's control selection (``visible_to``).

Every refusal is a ``CatalogRefusal`` raised before any change. A registered member kind's
resolver is never called while the catalog's lock is held (it may read the catalog back).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any, Final, Protocol

from engine.codec import encode

from .documents import CatalogError, Problem, decode_catalog_object, decode_source_group
from .identity import CatalogRef, membership_digest, version_digest
from .vocabulary import (
    C201_SCHEMA_VERSION,
    GROUP_KIND,
    INITIAL_HEALTH,
    INITIAL_READINESS,
    OBJECT_KINDS,
    RETIRED,
)

MEMBER_STATES: Final = ("current", "superseded", "retired", "absent")
# The readiness steps a catalog object takes by metadata review alone (C201 §5): its admission
# owner advances them one at a time (``advance_readiness``). ``sampled`` and ``qualified`` need an
# actual sample run and are not reachable here; ``retired`` is ``retire_object``'s.
METADATA_REVIEW_STEPS: Final = MappingProxyType(
    {
        "discovered": "provenance_checked",
        "provenance_checked": "access_reviewed",
        "access_reviewed": "rights_reviewed",
    }
)


class CatalogRefusal(CatalogError):
    """A refusal before any change. ``kind`` is ``absent``, ``conflict``, ``forbidden`` or
    ``invalid``; ``problems`` locate an invalid document."""

    def __init__(self, kind: str, code: str, problems: Sequence[Problem] = ()) -> None:
        super().__init__(f"{kind}: {code}")
        self.kind, self.code, self.problems = kind, code, tuple(problems)


class MemberResolver(Protocol):
    """A member kind's owner: the eligibility of an exact member version in ``realm`` now for a
    group of ``tenant_id`` (one of ``MEMBER_STATES``; a member another tenant owns is ``absent``
    to it, so it can neither be probed nor frozen into the group, ADR-150 §6)."""

    def __call__(self, realm: str, tenant_id: str | None, ref: CatalogRef) -> str: ...


class SourceIdentityRecorder(Protocol):
    """The sole policy registry's source-identity write (``PolicyRegistry``)."""

    def record_source_identity(
        self, resource_id: str, source_id: str, *, actor: str, now: datetime
    ) -> int: ...


@dataclass(frozen=True, slots=True)
class MemberState:
    ref: CatalogRef
    state: str


@dataclass(frozen=True, slots=True)
class CatalogVersion:
    """One immutable recorded version (an object version or a frozen group manifest)."""

    ref: CatalogRef
    document: Mapping[str, Any] = field(repr=False)
    recorded_by: str
    command_id: str
    recorded_at: datetime
    members: tuple[MemberState, ...] = ()  # a group version's member eligibility when frozen

    def body(self) -> dict[str, Any]:
        """A deep copy of the recorded document."""
        copied: dict[str, Any] = _copy(self.document)
        return copied


@dataclass(frozen=True, slots=True)
class Event:
    sequence: int
    at: datetime
    actor_id: str
    action: str
    before: CatalogRef | None
    after: CatalogRef | None
    basis: tuple[Mapping[str, Any], ...]  # the cited basis references, frozen as cited
    command_id: str


@dataclass(frozen=True, slots=True)
class RecordState:
    """A consistent read of one catalog object or source group: its versions and lifecycle
    events in order, as of the read (an immutable snapshot; the catalog keeps its own state)."""

    record_id: str
    kind: str
    versions: tuple[CatalogVersion, ...]
    events: tuple[Event, ...]
    retired: bool
    tenant_id: str | None  # the creating tenant (``None``: a shared, platform-wide record)

    @property
    def head(self) -> CatalogVersion:
        return self.versions[-1]

    def visible_to(self, tenant_id: str | None) -> bool:
        """Whether a caller of ``tenant_id`` may read this record: every catalog object (it
        describes a shared source), and a source group of the caller's own tenant or a shared
        one."""
        return _visible(self.kind, self.tenant_id, tenant_id)

    @property
    def etag(self) -> str:
        """The transport head: changes with every event (a new version or a retirement)."""
        return f'"{self.record_id}.{len(self.events)}.{self.head.ref.digest[:16]}"'

    def version(self, version: str) -> CatalogVersion | None:
        return next((v for v in self.versions if v.ref.version == version), None)


@dataclass
class _Record:
    """The catalog's own mutable state of one record (never handed out)."""

    record_id: str
    kind: str
    tenant_id: str | None
    versions: list[CatalogVersion] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    retired: bool = False

    @property
    def head(self) -> CatalogVersion:
        return self.versions[-1]

    def version(self, version: str) -> CatalogVersion | None:
        return next((v for v in self.versions if v.ref.version == version), None)

    def snapshot(self) -> RecordState:
        return RecordState(
            self.record_id,
            self.kind,
            tuple(self.versions),
            tuple(self.events),
            self.retired,
            self.tenant_id,
        )


def _copy(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _copy(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_copy(v) for v in value]
    return value


def recorded_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _identifier(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


class SourceCatalog:
    """The in-process source catalog (module docstring). One lock serializes every change."""

    def __init__(self, new_id: Callable[[str], str] = _identifier) -> None:
        self._lock = threading.Lock()
        self._new_id = new_id
        # A catalog record is read across tenants: its producer is a stable keyed pseudonym of
        # the principal under this catalog's own secret, never the principal identifier.
        self._producer_key = secrets.token_bytes(32)
        self._records: dict[tuple[str, str], _Record] = {}
        self._resolvers: dict[str, MemberResolver] = {}

    # --- reads ------------------------------------------------------------------------------

    def record(self, realm: str, record_id: str) -> RecordState | None:
        with self._lock:
            found = self._records.get((realm, record_id))
            return None if found is None else found.snapshot()

    def objects(self, realm: str) -> tuple[RecordState, ...]:
        with self._lock:
            return tuple(
                s.snapshot()
                for (r, _), s in self._records.items()
                if r == realm and s.kind != GROUP_KIND
            )

    def groups(self, realm: str, *, tenant_id: str | None) -> tuple[RecordState, ...]:
        """The source groups a caller of ``tenant_id`` may read (its own and shared ones)."""
        with self._lock:
            return tuple(
                s.snapshot()
                for (r, _), s in self._records.items()
                if r == realm and s.kind == GROUP_KIND and _visible(s.kind, s.tenant_id, tenant_id)
            )

    def dependents(
        self, realm: str, record_id: str, *, tenant_id: str | None
    ) -> tuple[CatalogRef, ...]:
        """The current heads that name ``record_id`` and that a caller of ``tenant_id`` may read:
        objects as a parent, groups (its own or shared) as a member."""
        with self._lock:
            out = []
            for (r, _), state in self._records.items():
                if r != realm or state.retired or state.record_id == record_id:
                    continue
                if not _visible(state.kind, state.tenant_id, tenant_id):
                    continue
                doc = state.head.document
                named = (*doc.get("parent_refs", ()), *doc.get("members", ()))
                if any(ref["id"] == record_id for ref in named):
                    out.append(state.head.ref)
            return tuple(out)

    def member_state(self, realm: str, ref: CatalogRef, *, tenant_id: str | None) -> str | None:
        """A member's eligibility now for a group of ``tenant_id``, from its kind's resolver
        (``None``: no resolver). A catalog object's does not depend on the tenant."""
        if ref.kind in OBJECT_KINDS:
            with self._lock:
                return self._object_member(realm, ref)
        return self._external_states(realm, (ref,), tenant_id).get(ref)

    def _external_states(
        self, realm: str, refs: Iterable[CatalogRef], tenant_id: str | None
    ) -> dict[CatalogRef, str | None]:
        """Each non-object member's eligibility from its kind's resolver (``None``: no
        resolver). Called **without** the lock: a resolver may read the catalog back (ADR-139
        §4). Its answer is its owner's, as of the call; the catalog checks it again only by
        calling it again."""
        with self._lock:
            resolvers = dict(self._resolvers)
        found: dict[CatalogRef, str | None] = {}
        for ref in refs:
            if ref.kind in OBJECT_KINDS or ref in found:
                continue
            resolver = resolvers.get(ref.kind)
            if resolver is None:
                found[ref] = None
                continue
            state = resolver(realm, tenant_id, ref)
            found[ref] = state if type(state) is str and state in MEMBER_STATES else "absent"
        return found

    def _member_state(
        self, realm: str, ref: CatalogRef, external: Mapping[CatalogRef, str | None]
    ) -> str | None:
        """Under the lock: an object member from the catalog, any other from ``external``."""
        if ref.kind in OBJECT_KINDS:
            return self._object_member(realm, ref)
        return external.get(ref)

    def _object_member(self, realm: str, ref: CatalogRef) -> str:
        state = self._records.get((realm, ref.id))
        if state is None or state.kind != ref.kind:
            return "absent"
        found = state.version(ref.version)
        if found is None or found.ref != ref:
            return "absent"
        if state.retired:
            return "retired"
        return "current" if state.head.ref == ref else "superseded"

    def register_member_kind(self, kind: str, resolver: MemberResolver) -> None:
        """Install a member kind's resolver (its owner, once): until then that kind is refused."""
        with self._lock:
            if kind in OBJECT_KINDS or kind == GROUP_KIND or kind in self._resolvers:
                raise ValueError(f"member kind {kind!r} is already resolvable or not allowed")
            if not kind:
                raise ValueError("a member kind is a non-empty string")
            self._resolvers[kind] = resolver

    # --- catalog objects --------------------------------------------------------------------

    def create_object(
        self,
        realm: str,
        raw: object,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Record a new catalog object (its first version) under a new opaque identifier, owned
        by ``tenant_id`` (``None``: a shared record, a platform-scope caller's only)."""
        document = decode_catalog_object(raw, "")
        with self._lock:
            problems: list[Problem] = []
            if document["expected_prior_ref"] is not None:
                problems.append(Problem("/expected_prior_ref", "expected_prior_on_create"))
            if document["readiness"] != INITIAL_READINESS:
                problems.append(Problem("/readiness", "readiness_transition_unowned"))
            if document["health"] != INITIAL_HEALTH:
                problems.append(Problem("/health", "health_observation_unowned"))
            problems += self._parent_problems(realm, document, None)
            if problems:
                raise CatalogRefusal("invalid", "catalog_object_invalid", problems)
            record_id = self._fresh_id(realm, "catalog-object")
            state = _Record(record_id, document["kind"], tenant_id)
            version = self._append(state, realm, document, actor, command_id, now)
            self._records[(realm, record_id)] = state
            self._event(state, now, actor, "create", None, version.ref, (), command_id)
            return version

    def revise_object(
        self,
        realm: str,
        record_id: str,
        raw: object,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Append a revision whose ``expected_prior_ref`` is exactly the current head."""
        document = decode_catalog_object(raw, "")
        with self._lock:
            state = self._object(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            head = state.head.body()
            if document["expected_prior_ref"] != head["ref"]:
                raise CatalogRefusal("conflict", "expected_prior_stale")
            problems: list[Problem] = []
            if document["kind"] != state.kind:
                problems.append(Problem("/kind", "kind_changed"))
            if document["readiness"] != head["readiness"]:
                problems.append(Problem("/readiness", "readiness_transition_unowned"))
            if document["health"] != head["health"]:
                problems.append(Problem("/health", "health_observation_unowned"))
            problems += self._parent_problems(realm, document, record_id)
            if problems:
                raise CatalogRefusal("invalid", "catalog_object_invalid", problems)
            before = state.head.ref
            version = self._append(state, realm, document, actor, command_id, now)
            self._event(state, now, actor, "revise", before, version.ref, (), command_id)
            return version

    def retire_object(
        self,
        realm: str,
        record_id: str,
        target: CatalogRef,
        basis: tuple[Mapping[str, Any], ...],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Retire the object at its exact head: appends the ``retired`` version (every earlier
        version and every relation naming it stay), and stops new use as a group member."""
        with self._lock:
            state = self._object(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            self._exact_head(state, target)
            if not basis:
                raise CatalogRefusal("invalid", "retirement_basis_missing")
            document = state.head.body()
            document["expected_prior_ref"] = document["ref"]
            document["readiness"] = RETIRED
            before = state.head.ref
            version = self._append(state, realm, document, actor, command_id, now)
            state.retired = True
            self._event(state, now, actor, "retire", before, version.ref, basis, command_id)
            return version

    def advance_readiness(
        self,
        realm: str,
        record_id: str,
        target: CatalogRef,
        to: str,
        basis: tuple[Mapping[str, Any], ...],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Append the version at the next metadata-review readiness ``to`` of the object at its
        exact head (``METADATA_REVIEW_STEPS``; anything else is ``readiness_step_unsupported``).
        Only the readiness changes: health, names, identities and every earlier version stay. The
        caller (the admission owner) decides whether the step is supported by its evidence; the
        catalog grants nothing (C201 I01)."""
        with self._lock:
            state = self._object(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            self._exact_head(state, target)
            document = state.head.body()
            if METADATA_REVIEW_STEPS.get(document["readiness"]) != to:
                raise CatalogRefusal("invalid", "readiness_step_unsupported")
            if not basis:
                raise CatalogRefusal("invalid", "readiness_basis_missing")
            document["expected_prior_ref"] = document["ref"]
            document["readiness"] = to
            before = state.head.ref
            version = self._append(state, realm, document, actor, command_id, now)
            self._event(state, now, actor, "readiness", before, version.ref, basis, command_id)
            return version

    # --- source groups ----------------------------------------------------------------------

    def create_group(
        self,
        realm: str,
        raw: object,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Record a new source group of ``tenant_id`` whose members are exact current versions."""
        document = decode_source_group(raw, "")
        external = self._external_states(realm, _member_refs(document), tenant_id)
        with self._lock:
            members = self._group_problems(realm, document, external)
            record_id = self._fresh_id(realm, "source-group")
            state = _Record(record_id, GROUP_KIND, tenant_id)
            version = self._append(state, realm, document, actor, command_id, now, members)
            self._records[(realm, record_id)] = state
            self._event(state, now, actor, "create", None, version.ref, (), command_id)
            return version

    def revise_group(
        self,
        realm: str,
        record_id: str,
        raw: object,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Append a group version (a new frozen manifest) over exact current members. The
        submitted ``ref`` must name the current head (compare-and-set)."""
        document = decode_source_group(raw, "")
        external = self._external_states(realm, _member_refs(document), tenant_id)
        with self._lock:
            state = self._group(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            if document["ref"] != state.head.body()["ref"]:
                raise CatalogRefusal("conflict", "expected_prior_stale")
            members = self._group_problems(realm, document, external)
            before = state.head.ref
            version = self._append(state, realm, document, actor, command_id, now, members)
            self._event(state, now, actor, "revise", before, version.ref, (), command_id)
            return version

    def resolve_group(
        self,
        realm: str,
        record_id: str,
        target: CatalogRef,
        basis: tuple[Mapping[str, Any], ...],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> CatalogVersion:
        """Freeze the head's exact members again now, with each member's eligibility; no member
        is upgraded, dropped or added, and nothing is granted. The members' resolvers are asked
        outside the lock; the head is then checked again (a change meanwhile is
        ``target_not_head``)."""
        with self._lock:
            state = self._group(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            self._exact_head(state, target)
            refs = _member_refs(state.head.document)
        external = self._external_states(realm, refs, tenant_id)
        with self._lock:
            state = self._group(realm, record_id)
            self._live(state)
            self._exact_head(state, target)
            document = state.head.body()
            members = tuple(
                MemberState(ref, self._member_state(realm, ref, external) or "absent")
                for ref in refs
            )
            before = state.head.ref
            version = self._append(state, realm, document, actor, command_id, now, members)
            self._event(
                state, now, actor, "resolve_members", before, version.ref, basis, command_id
            )
            return version

    def retire_group(
        self,
        realm: str,
        record_id: str,
        target: CatalogRef,
        basis: tuple[Mapping[str, Any], ...],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str | None,
    ) -> RecordState:
        """Retire the group at its exact head: no new run selects it; its manifests stay."""
        with self._lock:
            state = self._group(realm, record_id)
            self._may_change(state, tenant_id)
            self._live(state)
            self._exact_head(state, target)
            if not basis:
                raise CatalogRefusal("invalid", "retirement_basis_missing")
            state.retired = True
            self._event(state, now, actor, "retire", target, None, basis, command_id)
            return state.snapshot()

    # --- source binding ---------------------------------------------------------------------

    def source_id(self, realm: str, record_id: str) -> str:
        """The source identity of catalog object ``record_id`` (404 when it is absent)."""
        state = self.record(realm, record_id)
        if state is None or state.kind == GROUP_KIND:
            raise CatalogRefusal("absent", "catalog_object_absent")
        return f"catalog-source:{realm}:{record_id}"

    def bind_source(
        self,
        realm: str,
        record_id: str,
        resource_id: str,
        recorder: SourceIdentityRecorder,
        *,
        actor: str,
        now: datetime,
    ) -> int:
        """Record, in the sole policy registry, that policy resource ``resource_id`` is a
        recording of catalog object ``record_id``: every hold naming any recording of that
        object then binds this one. Returns the registry's new epoch; its refusals propagate."""
        return recorder.record_source_identity(
            resource_id, self.source_id(realm, record_id), actor=actor, now=now
        )

    # --- internals (called under the lock) --------------------------------------------------

    def _producer(self, tenant_id: str | None, realm: str, actor: str) -> str:
        """The recorded ``producer_id``: a keyed pseudonym of the principal scoped to the
        record's own tenant and realm, so it never links one principal's records across tenants
        (ADR-139 §3; readers of another tenant see a reader-scoped pseudonym instead)."""
        scoped = encode([tenant_id, realm, actor])
        keyed = hmac.new(self._producer_key, scoped, hashlib.sha256)
        return "producer-" + keyed.hexdigest()[:32]

    def _fresh_id(self, realm: str, prefix: str) -> str:
        for _ in range(8):
            candidate = self._new_id(prefix)
            if (realm, candidate) not in self._records:
                return candidate
        raise CatalogRefusal("conflict", "identifier_exhausted")

    def _object(self, realm: str, record_id: str) -> _Record:
        state = self._records.get((realm, record_id))
        if state is None or state.kind == GROUP_KIND:
            raise CatalogRefusal("absent", "catalog_object_absent")
        return state

    def _group(self, realm: str, record_id: str) -> _Record:
        state = self._records.get((realm, record_id))
        if state is None or state.kind != GROUP_KIND:
            raise CatalogRefusal("absent", "source_group_absent")
        return state

    @staticmethod
    def _may_change(state: _Record, tenant_id: str | None) -> None:
        """Only the record's own tenant changes it; a shared record needs platform scope."""
        if state.tenant_id is None and tenant_id is not None:
            raise CatalogRefusal("forbidden", "platform_scope_required")
        if state.tenant_id != tenant_id:
            raise CatalogRefusal("forbidden", "record_of_another_tenant")

    @staticmethod
    def _live(state: _Record) -> None:
        if state.retired:
            raise CatalogRefusal("conflict", "record_retired")

    @staticmethod
    def _exact_head(state: _Record, target: CatalogRef) -> None:
        if target != state.head.ref:
            raise CatalogRefusal("conflict", "target_not_head")

    def _parent_problems(
        self, realm: str, document: Mapping[str, Any], record_id: str | None
    ) -> list[Problem]:
        problems = []
        for index, raw in enumerate(document["parent_refs"]):
            ref = CatalogRef.of(raw)
            pointer = f"/parent_refs/{index}"
            if ref.kind not in OBJECT_KINDS or self._object_member(realm, ref) == "absent":
                problems.append(Problem(pointer, "parent_unresolved"))
            elif record_id is not None and record_id in self._ancestors(realm, ref.id):
                problems.append(Problem(pointer, "parent_cycle"))
        return problems

    def _ancestors(self, realm: str, record_id: str) -> set[str]:
        """``record_id`` and every object any recorded version of it names as a parent,
        transitively (a parent cited at an earlier version still counts, ADR-139 §9)."""
        found, frontier = {record_id}, [record_id]
        while frontier:
            state = self._records.get((realm, frontier.pop()))
            if state is None:
                continue
            for version in state.versions:
                for parent in version.document.get("parent_refs", ()):
                    if parent["id"] not in found:
                        found.add(parent["id"])
                        frontier.append(parent["id"])
        return found

    def _group_problems(
        self,
        realm: str,
        document: Mapping[str, Any],
        external: Mapping[CatalogRef, str | None],
    ) -> tuple[MemberState, ...]:
        problems = []
        if document["selection_expression_ref"] is not None:
            problems.append(
                Problem("/selection_expression_ref", "selection_expression_unavailable")
            )
        seen: set[str] = set()
        members = []
        for index, raw in enumerate(document["members"]):
            ref = CatalogRef.of(raw)
            pointer = f"/members/{index}"
            if ref.id in seen:
                problems.append(Problem(pointer, "member_duplicate"))
            seen.add(ref.id)
            state = self._member_state(realm, ref, external)
            if state is None:
                problems.append(Problem(pointer, "member_kind_unavailable"))
            elif state != "current":
                problems.append(Problem(pointer, f"member_{state}"))
            members.append(MemberState(ref, state or "absent"))
        if problems:
            raise CatalogRefusal("invalid", "source_group_invalid", problems)
        return tuple(members)

    def _append(
        self,
        state: _Record,
        realm: str,
        document: dict[str, Any],
        actor: str,
        command_id: str,
        now: datetime,
        members: tuple[MemberState, ...] = (),
    ) -> CatalogVersion:
        """Assign the server-owned members, compute the identity and append the version."""
        number = str(len(state.versions) + 1)
        document["envelope"] |= {
            "id": f"{state.record_id}@{number}",
            "schema_version": C201_SCHEMA_VERSION,
            "recorded_at": recorded_time(now),
            "producer_id": self._producer(state.tenant_id, realm, actor),
        }
        if state.kind == GROUP_KIND:
            document["resolved_at"] = recorded_time(now)
            document["membership_digest"] = membership_digest(state.record_id, document["members"])
            document["authority_union"] = False
        hex_digest = version_digest(state.kind, state.record_id, number, document)
        ref = CatalogRef(state.kind, state.record_id, number, hex_digest)
        document["ref"] = ref.document()
        version = CatalogVersion(ref, _freeze(document), actor, command_id, now, members)
        state.versions.append(version)
        return version

    @staticmethod
    def _event(
        state: _Record,
        at: datetime,
        actor: str,
        action: str,
        before: CatalogRef | None,
        after: CatalogRef | None,
        basis: Iterable[Mapping[str, Any]],
        command_id: str,
    ) -> None:
        frozen = tuple(_freeze(b) for b in basis)  # never the caller's mutable values
        state.events.append(
            Event(len(state.events) + 1, at, actor, action, before, after, frozen, command_id)
        )


def _visible(kind: str, record_tenant: str | None, tenant_id: str | None) -> bool:
    return kind != GROUP_KIND or record_tenant is None or record_tenant == tenant_id


def _member_refs(document: Mapping[str, Any]) -> tuple[CatalogRef, ...]:
    return tuple(CatalogRef.of(m) for m in document["members"])


def _freeze(value: Any) -> Any:
    """A recorded document: read through ``CatalogVersion.body`` (a deep copy)."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_freeze(v) for v in value)
    return value
