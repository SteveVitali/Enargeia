"""The E201 answers about accepted content: ``ContentInspection``, the exact D202
``PartitionContent`` and ``ArtifactContentPage``, each with its state.

What E201 has no member for is in the state (ADR-309 §5, ADR-310): a manifest that no answer can
hold is ``null`` beside ``manifest_exceeds_the_response``, and its bytes are linked. There is no
validation receipt of its own: the receipt of the group that accepted the content stands for it,
because its validator ran inside that commit. An omission that takes nothing from the content leaves
it ``available``: a record that no path can name is not linked, ``accepted_commit`` is one member's
where a group has several, and a publication of the commit may still be owed.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.codec import VersionRef, selected_bytes_digest
from engine.content_inspection import Bytes, CommitContent, PartitionBody
from engine.schemas import D201, D202

from ..commands import CommandRefusal, Ref
from ..jobs import ENVELOPE_BYTES, RESPONSE_BYTES
from ..path_names import ID_MAX, path_name
from ..registration import GrantScope
from ..resources import digest_of, wire_time
from ..routes import CONTENT_ROUTES, addressable

COMMIT: Final = "e201_commit_content"
PARTITION: Final = "e201_content_partition"
PAGES: Final = "e201_artifact_content"
PARTITIONS_MAX: Final = 200  # E201 ``available_partition_refs``
CHUNK_BYTES: Final = 65_536  # E201 ``ArtifactContentPage``
MISSING: Final = "partitions_missing"
NOT_COMPARED: Final = "the_whole_content_was_not_compared"
TOO_LARGE: Final = "manifest_exceeds_the_response"
UNLINKED: Final = "a_record_has_a_name_that_no_path_can_carry_and_no_link"
SEVERAL: Final = "accepted_commit_names_one_of_several_members"
OWED: Final = "publication_owed"  # the word of the commit's own inspection
_RECEIPT, _HISTORY = "arch_c03_2", "arch_c03_3"  # of the commit itself
_PATHS: Final = {operation: path for path, _, operation in CONTENT_ROUTES}


def commit_content(
    found: CommitContent, start: int, cursor: str | None, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    """The inspection with the partitions from ``start`` on, ``PARTITIONS_MAX`` at most."""
    change, manifest = found.change, found.body
    partitioned = manifest["storage_form"] == "partitioned"
    entries = manifest["partitions"][start : start + PARTITIONS_MAX] if partitioned else []
    shown = [e for e, kept in zip(entries, found.kept[start:], strict=False) if kept]
    document: dict[str, Any] = {
        "manifest": dict(manifest),
        "available_partition_refs": shown,
        "validation_receipt_refs": [_ref(D201.uri, change.receipt)],
        "accepted_commit": {
            "scope_id": change.manifest_scope, "sequence": change.manifest_sequence,
        },
        "staging_only": False,  # what is only staged is told to nobody here
        "missing_partition_count": found.kept.count(False),
        "manifest_ref": _ref(D202.uri, found.manifest),
        "next_partition_cursor": cursor,
        "storage_form": manifest["storage_form"],
    }  # fmt: skip
    links = [_link("content-pages", PAGES, found.manifest.id)]
    for entry in shown:
        name = _name(VersionRef.from_json(entry["partition_ref"]))
        links.append(_link("partition", PARTITION, name))
    links += [_link("receipt", _RECEIPT, change.group_id),
              _link("history", _HISTORY, change.group_id)]  # fmt: skip
    omissions = [] if found.whole else [MISSING, NOT_COMPARED]
    if not _fits([document, links]):
        document["manifest"] = None
        omissions.append(TOO_LARGE)
        _require_fits([document, links])
    etag = digest_of([found.manifest.to_json(), list(found.kept)])
    notes = [SEVERAL] * (len(change.members) > 1) + [OWED] * change.owed
    ref = _ref(D202.uri, found.manifest)
    return _wire(document, ref, etag, omissions, links, grant, now, notes)


def partition(found: PartitionBody, grant: GrantScope, now: datetime) -> dict[str, Any]:
    """The whole stored body, never a part of it."""
    _require_fits(found.body)
    links = [
        _link("content-pages", PAGES, found.ref.id),
        _link("commit", COMMIT, found.change.group_id),
    ]
    ref = _ref(D202.uri, found.ref)
    return _wire(dict(found.body), ref, found.ref.digest, [], links, grant, now)


def content_page(
    found: Bytes, start: int, cursor: str | None, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    """The bytes from ``start`` on. They are always those of the whole stored body: a reader who
    may not be told all of it is told nothing, so there is no other projection."""
    chunk = found.data[start : start + CHUNK_BYTES]
    ref, sha256 = _ref(D202.uri, found.ref), selected_bytes_digest([found.data]).hex
    document = {
        "artifact_ref": ref,
        "projection_ref": ref,
        "projection_sha256": sha256,
        "digest_subject": "exact_registered_body",
        "encoding": "base64",
        "chunk": base64.b64encode(chunk).decode(),
        "byte_offset": start,
        "byte_count": len(chunk),
        "total_bytes": len(found.data),
        "next_cursor": cursor,
        "current_policy_epoch": grant.policy_epoch,
        "complete_projection": True,
    }
    links = [_link("commit", COMMIT, found.change.group_id)]
    return _wire(document, ref, sha256, [], links, grant, now)


def _wire(
    document: Mapping[str, Any], ref: dict[str, str], etag: str, omissions: Sequence[str],
    links: Sequence[dict[str, str] | None], grant: GrantScope, now: datetime,
    notes: Sequence[str] = (),
) -> dict[str, Any]:  # fmt: skip
    """``omissions`` of the content itself, and ``notes`` that take nothing from it."""
    linked = [link for link in links if link is not None]
    unlinked = [UNLINKED] * (len(linked) < len(links))
    state = {
        "ref": ref,
        "etag": etag,
        "lifecycle": "accepted",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": [*omissions, *unlinked, *notes],
        "actions": [],  # nothing is done to stored content here
        "links": linked,
    }
    return {"state": state, "document": document}


def _link(rel: str, operation: str, name: str) -> dict[str, str] | None:
    """The link to ``name``, or ``None`` where its route cannot carry it: it is never cut to fit."""
    path = _PATHS.get(operation, _PATHS[COMMIT])  # the commit's other reads take the same name
    if len(name) > ID_MAX or not addressable(path, name):
        return None
    return {"rel": rel, "operation_id": operation, "resource_id": name}


def _name(ref: VersionRef) -> str:
    """The path name of a partition; none at all where it would be too long for a path."""
    try:
        return path_name((ref.kind, ref.id, ref.version))
    except CommandRefusal:
        return ""


def _ref(schema_uri: str, ref: VersionRef) -> dict[str, str]:
    """A stored ID holds more than an E201 one: a longer one is never cut to fit."""
    if max(len(ref.id), len(ref.version)) > ID_MAX:
        raise CommandRefusal("dependency_unavailable", 503, "identifier_too_long")
    return Ref(schema_uri, ref.kind, ref.id, ref.version, ref.digest).wire()


def _fits(body: Any) -> bool:
    """Whether the answer around ``body`` stays in the response bound, as it is written: ASCII
    only, one byte per character."""
    return len(json.dumps(body)) <= RESPONSE_BYTES - ENVELOPE_BYTES


def _require_fits(body: Any) -> None:
    """A body that no answer can hold is never clipped: its bytes are read in pages instead."""
    if not _fits(body):
        raise CommandRefusal(
            "dependency_unavailable", 503, "content_exceeds_the_response",
            next_operation_ids=(PAGES,), detail=LARGE,
        )  # fmt: skip


LARGE: Final = "This content is too large for one answer: read its bytes in pages."

__all__ = [
    "COMMIT",
    "MISSING",
    "NOT_COMPARED",
    "OWED",
    "PAGES",
    "PARTITION",
    "SEVERAL",
    "TOO_LARGE",
    "UNLINKED",
    "commit_content",
    "content_page",
    "partition",
]
