"""The artifact lineage owner: RES-C10's three reads and two questions over
``engine.causal_lineage``.

An artifact here is one accepted assertion version. Another kind of record is listed by its own
owner, so an accepted assertion's parents of other kinds are references and no artifacts of this
list (D-RES04A-2). An artifact that may not be told, another tenant's and one that never was are
the same 404. What is found is judged once more before the answer is built, the grant is judged
again after it, and one whose policy epoch moved meanwhile is 412 and releases nothing.

``res_c10_4`` (impact) and ``res_c10_5`` (lineage) change nothing, but E201 states them as admitted
commands: they need the artifact's exact admission and a key, and their answer is the receipt of
the question. Impact goes to what rests on the artifact and is never narrowed; lineage goes either
way. The ``GraphInput`` names as roots the artifact itself and, if the caller wants, records that
its document names, each by its exact reference; ``edge_kinds`` are dependency roles; ``cut_ref``
is the receipt of the accepted group whose knowledge is the base: what was accepted later is not
in the answer, so the latest listed artifact's receipt asks about now and an artifact's own asks
about the moment it was accepted. An answer beyond the stated limits is 422, never its first part.

**An answer is always partial.** It names only accepted assertions this reader may be told, no
consumer domain is connected and a withheld record is told of by nothing. The receipt says so
whatever it holds: its state is ``partial`` and it has no total. No answer says that nothing rests
on an artifact.

A kept receipt is judged again whenever it is looked up: ``result_visibility`` is ``available`` only
while the artifact it is about and every assertion it names may be told. The shared protocol prints
the references of a receipt whatever the word is (D-RES04A-7).

A tenantless grant is 403 ``platform_scope_required`` (D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.causal_lineage`` is ``None``): every route is a typed 503.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import (
    ROLES,
    Accepted,
    AcceptedLineage,
    Answer,
    Artifact,
    AssertionIdentity,
    Found,
    Question,
    Reading,
    answer,
    as_stored,
    rows_of,
)
from engine.codec import VersionRef
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_graph_input,
)
from ..jobs import Frame, ListQuery, PageCursors, serve_page
from ..registration import GrantScope
from ..released_reads import Connect, Connection, ReleasedReads
from ..resources import E201, query_parameters
from .projection import (
    ALWAYS,
    COVERS,
    HISTORY,
    IMPACT,
    INSPECT,
    KIND,
    LINEAGE,
    LIST,
    document,
    head,
    history,
    identity_of,
    named,
    ref_of,
)

LINEAGE_PURPOSE: Final = "causal lineage"
READS: Final = (LIST, INSPECT, HISTORY)
COMMANDS: Final = (IMPACT, LINEAGE)
UNREAD: Final = "artifact_unknown"
USE_UNKNOWN: Final = "current_use_unknown"
RECEIPT: Final = "CommitGroupReceipt"
_UNITS: Final = {
    IMPACT: "accepted assertions told of that rested on it at the cut, others may",
    LINEAGE: "records told of at the cut, others may exist",
}
_ID_MAX: Final = 256
_STATUS: Final = {
    "absent": ("absent", 404),
    "conflict": ("conflict", 409),
    "invalid": ("invalid_semantics", 422),
    "unavailable": ("current_authority_unknown", 503),
}
Clock = Callable[[Connection], datetime]


def refused(refusal: CommitRefusal) -> CommandRefusal:
    """The closed Problem of a refusal, without what a deeper owner said of a record."""
    code, status = _STATUS.get(refusal.disposition, ("dependency_unavailable", 503))
    return CommandRefusal(code, status, refusal.code)


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


class LineageStore(ReleasedReads):
    """The connections, reader and clock of the owner."""

    def __init__(self, connect: Connect, reader: AcceptedLineage, clock: Clock) -> None:
        super().__init__(connect, "lineage_store")
        self.reader, self.clock = reader, clock

    def now(self, conn: Connection) -> datetime:
        try:
            return self.clock(conn)
        except Exception:
            raise CommandRefusal("dependency_unavailable", 503, "lineage_clock") from None

    def reading(self, conn: Connection, tenant: str) -> Reading:
        return self.reader.reading(conn, tenant, self.now(conn))


class LineageOwner:
    """The owner of the three reads and the two questions (module docstring)."""

    def __init__(self, store: LineageStore, catalog: Catalog) -> None:
        self.store, self.catalog = store, catalog
        self.cursors = PageCursors()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        for operation_id in COMMANDS:
            registry = registry.with_handler(operation_id, self.ask, purpose=LINEAGE_PURPOSE)
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """The artifact's current head (``None``: absent), as its inspection gives it."""
        if operation_id not in COMMANDS:
            return None
        identifier = {p.name: p.value for p in path_parameters}.get("id", "")
        try:
            etag, ref = head(self._told(_tenant(scope.tenant_id), identifier)[0])
        except CommitRefusal as refusal:
            if refusal.disposition == "absent":
                return None
            raise refused(refusal) from None
        return TargetHead(etag, (ref,))

    # --- the two questions ----------------------------------------------------------------------

    def ask(self, invocation: Invocation) -> OwnerResult:
        """``res_c10_4`` and ``res_c10_5``: one question about the artifact of the path."""
        operation, tenant = invocation.operation_id, _tenant(invocation.tenant_id)
        asked = decode_graph_input(invocation.input)
        if operation == IMPACT and asked["direction"] == "inbound":
            raise CommandRefusal("invalid_semantics", 422, "impact_is_outbound")
        if not set(asked["edge_kinds"]) <= set(ROLES):
            raise CommandRefusal("invalid_semantics", 422, "edge_kind_unknown")
        identifier = {p.name: p.value for p in invocation.path_parameters}.get("id", "")
        try:
            target, told = self._answer(tenant, _identity(identifier), asked)
        except CommitRefusal as refusal:
            raise refused(refusal) from None
        refs = dict.fromkeys(ref_of(*one) for one in (*told.below, *told.above))
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="partial",  # always (module docstring)
            progress=Progress(len(refs), None, _UNITS[operation], asked["cut"]),
            result_refs=tuple(refs),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    def _answer(
        self, tenant: str, identity: AssertionIdentity, asked: Mapping[str, Any]
    ) -> tuple[Ref, Answer]:
        store = self.store

        def find(conn: Connection) -> Found:
            reading = store.reading(conn, tenant)
            return reading.ask(identity, _question(reading.about(identity), asked))

        def release(conn: Connection, found: Found) -> Answer:
            return answer(found, store.reader.released(conn, tenant, found.rows, store.now))

        told = store.read(tenant, find, release)
        return head(told.root)[1], told

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> str:
        """Whether every accepted assertion that a kept receipt names, the artifact it is about
        among them, may still be told. The uses alone say it: one whose group cannot be read now
        was named without its digest and stays so."""
        asked = [(ref.id, ref.version) for ref in result_refs if ref.kind == KIND]
        try:
            verdicts = self._stand(_tenant(scope.tenant_id), asked)
        except (CommitRefusal, CommandRefusal):
            return "unavailable"
        if False in verdicts:
            return "restricted"
        return "unavailable" if None in verdicts else "available"

    def _stand(self, tenant: str, asked: Sequence[tuple[str, str | None]]) -> set[bool | None]:
        """The verdicts of these references, judged twice as whatever is told. One stands while
        any version does that it may mean."""
        store = self.store
        Judged = list[tuple[tuple[Accepted, bool | None], ...]]

        def find(conn: Connection) -> Judged:
            reading = store.reading(conn, tenant)
            return [reading.versions(*one) for one in asked]

        def release(conn: Connection, found: Judged) -> set[bool | None]:
            rows = [row for versions in found for row, _ in versions]
            last = store.reader.released(conn, tenant, rows, store.now)
            said = [{last.of(row) if first else first for row, first in versions}
                    for versions in found]  # fmt: skip
            return {True if True in one else None if None in one else False for one in said}

        return store.read(tenant, find, release)

    # --- reads ----------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """One of the three reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        if any("\x00" in text for text in query.values()):
            raise CommandRefusal("invalid_request", 400, "nul_character")
        if operation_id == INSPECT and query:
            raise CommandRefusal("invalid_request", 400, "query_parameters")
        try:
            if operation_id == LIST:
                return self._list(tenant, grant, query)
            if operation_id == HISTORY:
                return self._history(tenant, grant, identifier, query)
            one, now = self._told(tenant, identifier)
        except CommitRefusal as refusal:
            raise refused(refusal) from None
        shown = document(one, grant, now, self.catalog)
        return {"state": shown["state"], "document": shown}

    def _told(self, tenant: str, identifier: str) -> tuple[Artifact, datetime]:
        """The artifact of a path identifier, ``released``, and the moment it was judged at."""
        store, identity = self.store, _identity(identifier)

        def find(conn: Connection) -> Artifact:
            return store.reading(conn, tenant).about(identity)

        def release(conn: Connection, one: Artifact) -> tuple[Artifact, datetime]:
            verdicts = store.reader.released(conn, tenant, rows_of(one), store.now)
            verdicts.require(one.row)
            return verdicts.told(one), verdicts.now

        return store.read(tenant, find, release)

    def _list(self, tenant: str, grant: GrantScope, query: Mapping[str, str]) -> dict[str, Any]:
        """``filter_ref`` takes the ID of an assertion, a subject, a predicate or a group."""
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(LIST, grant, "", only, cursor, limit)
        self.cursors.verify(asked)
        store = self.store

        def find(conn: Connection) -> tuple[Frame, list[Artifact | None], bool]:
            reading = store.reading(conn, tenant)
            rows, unknown = reading.listing(only)
            named_by = {f"{r.identity.assertion_id}\x00{r.identity.version}": r for r in rows}
            frame = self.cursors.frame(asked, list(named_by))
            return frame, [_tried(reading, named_by[key]) for key in frame.window], unknown

        def release(
            conn: Connection, found: tuple[Frame, list[Artifact | None], bool]
        ) -> tuple[Frame, list[tuple[Artifact | None, bool | None]], bool, datetime]:
            frame, shown, unknown = found
            rows = [row for one in shown if one is not None for row in rows_of(one)]
            last = store.reader.released(conn, tenant, rows, store.now)
            final: list[tuple[Artifact | None, bool | None]] = [
                (None, None) if one is None else (last.told(one), last.of(one.row)) for one in shown
            ]
            return frame, final, unknown, last.now

        frame, final, unknown, now = store.read(tenant, find, release)
        codes = {COVERS, *ALWAYS} | ({USE_UNKNOWN} if unknown else set())
        rows: list[dict[str, Any] | None] = []
        for one, verdict in final:
            shown = None
            if one is not None and verdict:
                try:
                    shown = document(one, grant, now, self.catalog)
                except CommandRefusal:
                    codes.add(UNREAD)
            elif verdict is None:
                codes.add(UNREAD if one is None else USE_UNKNOWN)
            rows.append(shown)
        page = serve_page(frame, rows, sorted(codes), "ArtifactPage")
        return page | {"completeness": _completeness(page)}

    def _history(
        self, tenant: str, grant: GrantScope, identifier: str, query: Mapping[str, str]
    ) -> dict[str, Any]:
        """``filter_ref`` keeps the entries that name this ID."""
        cursor, limit, only = query_parameters(query)
        asked = ListQuery(HISTORY, grant, identifier, only, cursor, limit)
        self.cursors.verify(asked)
        one, _ = self._told(tenant, identifier)
        entries = {}
        for entry in history(one):
            refs = [entry["before_ref"], entry["after_ref"], *entry["evidence_refs"]]
            if only is None or only in {r["id"] for r in refs if r is not None}:
                entries[entry["action"]] = entry
        frame = self.cursors.frame(asked, list(entries))
        page = serve_page(frame, [entries[key] for key in frame.window], list(ALWAYS),
                          "ArtifactHistory")  # fmt: skip
        return page | {"completeness": _completeness(page)}


def _completeness(page: Mapping[str, Any]) -> str:
    """A page that says only what every page does is complete in its frame; one that says that
    something is unknown may lack anything."""
    said = set(page["omission_codes"])
    if said & {USE_UNKNOWN, UNREAD}:
        return "unknown"
    return "complete_in_frame" if said <= {COVERS, *ALWAYS} else str(page["completeness"])


def _tried(reading: Reading, row: Any) -> Artifact | None:
    """The artifact of a listed row, or ``None``: it cannot be read, which the list says."""
    try:
        found: Artifact = reading.artifact(row)
        return found
    except CommitRefusal:
        return None


def _identity(identifier: str) -> AssertionIdentity:
    found = identity_of(identifier) if 1 <= len(identifier) <= _ID_MAX else None
    if found is None or "\x00" in found.assertion_id + found.version:
        raise CommandRefusal("absent", 404, "artifact_absent")  # it names no artifact at all
    return found


def _question(root: Artifact, asked: Mapping[str, Any]) -> Question:
    """The stated question over the records its references name, each exactly as the document does.
    One that names no version names every version the artifact rests on."""
    known = {head(root)[1]: {root.node}}
    for node, digest in named(root):
        known.setdefault(ref_of(node, digest), set()).add(as_stored(node))
    if not set(asked["roots"]) <= known.keys():
        raise CommandRefusal("invalid_semantics", 422, "root_not_of_the_artifact")
    cut = asked["cut"]
    exact = ref_of((RECEIPT, cut.id, cut.version or ""), cut.digest)
    if cut != exact or cut.version is None or cut.digest is None:
        raise CommandRefusal("invalid_semantics", 422, "cut_ref_kind")
    return Question(
        roots=tuple(dict.fromkeys(n for r in asked["roots"] for n in sorted(known[r]))),
        cut=VersionRef(RECEIPT, cut.id, cut.version, cut.digest),
        direction=asked["direction"], roles=frozenset(asked["edge_kinds"]),
        depth=asked["max_depth"], nodes=asked["max_nodes"], edges=asked["max_edges"],
    )  # fmt: skip


def read_artifacts(
    service: CommandService,
    owner: LineageOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one artifact read under the authority current when it is released."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    grant = service.scope_for(context, LINEAGE_PURPOSE, operation_id, service.clock())
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "lineage_unavailable")
    body = owner.read(operation_id, grant, identifier, query)
    again = service.scope_for(context, LINEAGE_PURPOSE, operation_id, service.clock())
    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):
        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")
    return body


__all__ = [
    "COMMANDS",
    "LINEAGE_PURPOSE",
    "READS",
    "LineageOwner",
    "LineageStore",
    "read_artifacts",
]
