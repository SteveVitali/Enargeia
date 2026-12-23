"""The C201-UI12 wire documents: the E201 ``ResourceState`` of a document observation and of a
resolved source locator, and the E201 ``Ref`` of each recorded version.

A **document**'s state names its exact observation (C201 ``DocumentObservation`` URI), its
lifecycle (``observed``), its availability (``available`` while the evidence it observed is
retained and readable, else ``unavailable`` or ``restricted``) and the decisive fields as
omissions: ``evidence_not_retained``, ``evidence_restricted``, ``page_set_unknown``,
``page_count_undeclared``; links reach its pages, segments, extraction runs and the evidence
object. A **locator**'s state is its current resolution (``exact`` available, ``ambiguous``
partial, ``unavailable``, ``restricted``) with each reason as an omission. No source byte, quote
or raw cursor is ever projected; extracted text (segment literals, page labels) appears only while
its run's ``text_access`` permits now, and a segment shown without its text names the projection
it is (``withheld_ref``: a ``selected_projection`` digest of what is shown, never the recorded
version's digest; ADR-159 §1).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from engine.extraction import (
    DOCUMENT_KIND,
    LOCATOR_KIND,
    RUN_KIND,
    SCHEMA_OF,
    SEGMENT_KIND,
    DocumentView,
    ExtractionView,
    LocatorView,
    Resolution,
    ReviewRecord,
    version_digest,
)

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, digest_of, wire_time

OWNER_ROLE: Final = "document extraction"
REVIEW_KIND: Final = "ExtractionReview"
REVIEW_SCHEMA: Final = "urn:enargeia:phase2:E201:contracts:1#/$defs/ReviewInput"
AVAILABILITY: Final = {
    "exact": "available",
    "ambiguous": "partial",
    "unavailable": "unavailable",
    "restricted": "restricted",
}


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel[:256], "operation_id": operation_id, "resource_id": resource_id[:256]}


def document_ref(document: DocumentView) -> Ref:
    return Ref(SCHEMA_OF[DOCUMENT_KIND], DOCUMENT_KIND, document.document_id, "1", document.digest)


def run_ref(run: ExtractionView) -> Ref:
    return Ref(SCHEMA_OF[RUN_KIND], RUN_KIND, run.run_id, run.version, run.digest)


def review_ref(review: ReviewRecord) -> Ref:
    body = {
        "run": [review.run_id, review.run_version],
        "decision": review.decision,
        "rubric": dict(review.rubric),
        "readouts": [dict(r) for r in review.readouts],
        "impact": dict(review.impact),
        "obligations": [dict(o) for o in review.obligations],
    }
    return Ref(REVIEW_SCHEMA, REVIEW_KIND, review.review_id, "1", digest_of(body))


def withheld_ref(segment: dict[str, Any]) -> dict[str, Any]:
    """The C201 ``Ref`` of a segment shown without its text: the same id and version, digesting
    the shown projection (subject ``selected_projection``), so it never vouches for the
    recorded literal."""
    recorded = segment["ref"]
    digest = version_digest(SEGMENT_KIND, recorded["id"], recorded["version"], segment)
    return dict(recorded) | {
        "digest": {"algorithm": "sha256", "hex": digest, "subject": "selected_projection"}
    }


def document_state(
    document: DocumentView,
    retained: bool,
    readable: bool,
    runs: tuple[ExtractionView, ...],
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
) -> dict[str, Any]:
    """The document's E201 ``ResourceState`` (module docstring)."""
    body = document.document
    omissions: list[str] = []
    availability = "available"
    if not retained:
        omissions.append("evidence_not_retained")
        availability = "unavailable"
    elif not readable:
        omissions.append("evidence_restricted")
        availability = "restricted"
    if body["page_set_verdict"]["status"] == "unknown":
        omissions.append("page_set_unknown")
    if body["declared_page_count"] is None:
        omissions.append("page_count_undeclared")
    identifier = document.document_id
    links = [
        _link("pages", "c201_ui12_2", identifier),
        _link("segments", "c201_ui12_3", identifier),
        _link("extractions", "c201_ui12_4", identifier),
        _link("evidence", "c201_ui11_2", document.evidence_id),
    ]
    links += [_link(f"extraction:{r.head['status']}", "c201_ui12_4", r.run_id) for r in runs[-20:]]
    blocked = None if retained and readable else omissions[0]
    return {
        "ref": document_ref(document).wire(),
        "etag": f'"{document.digest[:32]}-{len(runs)}"',
        "lifecycle": "observed",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": availability,
        "omissions": sorted(set(omissions)),
        "actions": [
            action(catalog, grant, "c201_ui12_5", blocked, OWNER_ROLE),
            action(catalog, grant, "c201_ui12_6", None if runs else "no_extraction", OWNER_ROLE),
        ],
        "links": links,
    }


def locator_state(
    locator: LocatorView, resolution: Resolution, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    """The locator's E201 ``ResourceState``: its current resolution and why."""
    links = [_link("document", "c201_ui12_1", locator.document_id)]
    if locator.run_id is not None:
        links.append(_link("extraction", "c201_ui12_4", locator.run_id))
    ref = Ref(SCHEMA_OF[LOCATOR_KIND], LOCATOR_KIND, locator.locator_id, "1",
              digest_of(dict(locator.locator)))  # fmt: skip
    return {
        "ref": ref.wire(),
        "etag": f'"{digest_of([dict(locator.locator), resolution.status])[:32]}"',
        "lifecycle": resolution.status,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": AVAILABILITY[resolution.status],
        "omissions": list(resolution.reasons),
        "actions": [],
        "links": links,
    }
