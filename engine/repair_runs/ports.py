"""What the repair writer asks of other owners, and what an answer is (ADR-303, ADR-304).

Each port may be unconnected (``None``). An owner that is not connected, raises, answers nothing or
answers another type has said nothing: the step that needs the answer is refused and the duty stays
open. This package makes no receipt, barrier or proof itself. A deadlock or a serialization failure
that an owner raises stays itself, so that the caller sends the step again.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef

from .containment import Installed
from .records import RETRIED, Connection, Doc, refuse


@dataclass(frozen=True, slots=True)
class CurrentBarrier:
    """A barrier that stands now and withholds the whole of what the containment holds."""

    ref: VersionRef


@dataclass(frozen=True, slots=True)
class ControlReceipt:
    """What current control did for one repair: ``ref`` is the exact receipt, of the repair with
    this effect key, under the barrier ``barrier``. Answered only while it is current."""

    ref: VersionRef
    effect_key: str
    barrier: VersionRef


@dataclass(frozen=True, slots=True)
class ComparisonReceipt:
    """An actual comparison of the whole output of one repair's plan with what stands: ``equal``
    when nothing differs."""

    ref: VersionRef
    effect_key: str
    plan: VersionRef
    equal: bool


@dataclass(frozen=True, slots=True)
class LayerAnswer:
    """What the owner of a layer says of one action now. ``by``: a controlled disposition, or an
    actual notice to or repair with whoever holds an external copy."""

    state: str
    by: Literal["disposition", "notice", "repair"] = "disposition"


class Barriers(Protocol):
    def current(
        self, conn: Connection, tenant_id: str, scope_id: str, ref: VersionRef, held: Installed
    ) -> CurrentBarrier | None: ...


class Impacts(Protocol):
    def complete(self, conn: Connection, tenant_id: str, plan: Doc, held: Installed) -> bool | None:
        """Whether the plan's impact is complete at its base by the owner's own reading, with
        everything it reaches held. The plan's ``impact_complete`` is no answer."""
        ...


class ControlReceipts(Protocol):
    def control_receipt(
        self, conn: Connection, tenant_id: str, scope_id: str, ref: VersionRef
    ) -> ControlReceipt | None: ...


class Comparisons(Protocol):
    def comparison(
        self, conn: Connection, tenant_id: str, scope_id: str, ref: VersionRef
    ) -> ComparisonReceipt | None: ...


class LayerOwner(Protocol):
    def answer(
        self, conn: Connection, tenant_id: str, action: Doc, barrier: VersionRef | None
    ) -> LayerAnswer | None:
        """What stands for ``action`` now, by the evidence it names."""
        ...


@dataclass(frozen=True, slots=True)
class Owners:
    """The connected owners. The shipped runtime constructs none."""

    barriers: Barriers | None = None
    impacts: Impacts | None = None
    control: ControlReceipts | None = None
    comparisons: Comparisons | None = None
    layers: LayerOwner | None = None


def answered[T](ask: Callable[[], Any] | None, kind: type[T], code: str) -> T:
    """The owner's answer, exactly a ``kind``; anything else is no answer."""
    if ask is None:
        raise refuse(code, "unavailable", "its owner is not connected")
    try:
        found = ask()
    except RETRIED:
        raise
    except CommitRefusal as refusal:
        raise refuse(code, "unavailable", f"its owner refused: {refusal.code}") from None
    except Exception:
        raise refuse(code, "unavailable", "its owner did not answer") from None
    if type(found) is not kind:
        raise refuse(code, "unavailable", "its owner knows of none")
    return found


__all__ = [
    "Barriers",
    "ComparisonReceipt",
    "Comparisons",
    "ControlReceipt",
    "ControlReceipts",
    "CurrentBarrier",
    "Impacts",
    "LayerAnswer",
    "LayerOwner",
    "Owners",
    "answered",
]
