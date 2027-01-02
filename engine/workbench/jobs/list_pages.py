"""The job owner's bounded list and history pages: signed cursors over one query manifest.

E201 section 3: a list read pages by an opaque signed cursor over a stable snapshot or query
manifest, at the current policy epoch, for one declared filter, at most 200 items and 1 MiB.

The manifest is the ordered identifiers the query selects for this caller. ``Frame`` takes it
from the read's own snapshot; a cursor carries the next position, the manifest's keyed digest and
the policy epoch's, under a MAC that binds them to the operation, principal, tenant, realm,
purpose, resource and filter. A following page re-selects the manifest and continues only when it
is unchanged, so no page is ever filled from a different selection. A cursor that does not verify
(forged, another caller's, another query's, another process's) is a typed 400; a verified one
whose policy epoch or manifest changed is the explicit reset: 410 ``cursor_reset``, read the list
again. A history (``append_only``) keeps the manifest of its first page: entries written since
are not in that frame, and the next first page shows them.

The key is process-local and never stored, so a cursor dies with its process. Nothing here keeps
the pages' rows: each page reports its items' state when it was read (there is no durable
snapshot), while the membership and order are the first page's.

``serve`` bounds the response: a page stops before 1 MiB (its cursor continues with the next
item), and an item too large for any page is withheld with ``item_exceeds_response_bound``. What
an owner says beside an item, where its record has no member for it, counts with it and stands in
the page's codes only when the item does.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

from engine.codec import encode
from engine.security import DigestKey, digests_equal

from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import E201, page

RESPONSE_BYTES: Final = 1 << 20
# What the page's own members may take: cursor, snapshot reference, omission codes and epoch.
ENVELOPE_BYTES: Final = 1 << 14
ITEM_WITHHELD: Final = "item_exceeds_response_bound"
CURSOR_RESET: Final = "The list changed since its first page: read it again from the start."
_PURPOSE: Final = "enargeia/list-cursor/1"
_CURSOR: Final = re.compile(
    r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.([0-9a-f]{32})\.([0-9a-f]{64})\.([0-9a-f]{64})"
)


@dataclass(frozen=True, slots=True)
class ListQuery:
    """One list or history read of one caller: what a cursor is bound to, and where it is."""

    operation_id: str
    grant: GrantScope
    resource_id: str
    filter_ref: str | None
    cursor: str | None
    limit: int


@dataclass(frozen=True, slots=True)
class Frame:
    """The query's manifest and the page's position in it."""

    query: ListQuery
    ids: tuple[str, ...]
    start: int
    append_only: bool
    cursors: PageCursors

    @property
    def window(self) -> tuple[str, ...]:
        """The identifiers this page may show, in order."""
        return self.ids[self.start : self.start + self.query.limit]

    @property
    def after(self) -> str | None:
        """The identifier before the window (``None``: the window is the first)."""
        return self.ids[self.start - 1] if self.start else None


class PageCursors:
    """The signed cursors of one process (module docstring)."""

    def __init__(self, key: DigestKey | None = None) -> None:
        self._key = DigestKey.generate() if key is None else key

    def _digest(self, part: str, value: list[Any]) -> str:
        return self._key.digest(f"{_PURPOSE}/{part}", encode(value).decode())

    def _epoch(self, grant: GrantScope) -> str:
        return self._digest("epoch", [grant.policy_epoch])[:32]

    def manifest(self, ids: Sequence[str]) -> str:
        return self._digest("manifest", list(ids))

    def _mac(self, query: ListQuery, carried: str) -> str:
        grant = query.grant
        return self._digest(
            "cursor",
            [
                query.operation_id,
                grant.principal_id,
                grant.tenant_id,
                grant.realm,
                grant.purpose,
                query.resource_id,
                query.filter_ref,
                carried,
            ],
        )

    def cursor(self, frame: Frame, start: int) -> str:
        """The cursor of the page starting at ``start`` of ``frame``."""
        framed = len(frame.ids) if frame.append_only else 0
        epoch = self._epoch(frame.query.grant)
        carried = f"{start}.{framed}.{epoch}.{self.manifest(frame.ids)}"
        return f"{carried}.{self._mac(frame.query, carried)}"

    def verify(self, query: ListQuery) -> None:
        """Refuse a cursor that is not this query's or whose policy epoch is past, before the read
        selects anything; ``frame`` refuses one whose manifest changed."""
        self._carried(query)

    def _carried(self, query: ListQuery) -> tuple[int, int, str] | None:
        """``(start, framed, manifest)`` of the query's verified cursor."""
        if query.cursor is None:
            return None
        parsed = _CURSOR.fullmatch(query.cursor)
        if parsed is None:
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        start, framed, epoch, manifest, mac = parsed.groups()
        if not digests_equal(mac, self._mac(query, f"{start}.{framed}.{epoch}.{manifest}")):
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        if epoch != self._epoch(query.grant):
            raise _reset(query)
        return int(start), int(framed), manifest

    def frame(self, query: ListQuery, ids: Sequence[str], *, append_only: bool = False) -> Frame:
        """The frame of ``query`` over the identifiers its read selects now (400 for a cursor
        that does not verify, 410 for one whose epoch or manifest changed)."""
        carried = self._carried(query)
        if carried is None:
            return Frame(query, tuple(ids), 0, append_only, self)
        start, framed, manifest = carried
        kept = tuple(ids[:framed] if append_only else ids)
        if manifest != self.manifest(kept):
            raise _reset(query)
        return Frame(query, kept, start, append_only, self)


def _reset(query: ListQuery) -> CommandRefusal:
    return CommandRefusal(
        "expired",
        410,
        "cursor_reset",
        detail=CURSOR_RESET,
        next_operation_ids=(query.operation_id,),
    )


def serve(
    frame: Frame,
    rows: Sequence[dict[str, Any] | None],
    omissions: Sequence[str],
    kind: str,
    beside: Callable[[int, int], Sequence[str]] | None = None,
) -> dict[str, Any]:
    """The E201 page of ``frame``'s window: ``rows`` are its items in the window's order
    (``None``: withheld by its owner). ``beside``: what is said of a row, by its place in
    ``rows``, as the page's item of the number that it gets, from 1. The snapshot
    reference names the manifest, the same for every page of one frame."""
    shown: list[dict[str, Any]] = []
    codes = set(omissions)
    left = RESPONSE_BYTES - ENVELOPE_BYTES
    taken = 0
    for place, row in enumerate(rows):
        said = () if row is None or beside is None else beside(place, len(shown) + 1)
        # As the response is written: ASCII-escaped, one byte per character, ``, `` between.
        size = 0 if row is None else sum(len(json.dumps(part)) + 2 for part in (row, *said))
        if size > RESPONSE_BYTES - ENVELOPE_BYTES:
            codes.add(ITEM_WITHHELD)
        elif size > left:
            break
        elif row is not None:
            shown.append(row)
            codes.update(said)
            left -= size
        taken += 1
    following = frame.start + taken
    more = frame.cursors.cursor(frame, following) if following < len(frame.ids) else None
    grant = frame.query.grant
    manifest = frame.cursors.manifest(frame.ids)
    snapshot = Ref(E201, kind, f"{kind}:{manifest[:16]}", grant.policy_epoch, manifest)
    return page(shown, more, sorted(codes), grant, kind) | {"snapshot_ref": snapshot.wire()}
