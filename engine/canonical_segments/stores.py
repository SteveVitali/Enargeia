"""The port to wherever the bytes are (ADR-337). No object store is connected, and this package has
none: a store is handed to it by its installer. The tests have one in memory.

A location is an opaque random name, minted in a recorded plan before anything is written there. So
bytes that no database row accounts for cannot exist, unless somebody else put them there.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from engine.canonical_commits import CommitRefusal


class LocationTaken(Exception):
    """There is something at the location already. A store never replaces it."""


@dataclass(frozen=True, slots=True)
class StoredBytes:
    """``version``: the store's own name for exactly these bytes at the location, if it has one."""

    data: bytes = field(repr=False)
    version: str | None = None


class SegmentStore(Protocol):
    """Any exception but ``LocationTaken`` means that nobody knows what happened."""

    @property
    def store_id(self) -> str: ...

    def put(self, location: str, data: bytes) -> None:
        """Keep ``data`` durably at ``location``, where nothing is yet, or raise
        ``LocationTaken``."""
        ...

    def get(self, location: str, version: str | None, most: int) -> StoredBytes | None:
        """At most the first ``most`` octets of what is at ``location``: of ``version``, or of the
        only one. ``None``: nothing is there."""
        ...


def fetch(store: SegmentStore, location: str, version: str | None, most: int) -> StoredBytes:
    """What the store has, one octet more than ``most`` at the most, so that whoever compares it
    notices. An answer of another type is none."""
    try:
        found = store.get(location, version, most + 1)
    except Exception:
        raise CommitRefusal("segment_store_unavailable", "unavailable") from None
    if found is None:
        raise CommitRefusal("segment_bytes_missing", "unavailable")
    if type(found) is not StoredBytes or type(found.data) is not bytes:
        raise CommitRefusal("segment_store_unavailable", "unavailable", "no bytes")
    return found


__all__ = ["LocationTaken", "SegmentStore", "StoredBytes", "fetch"]
