"""The starting-state bodies judged by their existing native-admission owners.

* Native handles and subject bindings (``engine.native_handles``): the handles' seeds (each handle
  minus the members the registration adds at its commit) are decoded as one closed
  ``NativeHandlePlan`` by the owner's decoder (exact seed members, key arity, one identity per
  observation and per native tuple); each handle is the owner's ``handle_body`` of its seed at its
  recorded commit, creation time and policy binding, and each binding is the owner's
  ``subject_binding`` of the handle's observation, with the observation's grain and the handle's
  record kind. Both must be the journey's body exactly (JSON value and types; the owner's member
  order is its own).
* The parent packet (``engine.semantic_intake``): the intake owner's closed ``decode_packet`` must
  accept it unchanged, and its kind must be ``native_batch_ready``.

These are the owners' pure document rules only: nothing is registered, written, admitted or
evaluated, and no current gate, policy or control is consulted.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef, escape, typed_problems
from engine.native_handles import (
    PLAN_KIND,
    SEED_MEMBERS,
    decode_plan,
    handle_body,
    subject_binding,
)
from engine.semantic_intake import IntakeRefusal, decode_packet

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
        where = f"/bindings/{list(bindings).index(binding)}"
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
    """The intake owner's closed decoder accepts the packet unchanged, as a native batch ready."""
    try:
        decoded = decode_packet(packet)
    except IntakeRefusal as refusal:
        return [StartingStateProblem("owner:semantic_packet", "/parent_packet", refusal.code)]
    problems = [
        StartingStateProblem("owner:semantic_packet", "/parent_packet", p)
        for p in typed_problems(decoded, packet)
    ]
    if decoded.get("kind") != PACKET_KIND:
        problems.append(
            StartingStateProblem(
                "owner:semantic_packet", "/parent_packet/kind", f"not {PACKET_KIND}"
            )
        )
    return problems
