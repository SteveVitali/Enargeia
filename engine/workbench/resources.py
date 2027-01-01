"""The E201 resource read shapes every workbench operation owner projects into.

One place for what the owners' reads share: the wire time, the content digest of a projected
document, the bounded E201 page (``items``, ``next_cursor``, ``snapshot_ref``, ``completeness``,
``omission_codes``, ``policy_epoch``), the closed ``cursor``/``limit``/``filter_ref`` query of a
list or history read, a history page by sequence, and one ``ActionAvailability`` under the caller's
exact scoped permission (``disabled``/``permission_denied`` when the grant lacks the operation or
its permission), the JSON form of an exact decimal (``servable``), and the history pseudonym of
another principal (``actor_display``: keyed by a process-local secret and scoped to the reader's
tenant and realm, so it neither discloses nor confirms a principal ID and never links one across
tenants, ADR-124 §6). Django-free.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Final

from engine.codec import CodecError, encode, parse
from engine.security import DigestKey

from .capability_catalog import Catalog
from .commands import CommandRefusal, Ref
from .registration import GrantScope

E201: Final = "urn:enargeia:phase2:E201:contracts:1"
ID_MAX: Final = 256  # of every E201 identifier
LIMIT_DEFAULT: Final = 50
LIMIT_MAX: Final = 200
_QUERY: Final = frozenset({"cursor", "limit", "filter_ref"})


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _exact(value: Any) -> Any:
    """``value`` with each binary float as the decimal it is written as (the codec encodes no
    float)."""
    if isinstance(value, float):
        return Decimal(repr(value))
    if isinstance(value, Mapping):
        return {name: _exact(member) for name, member in value.items()}
    if isinstance(value, list | tuple):
        return [_exact(member) for member in value]
    return value


def servable(value: Any) -> Any:
    """``value`` with each exact decimal as the JSON float exactly equal to it (the shared JSON
    response encoder has no exact decimal), refused 503 ``exact_number_unservable`` when there is
    none: never a different number (ADR-183 §9, ADR-185)."""
    if type(value) is Decimal:
        converted = float(value)
        if Decimal(converted) != value:
            raise CommandRefusal("dependency_unavailable", 503, "exact_number_unservable")
        return converted
    if isinstance(value, Mapping):
        return {k: servable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [servable(v) for v in value]
    return value


def digest_of(value: Any) -> str:
    return hashlib.sha256(encode(_exact(value))).hexdigest()


def path_name(node: tuple[str, str, str]) -> str:
    """The path identifier of the artifact ``(kind, ID, version)``: base64url of its canonical JSON.
    An E201 path carries one ``{id}`` of one segment, a stored ID may hold any character, and an ID
    without its version would name a history, not an artifact. Refused 503 where no path could carry
    it: it is never cut to fit."""
    name = base64.urlsafe_b64encode(encode(list(node))).decode().rstrip("=")
    if len(name) > ID_MAX:
        raise CommandRefusal("dependency_unavailable", 503, "identifier_too_long")
    return name


def named_by(identifier: str) -> tuple[str, str, str] | None:
    """The artifact that ``identifier`` names, if ``path_name`` writes it exactly so."""
    if not 1 <= len(identifier) <= ID_MAX:
        return None
    try:
        padded = identifier + "=" * (-len(identifier) % 4)
        node = parse(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, CodecError, ValueError):
        return None
    if not isinstance(node, list) or len(node) != 3 or not all(type(n) is str for n in node):
        return None
    kind, name, version = map(str, node)
    if "\x00" in kind + name + version or path_name((kind, name, version)) != identifier:
        return None
    return kind, name, version


def page(
    items: list[dict[str, Any]],
    next_cursor: str | None,
    omissions: list[str],
    grant: GrantScope,
    kind: str,
) -> dict[str, Any]:
    """The bounded E201 page around ``items``."""
    snapshot = Ref(
        E201,
        kind,
        f"{kind}:{digest_of(items)[:16]}",
        grant.policy_epoch,
        digest_of({"items": items, "next": next_cursor}),
    )
    return {
        "items": items,
        "next_cursor": next_cursor,
        "snapshot_ref": snapshot.wire(),
        "completeness": "partial" if omissions else "complete_in_frame",
        "omission_codes": omissions,
        "policy_epoch": grant.policy_epoch,
    }


PSEUDONYM_PURPOSE: Final = "workbench history pseudonym"


def actor_display(actor_id: str, reader: GrantScope, key: DigestKey) -> str:
    """The reader's own actions say ``you``; another principal is a pseudonym under ``key`` (a
    process-local secret, never a committed or derivable value), scoped to the reader's tenant
    and realm: stable for that reader's tenant while the process lives, unlinkable across
    tenants, and no confirmation oracle for a guessed principal ID."""
    if actor_id == reader.principal_id:
        return "you"
    scoped = encode([reader.tenant_id, reader.realm, actor_id]).decode()
    return "principal " + key.digest(PSEUDONYM_PURPOSE, scoped)[:12]


def query_parameters(query: Mapping[str, str]) -> tuple[str | None, int, str | None]:
    """``(cursor, limit, filter_ref)`` of a list or history read (400 on any other query)."""
    if set(query) - _QUERY:
        raise CommandRefusal("invalid_request", 400, "query_parameters")
    for name in ("cursor", "filter_ref"):
        value = query.get(name)
        if value is not None and not 1 <= len(value) <= 256:
            raise CommandRefusal("invalid_request", 400, f"{name}_parameter")
    raw = query.get("limit", str(LIMIT_DEFAULT))
    if not raw.isdecimal() or not 1 <= int(raw) <= LIMIT_MAX:
        raise CommandRefusal("invalid_request", 400, "limit_parameter")
    return query.get("cursor"), int(raw), query.get("filter_ref")


def page_window(
    keys: Sequence[str], cursor: str | None, limit: int, only: str | None
) -> tuple[list[str], str | None]:
    """The resource IDs one list page shows and its next cursor: ``cursor`` is the last ID shown
    (410 once it is no longer listed) and ``only`` keeps the one ID ``filter_ref`` names."""
    kept = [key for key in keys if only is None or key == only]
    start = 0
    if cursor is not None:
        if cursor not in kept:
            raise CommandRefusal("expired", 410, "cursor_expired")
        start = kept.index(cursor) + 1
    shown = kept[start : start + limit]
    return shown, shown[-1] if shown and start + limit < len(kept) else None


def history_page(
    entries: list[dict[str, Any]],
    cursor: str | None,
    limit: int,
    only: str | None,
    grant: GrantScope,
    kind: str,
    omissions: list[str] | None = None,
) -> dict[str, Any]:
    """History pages by sequence: ``cursor`` is the last shown sequence; ``filter_ref`` keeps
    entries whose evidence or after-ref names that ID; ``omissions`` mark a partial page."""
    if cursor is not None and not cursor.isdecimal():
        raise CommandRefusal("invalid_request", 400, "cursor_parameter")
    kept = [
        e
        for e in entries
        if (cursor is None or e["sequence"] > int(cursor))
        and (only is None or only in {r["id"] for r in [*e["evidence_refs"], e["after_ref"]] if r})
    ]
    shown = kept[:limit]
    more = str(shown[-1]["sequence"]) if len(kept) > limit else None
    return page(shown, more, [*(omissions or [])], grant, kind)


def permitted(catalog: Catalog, grant: GrantScope, operation_id: str) -> bool:
    return (
        operation_id in grant.operations
        and catalog.operation(operation_id).permission in grant.permissions
    )


def action(
    catalog: Catalog,
    grant: GrantScope,
    operation_id: str,
    blocked: str | None,
    owner_role: str,
    prerequisites: Sequence[Ref] = (),
) -> dict[str, Any]:
    """One E201 ``ActionAvailability`` under the caller's exact scoped permission."""
    if not permitted(catalog, grant, operation_id):
        state, reason = "disabled", "permission_denied"
    elif blocked is not None:
        state, reason = "blocked", blocked
    else:
        state, reason = "available", None
    return {
        "operation_id": operation_id,
        "state": state,
        "reason_code": reason,
        "prerequisite_refs": [ref.wire() for ref in prerequisites],
        "owner_role": owner_role,
        "precondition_operation_id": "e201_precondition_read",
    }
