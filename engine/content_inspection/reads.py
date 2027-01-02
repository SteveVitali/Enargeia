"""Who may be told of accepted content, and its exact bodies (ADR-308).

**Who may be told.** Content is told of while every record of its change may be: each assertion by
the use it was accepted under, each attachment by the uses of the change and with the assertion it
supports, each relation plan with the assertion that is its effect, and the change itself by its own
``derive`` uses in every scope it wrote. An open repair
that holds one of the records holds all, and so does one that names the manifest, a partition,
another artifact that the change accepted or its receipt (``UsesNow``, ADR-310 §2). It is judged
twice: by the stored rows in the snapshot it comes from, and by ``released`` with the current
witness and a fresh clock, once everything is read. Content that is not told, another tenant's,
content that is only staged and one that never was are the same ``absent``. Where nobody can say, it
is ``unavailable``; but one use that was read and has ended says no, whatever else could not be
read.

**What is told.** The stored body itself. Its digest is computed again and its owner compares it: a
partition with its entry in the manifest, a whole commit as the one union. Every record that a body
names must be one that was judged. A body that is no longer kept, or that no longer agrees, is
refused by a code, never replaced. Only the inspection of a commit says how many partitions are
missing, and then that the whole was not compared.

Reads take no lock and change nothing; ``released`` lets the control witness lock its rows.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, UseGate, conforms, plain_copy
from engine.canonical_content import (
    CATEGORIES,
    COUNT_NAMES,
    MANIFEST_KIND,
    PARTITION_KIND,
    ContentInspection,
    ContentLimits,
    Resolved,
    decode_manifest,
    decode_partition,
    effect_key,
    kept_partitions,
    verify_partition,
)
from engine.codec import CodecError, SubjectError, VersionRef, encode, owner_digest
from engine.normalization import ReleaseHolds, UsesNow, Verdict, every, last_pass
from engine.schemas import D202
from engine.semantic_eligibility import ObservedControl, StoredControls

from .records import (
    ATTACHMENT,
    Attached,
    Change,
    Connection,
    ContentRecords,
    Doc,
    Node,
    Partly,
    Stored,
    Under,
    refuse,
    require,
)

ABSENT: Final = "content_absent"
UNKNOWN: Final = "content_unknown"
UNSTATED: Final = "content_use_unstated"
# The kinds of which it is known who may be told: the change that accepted one says it.
KINDS: Final = (MANIFEST_KIND, PARTITION_KIND, ATTACHMENT)
_PROFILE: Final = "logical-artifact/1"
_EFFECTS, _SUPPORT = "assertion_effects", "support_attachments"
_PLANS: Final = "relation_plans"
_JUDGED: Final = (_EFFECTS, _SUPPORT, _PLANS)  # of these a landed owner says who may be told
_ENDS: Final = ("first_effect_key", "last_effect_key")
_MISSING: Final = "partition_unavailable"
_CHANGES: Final[tuple[type[Change | Partly], ...]] = (Change, Partly)


@dataclass(frozen=True, slots=True)
class CommitContent:
    """The whole content of one commit. ``kept``: of each partition, in the manifest's order,
    whether its exact body is still there; ``whole``: the owner compared all of it again."""

    change: Change
    manifest: VersionRef
    body: Doc = field(repr=False)
    kept: tuple[bool, ...]
    whole: bool


@dataclass(frozen=True, slots=True)
class PartitionBody:
    change: Change
    ref: VersionRef
    body: Doc = field(repr=False)


@dataclass(frozen=True, slots=True)
class Bytes:
    """The canonical JSON of one stored body: the bytes whose logical digest ``ref`` states."""

    change: Change
    ref: VersionRef
    data: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class AcceptedContent:
    """The reader (module docstring)."""

    records: ContentRecords
    use: UseGate | None
    controls: StoredControls
    holds: ReleaseHolds | None

    def reading(self, conn: Connection, tenant_id: str, now: datetime) -> Reading:
        """One read-only pass over the store at ``now``, by the stored rows alone."""
        return Reading(self.records, conn, tenant_id, self._uses(conn, tenant_id, now, False, {}))

    def released(
        self, conn: Connection, tenant_id: str, change: Change,
        clock: Callable[[Connection], datetime],
    ) -> datetime:  # fmt: skip
        """Refuse unless all of ``change`` may be told now; the moment it was judged at. A deadlock
        or a serialization failure stays itself: the caller judges all of it again."""
        scopes: dict[str, ObservedControl | None] = {}

        def uses() -> UsesNow:
            return self._uses(conn, tenant_id, clock(conn), True, scopes)

        last = last_pass(uses, (under.scope_id for under in change.under))
        require_told(last, change.under, change.content)
        return last.now

    def _uses(
        self, conn: Connection, tenant_id: str, now: datetime, witnessed: bool,
        scopes: dict[str, ObservedControl | None],
    ) -> UsesNow:  # fmt: skip
        return UsesNow(self.use, self.controls, self.holds, conn, tenant_id, now, witnessed, scopes)


def told(
    uses: UsesNow, under: Sequence[Under], content: Iterable[tuple[str, Node]]
) -> Verdict:  # fmt: skip
    """Whether all that rests on ``under``, and the ``content`` that holds it, may be told. Each use
    is judged, and each record is asked about once, however many uses let it out, whatever the
    others say. Under no use at all nobody can say it."""
    verdicts: list[Verdict] = [] if under else [None]
    records = dict[Node, None]()
    for one in under:
        verdicts.append(None if one.use is None else uses.current(one.use, one.scope_id))
        records.update(dict.fromkeys(one.nodes))
    verdicts += map(uses.free, records)
    return every([*verdicts, *(uses.unnamed(node, scope) for scope, node in content)])


def require_told(
    uses: UsesNow, under: Sequence[Under], content: Iterable[tuple[str, Node]]
) -> None:  # fmt: skip
    verdict = told(uses, under, content)
    if verdict is False:
        raise refuse(ABSENT, "absent")
    require(verdict is True, UNKNOWN)


class Reading:
    """What one snapshot holds."""

    def __init__(
        self, records: ContentRecords, conn: Connection, tenant_id: str, uses: UsesNow
    ) -> None:
        self.records, self.conn, self.tenant_id, self.uses = records, conn, tenant_id, uses
        # the change once it may be told: whatever is refused after that says that it is there
        self.judged: Change | None = None

    def commit(self, group_id: str) -> CommitContent:
        """The whole content that the group accepted."""
        change = self._told(group_id)
        manifest, body = self._manifest(change)
        found = _asked(lambda: self.records.inspected(self.conn, self.tenant_id, manifest),
                       ContentInspection)  # fmt: skip
        if found is None or found.manifest != manifest:
            raise refuse(UNKNOWN, "unavailable", manifest.id)
        if found.structural == "verified":
            entries = _entries(body)
            parts = {
                (p.ref.kind, p.ref.id, p.ref.version): (p.scope_id, p.accepted_sequence)
                for p in found.partitions
            }
            same = len(found.partitions) == len(entries) and all(
                parts.get(node) == change.artifacts[node] for node in entries
            )
            require(same, UNKNOWN, manifest.id)  # another answer than what was asked for
            return CommitContent(change, manifest, body, (True,) * len(entries), True)
        require(found.structural == _MISSING, found.structural, manifest.id)
        kept = kept_partitions(body, lambda ref: self._kept(change, ref), ContentLimits())
        require(not all(kept), UNKNOWN, manifest.id)  # the two readings disagree
        return CommitContent(change, manifest, body, kept, False)

    def partition(self, node: Node) -> PartitionBody:
        """One whole partition, exactly as the manifest of its commit pins it."""
        if node[0] != PARTITION_KIND:
            raise refuse(ABSENT, "absent")
        return PartitionBody(*self._accepted(node))

    def artifact(self, node: Node) -> Bytes:
        """The bytes of one content artifact (``KINDS``)."""
        if node[0] not in KINDS:
            raise refuse(ABSENT, "absent")
        change, ref, body = self._accepted(node)
        return Bytes(change, ref, encode(dict(body)))

    # --- who may be told ------------------------------------------------------------------------

    def _told(self, group_id: str | None) -> Change:
        change: Change | Partly | None = None
        if group_id is not None:
            try:
                change = _asked(
                    lambda: self.records.change(self.conn, self.tenant_id, group_id), *_CHANGES
                )
            except CommitRefusal:  # rows that say who may be told differ: nobody can say it
                raise refuse(UNKNOWN, "unavailable") from None
        if change is None:
            raise refuse(ABSENT, "absent")
        if isinstance(change, Partly):
            no = told(self.uses, change.under, change.artifacts) is False
            raise refuse(ABSENT, "absent") if no else refuse(UNKNOWN, "unavailable")
        require_told(self.uses, change.under, change.content)
        self.judged = change
        return change

    def _accepted(self, node: Node) -> tuple[Change, VersionRef, Doc]:
        change = self._told(_asked(lambda: self.records.accepting(self.conn, node), str))
        ref, whole = self._manifest(change)
        if node == change.manifest:
            return change, ref, whole
        stored = self._stored(change, node)
        body = exact(stored)
        if node[0] == PARTITION_KIND:
            verify_partition(whole, stored.ref, lambda _: Resolved("", body), ContentLimits())
            _require_judged(change, decode_partition(body))
        else:
            require(conforms(dict(body), D202, ATTACHMENT), "attachment_body_differs", node[1])
            _require_judged(change, {_SUPPORT: [body]})
        return change, stored.ref, body

    # --- the exact bodies -----------------------------------------------------------------------

    def _manifest(self, change: Change) -> tuple[VersionRef, Doc]:
        """The manifest of the change, whose records are those that were judged, no more and no
        fewer."""
        stored = self._stored(change, change.manifest)
        body = decode_manifest(exact(stored))
        counts = _counts(body)
        judged = dict.fromkeys(COUNT_NAMES.values(), 0) | {
            COUNT_NAMES[_EFFECTS]: len(change.effects),
            COUNT_NAMES[_SUPPORT]: len(change.attachments),
            COUNT_NAMES[_PLANS]: len(change.plans),
        }
        for category in CATEGORIES:
            if category not in _JUDGED:
                require(counts[COUNT_NAMES[category]] == 0, UNSTATED, category)
        require(counts == judged, "accepted_rows_differ", change.group_id)
        if body["storage_form"] == "inline":
            _require_judged(change, body)
        else:  # an entry names the first and last record of its partition
            named = {e[k] for e in body["partitions"] for k in _ENDS}
            require(named <= _keys(change), "accepted_rows_differ", change.group_id)
            own = all(node in change.artifacts for node in _entries(body))
            require(own, "partition_of_another_commit", change.group_id)
        return stored.ref, body

    def _stored(self, change: Change, node: Node) -> Stored:
        found = _asked(
            lambda: self.records.artifact(self.conn, node, sorted(change.members)), Stored
        )
        if found is None:
            raise refuse(UNKNOWN, "unavailable", node[1])
        return found

    def _kept(self, change: Change, ref: VersionRef) -> Resolved | None:
        """The exact body of one partition, if it is there. One that differs is refused."""
        node = (ref.kind, ref.id, ref.version)
        found = _asked(
            lambda: self.records.artifact(self.conn, node, sorted(change.members)), Stored
        )
        return None if found is None or found.body is None else Resolved("", exact(found))


def exact(stored: Stored) -> Doc:
    """The body, if it is the one its reference names and the codec can still say so. A body with
    a fraction reads back as binary numbers, which have no exact digest (D-DATA02D-7)."""
    require(stored.body is not None, "content_not_kept", stored.ref.id)
    body = plain_copy(stored.body, "content_body_differs")
    require(stored.profile == _PROFILE, "content_digest_unknown", stored.ref.id)
    try:
        digest = owner_digest(_PROFILE, body).hex
    except (CodecError, SubjectError):
        raise refuse("content_not_exact", "unavailable", stored.ref.id) from None
    same = digest == stored.ref.digest and body.get("artifact") == stored.ref.to_json()
    require(same, "content_body_differs", stored.ref.id)
    return body


def _counts(manifest: Doc) -> dict[str, int]:
    if manifest["storage_form"] == "partitioned":
        return dict(manifest["total_counts"])
    return {COUNT_NAMES[category]: len(manifest[category]) for category in CATEGORIES}


def _keys(change: Change) -> set[str]:
    """The effect keys of the records that were judged."""
    support = [(ATTACHMENT, one.attachment_id, one.version) for one in change.attachments]
    versioned = [(_SUPPORT, node) for node in support] + [(_PLANS, node) for node in change.plans]
    return {effect_key(_EFFECTS, {"effect_id": name}) for name in change.effects} | {
        effect_key(category, {"artifact": dict(zip(("kind", "id", "version"), node, strict=True))})
        for category, node in versioned
    }


def _require_judged(change: Change, body: Mapping[str, Any]) -> None:
    """Refuse a body that names a record which is not among those that were judged."""
    effects = {item["effect_id"] for item in body.get(_EFFECTS, ())}
    support = {
        Attached(item["artifact"]["id"], item["artifact"]["version"], item["assertion_ref"]["id"],
                 item["assertion_ref"]["version"])
        for item in body.get(_SUPPORT, ())
    }  # fmt: skip
    plans = {tuple(item["artifact"][n] for n in ("kind", "id", "version"))
             for item in body.get(_PLANS, ())}  # fmt: skip
    edges = {(item["effect"] or {}).get("effect_id") for item in body.get(_PLANS, ())}
    for category in CATEGORIES:
        if category not in _JUDGED:
            require(not body.get(category), UNSTATED, category)
    judged = effects | edges <= change.effects and support <= change.attachments
    judged = judged and plans <= set(change.plans)
    require(judged, "accepted_rows_differ", change.group_id)


def _entries(manifest: Doc) -> list[Node]:
    """The partitions that the manifest pins, in its order."""
    if manifest["storage_form"] != "partitioned":
        return []
    refs = (entry["partition_ref"] for entry in manifest["partitions"])
    return [(ref["kind"], ref["id"], ref["version"]) for ref in refs]


def _asked[T](ask: Callable[[], T | None], *kinds: type[T]) -> T | None:
    """What the store says. Whatever else it answers or raises, it said nothing."""
    try:
        found = ask()
    except (CommitRefusal, psycopg.Error):
        raise
    except Exception:
        raise refuse(UNKNOWN, "unavailable") from None
    require(found is None or type(found) in kinds, UNKNOWN)
    return found


__all__ = [
    "ABSENT",
    "KINDS",
    "UNKNOWN",
    "UNSTATED",
    "AcceptedContent",
    "Bytes",
    "CommitContent",
    "PartitionBody",
    "Reading",
]
