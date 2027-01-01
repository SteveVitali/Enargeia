"""The stored content owner: what one commit accepted, one whole partition of it, and the exact
bytes of one of its artifacts in pages, over ``engine.content_inspection`` (ADR-308, ADR-309).

``{id}`` of a commit is its group ID, as on the other commit routes. An artifact is named as E201
has it: its ID in the path, ``kind`` and ``version`` beside it. The storage has one artifact of each
such name over all scopes, so nothing is ambiguous. Without ``version`` it is 422 and never the
latest one (ADR-310 §1). Three kinds are served, and any other is 422 whether there is one or not.
E201 gives a partition ``{id}`` alone: there it is the kind, ID and version in one path segment
(``path_name``), and a text that is no such name is 400 by its spelling.

What may not be told whole, another tenant's, what is only staged and what never was are one 404.
What was found is judged once more before the answer is built, and the grant again after it: one
whose policy epoch moved is 412 and releases nothing.

A page is one of an exact version: its cursor is bound to the caller, the policy epoch, the kind, ID
and version, the digest and the place, and each page asks everything again. A cursor of another
caller or another artifact is 400, one of a past epoch or of content that changed since is 410. The
last page has no cursor, so there is no page after the end and no empty one: a stored body is an
object and has bytes. ``cursor`` of the commit route is the one its own answers give, although E201
does not list it as a parameter (D-DATA02E-1).

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.content_inspection`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.content_inspection import (
    KINDS,
    UNKNOWN,
    UNSTATED,
    AcceptedContent,
    Bytes,
    Change,
    CommitContent,
    PartitionBody,
    Reading,
)
from engine.security import SecurityContext

from ..commands import CommandRefusal, CommandService, FieldError
from ..jobs import ListQuery, PageCursors
from ..path_names import ID_MAX, named_by
from ..registration import GrantScope
from ..released_reads import Connect, Connection, ReleasedReads
from .projection import (
    CHUNK_BYTES,
    COMMIT,
    PAGES,
    PARTITION,
    PARTITIONS_MAX,
    commit_content,
    content_page,
    partition,
)

CONTENT_PURPOSE: Final = "content inspection"
READS: Final = (COMMIT, PARTITION, PAGES)
_PARAMETERS: Final[Mapping[str, frozenset[str]]] = {
    COMMIT: frozenset({"cursor"}),
    PARTITION: frozenset(),
    PAGES: frozenset({"kind", "version", "cursor"}),
}
Clock = Callable[[Connection], datetime]


GONE: Final = "This content was accepted, and its exact body is no longer stored."
BEYOND: Final = "This content is too large to be compared again, so it is not shown."
NOT_EXACT: Final = (
    "The stored content cannot be shown to be exactly what was accepted, so it is not shown."
)
NOBODY_SAYS: Final = (
    "Part of this content has no owner who could say whether it may be shown, so none of it is."
)
STATE_VERSION: Final = "State the exact version: this read never takes the latest one."
_DETAIL: Final = {
    "content_not_kept": GONE,
    "content_deferred_oversize": BEYOND,
}


def refused(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem. Content that disagrees with itself is no fault of the asker."""
    if refusal.disposition == "absent":
        return CommandRefusal("absent", 404, refusal.code)
    if refusal.code in (UNKNOWN, UNSTATED):
        said = NOBODY_SAYS if refusal.code == UNSTATED else None
        return CommandRefusal("current_authority_unknown", 503, refusal.code, detail=said)
    detail = _DETAIL.get(refusal.code, NOT_EXACT)
    return CommandRefusal("dependency_unavailable", 503, refusal.code, detail=detail)


class ContentStore(ReleasedReads):
    """The connections, reader and clock of the owner."""

    def __init__(self, connect: Connect, reader: AcceptedContent, clock: Clock) -> None:
        super().__init__(connect, "content_store")
        self.reader, self.clock = reader, clock

    def now(self, conn: Connection) -> datetime:
        try:
            return self.clock(conn)
        except Exception:
            raise CommandRefusal("dependency_unavailable", 503, "content_clock") from None

    def told[Found: (CommitContent, PartitionBody, Bytes)](
        self, tenant: str, view: Callable[[Reading], Found]
    ) -> tuple[Found, datetime]:
        """What ``view`` finds, once all of its change may still be told, and that moment. A
        refusal about stored content says that there is some: it is released in the same way."""

        def find(conn: Connection) -> tuple[Change, Found | CommitRefusal]:
            reading = self.reader.reading(conn, tenant, self.now(conn))
            try:
                found = view(reading)
            except CommitRefusal as refusal:
                if reading.judged is None:
                    raise
                return reading.judged, refusal
            return found.change, found

        def release(
            conn: Connection, one: tuple[Change, Found | CommitRefusal]
        ) -> tuple[Found, datetime]:
            change, found = one
            at = self.reader.released(conn, tenant, change, self.now)
            if isinstance(found, CommitRefusal):
                raise found
            return found, at

        return self.read(tenant, find, release)


class ContentInspectionOwner:
    """The owner of the three reads (module docstring)."""

    def __init__(self, store: ContentStore) -> None:
        self.store = store
        self.cursors = PageCursors()

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        if grant.tenant_id is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if set(query) - _PARAMETERS[operation_id]:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        for name, value in query.items():
            if not 1 <= len(value) <= ID_MAX or "\x00" in value:
                raise CommandRefusal("invalid_request", 400, f"{name}_parameter")
        if not 1 <= len(identifier) <= ID_MAX or "\x00" in identifier:
            raise CommandRefusal("invalid_request", 400, "identifier")
        try:
            if operation_id == COMMIT:
                return self._commit(grant.tenant_id, grant, identifier, query.get("cursor"))
            if operation_id == PARTITION:
                return self._partition(grant.tenant_id, grant, identifier)
            return self._bytes(grant.tenant_id, grant, identifier, query)
        except CommitRefusal as refusal:
            raise refused(refusal) from None

    def _commit(
        self, tenant: str, grant: GrantScope, group_id: str, cursor: str | None
    ) -> dict[str, Any]:
        asked = ListQuery(COMMIT, grant, group_id, None, cursor, PARTITIONS_MAX)
        self.cursors.verify(asked)
        found, now = self.store.told(tenant, lambda reading: reading.commit(group_id))
        kept = "".join("10"[not k] for k in found.kept)
        start, more = self._place(asked, [found.manifest.digest, kept], len(found.kept))
        return commit_content(found, start, more, grant, now)

    def _partition(self, tenant: str, grant: GrantScope, identifier: str) -> dict[str, Any]:
        node = named_by(identifier)
        if node is None:  # no answer of these routes gives such a text, whatever is stored
            raise CommandRefusal("invalid_request", 400, "identifier")
        found, now = self.store.told(tenant, lambda reading: reading.partition(node))
        return partition(found, grant, now)

    def _bytes(
        self, tenant: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        kind = query.get("kind")
        if kind is None:
            raise CommandRefusal("invalid_request", 400, "kind_parameter")
        if kind not in KINDS:
            error = FieldError("/query/kind", "artifact_kind_not_served")
            raise CommandRefusal("invalid_semantics", 422, error.code, field_errors=[error])
        version = query.get("version")
        if version is None:
            error = FieldError("/query/version", "artifact_version_required")
            raise CommandRefusal(
                "invalid_semantics", 422, error.code, field_errors=[error], detail=STATE_VERSION
            )
        node = (kind, identifier, version)
        asked = ListQuery(PAGES, grant, "\x00".join(node), None, query.get("cursor"), CHUNK_BYTES)
        self.cursors.verify(asked)
        found, now = self.store.told(tenant, lambda reading: reading.artifact(node))
        start, more = self._place(asked, [_exact(found.ref)], len(found.data))
        return content_page(found, start, more, grant, now)

    def _place(self, asked: ListQuery, version: list[str], size: int) -> tuple[int, str | None]:
        """Where the page of ``asked`` starts in ``size`` of ``version``, and the next cursor."""
        frame = self.cursors.frame(asked, version)
        after = frame.start + asked.limit
        return frame.start, self.cursors.cursor(frame, after) if after < size else None


def _exact(ref: VersionRef) -> str:
    return "\x00".join((ref.kind, ref.id, ref.version, ref.digest))


def read_content(
    service: CommandService,
    owner: ContentInspectionOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one content read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, CONTENT_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "content_inspection_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, CONTENT_PURPOSE, operation_id, service.clock())
    if again.policy_epoch != grant.policy_epoch:  # of the same tenant, as both were checked
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "CONTENT_PURPOSE",
    "READS",
    "ContentInspectionOwner",
    "ContentStore",
    "read_content",
]
