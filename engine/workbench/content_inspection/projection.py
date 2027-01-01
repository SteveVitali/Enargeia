"""The E201 answers about accepted content: ``ContentInspection``, the exact D202
``PartitionContent`` and ``ArtifactContentPage``, each with its state.

What E201 has no member for is in the state (ADR-309 §5): a manifest that no answer can hold is
``null`` beside ``manifest_exceeds_the_response``, and its bytes are linked. There is no validation
receipt of its own: the receipt of the group that accepted the content stands for it, because its
validator ran inside that commit.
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

COMMIT: Final = "e201_commit_content"
PARTITION: Final = "e201_content_partition"
PAGES: Final = "e201_artifact_content"
PARTITIONS_MAX: Final = 200  # E201 ``available_partition_refs``
CHUNK_BYTES: Final = 65_536  # E201 ``ArtifactContentPage``
MISSING: Final = "partitions_missing"
NOT_COMPARED: Final = "the_whole_content_was_not_compared"
TOO_LARGE: Final = "manifest_exceeds_the_response"
UNNAMED: Final = "a_partition_has_a_name_that_no_path_can_carry"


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
    links, unnamed = [_link("content-pages", PAGES, found.manifest)], False
    for ref in (VersionRef.from_json(entry["partition_ref"]) for entry in shown):
        try:
            links.append(_link("partition", PARTITION, ref))
        except CommandRefusal:
            unnamed = True
    omissions = ([] if found.whole else [MISSING, NOT_COMPARED]) + [UNNAMED] * unnamed
    if not _fits([document, links]):
        document["manifest"] = None
        omissions.append(TOO_LARGE)
        _require_fits([document, links])
    etag = digest_of([found.manifest.to_json(), list(found.kept)])
    return _wire(document, _ref(D202.uri, found.manifest), etag, omissions, links, grant, now)


def partition(found: PartitionBody, grant: GrantScope, now: datetime) -> dict[str, Any]:
    """The whole stored body, never a part of it."""
    _require_fits(found.body)
    links = [
        _link("content-pages", PAGES, found.ref),
        {"rel": "commit", "operation_id": COMMIT, "resource_id": found.change.group_id},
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
    links = [{"rel": "commit", "operation_id": COMMIT, "resource_id": found.change.group_id}]
    return _wire(document, ref, sha256, [], links, grant, now)


def _wire(
    document: Mapping[str, Any], ref: dict[str, str], etag: str, omissions: Sequence[str],
    links: Sequence[dict[str, str]], grant: GrantScope, now: datetime,
) -> dict[str, Any]:  # fmt: skip
    state = {
        "ref": ref,
        "etag": etag,
        "lifecycle": "accepted",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if omissions else "available",
        "omissions": list(omissions),
        "actions": [],  # nothing is done to stored content here
        "links": [link for link in links if len(link["resource_id"]) <= ID_MAX],
    }
    return {"state": state, "document": document}


def _link(rel: str, operation: str, ref: VersionRef) -> dict[str, str]:
    name = path_name((ref.kind, ref.id, ref.version))
    return {"rel": rel, "operation_id": operation, "resource_id": name}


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
    "PAGES",
    "PARTITION",
    "TOO_LARGE",
    "UNNAMED",
    "commit_content",
    "content_page",
    "partition",
]
