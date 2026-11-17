"""The 30 selections of the DATA00F1 companion, in companion order, with owner and consumers.

Source: ``docs/build/planning/v09/packets/DATA00F1/companion.json`` ``roots.selections``
(decoded losslessly by the test decoder). Only ``(document, selector, owner, consumers)`` is
listed: every body is read from the SHA-256-pinned original bytes, and a test proves this
list, its order and every body equal the decoded companion.

``current_semantic_owner`` and ``consumers`` are provenance metadata. They are recorded,
never interpreted: a named owner is not a runtime authorization and metadata never
substitutes for body/schema/digest validation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from .sources import D201F, D202F, E201, FixtureDocument


@dataclass(frozen=True, slots=True)
class Selection:
    """One companion selection: a pinned document, an RFC 6901 selector and metadata."""

    document: FixtureDocument
    selector: str
    semantic_owner: str
    consumers: tuple[str, ...]


def _s(document: FixtureDocument, selector: str, owner: str, *consumers: str) -> Selection:
    return Selection(document, selector, owner, consumers)


F1_SELECTIONS: Final[tuple[Selection, ...]] = (
    _s(E201, "/records/207", "DATA02A", "DATA02B", "DATA08"),
    _s(D201F, "/correction_registry/2", "DATA02C", "DATA02D", "DATA08"),
    _s(E201, "/records/148", "DATA02C", "DATA02D", "DATA08"),
    _s(D201F, "/correction_registry/6", "DATA02A", "DATA02D"),
    _s(
        D201F,
        "/correction_registry/10",
        "DATA02A",
        "DATA02D",
        "DATA03B",
        "DATA04B",
        "DATA04D",
        "DATA05",
        "DATA05B",
        "DATA08",
    ),
    _s(
        D201F,
        "/correction_registry/11",
        "DATA03A",
        "DATA03B",
        "DATA04B",
        "DATA04D",
        "DATA05",
        "DATA05B",
        "DATA08",
    ),
    _s(D201F, "/correction_registry/12", "DATA03A", "DATA03B", "DATA08"),
    _s(D201F, "/registry_additions/10", "FUND02", "DATA03B", "DATA08"),
    _s(D201F, "/correction_registry/13", "DATA03A", "DATA03B", "DATA08"),
    _s(D201F, "/registry_additions/16", "FUND02", "DATA03B", "DATA08"),
    _s(D201F, "/correction_registry/15", "DATA03A", "DATA03B", "DATA08"),
    _s(D201F, "/registry_additions/19", "FUND02", "DATA03B", "DATA08"),
    _s(D201F, "/correction_registry/16", "DATA03A", "DATA03B", "DATA08"),
    _s(D201F, "/registry_additions/13", "FUND02", "DATA03B", "DATA08"),
    _s(D201F, "/correction_registry/14", "DATA03A", "DATA03B", "DATA08"),
    _s(D202F, "/schema_examples/25/instance", "DATA02A", "RES04C"),
    _s(D201F, "/correction_registry/18", "DATA02C", "DATA08"),
    _s(E201, "/records/146", "RES01B", "DATA08"),
    _s(D201F, "/correction_registry/8", "RES04A", "DATA08"),
    _s(E201, "/records/206", "DATA02A", "DATA08"),
    _s(E201, "/records/150", "DATA03B", "DATA06D", "DATA08"),
    _s(D201F, "/registry_additions/6", "RES03", "DATA08"),
    _s(E201, "/records/149", "DATA03B", "DATA08"),
    _s(E201, "/records/208", "DATA04B", "DATA06D", "DATA08"),
    _s(D201F, "/registry_additions/1", "DATA02D", "DATA08"),
    _s(E201, "/records/153", "DATA02D", "DATA08"),
    _s(E201, "/records/216", "DATA05", "DATA05B"),
    _s(E201, "/records/174", "RES04B", "RES04E"),
    _s(E201, "/records/178", "RES04B", "RES04E"),
    _s(E201, "/records/177", "RES04B", "RES04E"),
)

# The one A3-consumable selection: E201 record 150, the only generation wrapper.
A3_SELECTOR: Final = "/records/150"
