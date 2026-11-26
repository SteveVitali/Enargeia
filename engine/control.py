"""The current-control witness interface: is the authoritative control state available now?

Every release and notice check (``engine.security``) and every source-use evaluation and gate
(the use-policy evaluator) asks a ``CurrentControl`` witness before it allows anything. The
independent current-control service will provide the real witness; until it is connected,
``CONTROL_UNAVAILABLE`` is the only witness and it denies every tenant at every time, so every
check fails closed with ``unavailable``.

This module depends on no engine package and on no framework, so every layer may use it.
``CONTROL_UNAVAILABLE`` is one object: callers and tests compare it by identity.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final, Protocol


class CurrentControl(Protocol):
    """The current-control witness: is the authoritative control state available now?"""

    def available(self, tenant_id: str, now: datetime) -> bool: ...


@dataclass(frozen=True, slots=True)
class _Unavailable:
    def available(self, tenant_id: str, now: datetime) -> bool:
        return False


CONTROL_UNAVAILABLE: Final[CurrentControl] = _Unavailable()

__all__ = ["CONTROL_UNAVAILABLE", "CurrentControl"]
