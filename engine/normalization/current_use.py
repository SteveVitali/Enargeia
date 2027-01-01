"""Whether the ``derive`` use of a run is current: the one statement of it, for the kernel before it
runs or serves an effect and for a reader of what was kept (ADR-271 §3, ADR-281 §1).

``require_use`` judges what the binding itself says at one stored policy epoch, ``require_permit``
what its owner says now in one scope of the base. The one use states one epoch, so it is current
only while every scope of the base, owned or read, is at that epoch (D-SEM04E-6 (1)): the caller
asks both for each scope.

``UsesNow`` asks both for a reader, who gets a verdict and never a refusal: whatever an owner of
the answer does, a use stands, does not stand or nobody can say. The readers of kept runs and of
accepted assertions (``engine.reconciliation``) share it (ADR-289 §2).

It also asks whether an open repair holds what the reader is about to tell (``ReleaseHolds``;
ADR-302): the use of something may stand while the thing itself waits for its correction. Held is
told like a use that does not stand, and nobody is told which of the two it is. Of what the causal
graph never reads, as the manifest of a change, a repair can only say whether it names it
(``HeldNow.names``, ADR-310 §2).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Protocol

from engine.canonical_commits import UseGate
from engine.evaluation_design import instant_of
from engine.semantic_eligibility import ObservedControl, StoredControls
from engine.semantic_rules import plain

from .documents import instant
from .records import RETRYABLE, Connection, Doc, NormalizationRefusal, asked, document, require

DERIVE: Final = "derive"
CURRENT_USE: Final = "/execution_request/current_policy_binding"
_UNKNOWN: Final = "current_use_unknown"
# The ``derive`` uses of the change of scope ``$scope``, in the body of its proposal.
CHANGE_USES: Final = (
    b"$.attempt.participants[*] ? (@.scope_id == $scope).current_policy_bindings[*]"
    b' ? (@.gate_act == "derive")'
)
Verdict = bool | None  # ``None``: nobody can say
Named = tuple[str, str, str]  # kind, ID and version of what a reader would tell


class HeldNow(Protocol):
    def blocks(self, node: Named, domain: str | None = None) -> bool: ...

    def names(self, node: Named, scope_id: str) -> bool:
        """Whether an open repair says of ``node`` itself that it is held, holds the whole of its
        scope, or holds everything. Unlike ``blocks``: what no repair ever heard of is not named."""
        ...


class ReleaseHolds(Protocol):
    """The owner of open repairs (``engine.repair_runs``)."""

    def held(self, conn: Connection, tenant_id: str) -> HeldNow | None:
        """What the tenant's open repairs hold at the caller's snapshot; ``None``: not known."""
        ...


def require_use(binding: Doc, epoch: int, inferred: Any, moment: Any) -> None:
    """An extraction or acceptance permit is another act's and never stands in for this one."""
    evaluation = binding["f1_evaluation"]
    scope = evaluation["request_scope"]
    require(binding["gate_act"] == scope["act"] == DERIVE, "forbidden", "use_act_mismatch",
            CURRENT_USE)  # fmt: skip
    require(evaluation["result"] == "permit", "forbidden", "use_denied", CURRENT_USE)
    require(binding["current_policy_epoch_at_gate"] == evaluation["policy_epoch"] == epoch,
            "stale", "policy_epoch_changed", CURRENT_USE)  # fmt: skip
    # what the use lets out: the gate's owner calls no permit without a projection executable
    require(evaluation["allowed_projection_ref"] is not None, "forbidden",
            "use_without_projection", CURRENT_USE)  # fmt: skip
    starts = [instant(t, CURRENT_USE) for t in (evaluation["evaluated_at"], scope["valid_from"])]
    require(all(t <= inferred for t in starts) and not has_ended(binding, moment), "stale",
            "use_expired", CURRENT_USE)  # fmt: skip


def has_ended(binding: Doc, moment: Any) -> bool:
    """Whether the use's own end has come: it is never current again, whatever its owner says."""
    evaluation = binding["f1_evaluation"]
    ends = (evaluation["valid_until"], evaluation["request_scope"]["valid_until"])
    return any(moment >= instant(t, CURRENT_USE) for t in ends if t is not None)


def require_permit(
    gate: UseGate | None, binding: Doc, scope_id: str, tenant_id: str, now: datetime
) -> None:
    if gate is None:
        raise NormalizationRefusal("unavailable", "current_use_unknown", CURRENT_USE)
    allowed = asked(
        lambda: gate.judge(plain(binding), scope_id, tenant_id, now), "current_use_unknown",
        CURRENT_USE,
    )  # fmt: skip
    require(type(allowed) is bool, "unavailable", "current_use_unknown", CURRENT_USE)
    require(allowed is True, "forbidden", "use_denied", CURRENT_USE)


@dataclass(frozen=True, slots=True)
class UsesNow:
    """One pass of a reader's questions about uses, at one clock. ``witnessed``: a scope's current
    witness is asked too, not only its stored row. Passes that share ``scopes`` share what each
    scope was first observed as; what is held is read again in every pass. Without ``holds`` nobody
    can say whether a repair is open, so nothing stands."""

    gate: UseGate | None
    controls: StoredControls
    holds: ReleaseHolds | None
    conn: Connection
    tenant_id: str
    now: datetime
    witnessed: bool
    scopes: dict[str, ObservedControl | None] = field(default_factory=dict)
    _held: list[HeldNow | None] = field(default_factory=list, init=False)  # once read, its answer

    def stands(self, use: Any, scope_ids: Sequence[str], node: Named) -> Verdict:
        """Whether ``node`` may be told: no open repair holds it, and the ``derive`` use is
        current in each of ``scope_ids``. A deadlock or a serialization failure stays itself."""
        return self.all_stand(use, scope_ids, (node,))

    def all_stand(self, use: Any, scope_ids: Sequence[str], nodes: Sequence[Named]) -> Verdict:
        """``stands`` of every one of ``nodes``, accepted under the one ``use``: that is judged
        once, and each of them is asked of the open repairs. Of nothing nobody can say it."""

        def asked() -> Verdict:
            binding = document(lambda: use, _UNKNOWN, "/")
            verdicts = [self._in_scope(binding, scope) for scope in scope_ids]
            if not verdicts or not nodes:
                return None
            return every([*verdicts, *map(self._free, nodes)])

        return self._said(asked)

    def current(self, use: Any, scope_id: str) -> Verdict:
        """Whether the ``derive`` use is current in the scope, whatever it let out."""
        return self._said(lambda: self._in_scope(document(lambda: use, _UNKNOWN, "/"), scope_id))

    def free(self, node: Named) -> Verdict:
        """Whether no open repair holds ``node``."""
        return self._said(lambda: self._free(node))

    def unnamed(self, node: Named, scope_id: str) -> Verdict:
        """Whether no open repair names ``node`` of the scope (``HeldNow.names``)."""

        def asked() -> Verdict:
            held = self._repairs()
            return _not(None if held is None else held.names(node, scope_id))

        return self._said(asked)

    def _said(self, ask: Callable[[], Verdict]) -> Verdict:
        try:
            return ask()
        except RETRYABLE:
            raise
        except Exception:  # whatever an owner raises, it did not say yes
            return None

    def _repairs(self) -> HeldNow | None:
        if not self._held:
            self._held.append(None)
            if self.holds is not None:
                self._held[0] = self.holds.held(self.conn, self.tenant_id)
        return self._held[0]

    def _free(self, node: Named) -> Verdict:
        held = self._repairs()
        return _not(None if held is None else held.blocks(node))

    def _in_scope(self, binding: Doc, scope_id: str) -> Verdict:
        control = self.control(scope_id)
        if control is not None and control.barrier_installed:
            return False
        own = binding["f1_evaluation"]["policy_epoch"]
        moment = instant_of(self.now)
        try:
            # a use that ended or is refused does not stand, whether or not its scope can be read
            require_use(binding, own if control is None else control.policy_epoch, moment, moment)
            require_permit(self.gate, binding, scope_id, self.tenant_id, self.now)
        except NormalizationRefusal as refusal:
            return False if refusal.kind in ("forbidden", "stale") else None
        return True if control is not None and control.available else None

    def control(self, scope_id: str) -> ObservedControl | None:
        """The scope as it was first observed; ``None``: nobody could say."""
        if scope_id not in self.scopes:
            try:
                if self.witnessed:
                    seen = self.controls.observed(self.conn, self.tenant_id, scope_id, self.now)
                else:
                    seen = self.controls.stored(self.conn, scope_id)
            except RETRYABLE:
                raise
            except Exception:
                seen = None
            self.scopes[scope_id] = seen if type(seen) is ObservedControl else None
        return self.scopes[scope_id]


def last_pass(uses: Callable[[], UsesNow], scope_ids: Iterable[str]) -> UsesNow:
    """The pass that judges last: every scope is observed first, each once and in the one ascending
    order in which all owners take the scopes' rows, and the last clock is read after that. The
    passes that ``uses`` gives share their ``scopes``."""
    for scope_id in sorted(set(scope_ids)):
        uses().control(scope_id)
    return uses()


def _not(said: Any) -> Verdict:
    return not said if type(said) is bool else None


def every(verdicts: Sequence[Verdict]) -> Verdict:
    """Whether each holds; none at all says nothing."""
    if any(verdict is False for verdict in verdicts):
        return False
    return True if verdicts and all(verdict is True for verdict in verdicts) else None
