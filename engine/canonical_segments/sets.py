"""The sealed sets of one scope, as the database has them (ADR-335).

A set is one range of commits. The sets of a scope follow each other from its first commit, with no
gap and no overlap, so "what is in no set" is never confused with "what there is not". Membership is
told by ``segment_member`` at the last commit of the range, and the set's manifest says the same:
where one of them says something else, the scope's sets are unavailable. Nothing is ever found by
listing a store.

A tenant that has no set in the scope is told that, whether or not another one has.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef, owner_digest

from .accepted import Connection, Range
from .layouts import FORMAT, INDEXES, KINDS, LAYOUT_DIGEST, MEDIA_TYPE
from .record_store import MANIFEST, VALIDATION, read_records

Doc = Mapping[str, Any]
ADD: Final = "add"  # the one membership that is written and read here (``replace_physical``: 182)
AVAILABLE: Final = "verified"


@dataclass(frozen=True, slots=True)
class Segment:
    """One file of a sealed set, as its manifest names it. ``available``: whether the database says
    that the object and the copy that was verified are there to be read."""

    kind: str
    segment_id: str
    object_id: str
    location: str
    provider_version: str | None
    sha256: str
    byte_length: int
    records: int
    semantic_digest: str
    store_id: str
    available: bool


@dataclass(frozen=True, slots=True)
class SegmentSet:
    """``plan``: the recorded attempt whose files these are."""

    set_id: str
    asked: Range
    manifest: VersionRef
    plan: VersionRef
    segments: Mapping[str, Segment]
    _body: Doc = field(repr=False)

    @property
    def left_out(self) -> dict[str, int]:
        """How many records the range accepted that no file here holds, by kind."""
        return dict(self._body["left_out"])

    def body(self) -> dict[str, Any]:
        return dict(self._body)


def set_id_of(tenant_id: str, asked: Range) -> str:
    """The identity of the work: whoever does it, and however often."""
    work: dict[str, Any] = {
        "artifact": {"kind": "SegmentSetWork", "id": tenant_id, "version": "1"},
        "scope_id": asked.scope_id, "after": asked.after, "upto": asked.upto, "format": FORMAT,
    }  # fmt: skip
    return f"segments-{owner_digest('logical-artifact/1', work).hex}"


_MEMBERS: Final = (
    b"SELECT s.segment_id, n.knowledge_sequence, n.membership, s.kind, s.record_count,"
    b" s.semantic_digest, s.validator_digest, s.index_manifest_digest, s.validation_receipt_id,"
    b" s.schema_uri, s.schema_version, o.object_id, o.digest, o.digest_subject, o.byte_length,"
    b" o.media_type, o.retention_ref, o.state FROM engine_p2.segment_member n"
    b" JOIN engine_p2.canonical_segment s ON s.segment_id = n.segment_id"
    b" JOIN engine_p2.object_representation o ON o.object_id = s.object_id"
    b" WHERE n.scope_id = %s ORDER BY n.knowledge_sequence LIMIT %s"
)
_COPIES: Final = (
    b"SELECT copy_id, object_id, store_id, opaque_location, provider_version, retention_ref, state"
    b" FROM engine_p2.object_copy WHERE copy_id = ANY(%s)"
)


def segment_facts(
    kind: str, planned: Doc, sha256: str, byte_length: int, records: int, semantic: str,
    store_id: str, provider_version: str | None,
) -> dict[str, Any]:  # fmt: skip
    """What a manifest and a validation say of one file."""
    return {
        "kind": kind, "segment_id": planned["segment_id"], "object_id": planned["object_id"],
        "copy_id": planned["copy_id"], "store_id": store_id, "location": planned["location"],
        "provider_version": provider_version, "sha256": sha256, "byte_length": byte_length,
        "records": records, "semantic_digest": semantic,
    }  # fmt: skip


def digest_subject(kind: str) -> str:
    return "index_segment" if kind in INDEXES else "canonical_segment"


def _expected(body: Doc, facts: Doc, manifest: VersionRef, schema: Doc) -> tuple[Any, ...]:
    """The rows of the one file, as the sealing transaction wrote them. ``schema``: the one by which
    the set was validated, which a later version of the document does not change."""
    return (
        facts["segment_id"], body["upto"], ADD, facts["kind"], facts["records"],
        facts["semantic_digest"], body["validator"]["digest"], manifest.digest,
        body["validation"]["id"], schema["id"], schema["version"], facts["object_id"],
        facts["sha256"],
        digest_subject(facts["kind"]), facts["byte_length"], MEDIA_TYPE, body["retention"]["id"],
    )  # fmt: skip


def read_sets(
    conn: Connection, tenant_id: str, scope_id: str, most: int
) -> tuple[SegmentSet, ...]:  # fmt: skip
    """Every sealed set of the scope in the order of its range, from the first commit without a gap.
    Refused: members, records, objects or copies that do not say the same. Only its own records
    decide whether the tenant has a set here: a file that none of them names is looked at once it
    has one."""
    manifests = read_records(conn, scope_id, MANIFEST, tenant_id, most)
    validations = read_records(conn, scope_id, VALIDATION, tenant_id, most)
    if not manifests and not validations:
        return ()
    members: dict[str, list[tuple[Any, ...]]] = {}
    for row in conn.execute(_MEMBERS, (scope_id, most * len(KINDS) + 1)).fetchall():
        members.setdefault(str(row[7]), []).append(tuple(row))
    listed = [s["copy_id"] for _, body in manifests.values() for s in body["segments"]]
    copies = {str(row[0]): tuple(row[1:]) for row in conn.execute(_COPIES, (listed,)).fetchall()}
    found = []
    for set_id, (ref, body) in manifests.items():
        named = validations.get(set_id)
        if named is None or named[0].to_json() != body["validation"]:
            raise _differ(set_id)
        if named[1]["segments"] != body["segments"]:
            raise _differ(set_id)
        schema = named[1]["schema_ref"]
        found.append(_set(ref, body, schema, members.pop(ref.digest, []), copies))
    if members or len(validations) != len(manifests):  # a file that no manifest here names
        raise _differ(scope_id)
    found.sort(key=lambda one: one.asked.after)
    _require_chain(scope_id, found)
    return tuple(found)


def has_members(conn: Connection, scope_id: str) -> bool:
    """Whether anybody has a sealed file in the scope: a question of the writer, and no answer to a
    tenant."""
    return bool(conn.execute(_MEMBERS, (scope_id, 1)).fetchall())


def _differ(name: str) -> CommitRefusal:
    return CommitRefusal("segment_records_differ", "unavailable", name)


def _require_chain(scope_id: str, found: Sequence[SegmentSet]) -> None:
    at, before = 0, None
    for one in found:
        if one.asked.after != at or one.body()["base"] != before:
            raise _differ(scope_id)
        at, before = one.asked.upto, one.manifest.to_json()


def _set(
    ref: VersionRef, body: Doc, schema: Doc, rows: list[tuple[Any, ...]],
    copies: Mapping[str, tuple[Any, ...]],
) -> SegmentSet:  # fmt: skip
    if (body["format"], body["layouts"]) != (FORMAT, LAYOUT_DIGEST):
        raise CommitRefusal("segment_format_unsupported", "unavailable", str(body["format"]))
    listed = body["segments"]
    if [s["kind"] for s in listed] != list(KINDS):
        raise _differ(ref.id)
    states = {str(row[0]): str(row[-1]) for row in rows}
    written = {_expected(body, s, ref, schema) for s in listed}
    if len(rows) != len(listed) or {row[:-1] for row in rows} != written:
        raise _differ(ref.id)
    segments = {}
    for s in listed:
        *where, state = copies.get(s["copy_id"], (None,))
        expected = [s["object_id"], s["store_id"], s["location"], s["provider_version"],
                    body["retention"]["id"]]  # fmt: skip
        if where != expected:
            raise _differ(ref.id)
        segments[s["kind"]] = Segment(
            s["kind"], s["segment_id"], s["object_id"], s["location"], s["provider_version"],
            s["sha256"], s["byte_length"], s["records"], s["semantic_digest"], s["store_id"],
            states[s["segment_id"]] == state == AVAILABLE,
        )  # fmt: skip
    asked = Range(body["scope_id"], body["after"], body["upto"])
    return SegmentSet(
        ref.id, asked, ref, VersionRef.from_json(body["plan"]), segments, body
    )  # fmt: skip


__all__ = [
    "ADD",
    "AVAILABLE",
    "Segment",
    "SegmentSet",
    "digest_subject",
    "has_members",
    "read_sets",
    "segment_facts",
    "set_id_of",
]
