"""The E201 shapes of one accepted assertion's lineage: ``StatusDocument``, its state and history.

E201 has no member for the role a parent plays, for the stated digest's absence or for the parts
of an impact (D-RES04A-2): a document names what the assertion rests on, its evidence apart from
the rest, and a question's receipt names what it reached.

The path identifier of an artifact is its kind, ID and version in one path segment: E201 paths
carry one ``{id}``, and an ID without its version would name a history, not an artifact.
"""

from __future__ import annotations

import base64
import binascii
from datetime import datetime
from typing import Any, Final

from engine.causal_lineage import READ_MAX, Accepted, Artifact, Named, Node
from engine.codec import CodecError, encode, parse
from engine.schemas import C201, C202, D201, D202, schema_registry
from engine.semantic_acceptance import ASSERTION, AssertionIdentity

from ..capability_catalog import Catalog
from ..commands import CommandRefusal, Ref
from ..registration import GrantScope
from ..resources import action, digest_of, wire_time

LIST: Final = "res_c10_1"
INSPECT: Final = "res_c10_2"
HISTORY: Final = "res_c10_3"
IMPACT: Final = "res_c10_4"
LINEAGE: Final = "res_c10_5"
KIND: Final = "AssertionVersion"
OWNER_ROLE: Final = "the causal lineage service"
WRITER_DISPLAY: Final = "the canonical transaction"
NAMED_MAX: Final = 200
# What every answer says whatever it holds, so that saying it tells nothing.
ALWAYS: Final = (
    "only_what_this_reader_may_be_told",
    "a_record_only_the_lineage_manifest_names_is_told_only_if_it_is_a_told_assertion",
    f"first_{NAMED_MAX}_records_it_rests_on",
)
COVERS: Final = f"latest_{READ_MAX}_accepted_assertions"
_ACCEPTS: Final = "e201_canonical_commit"
_ID_MAX: Final = 256
_OBSERVATION: Final = "C201.NativeObservationV2"
_DOCUMENTS: Final = {"C201": C201.uri, "C202": C202.uri, "D201": D201.uri, "D202": D202.uri}
_FAMILIES: Final = ("F1", "F2", "F3", "F6")


# --- identifiers and references -----------------------------------------------------------------


def artifact_id(node: Node) -> str:
    """The path identifier of ``node``: base64url of its canonical JSON, one path segment."""
    name = base64.urlsafe_b64encode(encode(list(node))).decode().rstrip("=")
    if len(name) > _ID_MAX:  # no path could carry it, and it is never cut to fit
        raise unservable("identifier_too_long")
    return name


def identity_of(identifier: str) -> AssertionIdentity | None:
    """The accepted assertion that a path identifier names, exactly as ``artifact_id`` writes it."""
    try:
        padded = identifier + "=" * (-len(identifier) % 4)
        node = parse(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, CodecError, ValueError):
        return None
    if not isinstance(node, list) or len(node) != 3 or not all(type(n) is str for n in node):
        return None
    kind, name, version = map(str, node)
    exact = kind == ASSERTION and artifact_id((kind, name, version)) == identifier
    return AssertionIdentity(name, version) if exact else None


def ref_of(node: Node, digest: str | None) -> Ref:
    """The transport reference to a record. A dotted kind names its own contract; for the rest it
    is the contract that has a definition of the kind, else D201's, whose tables hold it. E201
    has a version only beside a digest: a record stated without its digest is named by its ID."""
    kind, name, version = node
    document, dot, short = kind.partition(".")
    if dot and document in _DOCUMENTS:
        uri, kind = _DOCUMENTS[document], short
    elif dot and document in _FAMILIES:
        uri, kind = f"urn:enargeia:schema:{document}:1.0.0", short
    else:
        uri = next((d.uri for d in (D201, C202, D202) if _defines(d.uri, kind)), D201.uri)
    if any(len(text) > _ID_MAX for text in (kind, name, version)):
        raise unservable("identifier_too_long")
    exact = bool(version) and digest is not None
    return Ref(uri, kind, name, version, digest) if exact else Ref(uri, kind, name)


def _defines(uri: str, kind: str) -> bool:
    return any(e.uri == f"{uri}#/$defs/{kind}" for e in schema_registry().entries())


# --- one artifact -------------------------------------------------------------------------------


def named(one: Artifact) -> tuple[Named, ...]:
    """What ``one`` rests on, as far as it is told: what its body names, then the assertions that
    only its manifest does."""
    body = sorted((p.node, p.digest) for p in one.parents)
    beside = sorted((p.node, p.digest) for _, p in one.beside)
    return tuple((*body, *beside))[:NAMED_MAX]


def document(one: Artifact, grant: GrantScope, now: datetime, catalog: Catalog) -> dict[str, Any]:
    """The ``StatusDocument``. The first related reference is the receipt of the group it was
    accepted in: the cut that a question about it may name."""
    rests, cut = named(one), _receipt(one).wire()
    return {
        "state": _state(one, grant, now, catalog),
        "kind": KIND,
        "related_refs": [cut, *(ref_of(*n).wire() for n in rests if n[0][0] != _OBSERVATION)],
        "evidence_refs": [ref_of(*n).wire() for n in rests if n[0][0] == _OBSERVATION],
        "progress": {
            "completed": len(rests), "total": None, "unit": "records it rests on",
            "basis_ref": cut,
        },
        "latest_operation_id": None,  # the accepted rows keep no operation
        "obligation_refs": [],  # what is owed to a change is the repair owner's
    }  # fmt: skip


def head(one: Artifact) -> tuple[str, Ref]:
    """The ETag and the reference of an artifact: a digest of what is told of it, whoever asks and
    whenever."""
    ref = ref_of(one.node, one.digest)
    rests = [ref_of(*n).wire() for n in named(one)]
    return digest_of([ref.wire(), lifecycle(one.row), _receipt(one).wire(), rests]), ref


def lifecycle(row: Accepted) -> str:
    return "accepted" if row.closed_at is None else "closed"


def _receipt(one: Artifact) -> Ref:
    if one.receipt is None:
        raise unservable("artifact_unknown")
    return ref_of((one.receipt.kind, one.receipt.id, one.receipt.version), one.receipt.digest)


def _state(one: Artifact, grant: GrantScope, now: datetime, catalog: Catalog) -> dict[str, Any]:
    name = artifact_id(one.node)
    etag, ref = head(one)
    return {
        "ref": ref.wire(),
        "etag": etag,
        "lifecycle": lifecycle(one.row),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial",  # always: a manifest may name what is not told (``ALWAYS``)
        "omissions": list(ALWAYS),
        "actions": [action(catalog, grant, op, None, OWNER_ROLE) for op in (IMPACT, LINEAGE)],
        "links": [
            {"rel": "artifact", "operation_id": INSPECT, "resource_id": name},
            {"rel": "history", "operation_id": HISTORY, "resource_id": name},
        ],
    }


def history(one: Artifact) -> list[dict[str, Any]]:
    """Its acceptance and, once, its closing. The accepted rows keep no actor."""
    row, ref = one.row, ref_of(one.node, one.digest).wire()
    evidence = [ref_of(p.node, p.digest).wire() for p in one.parents if p.node[0] == _OBSERVATION]
    entries = [_entry(0, row.accepted_at, "assertion accepted", None, ref, evidence)]
    if row.closed_at is not None:
        ended = f"assertion closed: {row.cause}"
        entries.append(_entry(1, row.ended_at, ended, ref, None, []))
    return entries


def _entry(
    sequence: int, at: datetime | None, what: str, before: Any, after: Any, evidence: list[Any]
) -> dict[str, Any]:
    if at is None or len(what) > _ID_MAX:
        raise unservable("artifact_unknown")
    return {
        "sequence": sequence,
        "at": wire_time(at),
        "actor_display": WRITER_DISPLAY,
        "action": what,
        "before_ref": before,
        "after_ref": after,
        "operation_id": _ACCEPTS,
        "evidence_refs": evidence,
        "outstanding_obligation_refs": [],
    }


def unservable(reason: str) -> CommandRefusal:
    return CommandRefusal("dependency_unavailable", 503, reason)
