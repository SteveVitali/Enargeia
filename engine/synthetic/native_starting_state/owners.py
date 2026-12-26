"""The starting-state bodies judged by their existing native-admission owners.

* Native handles and subject bindings (``engine.native_handles``): the handles' seeds (each handle
  minus the members the registration adds at its commit) are decoded as one closed
  ``NativeHandlePlan`` by the owner's decoder (exact seed members, key arity, one identity per
  observation and per native tuple); each handle is the owner's ``handle_body`` of its seed at its
  recorded commit, creation time and policy binding, and each binding is the owner's
  ``subject_binding`` of the handle's observation, with the observation's grain and the handle's
  record kind. Both must be the journey's body exactly (JSON value and types; the owner's member
  order is its own).
  Each handle's recorded derive binding must name the handle's resource by the registration's own
  rule (``use_binding``: ``use_binding_scope``, ADR-210 §3).
* The parent packet (``engine.semantic_intake``): the intake owner's closed ``decode_packet`` must
  accept it unchanged, and its kind must be ``native_batch_ready``. Then the intake owner's static
  consumption rules run on it (``intake_problems``, ADR-210 §1): ``packet_refusal``, and
  ``admission`` and ``batch_binding`` over seams that answer only with owned members (the
  accepted batch and its observations as the stored batch; the admission's review at the batch's
  policy epoch, agreeing on the act and purpose the state does not record). A rule that would read
  a body the state does not own (the review's candidates, the batch's store binding) ends the
  run: every rule before it held. Each refusal is a problem; the journey's own are pinned
  (``SOURCE_CONFLICTS``, D-DATA00J2-3).

These are the owners' own rules only: nothing is registered, written, admitted or evaluated, and
no current gate, policy or control is consulted.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any, Final, cast

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef, escape, typed_problems
from engine.native_handles import (
    PLAN_KIND,
    SEED_MEMBERS,
    decode_plan,
    handle_body,
    subject_binding,
    use_binding,
)
from engine.semantic_intake import (
    ACT_OF,
    NATIVE_BATCH_READY,
    IntakeRefusal,
    SemanticIntake,
    decode_packet,
)
from engine.synthetic import REALM

from .assignments import PACKET_KIND
from .problems import StartingStateProblem

# The reference the starting state's handle plan is decoded under (a fixture-local identity).
PLAN_REF: Final = VersionRef(PLAN_KIND, "D203-native-starting-state", "1", "0" * 64)


def _problem(pointer: str, detail: str) -> StartingStateProblem:
    return StartingStateProblem("owner:native_handles", pointer, detail)


def native_handle_problems(
    handles: Sequence[Any], bindings: Sequence[Any], observations: Sequence[Any]
) -> list[StartingStateProblem]:
    """Every disagreement between the journey's handles and bindings and their owner's rules."""
    if not all(isinstance(h, Mapping) for h in handles):
        return [_problem("/native_handles", "a handle is not an object")]
    seeds = [{name: h[name] for name in SEED_MEMBERS if name in h} for h in handles]
    try:
        plan = decode_plan({"artifact": PLAN_REF.to_json(), "seeds": seeds}, PLAN_REF)
    except CommitRefusal as refusal:
        return [_problem("/native_handles", f"the owner refuses the plan: {refusal.code}")]
    by_id = {o.get("id"): o for o in observations if isinstance(o, Mapping)}
    bound = {
        b.get("source_subject", {}).get("id"): b
        for b in bindings
        if isinstance(b, Mapping) and isinstance(b.get("source_subject"), Mapping)
    }
    problems: list[StartingStateProblem] = []
    for index, (seed, handle) in enumerate(zip(plan.seeds, handles, strict=True)):
        here = f"/native_handles/{index}"
        commit = handle.get("created_commit")
        if not isinstance(commit, Mapping):
            problems.append(_problem(here, "no created_commit"))
            continue
        try:
            built = handle_body(
                seed,
                (commit.get("scope_id"), commit.get("sequence")),  # type: ignore[arg-type]
                handle.get("created_at"),
                handle.get("policy_binding", {}),
            )
        except CommitRefusal as refusal:
            problems.append(_problem(here, f"the owner refuses the handle: {refusal.code}"))
            continue
        problems += [_problem(here, p) for p in _value_differences(built, handle)]
        try:
            use_binding(
                [handle.get("policy_binding", {})], str(commit.get("scope_id")), "derive", seed
            )
        except CommitRefusal as refusal:
            problems.append(
                _problem(f"{here}/policy_binding", f"the owner refuses: {refusal.code}")
            )
        observation = by_id.get(seed.observations[0] if seed.observations else None)
        binding = bound.get(seed.handle_id)
        grain = observation.get("grain") if observation is not None else None
        if observation is None or binding is None or type(grain) is not str:
            problems.append(_problem(here, "no observation, grain or binding of this handle"))
            continue
        try:
            owned = subject_binding(str(observation.get("id")), seed, grain, seed.record_kind)
        except CommitRefusal as refusal:
            problems.append(_problem(here, f"the owner refuses the binding: {refusal.code}"))
            continue
        if owned is None:
            problems.append(_problem(here, "the owner makes no binding for this handle"))
            continue
        where = f"/bindings/{next(i for i, b in enumerate(bindings) if b is binding)}"
        problems += [_problem(where, p) for p in typed_problems(owned, binding)]
    return problems


def _value_differences(owned: Mapping[str, Any], journey: Mapping[str, Any]) -> list[str]:
    """JSON value differences (types, arrays and nulls strict): the owner builds its body in its
    own member order at every level, so object members are compared as sets; the journey's own
    member order is held by the exact selection."""
    return typed_problems(owned, journey, unordered=frozenset(_object_pointers(owned, "")))


def _object_pointers(value: Any, pointer: str) -> Iterator[str]:
    if isinstance(value, Mapping):
        yield pointer
        for name, item in value.items():
            yield from _object_pointers(item, f"{pointer}/{escape(str(name))}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _object_pointers(item, f"{pointer}/{index}")


def packet_problems(packet: Any) -> list[StartingStateProblem]:
    """The intake owner's closed decoder accepts the packet, as a native batch ready."""
    try:
        decoded = decode_packet(packet)
    except IntakeRefusal as refusal:
        return [StartingStateProblem("owner:semantic_packet", "/parent_packet", refusal.code)]
    if decoded.get("kind") != PACKET_KIND:
        return [
            StartingStateProblem(
                "owner:semantic_packet", "/parent_packet/kind", f"not {PACKET_KIND}"
            )
        ]
    return []


# The fixture-local tenant the intake owner's static rules are asked under.
INTAKE_TENANT: Final = "D203-native-starting-state"
_INTAKE = "owner:semantic_intake"
RECEIPT_CONFLICT: Final = "accepted, but the intake owner rejects the packet"


class _Unowned(Exception):
    """The intake owner reached a rule that reads a body the starting state does not own."""


class _Evaluation:
    def __init__(self, epoch: object) -> None:
        self.epoch = epoch


class _Review:
    """The use review the packet's admission names, as far as owned members state it."""

    def __init__(self, packet: Mapping[str, Any], epoch: object) -> None:
        self.tenant_id = INTAKE_TENANT
        self.scope = {
            "act": ACT_OF.get(str(packet.get("kind"))),
            "purpose": packet.get("allowed_evidence_purpose"),
        }
        self.evaluation = _Evaluation(epoch)

    @property
    def candidates(self) -> Any:
        raise _Unowned("the review's candidates")


class _Desk:
    def __init__(self, review: _Review) -> None:
        self._review = review

    def review(self, realm: str, review_id: str) -> _Review:
        return self._review


class _StoredBatch(Mapping[str, Any]):
    """Native acceptance's stored batch inspection, answered with the owned batch and its
    observations; its store binding is not owned."""

    def __init__(self, batch: Any, observations: Any) -> None:
        self._items = {"batch": batch, "observations": observations}

    def __getitem__(self, key: str) -> Any:
        if key == "store_binding":
            raise _Unowned("the batch's store binding")
        return self._items[key]

    def __iter__(self) -> Iterator[str]:
        return iter((*self._items, "store_binding"))

    def __len__(self) -> int:
        return len(self._items) + 1


class _Batches:
    def __init__(self, batch: Any, observations: Any) -> None:
        self._stored = _StoredBatch(batch, observations)

    def inspect(self, tenant_id: str, batch_id: str) -> _StoredBatch:
        return self._stored


def intake_problems(
    packet: Mapping[str, Any],
    receipt: Mapping[str, Any],
    batch: Mapping[str, Any],
    observations: Sequence[Any],
) -> list[StartingStateProblem]:
    """Every refusal of the intake owner's static consumption rules (module doc), and the
    receipt's ``accepted`` status when the owner refuses the packet."""
    problems: list[StartingStateProblem] = []
    refusal = SemanticIntake.packet_refusal(packet)
    if refusal is not None:
        problems.append(StartingStateProblem(_INTAKE, "/parent_packet", refusal))
    intake = SemanticIntake(
        cast(Any, _Desk(_Review(packet, batch["policy_epoch"]))),
        cast(Any, None),
        cast(Any, _Batches(batch, observations)),
    )
    try:
        _, reason = intake.admission(REALM, INTAKE_TENANT, packet)
    except _Unowned:
        reason = "permit"
    if reason != "permit":
        problems.append(StartingStateProblem(_INTAKE, "/parent_packet/admission", reason))
    if packet["kind"] == NATIVE_BATCH_READY:
        try:
            status, reason = intake.batch_binding(REALM, INTAKE_TENANT, packet)
        except _Unowned:
            status = "accepted"
        if status != "accepted":
            problems.append(StartingStateProblem(_INTAKE, "/parent_packet/accepted_batch", reason))
    if problems and receipt["status"] == "accepted":
        problems.append(
            StartingStateProblem(_INTAKE, "/consumer_receipt_boundary/status", RECEIPT_CONFLICT)
        )
    return problems
