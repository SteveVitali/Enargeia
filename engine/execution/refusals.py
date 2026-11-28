"""The one error of durable execution: a typed refusal with a stable reason code."""

from __future__ import annotations


class ExecutionRefusal(Exception):
    """A durable-execution operation refused before any state change.

    ``code`` is a stable machine reason (for example ``control_unavailable``, ``stale_fence``,
    ``budget_exhausted``, ``effect_conflict``); ``detail`` is for people. A refused transaction
    changes nothing: the caller's transaction is rolled back to before the operation.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
