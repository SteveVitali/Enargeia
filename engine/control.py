"""The current-control witness interface: is the authoritative control state available now?

Every release and notice check (``engine.security``) and every source-use evaluation and gate
(the use-policy evaluator) asks a ``CurrentControl`` witness before it allows anything. The
controller (``engine.current_control``) implements the real witness: its ``ReleaseGate`` answers
from the caller's locked transaction and fresh direct reads of the independent witness. Until a
deployment connects that service, ``CONTROL_UNAVAILABLE`` is the only shipped witness and it
denies every tenant at every time, so every check fails closed with ``unavailable``.

``is_available`` is the one way a consumer asks: only the exact answer ``True`` counts, and an
exception, a timeout or any other value (a truthy string, ``1``, ``None``) is unavailable.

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


def is_available(control: CurrentControl, tenant_id: str, now: datetime) -> bool:
    """Whether ``control`` answers exactly ``True`` for ``tenant_id`` at ``now``; fail closed."""
    try:
        answer = control.available(tenant_id, now)
    except Exception:
        return False
    return answer is True


__all__ = ["CONTROL_UNAVAILABLE", "CurrentControl", "is_available"]
