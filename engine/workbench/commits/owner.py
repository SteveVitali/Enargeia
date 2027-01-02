"""The ARCH-C03 commit owner on the shared protocol: the canonical commit command and the commit
group reads.

``CommitsOwner`` installs the handler of ``e201_canonical_commit`` (``POST /v1/engine/commits``)
on the shared command registry under the ``canonical commits`` purpose, so it runs after the
shared protocol's admission, idempotency, scope, policy-epoch, control-generation and budget-root
checks, and only when at least one subtype validator is installed (the commit action is usable
only with an installed subtype; otherwise the route stays the uninstalled typed 503).
``read_commits`` serves the four reads (``arch_c03_1`` list, ``arch_c03_2`` inspect,
``arch_c03_3`` history, ``arch_c03_4`` dependencies) after the same current-scope check; the
inspectors mount whether or not a subtype is installed.

The command's input is the D201 ``CanonicalChangeProposal``: the kernel decodes it (schema-invalid
400 with its pointers, and a NUL anywhere in it 400 ``nul_character``, as in a read's identifier,
cursor or filter; any other refusal of its shape 422), the effect's root must be the command
guard's budget root (422 ``budget_root_differs``) and its derived identities must fit an E201
``Ref`` (422 ``identifier_too_long``). The kernel's refusals map by disposition: invalid 422,
conflict or stale head/fence 409, a changed policy epoch 412, absent 404, forbidden 403,
unavailable 503 (a COMMIT the database definitely refused: 503 ``dependency_unavailable``, nothing
accepted). A lost commit acknowledgement leaves the command's outcome unknown; the same key
and body reconcile it through the shared lookup, and the same proposal (any key) resolves the
original receipt after the current gates.

A group that an open repair names, by its receipt, its effect or anything it accepted, is absent in
every read and is no cursor (``held_records``; ADR-356). Lineage that such a repair names is an
unknown page. What a list leaves out it does not say. A list page that had to look at too much of
what is withheld ends early, with a cursor of this process that goes on behind it and names nothing
(``_Places``; ADR-358, ADR-360).

Every record is the caller's tenant's: a grant with no tenant would read or act platform-wide,
which no grant may (403 ``platform_scope_required``, D-OPS03-10). Nothing is connected in the
shipped runtime (``Runtime.commits`` is ``None``): every ARCH-C03 route is a typed 503.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Mapping
from datetime import datetime
from secrets import token_hex
from threading import Lock
from typing import Any, Final

from engine.canonical_commits import (
    ChangeProposal,
    CommitRefusal,
    GroupView,
    decode_proposal,
    group_dependencies,
    list_groups,
    read_group,
)
from engine.codec import D201_CONTRACTS_SHA256, D201_SCHEMA_ID, VersionRef
from engine.schemas import InstanceError, schema_validator
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldError,
    Invocation,
    OwnerResult,
    Progress,
    Ref,
)
from ..held_records import HeldRecords, held_records
from ..registration import GrantScope
from ..resources import E201, history_page, page, query_parameters, wire_time
from .store import CommitStore

COMMITS_PURPOSE: Final = "canonical commits"
COMMAND: Final = "e201_canonical_commit"
READS: Final = ("arch_c03_1", "arch_c03_2", "arch_c03_3", "arch_c03_4")
OUTBOX_SCHEMA: Final = "urn:enargeia:schema:G2:outbox"
WRITER_DISPLAY: Final = "the canonical transaction"
_E201_ID_MAX: Final = 256
_PLACE: Final = "list-place-"
_PLACE_NAME: Final = re.compile(_PLACE + "[0-9a-f]{64}")
CURSOR_RESET: Final = "This list cannot be continued here any more: read it again from the start."
LOOKED_MAX: Final = 1000  # groups that one page looks at, when open repairs hold most of them
WEIGHED_MAX: Final = 20_000  # records of these groups that it asks about: a receipt may have 5,000
PLACES_EACH: Final = 50  # unfinished lists that one process remembers of one caller
CALLERS_MAX: Final = 1000  # and of how many callers
_STATUS: Final = {
    "invalid": ("invalid_semantics", 422),
    "conflict": ("conflict", 409),
    "stale": ("conflict", 409),
    "absent": ("absent", 404),
    "forbidden": ("forbidden", 403),
    "unavailable": ("current_authority_unknown", 503),
}
_SPECIFIC: Final = {
    "proposal_shape": ("invalid_request", 400),
    "nul_character": ("invalid_request", 400),
    "policy_epoch_changed": ("stale_version", 412),
    "subtype_unavailable": ("dependency_unavailable", 503),
    "commit_refused": ("dependency_unavailable", 503),
}


def refusal(error: CommitRefusal, proposal: ChangeProposal | None = None) -> CommandRefusal:
    """The closed Problem of a kernel refusal (module docstring). A missing or future cut is named
    at its own input-vector entry (``/input/effect/input_vector/<index>/sequence``, a JSON pointer
    into the submitted array); the kernel names cuts only in the change's own owning and read
    scopes (the permitted diagnostics, ADR-164 §1)."""
    code, status = _SPECIFIC.get(error.code) or _STATUS[error.disposition]
    errors = [FieldError("/input" + p, error.code) for p in error.pointers]
    vector = [scope for scope, _ in proposal.input_vector] if proposal is not None else []
    errors += [
        FieldError(
            f"/input/effect/input_vector/{vector.index(s)}/sequence"
            if s in vector
            else "/input/effect/input_vector",
            f"requires:{n}",
        )
        for s, n in error.cuts
    ]
    # Without a pointer the reason is named at the input itself: the caller's own records only,
    # never a name, count or digest of anything the caller cannot see.
    errors = errors or [FieldError("/input", error.code)]
    return CommandRefusal(code, status, error.code, field_errors=errors)


def _no_nul(*values: str | None) -> None:
    """A read identifier, cursor or filter holding a NUL names nothing a column can hold (400,
    as ADR-126)."""
    if any(v is not None and "\x00" in v for v in values):
        raise CommandRefusal("invalid_request", 400, "nul_character")


def receipt_ref(ref: VersionRef) -> Ref:
    return Ref(D201_SCHEMA_ID, ref.kind, ref.id, ref.version, ref.digest)


def _tenant(tenant_id: str | None) -> str:
    if tenant_id is None:
        raise CommandRefusal("forbidden", 403, "platform_scope_required")
    return tenant_id


class CommitsOwner:
    """The owner of the canonical commit command and the ARCH-C03 reads (module docstring)."""

    def __init__(self, store: CommitStore, operations: Catalog) -> None:
        self.store = store
        self.operations = operations
        self.places = _Places()

    def provides(self, operation_id: str) -> bool:
        """Whether this runtime serves ``operation_id``: the reads always, the commit only with an
        installed subtype validator."""
        if operation_id == COMMAND:
            return bool(self.store.validators)
        return operation_id in READS

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with the commit handler under the canonical-commits purpose, when a
        subtype validator is installed; else unchanged (the command stays uninstalled)."""
        if not self.provides(COMMAND):
            return registry
        return registry.with_handler(COMMAND, self.commit, purpose=COMMITS_PURPOSE)

    # --- the command ------------------------------------------------------------------------

    def commit(self, invocation: Invocation) -> OwnerResult:
        """``e201_canonical_commit``: accept one canonical change atomically (TX-A)."""
        tenant = _tenant(invocation.tenant_id)
        try:
            proposal = decode_proposal(invocation.input)
        except CommitRefusal as error:
            raise refusal(error) from None
        if proposal.root_budget_id != invocation.context.guard.budget_root_id:
            raise CommandRefusal(
                "invalid_semantics", 422, "budget_root_differs",
                field_errors=[FieldError("/input/effect/root_budget_id", "budget_root_differs")],
            )  # fmt: skip
        if len(f"receipt:{proposal.group_id}") > _E201_ID_MAX:
            raise CommandRefusal(
                "invalid_semantics", 422, "identifier_too_long",
                field_errors=[FieldError("/input/effect/group_id", "identifier_too_long")],
            )  # fmt: skip
        try:
            accepted = self.store.accept(proposal, tenant)
        except CommitRefusal as error:
            raise refusal(error, proposal) from None
        target = receipt_ref(accepted.receipt_ref)
        count = len(accepted.members)
        return OwnerResult(
            target_ref=target,
            job_id=None,
            producer_state="succeeded",  # a replay reports the same completed effect
            progress=Progress(count, count, "commit group member", None),
            result_refs=(target,),
            audit_ref=Ref(E201, "AuditRecord", invocation.command_id),
        )

    # --- reads ------------------------------------------------------------------------------

    def read(
        self, operation_id: str, grant: GrantScope, identifier: str, query: Mapping[str, str],
        now: datetime,
    ) -> dict[str, Any]:  # fmt: skip
        """One of the four reads for ``grant`` (already checked for ``operation_id``)."""
        tenant = _tenant(grant.tenant_id)
        cursor, limit, only = query_parameters(query)
        _no_nul(identifier, cursor, only)
        if operation_id == "arch_c03_1":
            return self.store.read(
                tenant, lambda conn: self._list(conn, grant, cursor, limit, only)
            )

        def snapshot(conn: Any) -> tuple[GroupView | None, list[Any] | None]:
            held = held_records(self.store.holds, conn, tenant)
            found = _told(conn, held, tenant, identifier)
            if found is None or operation_id != "arch_c03_4":
                return found, None
            edges = group_dependencies(conn, found)
            return found, None if edges is None or _names_held(held, found, edges) else edges

        view, edges = self.store.read(tenant, snapshot)
        if view is None:
            raise CommandRefusal("absent", 404, "commit_group_absent")
        if operation_id == "arch_c03_2":
            return {"state": self._state(view, grant, now), "document": dict(view.receipt)}
        if operation_id == "arch_c03_3":
            return history_page(_history(view), cursor, limit, only, grant, "CommitGroupHistory")
        return _dependencies(edges, cursor, limit, grant)

    def _list(
        self, conn: Any, grant: GrantScope, cursor: str | None, limit: int, only: str | None
    ) -> dict[str, Any]:
        tenant = _tenant(grant.tenant_id)
        held = held_records(self.store.holds, conn, tenant)
        after = self.places.behind(grant, only, cursor) if cursor is not None else None
        if after is None and cursor is not None:
            if _told(conn, held, tenant, cursor) is None:
                raise CommandRefusal("invalid_request", 400, "cursor_parameter")
            after = cursor
        told, looked, weighed = list[GroupView](), 0, 0
        more, enough = True, False
        while more and not enough and len(told) <= limit:  # one more: a cursor is a told group
            groups, more = list_groups(conn, tenant, scope_id=only, after=after, limit=limit + 1)
            for group in groups:
                enough = looked >= LOOKED_MAX or weighed >= WEIGHED_MAX
                if enough or len(told) > limit:
                    break
                is_held, weight = held.weighed(group)
                looked, weighed, after = looked + 1, weighed + weight, group.group_id
                told += [] if is_held else [group]
        following = None
        if len(told) > limit:
            following = told[limit - 1].group_id
        elif enough and after is not None:
            at_told = bool(told) and told[-1].group_id == after
            following = after if at_told else self.places.keep(grant, only, after)
        items = [dict(g.receipt) for g in told[:limit]]
        return page(items, following, [], grant, "CommitGroupPage")

    def _state(self, view: GroupView, grant: GrantScope, now: datetime) -> dict[str, Any]:
        owed = [o for o, state in view.outboxes if state != "done"]
        return {
            "ref": receipt_ref(view.receipt_ref).wire(),
            "etag": view.receipt_ref.digest,
            "lifecycle": "accepted",
            "observed_at": wire_time(now),
            "policy_epoch": grant.policy_epoch,
            "availability": "available",
            "omissions": ["publication_owed"] if owed else [],
            "actions": [],
            "links": [
                {"rel": "history", "operation_id": "arch_c03_3", "resource_id": view.group_id},
                {"rel": "dependencies", "operation_id": "arch_c03_4", "resource_id": view.group_id},
            ],
        }


class _Places:
    """Where a list goes on that ended behind a withheld group: its cursor is a random name of the
    place, good for this process, this caller and this filter, so that it tells of no group. Each
    caller has places of their own, and the caller who made none for the longest time is forgotten
    first. One that is not remembered is the explicit reset, and so is another caller's: the list
    is read again from the start."""

    def __init__(self) -> None:
        self._of: OrderedDict[tuple[Any, ...], OrderedDict[str, tuple[str | None, str]]]
        self._of = OrderedDict()
        self._lock = Lock()

    def keep(self, grant: GrantScope, only: str | None, after: str) -> str:
        name = f"{_PLACE}{token_hex(32)}"
        with self._lock:
            mine = self._of.setdefault(_caller(grant), OrderedDict())
            self._of.move_to_end(_caller(grant))
            mine[name] = (only, after)
            if len(mine) > PLACES_EACH:
                mine.popitem(last=False)
            if len(self._of) > CALLERS_MAX:
                self._of.popitem(last=False)
        return name

    def behind(self, grant: GrantScope, only: str | None, cursor: str) -> str | None:
        """The place that ``cursor`` names. ``None``: it is not the name of one."""
        if not _PLACE_NAME.fullmatch(cursor):
            return None
        with self._lock:
            mine = self._of.get(_caller(grant))
            found = None if mine is None else mine.get(cursor)
        if found is None:
            raise CommandRefusal("expired", 410, "cursor_reset", detail=CURSOR_RESET,
                                 next_operation_ids=("arch_c03_1",))  # fmt: skip
        filtered, after = found
        if filtered != only:
            raise CommandRefusal("invalid_request", 400, "cursor_parameter")
        return after


def _caller(grant: GrantScope) -> tuple[Any, ...]:
    return grant.principal_id, grant.tenant_id, grant.realm


def _told(conn: Any, held: HeldRecords, tenant_id: str, group_id: str) -> GroupView | None:
    """The tenant's group, unless an open repair names it."""
    found = read_group(conn, tenant_id, group_id)
    return None if found is None or held.group(found) else found


def _names_held(held: HeldRecords, view: GroupView, edges: list[Any]) -> bool:
    """Whether a repair names either end of an edge. One that is no edge is the page's to refuse."""
    scopes = [scope for scope, _ in view.members]
    for edge in filter(_lineage_edge, edges):
        ends = [
            (r["kind"], r["id"], r.get("version") or "") for r in (edge["child"], edge["parent"])
        ]
        if held.any_of(ends, {*scopes, edge["parent_scope"]}):
            return True
    return False


def _history(view: GroupView) -> list[dict[str, Any]]:
    """The group's immutable outcomes as E201 ``HistoryEntry`` values; each names the member
    outboxes still owed."""
    effect = VersionRef.from_json(view.receipt["effect_ref"])
    attempt = VersionRef.from_json(view.receipt["attempt_ref"])
    owed = [Ref(OUTBOX_SCHEMA, "Outbox", o).wire() for o, state in view.outboxes if state != "done"]
    return [
        {
            "sequence": sequence,
            "at": wire_time(at),
            "actor_display": WRITER_DISPLAY,
            "action": f"canonical change {outcome}",
            "before_ref": None,
            "after_ref": receipt_ref(view.receipt_ref).wire(),
            "operation_id": COMMAND,
            "evidence_refs": [receipt_ref(effect).wire(), receipt_ref(attempt).wire()],
            "outstanding_obligation_refs": owed,
        }
        for sequence, (outcome, _, at) in enumerate(view.outcomes)
    ]


def _dependencies(
    edges: list[Any] | None, cursor: str | None, limit: int, grant: GrantScope
) -> dict[str, Any]:
    """The accepted lineage edges, each a validated D201 ``LineageEdge``; an unretained or
    invalid lineage body is an unknown page, never an empty one."""
    if cursor is not None and not cursor.isdecimal():
        raise CommandRefusal("invalid_request", 400, "cursor_parameter")
    start = int(cursor or 0)
    if edges is None or not all(_lineage_edge(e) for e in edges):
        unknown = page([], None, ["lineage_unavailable"], grant, "LineageEdgePage")
        return unknown | {"completeness": "unknown"}
    shown = edges[start : start + limit]
    more = str(start + limit) if start + limit < len(edges) else None
    return page(shown, more, [], grant, "LineageEdgePage")


def _lineage_edge(edge: Any) -> bool:
    try:
        return (
            schema_validator()
            .validate(
                edge,
                D201_SCHEMA_ID,
                "/$defs/LineageEdge",
                version="1",
                digest=D201_CONTRACTS_SHA256,
            )
            .valid
        )
    except InstanceError:
        return False


def read_commits(
    service: CommandService,
    owner: CommitsOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve one ARCH-C03 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, COMMITS_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "canonical_commits_unavailable")
    return owner.read(operation_id, grant, identifier, query, now)
