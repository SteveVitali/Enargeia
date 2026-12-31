"""The assertion reconciliation owner: RES-C08's four reads over ``engine.reconciliation``.

A reconciliation is what the accepted assertions of one question say together: one subject, one
exact predicate version, one valid extent. Its ID is the question's (``res_c08_2``, ``res_c08_3``);
``res_c08_4`` finds it by one of its assertions. Nothing is stored for it and nothing is decided by
reading it, so these routes have no command.

A read tells only of assertions whose use stands now (``AcceptedQuestions``): a question none of
whose assertions may be told, another tenant's and one that never was are the same 404. One of
which some are told is ``unavailable`` for the rest that count, with one word that says neither
which nor why. What is not told and cannot change the answer leaves no trace: every answer, list
and history says, whatever it holds, that it has only what this reader may be told (``ALWAYS``).
What was found is judged once more, then the answer is built, and then the grant is judged again;
one whose policy epoch moved meanwhile is 412 and releases nothing.

The list says whatever it holds that it covers the latest ``READ_MAX`` accepted assertions
(``COVERS``). ``filter_ref`` takes the ID of a question, a subject, a predicate or an assertion. An
item of the list cannot name its own ID (E201 gives it no member): each of its assertions leads to
it. A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.reconciliation`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.reconciliation import READ_MAX, AcceptedQuestions, Found, Reading
from engine.security import SecurityContext

from ..commands import CommandRefusal, CommandService
from ..jobs import Frame, ListQuery, PageCursors, serve_page
from ..registration import GrantScope
from ..released_reads import Connect, Connection, ReleasedReads
from ..resources import query_parameters
from .projection import (
    ALWAYS,
    HISTORY,
    INSPECT,
    KIND,
    LIST,
    OF_ASSERTION,
    document,
    history,
    state,
    withheld,
)

RECONCILIATION_PURPOSE: Final = "assertion reconciliation"
READS: Final = (LIST, INSPECT, HISTORY, OF_ASSERTION)
USE_UNKNOWN: Final = "current_use_unknown"
UNREAD: Final = "reconciliation_unknown"
COVERS: Final = f"latest_{READ_MAX}_accepted_assertions"
_ID_MAX: Final = 256
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "unavailable": ("current_authority_unknown", 503),
}
Clock = Callable[[Connection], datetime]


def refused(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem of a refusal, without what a deeper owner said of a record."""
    code, status = _STATUS.get(refusal.disposition, ("dependency_unavailable", 503))
    return CommandRefusal(code, status, refusal.code)


class ReconciliationStore(ReleasedReads):
    """The connections, reader and clock of the owner."""

    def __init__(self, connect: Connect, reader: AcceptedQuestions, clock: Clock) -> None:
        super().__init__(connect, "reconciliation_store")
        self.reader, self.clock = reader, clock

    def now(self, conn: Connection) -> datetime:
        try:
            return self.clock(conn)
        except Exception:
            raise CommandRefusal("dependency_unavailable", 503, "reconciliation_clock") from None

    def reading(self, conn: Connection, tenant: str) -> Reading:
        return self.reader.reading(conn, tenant, self.now(conn))


class ReconciliationOwner:
    """The owner of the four reads (module docstring)."""

    def __init__(self, store: ReconciliationStore) -> None:
        self.store = store
        self.cursors = PageCursors()

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the four reads for ``grant`` (already checked for ``operation_id``)."""
        if grant.tenant_id is None:
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        if any("\x00" in text for text in (identifier, *query.values())):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id in (INSPECT, OF_ASSERTION) and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        if operation_id != LIST and not 1 <= len(identifier) <= _ID_MAX:
            raise CommandRefusal("invalid_request", 400, "identifier")
        try:
            if operation_id == LIST:
                return self._list(grant.tenant_id, grant, query)
            if operation_id == HISTORY:
                return self._history(grant.tenant_id, grant, identifier, query)
            by_assertion = operation_id == OF_ASSERTION
            return self._inspect(grant.tenant_id, grant, identifier, by_assertion=by_assertion)
        except CommitRefusal as refusal:
            raise refused(refusal) from None

    def _list(self, tenant: str, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(LIST, grant, "", only, cursor, limit)
        self.cursors.verify(asked)
        store = self.store

        def find(conn: Connection) -> tuple[Frame, list[Found | CommitRefusal], bool]:
            reading = store.reading(conn, tenant)
            listing = reading.listing(only)
            frame = self.cursors.frame(asked, listing.question_ids)
            return frame, [_tried(reading, name) for name in frame.window], listing.unknown

        def release(
            conn: Connection, answer: tuple[Frame, list[Found | CommitRefusal], bool]
        ) -> tuple[Frame, list[Found | CommitRefusal], bool]:
            frame, found, unknown = answer
            standing = [f for f in found if isinstance(f, Found)]
            final, _ = store.reader.released(conn, tenant, standing, store.now)
            again = iter(final)
            return frame, [next(again) if isinstance(f, Found) else f for f in found], unknown

        frame, final, unknown = store.read(tenant, find, release)
        codes = {COVERS, *ALWAYS} | ({USE_UNKNOWN} if unknown else set())
        rows: list[dict[str, Any] | None] = []
        for found in final:
            row, code = _item(found)
            rows.append(row)
            codes |= code
        page = serve_page(frame, rows, sorted(codes), f"{KIND}Page")
        if set(page["omission_codes"]) & {USE_UNKNOWN, UNREAD}:  # it may be anything
            return page | {"completeness": "unknown"}
        return _framed(page)

    def _found(
        self, tenant: str, name: str, *, by_assertion: bool = False
    ) -> tuple[Found, datetime]:
        """What may be told of the question, ``released``, and the moment it was judged at."""
        store = self.store

        def find(conn: Connection) -> Found:
            reading = store.reading(conn, tenant)
            return reading.about(name) if by_assertion else reading.read(name)

        def release(conn: Connection, found: Found) -> tuple[Found | CommitRefusal, datetime]:
            (final,), now = store.reader.released(conn, tenant, [found], store.now)
            return final, now

        final, now = store.read(tenant, find, release)
        if isinstance(final, CommitRefusal):
            raise final
        return final, now

    def _inspect(
        self, tenant: str, grant: GrantScope, name: str, *, by_assertion: bool
    ) -> dict[str, Any]:
        found, now = self._found(tenant, name, by_assertion=by_assertion)
        answer = found.answer()
        shown = document(answer)
        return {"state": state(answer, shown, grant, now), "document": shown}

    def _history(
        self, tenant: str, grant: GrantScope, name: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """``filter_ref`` keeps the entries that name this ID. A cursor continues only in the
        entries its first page had: any other set of them resets it."""
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(HISTORY, grant, name, only, cursor, limit)
        self.cursors.verify(asked)
        found, _ = self._found(tenant, name)
        answer = found.answer()
        entries = {}
        for entry in history(answer):
            named = [r for r in (entry["before_ref"], entry["after_ref"]) if r is not None]
            ids = {r["id"] for r in (*named, *entry["evidence_refs"])}
            if only is None or only in ids:
                key = [entry["action"], *(r["id"] for r in named), *(r["version"] for r in named)]
                entries["\x00".join(key)] = entry
        frame = self.cursors.frame(asked, list(entries))
        rows = [entries[key] for key in frame.window]
        codes = [*ALWAYS, *withheld(answer)]
        return _framed(serve_page(frame, rows, codes, f"{KIND}History"))


def _framed(page: dict[str, Any]) -> dict[str, Any]:
    """A page is complete in its frame if it says only what every page does."""
    whole = set(page["omission_codes"]) <= {COVERS, *ALWAYS}
    return page | {"completeness": "complete_in_frame"} if whole else page


def _tried(reading: Reading, question_id: str) -> Found | CommitRefusal:
    try:
        return reading.read(question_id)
    except CommitRefusal as refusal:
        return refusal


def _item(found: Found | CommitRefusal) -> tuple[dict[str, Any] | None, set[str]]:
    """The item of the list, or the word that one is missing. One whose uses ended since the list
    was found is said of by nothing."""
    if isinstance(found, CommitRefusal):
        return None, (set() if found.disposition == "absent" else {UNREAD})
    try:
        return document(found.answer()), set()
    except CommandRefusal:
        return None, {UNREAD}


def read_reconciliations(
    service: CommandService,
    owner: ReconciliationOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one reconciliation read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, RECONCILIATION_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "reconciliation_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, RECONCILIATION_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body
