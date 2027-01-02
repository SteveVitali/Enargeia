"""The port to wherever the bytes are (ADR-337, ADR-340 §6). No object store is connected, and this
package has none: a store is handed to it by its installer. The tests have one in memory.

A location is an opaque random name, minted in a recorded plan before anything is written there. So
bytes that no database row accounts for cannot exist, unless somebody else put them there.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Final, Protocol

from engine.canonical_commits import CommitRefusal
from engine.semantic_acceptance import storable_id

_clock: Final = time.monotonic


class LocationTaken(Exception):
    """There is something at the location already. A store never replaces it."""


@dataclass(frozen=True, slots=True)
class StoredBytes:
    """``version``: the store's own name for exactly these bytes at the location, if it has one."""

    data: bytes = field(repr=False)
    version: str | None = None


class SegmentStore(Protocol):
    """Any exception but ``LocationTaken`` means that nobody knows what happened. ``seconds``: how
    long the caller can wait. A store ends each call within that time, by an exception if it has no
    answer; nobody here can end a call that does not."""

    @property
    def store_id(self) -> str: ...

    def put(self, location: str, data: bytes, seconds: float) -> None:
        """Keep ``data`` durably at ``location``, where nothing is yet, or raise
        ``LocationTaken``."""
        ...

    def get(
        self, location: str, version: str | None, most: int, seconds: float
    ) -> StoredBytes | None:
        """At most the first ``most`` octets of what is at ``location``: of ``version``, or of the
        only one. ``None``: nothing is there."""
        ...


@dataclass(slots=True)
class Traffic:
    """What was asked of a store, also by calls that failed: so whoever pays for the work can count
    it, and can do so after a refusal."""

    puts: int = 0
    gets: int = 0
    octets_sent: int = 0
    octets_received: int = 0


@dataclass(slots=True)
class StoreCalls:
    """The calls that one piece of work makes, all of them within ``seconds`` from now."""

    store: SegmentStore
    seconds: float
    traffic: Traffic = field(default_factory=Traffic)
    _ends: float = field(init=False)

    def __post_init__(self) -> None:
        self._ends = _clock() + self.seconds

    def _left(self) -> float:
        left = self._ends - _clock()
        if left <= 0:
            raise _unavailable("no time is left")
        return left

    def put(self, location: str, data: bytes) -> None:
        """Raises ``LocationTaken``. Whether a write that failed did something is found out by the
        next one."""
        left = self._left()
        self.traffic.puts += 1
        self.traffic.octets_sent += len(data)
        try:
            self.store.put(location, data, left)
        except LocationTaken:
            raise
        except Exception:
            raise _unavailable("a write without an answer") from None
        self._left()

    def get(self, location: str, version: str | None, most: int) -> StoredBytes:
        """What the store has, one octet more than ``most`` at the most, so that whoever compares it
        notices. An answer of another type, or of another version than the one that was asked for,
        is none."""
        left = self._left()
        self.traffic.gets += 1
        try:
            found = self.store.get(location, version, most + 1, left)
        except Exception:
            raise _unavailable("a read without an answer") from None
        if found is None:
            raise CommitRefusal("segment_bytes_missing", "unavailable")
        if type(found) is not StoredBytes or type(found.data) is not bytes:
            raise _unavailable("no bytes")
        self.traffic.octets_received += len(found.data)
        if found.version is not None and not storable_id(found.version):
            raise _unavailable("no name of a version")
        if version is not None and found.version != version:
            raise _unavailable("another version")
        self._left()
        return found


def _unavailable(why: str) -> CommitRefusal:
    return CommitRefusal("segment_store_unavailable", "unavailable", why)


__all__ = ["LocationTaken", "SegmentStore", "StoreCalls", "StoredBytes", "Traffic"]
