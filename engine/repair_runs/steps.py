"""What a caller may ask of a run: its request, one step, one action (ADR-301)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Final, Literal

from engine.causal_lineage import TRIGGERS
from engine.codec import CodecError, NativeRef, VersionRef

from .plans import NewPlan
from .records import EVIDENCE_MAX, ID_MAX, Doc, RunView, identifier, reference, refuse, require
from .transitions import INTERRUPTED, STATES

# How a run names its canonical change: the change's own effect key and fingerprint, which are
# known before it is accepted. The artifact ``CanonicalChangeEffect`` is sealed only then.
CHANGE_KIND: Final = "CanonicalChangeReservation"
STATED_MAX: Final = EVIDENCE_MAX - 3  # what a step rests on by its kind is at most three more
NOTE_MAX: Final = 2000  # characters of a next action
# What a current control receipt alone may settle: permission or a body, never what a source or
# our own reading said (D202 scenario R30, "policy-only repair").
CONTROL_CAUSES: Final = frozenset(
    t.cause for t in TRIGGERS.values() if t.origin in ("policy", "body") and t.cause is not None
)


def change_ref(effect_key: str, fingerprint: str) -> VersionRef:
    """The canonical change that a semantic repair goes on with."""
    return reference({"kind": CHANGE_KIND, "id": identifier("effect_key", effect_key),
                      "version": "1", "digest": fingerprint}, "change_malformed")  # fmt: skip


@dataclass(frozen=True, slots=True)
class Request:
    """A new run. ``effect_key`` is the caller's name of this one repair, kept for ever."""

    run_id: str
    effect_key: str
    plan: NewPlan = field(repr=False)
    evidence: Sequence[Doc]
    owner: str
    next_action: str | None = None


@dataclass(frozen=True, slots=True)
class Receipt:
    """The receipt that a control-only or unchanged repair rests on."""

    kind: Literal["control_only", "no_change"]
    ref: VersionRef


@dataclass(frozen=True, slots=True)
class Replan:
    """The next version of the plan, under an effect key of its own."""

    effect_key: str
    plan: NewPlan = field(repr=False)


@dataclass(frozen=True, slots=True)
class Step:
    """One transition of the run at exactly revision ``expected``. ``evidence``: what the caller
    knows of it. What the step rests on by its kind has a member of its own, and stands first in
    the recorded evidence: ``barrier`` (a containment), ``change`` (what a semantic repair names
    when it is ready, and what was accepted), ``receipt`` (a repair without one), ``replacement``
    (the run that takes over from a cancelled one). ``frontier``: a checkpoint of the caller's."""

    run_id: str
    expected: int
    to_state: str
    evidence: Sequence[Doc]
    owner: str
    next_action: str | None = None
    frontier: VersionRef | None = None
    barrier: VersionRef | None = None
    change: VersionRef | None = None
    receipt: Receipt | None = None
    replan: Replan | None = None
    replacement: str | None = None


@dataclass(frozen=True, slots=True)
class ActionUpdate:
    """The state of one declared action, which was ``was`` when the caller read it."""

    run_id: str
    expected: int
    was: str
    action: Doc = field(repr=False)


def note(value: object) -> str | None:
    if value is None:
        return None
    sound = type(value) is str and 1 <= len(value) <= NOTE_MAX and "\0" not in value
    require(sound, "next_action_malformed", "invalid")
    return str(value)


def evidence_of(value: object) -> list[dict[str, Any]]:
    """The evidence that a caller states: at least one exact or native reference."""
    listed = isinstance(value, list | tuple) and 1 <= len(value) <= STATED_MAX
    require(listed, "evidence_missing_or_too_large", "invalid", f"1 to {STATED_MAX}")
    found = []
    for one in value:  # type: ignore[attr-defined]
        try:
            ref = (
                NativeRef.from_json(one)
                if "digest" not in one
                else reference(one, "evidence_malformed")
            )
        except (CodecError, KeyError, TypeError, ValueError):
            raise refuse("evidence_malformed", "invalid", "not a reference") from None
        require(ref.kind != CHANGE_KIND, "evidence_malformed", "invalid", "name the change itself")
        found.append(ref.to_json())
    return found


def require_step(step: Step) -> None:
    """The shape of a step alone, before anything is read."""
    identifier("run_id", step.run_id)
    identifier("owner", step.owner)
    require(type(step.expected) is int and step.expected >= 0, "revision_malformed", "invalid")
    require(step.to_state in STATES, "repair_state_unknown", "invalid", str(step.to_state)[:ID_MAX])
    for ref in (step.frontier, step.barrier, step.change):
        require(ref is None or type(ref) is VersionRef, "reference_malformed", "invalid")
    require(step.change is None or step.change.kind == CHANGE_KIND, "change_malformed", "invalid")
    if step.receipt is not None:
        sound = type(step.receipt) is Receipt and type(step.receipt.ref) is VersionRef
        require(sound and step.receipt.kind in ("control_only", "no_change"), "receipt_malformed",
                "invalid")  # fmt: skip
    require(note(step.next_action) is not None or step.to_state not in INTERRUPTED,
            "next_action_missing", "invalid", step.to_state)  # fmt: skip
    # Each member belongs to the steps it means something for: a caller who names one elsewhere
    # believes that something was judged which was not.
    allowed = {
        "barrier": ("contained", "propagating", "completed"),
        "change": ("ready", "committed", "propagating"),
        "receipt": ("propagating",),
        "replan": ("contained",),
        "replacement": ("cancelled",),
    }
    for member, states in allowed.items():
        misplaced = getattr(step, member) is not None and step.to_state not in states
        require(not misplaced, "step_member_misplaced", "invalid", f"{member}: {step.to_state}")


def transition_id(run_id: str, revision: int) -> str:
    """The one name of a run's transition: a run ID is unique, and so are its revisions."""
    return f"{run_id}/transition/{revision}"


def rested_on(step: Step) -> list[dict[str, Any]]:
    """What a step rests on by its kind, in the order in which it is recorded. A replacement run
    is known only once it is read."""
    receipt = None if step.receipt is None else step.receipt.ref
    plan = None if step.replan is None else reference(step.replan.plan.plan.get("artifact"))
    return [r.to_json() for r in (step.change, receipt, step.barrier, plan) if r is not None]


def is_replay(run: RunView, step: Step, evidence: list[dict[str, Any]], actor_ref: str) -> bool:
    """Whether the last transition of ``run`` is exactly this step, whoever's lease wrote it."""
    last, body, recorded = run.last, run.body, run.last.evidence
    own = rested_on(step)
    if step.replacement is not None:
        taken = str(recorded[0].get("id")).rpartition("/transition/")[0]
        if taken != step.replacement:
            return False
        own = recorded[:1]
    if step.to_state == "completed" and run.receipt is not None:
        own = [dict(run.receipt), *own]  # the writer states it itself
    kind = None if step.receipt is None else step.receipt.kind
    frontier = None if step.frontier is None else step.frontier.to_json()
    return (
        run.revision == step.expected + 1
        and (kind is None or kind == run.decided)
        and (step.replan is None or step.replan.effect_key == run.effect_key)
        and recorded == [*own, *evidence]
        and (last.to_state, last.body["actor_ref"]) == (step.to_state, actor_ref)
        and (body["owner"], body["next_action"], body["frontier_ref"])
        == (step.owner, step.next_action, frontier)
    )


__all__ = [
    "CHANGE_KIND",
    "CONTROL_CAUSES",
    "ActionUpdate",
    "Receipt",
    "Replan",
    "Request",
    "Step",
    "change_ref",
    "evidence_of",
    "is_replay",
    "note",
    "require_step",
    "rested_on",
    "transition_id",
]
