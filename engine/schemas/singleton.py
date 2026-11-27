"""The package's one locked-singleton helper: a value built exactly once, on first use.

``functools.cache`` is not single-execution under concurrency (two threads arriving together
both run the build), so each lazily built object of this package (the registry and the
validator) is a ``BuiltOnce``: the first ``get()`` runs the build under a lock and every later
call returns that same object, also when many threads arrive at once (ADR-026).

``reset_for_tests`` is the one documented test seam: it forgets the built value (the next
``get()`` builds again), or puts back an object built earlier so that session fixtures holding
it stay valid. Production code never calls it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable


class BuiltOnce[T]:
    """``build()`` run exactly once, on the first ``get()``, under a lock."""

    __slots__ = ("_build", "_lock", "_value")

    def __init__(self, build: Callable[[], T]) -> None:
        self._build = build
        self._lock = threading.Lock()
        self._value: T | None = None

    def get(self) -> T:
        """The built value; the first call builds it (concurrent first calls build it once)."""
        value = self._value
        if value is None:
            with self._lock:
                value = self._value
                if value is None:
                    value = self._build()
                    self._value = value
        return value

    def reset_for_tests(self, restore: T | None = None) -> None:
        """Tests only: forget the built value, or put back ``restore`` (an earlier build)."""
        with self._lock:
            self._value = restore
