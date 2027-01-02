"""Whether the ``derive`` use of a run is current: the one statement of it, for the kernel before it
runs or serves an effect and for a reader of what was kept (ADR-271 §3, ADR-281 §1).

``require_use`` judges what the binding itself says at one stored policy epoch, ``require_permit``
what its owner says now in one scope of the base. The one use states one epoch, so it is current
only while every scope of the base, owned or read, is at that epoch (D-SEM04E-6 (1)): the caller
asks both for each scope.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import UseGate
from engine.semantic_rules import plain

from .documents import instant
from .records import Doc, NormalizationRefusal, asked, require

DERIVE: Final = "derive"
CURRENT_USE: Final = "/execution_request/current_policy_binding"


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
