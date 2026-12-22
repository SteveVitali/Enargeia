"""What a discovery fetch reads through: the ``MetadataSource`` seam.

A discovery step reads one published metadata representation (a catalog page, a portal listing, a
dataset card) through a ``MetadataSource``. This library ships none that touches a network: the
fetch egress guard is a later library (SEC01) and every source act is gated by its owner. Tests
and the browser server pass a fixture source that answers from synthetic in-memory pages; such an
answer is never a source observation (``capture_kind: stand-in``; ADR-142 §5).

A ``Fetched`` is what the source answered: the C201 ``http_result``, the representation's digest
and validator (``None`` when there is none), whether its body is retained, the native field values
it carries and the links it lists, each with the catalog kind it claims when it names a source
candidate. A conditional request carries the validator of the exact retained representation it
revalidates.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Protocol

from .vocabulary import HTTP_RESULTS, VALUE_STATES

MAX_LINKS: Final = 200  # links one representation may list for expansion; more are a failure


@dataclass(frozen=True, slots=True)
class FieldValue:
    """One native metadata field as the representation states it."""

    selector: str
    value_state: str
    literal: str | None
    native_type: str | None = None
    source_modified: str | None = None

    def __post_init__(self) -> None:
        if self.value_state not in VALUE_STATES:
            raise ValueError(f"unknown value state {self.value_state!r}")


@dataclass(frozen=True, slots=True)
class Link:
    """One discovered locator: the catalog kind it claims (``None``: a page to walk, not a source
    candidate) and why it was found."""

    locator: str
    candidate_kind: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class FetchRequest:
    """One bounded metadata read: the locator, the validator of the exact retained representation
    to revalidate (``None``: unconditional) and the byte bound."""

    locator: str
    validator: str | None
    max_bytes: int


@dataclass(frozen=True, slots=True)
class Fetched:
    """A source's answer to one ``FetchRequest`` (module docstring)."""

    http_result: str
    representation_digest: str | None
    validator: str | None
    variant: str | None
    body_retained: bool
    fields: tuple[FieldValue, ...]
    links: tuple[Link, ...]
    names: tuple[str, ...]
    wire_bytes: int

    def __post_init__(self) -> None:
        if self.http_result not in HTTP_RESULTS:
            raise ValueError(f"unknown http result {self.http_result!r}")
        if type(self.wire_bytes) is not int or self.wire_bytes < 0:
            raise ValueError("wire_bytes is a non-negative integer")


class MetadataSource(Protocol):
    """Reads one metadata representation (module docstring). ``max_response_bytes`` bounds every
    answer's ``wire_bytes``: the attempt reservation is derived from it."""

    @property
    def max_response_bytes(self) -> int: ...

    def fetch(self, request: FetchRequest) -> Fetched: ...
