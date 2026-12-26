"""The ``native_handle_registration`` subtype validator of the canonical transaction.

``NativeRegistrationValidator`` is installed in the one subtype-validator registry
(``SubtypeValidators.with_validator``) and dispatched by the kernel for exactly the
``NativeHandlePlan`` manifest kind and the ``native_handle_registration`` operation. It runs inside
the kernel's locked TX-A, after the kernel checked the scopes, root, participants (job, fence,
cancellation, current-use bindings judged now), the effect identity, the input vector, the exact
references and the expected heads, and before any write. It reads only what the change may read:
the exact references the kernel resolved, the sole occurrence registry, and accepted V2 batches of
the change's own owning and read scopes. It never changes its inputs (every value is copied).

It is installed with ``install_validator`` (the operation reserved to it, ADR-165 §2). It checks,
refusing with ``CommitRefusal``:

* that the call is the native owner's registration (``register_native_handles`` or
  ``accept_registration``, which pass the kernel their handle writes as its post-assignment
  phase): any other caller of the kernel would accept the plan without its handle rows, so it is
  refused (``native_registration_owner_required``);
* no semantic activation (``activation_refs`` empty: native-only registration needs none);
* the closed plan, the impact (complete, exactly the new handles, no tuple collision) and the
  dependencies (the plan, exactly the effect's native batches and every cited observation);
* every seed's observations are accepted members of its cited V2 batches, batch and observation
  stored in scopes the change reads, in one owning scope, with the same resource, epoch,
  namespace and ordered native key as the seed;
* an accepted observation is the subject of one native identity: one cited by two seeds of a plan
  is refused by the decoder, and one already attached or subject-bound to another identity is
  ``observation_registered`` (ADR-168 §4);
* the seed's complete tuple against the sole registry: another identity holding the tuple, or
  this identity holding another tuple, conflicts (the caller replans; nothing is overwritten). A
  genuine legacy F3 handle already holding the tuple keeps its identity and storage and gains V2
  attachments; an already registered V2 handle gains attachments for new observations;
* the owning participant's current derive and store bindings name the seed's resource;
* the source-record type of the seed's record kind is registered exactly once;
* no other row holds an identity the writes need: a held handle storage id
  (``handle_storage_held``) or attachment artifact identity (``attachment_identity_held``) is
  refused as what it is, never as a tuple collision; a legacy attachment names the one real intake
  adapter (two are ``legacy_adapter_ambiguous``).

It returns one ``native_handles`` allocation per seed and moves each owning scope's expected
``scope_manifest`` head to ``native-registration-<plan version>`` (the D201 two-scope trace's
starting state after the registration). The validated plan is handed to the registration's write
phase through the call's private slot.
"""

from __future__ import annotations

import contextvars
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Literal

from engine.canonical_commits import (
    Allocation,
    CommitRefusal,
    HeadChange,
    PendingChange,
    SubtypeValidators,
    ValidatedChange,
    ValidatorIdentity,
    allocation_key,
)
from engine.codec import VersionRef, encode

from . import registry
from .documents import (
    ATTACHMENT_KIND,
    HANDLE_RECORD_TYPE,
    LEGACY_RECORD_TYPE,
    PLAN_KIND,
    BatchRef,
    Plan,
    Seed,
    attachment_id,
    decode_plan,
    fits,
    handle_body,
    plain,
    storage_id,
)

OPERATION: Final = "native_handle_registration"
CATEGORY: Final = "native_handles"
REQUIRED_ACTS: Final = frozenset({"derive", "store"})
HEAD_KIND: Final = "scope_manifest"
Mode = Literal["new", "legacy", "attached"]


@dataclass(frozen=True, slots=True)
class Pairing:
    """One V2 observation accepted in one batch, to attach at the registration cut."""

    observation_id: str
    batch: BatchRef
    native_grain: str
    adapter_id: str | None


@dataclass(frozen=True, slots=True)
class Registered:
    """One seed's validated registration (``new``: a V2 handle is created; ``legacy``: an F3
    handle gains attachments; ``attached``: a V2 handle gains attachments)."""

    seed: Seed
    scope_id: str
    mode: Mode
    handle_owner: str
    storage_id: str
    pairs: tuple[Pairing, ...]
    binding: str  # the owning participant's derive binding, canonical text
    registered_type: str
    type_version: str
    identity_scope: str


@dataclass(frozen=True, slots=True)
class RegistrationPlan:
    fingerprint: str
    plan: Plan
    items: tuple[Registered, ...]


@dataclass
class _Slot:
    fingerprint: str
    plan: RegistrationPlan | None = field(default=None)


_ACTIVE: contextvars.ContextVar[_Slot | None] = contextvars.ContextVar(
    "native_registration", default=None
)


def _invalid(code: str, detail: str) -> CommitRefusal:
    return CommitRefusal(code, "invalid", detail)


def install_validator(
    validators: SubtypeValidators, validator: NativeRegistrationValidator
) -> SubtypeValidators:
    """``validators`` with ``validator`` installed and ``native_handle_registration`` reserved to
    it (ADR-165 §2): a second validator declaring the operation is refused at installation, so no
    other installed validator can accept a registration without its handle rows."""
    return validators.with_validator(validator, exclusive={OPERATION})


def _legacy_adapter(conn: Any, seed: Seed, observation: str, storage: str) -> str | None:
    """The one real intake adapter of (observation, legacy storage), ``None`` when none exists;
    two are ambiguous and refused, never recorded as no adapter."""
    adapters = registry.legacy_adapters(conn, observation, storage)
    if len(adapters) > 1:
        raise CommitRefusal("legacy_adapter_ambiguous", "unavailable", seed.handle_id)
    return adapters[0] if adapters else None


def _binding(change: PendingChange, scope: str, act: str, seed: Seed) -> dict[str, Any]:
    participant = next(p for p in change.proposal.participants if p.scope_id == scope)
    return use_binding(participant.bindings, scope, act, seed)


def use_binding(
    bindings: Iterable[Mapping[str, Any]], scope: str, act: str, seed: Seed
) -> dict[str, Any]:
    """The one ``act`` binding of ``bindings`` (a participant's current-use bindings), which must
    name the seed's resource: ``use_binding_ambiguous`` unless exactly one binding is of the act,
    ``use_binding_scope`` when its F1 request scope does not hold the seed's resource version. The
    registration's own rule (``_seed``), also applied to a recorded binding (ADR-210)."""
    found = [plain(b) for b in bindings if b.get("gate_act") == act]
    if len(found) != 1:
        raise _invalid("use_binding_ambiguous", f"{scope}: exactly one {act} binding")
    resources = found[0]["f1_evaluation"]["request_scope"]["resource_versions"]
    wanted = {"id": seed.resource_id, "version": seed.resource_version}
    if wanted not in resources:
        raise CommitRefusal("use_binding_scope", "forbidden", f"{scope}: {act} of the resource")
    chosen: dict[str, Any] = found[0]
    return chosen


def _impact(body: Mapping[str, Any] | None, new: list[str]) -> None:
    impact = plain(body or {})
    if (
        set(impact) != {"artifact", "complete", "new_handles", "tuple_collisions"}
        or impact["complete"] is not True
        or impact["tuple_collisions"] != []
        or impact["new_handles"] != new
    ):
        raise _invalid("impact_incomplete", "a complete impact naming exactly the new handles")


def _dependencies(
    body: Mapping[str, Any] | None, plan: Plan, batches: list[Any], observations: list[str]
) -> None:
    lineage = plain(body or {})
    if (
        set(lineage) != {"artifact", "seeds", "native_batches", "complete", "observation_ids"}
        or lineage["complete"] is not True
        or lineage["seeds"] != plan.ref.to_json()
        or lineage["native_batches"] != batches
        or lineage["observation_ids"] != observations
    ):
        raise _invalid("lineage_incomplete", "the plan, its native batches and observations")


class NativeRegistrationValidator:
    """The installed subtype validator of native handle registration (module docstring)."""

    __slots__ = ("identity",)

    def __init__(self, validator: VersionRef) -> None:
        self.identity = ValidatorIdentity(
            validator, frozenset({PLAN_KIND}), frozenset({OPERATION}), REQUIRED_ACTS
        )

    def validate(self, conn: Any, change: PendingChange) -> ValidatedChange:
        slot = _ACTIVE.get()
        proposal = change.proposal
        if slot is None or slot.fingerprint != proposal.fingerprint:
            raise CommitRefusal(
                "native_registration_owner_required", "unavailable",
                "native handles register only through the native owner's registration",
            )  # fmt: skip
        effect = plain(proposal.effect())
        if effect["activation_refs"] != []:
            raise _invalid("activation_not_applicable", "native registration needs no activation")
        manifest = change.references["proposed_content_manifest"]
        plan = decode_plan(manifest.body, manifest.ref)
        batches = effect["native_batches"]
        batch_ids = [b["id"] for b in batches]
        if len(set(batch_ids)) != len(batch_ids) or set(batch_ids) != {
            b.batch_id for s in plan.seeds for b in s.batches
        }:
            raise _invalid("native_batches", "the effect cites exactly the seeds' batches")
        owning = set(proposal.owning_scopes)
        readable = owning | set(proposal.read_scopes)
        items = tuple(self._seed(conn, change, seed, owning, readable) for seed in plan.seeds)
        _impact(
            change.references["impact_manifest"].body,
            [i.seed.handle_id for i in items if i.mode == "new"],
        )
        _dependencies(
            change.references["lineage_manifest"].body,
            plan,
            batches,
            [o for s in plan.seeds for o in s.observations],
        )
        allocations = sorted(
            (Allocation(allocation_key(CATEGORY, i.seed.handle_id), i.scope_id) for i in items),
            key=lambda a: a.effect_key.encode("utf-8"),
        )
        heads = tuple(
            HeadChange(h.scope_id, h.kind, h.object_id, f"native-registration-{plan.ref.version}")
            for h in change.heads
            if h.scope_id in owning and h.kind == HEAD_KIND and h.object_id == h.scope_id
        )
        slot.plan = RegistrationPlan(proposal.fingerprint, plan, items)
        return ValidatedChange(tuple(allocations), heads)

    def _seed(
        self,
        conn: Any,
        change: PendingChange,
        seed: Seed,
        owning: set[str],
        readable: set[str],
    ) -> Registered:
        pairs: list[Pairing] = []
        scopes: set[str] = set()
        for observation in seed.observations:
            found = [
                (b, m)
                for b in seed.batches
                if (m := registry.member(conn, b.batch_id, observation, readable)) is not None
            ]
            if len(found) != 1:
                raise CommitRefusal(
                    "native_member_absent", "invalid",
                    f"{seed.handle_id}: {observation} in exactly one cited accepted batch",
                )  # fmt: skip
            batch, member = found[0]
            body, obs = plain(member.batch), plain(member.observation)
            if (
                observation not in (body.get("observation_refs") or [])
                or body.get("resource_epoch") != seed.resource_epoch
                or obs.get("resource_ref")
                != {"id": seed.resource_id, "version": seed.resource_version}
                or obs.get("resource_epoch") != seed.resource_epoch
                or obs.get("namespace") != seed.namespace
                or obs.get("native_key_fields") != list(seed.key_fields)
                or obs.get("native_key_values") != list(seed.key_values)
            ):
                raise _invalid("observation_tuple", f"{seed.handle_id}: {observation}")
            scopes.add(member.batch_scope)
            pairs.append(Pairing(observation, batch, str(obs.get("grain") or ""), None))
        if len(scopes) != 1 or not scopes <= owning:
            raise _invalid("handle_scope", f"{seed.handle_id}: one owning scope's batches")
        (scope,) = scopes
        for b in seed.batches:  # a cited batch must hold one of the seed's observations
            if not any(p.batch == b for p in pairs):
                raise _invalid("native_batches", f"{seed.handle_id}: {b.batch_id} unused")
        derive = _binding(change, scope, "derive", seed)
        _binding(change, scope, "store", seed)
        mode, owner, storage = self._registry_state(conn, seed)
        if mode == "legacy":
            pairs = [
                Pairing(p.observation_id, p.batch, p.native_grain,
                        _legacy_adapter(conn, seed, p.observation_id, storage))
                for p in pairs
            ]  # fmt: skip
        elif mode == "new" and registry.storage_held(conn, storage):
            raise CommitRefusal("handle_storage_held", "conflict", seed.handle_id)
        for observation in dict.fromkeys(p.observation_id for p in pairs):
            if registry.observation_holders(conn, observation) - {seed.handle_id}:
                raise CommitRefusal(
                    "observation_registered", "conflict",
                    f"{seed.handle_id}: {observation} is another identity's subject",
                )  # fmt: skip
        for p in pairs:
            ident = attachment_id(seed.handle_id, p.observation_id, p.batch.batch_id)
            if not fits(ident) or not fits(storage):
                raise _invalid("identifier_too_long", seed.handle_id)
            if registry.attached(conn, seed.handle_id, p.observation_id, p.batch.batch_id):
                raise CommitRefusal("attachment_exists", "conflict", seed.handle_id)
            if registry.artifact_held(conn, ATTACHMENT_KIND, ident, "1"):
                raise CommitRefusal("attachment_identity_held", "conflict", seed.handle_id)
        versions = registry.source_type_version(conn, seed.record_kind)
        if not versions:
            raise _invalid("source_type_unregistered", seed.record_kind)
        if len(versions) != 1:
            raise CommitRefusal("source_type_ambiguous", "unavailable", seed.record_kind)
        identity_scope = f"{seed.resource_id}:{seed.resource_epoch}"
        known = registry.source_subject(conn, seed.handle_id)
        if known is not None and known != (seed.record_kind, versions[0], identity_scope):
            raise CommitRefusal("source_subject_differs", "conflict", seed.handle_id)
        handle_body(seed, (scope, 1), "1970-01-01T00:00:00Z", derive)  # refuse before writes
        return Registered(
            seed=seed, scope_id=scope, mode=mode, handle_owner=owner, storage_id=storage,
            pairs=tuple(pairs), binding=encode(derive).decode("utf-8"),
            registered_type=seed.record_kind, type_version=versions[0],
            identity_scope=identity_scope,
        )  # fmt: skip

    @staticmethod
    def _registry_state(conn: Any, seed: Seed) -> tuple[Mode, str, str]:
        by_tuple = registry.occurrence_of_tuple(conn, seed)
        if by_tuple is not None and by_tuple.source_record_id != seed.handle_id:
            raise CommitRefusal("tuple_collision", "conflict", "another identity holds the tuple")
        if by_tuple is None:
            if registry.occurrence_of_id(conn, seed.handle_id) is not None:
                raise CommitRefusal("handle_id_collision", "conflict", "the id holds another tuple")
            return "new", HANDLE_RECORD_TYPE, storage_id(seed.handle_id)
        if by_tuple.continuity != seed.continuity:
            raise CommitRefusal("continuity_differs", "conflict", seed.handle_id)
        if by_tuple.record_type == LEGACY_RECORD_TYPE:
            return "legacy", LEGACY_RECORD_TYPE, by_tuple.storage_id
        if by_tuple.record_type == HANDLE_RECORD_TYPE:
            return "attached", HANDLE_RECORD_TYPE, by_tuple.storage_id
        raise CommitRefusal("tuple_owner_unknown", "unavailable", by_tuple.record_type)
