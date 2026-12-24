"""The closed C201/C202 documents of semantic intake: the packet's exact identity, decoded closed
through the one validator, and the receipts, evidence needs and evidence views built from
recorded state (07 §3.1).

* A packet's C201 ``Ref`` is ``{kind: <packet kind>, id: <envelope id>, version: <packet schema
  version>, digest: <packet fingerprint>}`` exactly (C202 SEAM-VIEW-POS): the fingerprint is
  the producer's, compared exactly and never recomputed (its preimage is the producer's).
* A receipt or need's C201 ``Ref`` digests its body's canonical codec bytes (subject
  ``original_bytes``); a view's C202 ``ArtifactRef`` digest is ``logical-artifact/1`` (the whole
  body with only ``/artifact/digest`` removed, C202 ``x_digest_contract``).
* A C201 ``Ref`` becomes a C202 ``ArtifactRef`` only with the schema version its checked
  resolver answered (``References``), never a guessed one.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from engine.codec import JsonValue, encode, owner_digest
from engine.schemas import C201, C202, InstanceError, schema_validator

from .records import IntakeRefusal
from .vocabulary import (
    C201_SCHEMA,
    C202_SCHEMA,
    CONSUMER_ID,
    NEED_DEFINITION,
    NEED_KIND,
    PACKET_DEFINITION,
    RECEIPT_DEFINITION,
    RECEIPT_KIND,
    RECORD_SCHEMA_VERSION,
    VIEW_DEFINITION,
)

ZERO_HEX = "0" * 64


def wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def plain(value: Any) -> Any:
    """A deep plain-JSON copy (``dict``/``list``) of a recorded or decoded value."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [plain(v) for v in value]
    return copy.copy(value)


def problems(instance: Any, definition: str, *, document: str = "C201") -> list[str]:
    """The one validator's issue locations of ``instance`` against a pinned C201 or C202
    definition (``not_plain_json`` when it is not a plain JSON value)."""
    pinned, uri = (C201, C201_SCHEMA) if document == "C201" else (C202, C202_SCHEMA)
    try:
        result = schema_validator().validate(
            instance, uri, f"/$defs/{definition}", version=pinned.version, digest=pinned.sha256
        )
    except InstanceError:
        return ["not_plain_json"]
    return sorted({issue.instance_path or "/" for issue in result.issues})


def decode_packet(raw: Any) -> dict[str, Any]:
    """The closed C201 ``SemanticPacket`` (a private copy), or ``invalid`` refusals: a value that
    is not a packet at all is ``packet_unidentified``, a closed-schema failure is
    ``packet_schema_invalid:<first location>`` (07 §3.1: only a closed supported packet is
    consumed)."""
    if not isinstance(raw, Mapping):
        raise IntakeRefusal("invalid", "packet_unidentified")
    found = problems(raw, PACKET_DEFINITION)  # before copying: a cycle is refused, not walked
    if found:
        raise IntakeRefusal("invalid", f"packet_schema_invalid:{found[0]}")
    packet = cast(dict[str, Any], plain(raw))
    held = _nul_pointer(packet, "")
    if held is not None:  # a record no route can address and no durable store can hold
        raise IntakeRefusal("invalid", f"nul_character:{held or '/'}")
    return packet


def _nul_pointer(value: Any, pointer: str) -> str | None:
    """The RFC 6901 pointer of the first string (member names included) holding a NUL."""
    if isinstance(value, str):
        return pointer if "\x00" in value else None
    items: list[tuple[str, Any]] = []
    if isinstance(value, dict):
        for name, item in value.items():
            escaped = name.replace("~", "~0").replace("/", "~1")
            if "\x00" in name:
                return f"{pointer}/{escaped}"
            items.append((escaped, item))
    elif isinstance(value, list):
        items = [(str(i), item) for i, item in enumerate(value)]
    for step, item in items:
        found = _nul_pointer(item, f"{pointer}/{step}")
        if found is not None:
            return found
    return None


def packet_ref(packet: Mapping[str, Any]) -> dict[str, Any]:
    """The packet's exact C201 ``Ref`` (module docstring)."""
    return {
        "kind": packet["kind"],
        "id": packet["envelope"]["id"],
        "version": packet["packet_schema_version"],
        "digest": plain(packet["fingerprint"]),
    }


def body_hex(body: Mapping[str, Any]) -> str:
    return hashlib.sha256(encode(cast(JsonValue, plain(body)))).hexdigest()


def record_ref(kind: str, identifier: str, body: Mapping[str, Any]) -> dict[str, Any]:
    """The C201 ``Ref`` of a record this owner writes (version ``1``; module docstring)."""
    return {
        "kind": kind,
        "id": identifier,
        "version": RECORD_SCHEMA_VERSION,
        "digest": {"algorithm": "sha256", "hex": body_hex(body), "subject": "original_bytes"},
    }


def artifact_ref(ref: Mapping[str, Any], schema_version: str) -> dict[str, Any]:
    """The C202 ``ArtifactRef`` of a checked C201 ``Ref`` (its resolver's schema version)."""
    return {
        "id": ref["id"],
        "version": ref["version"],
        "kind": ref["kind"],
        "schema_version": schema_version,
        "digest": ref["digest"]["hex"],
    }


def scoped_id(prefix: str, *parts: str) -> str:
    """A deterministic record ID over its exact identifying parts (never names or URLs)."""
    return (
        f"{prefix}-" + hashlib.sha256(encode(["semantic-intake", prefix, *parts])).hexdigest()[:24]
    )


def envelope(identifier: str, packet: Mapping[str, Any], now: datetime) -> dict[str, Any]:
    """A record envelope under the packet's own retention (the record is retained with it)."""
    return {
        "id": identifier,
        "schema_version": RECORD_SCHEMA_VERSION,
        "recorded_at": wire_time(now),
        "producer_id": CONSUMER_ID,
        "retention_ref": plain(packet["envelope"]["retention_ref"]),
        "input_refs": [],
    }


def receipt_document(
    identifier: str,
    packet: Mapping[str, Any],
    status: str,
    reason: str,
    now: datetime,
    *,
    consumed_refs: Sequence[Mapping[str, Any]] = (),
    consumed_imports: Sequence[Mapping[str, Any]] = (),
    next_owner_id: str | None = None,
    need_refs: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """A closed C201 ``ConsumerReceipt`` of ``packet`` (checked by the one validator: a
    receipt this owner cannot build closed is never recorded)."""
    document = {
        "envelope": envelope(identifier, packet, now),
        "packet_id": packet["envelope"]["id"],
        "consumer_id": CONSUMER_ID,
        "status": status,
        "consumed_refs": plain(list(consumed_refs)),
        "reason": reason,
        "next_owner_id": next_owner_id,
        "consumed_imports": plain(list(consumed_imports)),
        "packet_fingerprint": plain(packet["fingerprint"]),
        "result_profile_ref": None,
        "evidence_need_refs": plain(list(need_refs)),
        "semantic_activation_claim": False,
    }
    _closed(document, RECEIPT_DEFINITION, "receipt")
    return document


def receipt_ref(document: Mapping[str, Any]) -> dict[str, Any]:
    return record_ref(RECEIPT_KIND, str(document["envelope"]["id"]), document)


def need_document(
    identifier: str,
    packet: Mapping[str, Any],
    *,
    requester_id: str,
    reason: str,
    needed_claim: str,
    proposed_act: str,
    selectors: Sequence[str],
    budget_ref: Mapping[str, Any],
    now: datetime,
) -> dict[str, Any]:
    """A closed C201 ``EvidenceNeed``: a proposal to the admission owner (state ``proposed``,
    no result plan, no fetch authority, scoped to the exact packet)."""
    document = {
        "envelope": envelope(identifier, packet, now),
        "packet_id": packet["envelope"]["id"],
        "requester_id": requester_id,
        "reason": reason,
        "needed_claim": needed_claim,
        "existing_evidence_refs": plain(packet["evidence_refs"]),
        "proposed_act": proposed_act,
        "selectors": list(selectors),
        "requested_scope_ref": packet_ref(packet),
        "proposed_budget_ref": plain(budget_ref),
        "state": "proposed",
        "result_plan_ref": None,
        "auto_fetch_authority": False,
    }
    _closed(document, NEED_DEFINITION, "need")
    return document


def need_ref(document: Mapping[str, Any]) -> dict[str, Any]:
    return record_ref(NEED_KIND, str(document["envelope"]["id"]), document)


def seal_view(view: dict[str, Any]) -> dict[str, Any]:
    """``view`` with its ``logical-artifact/1`` digest set, checked closed by the one validator
    against C202 ``SemanticEvidenceView``."""
    sealed: dict[str, Any] = plain(view)  # one tree: a ref used twice is two copies
    sealed["artifact"]["digest"] = view_digest(sealed)
    _closed(sealed, VIEW_DEFINITION, "view", document="C202")
    return sealed


def view_digest(view: Mapping[str, Any]) -> str:
    return owner_digest("logical-artifact/1", cast(JsonValue, plain(view))).hex


def _closed(body: Mapping[str, Any], definition: str, what: str, *, document: str = "C201") -> None:
    found = problems(body, definition, document=document)
    if found:  # a builder defect: nothing that fails the closed schema is ever recorded
        raise IntakeRefusal("unavailable", f"{what}_not_closed:{found[0]}")
