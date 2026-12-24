"""The C201-UI13 wire documents: coverage and acceptance-decision states, their history and the
native batch inspection's state.

A **coverage assessment**'s E201 ``ResourceState`` names its exact C201 document, the intake's
state as lifecycle (``staged``, ``proposed``, ``decided``, ``outcome_unknown``), the decision its
coverage supports and every blocked claim as omissions (``decision:<...>``, ``blocked:<claim>``,
``denominator_unknown``), the proposal action (available only while the intake is staged, its
prerequisite the exact parse manifest) and links to its run, its staged batch (the identity a
proposal's sidecar names), its acceptance decision and, once accepted, the native batch. An
**acceptance decision**'s state names the F2 decision as lifecycle and links its coverage and
the accepted batch. History is immutable, in order; another principal is a tenant-scoped
pseudonym.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from engine.native_acceptance import (
    BATCH_KIND,
    COVERAGE_KIND,
    DECISION_KIND,
    EXTRACTION_KIND,
    REBASELINE_KIND,
    SCHEMA_OF,
    Decision,
    Draft,
    Event,
    StagedBatch,
)
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, digest_of, wire_time

PROPOSE = "c201_ui13_7"


def coverage_ref(staged: StagedBatch) -> Ref:
    coverage = staged.coverage
    return Ref(
        SCHEMA_OF[COVERAGE_KIND],
        COVERAGE_KIND,
        str(coverage["envelope"]["id"]),
        "1",
        digest_of(dict(coverage)),
    )


def decision_ref(decision: Decision) -> Ref:
    return Ref(
        SCHEMA_OF[DECISION_KIND],
        DECISION_KIND,
        decision.decision_id,
        "1",
        digest_of(dict(decision.document)),
    )


def batch_ref(batch_id: str) -> Ref:
    """The unversioned E201 ``Ref`` of a native batch (C201 batches have no body version)."""
    return Ref(SCHEMA_OF[BATCH_KIND], BATCH_KIND, batch_id)


def extraction_ref(staged: StagedBatch) -> Ref:
    raw = staged.extraction_ref()
    return Ref(raw["schema_uri"], EXTRACTION_KIND, raw["id"], raw["version"], raw["digest"])


def draft_ref(draft: Draft) -> Ref:
    return Ref(
        SCHEMA_OF[REBASELINE_KIND], REBASELINE_KIND, draft.draft_id, draft.version, draft.digest
    )


def _link(rel: str, operation_id: str, resource_id: str) -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id}


def coverage_state(
    staged: StagedBatch,
    decision: Decision | None,
    grant: GrantScope,
    operations: Catalog,
    now: datetime,
) -> dict[str, Any]:
    ref = coverage_ref(staged)
    omissions = [f"decision:{staged.decision_class}"]
    omissions += [f"blocked:{claim}" for claim in staged.blocked_claims]
    if staged.coverage["semantic_population"]["denominator"] is None:
        omissions.append("denominator_unknown")
    blocked = None if staged.state == "staged" else f"intake_{staged.state}"
    links = [
        _link("run", "c201_ui09_2", staged.run_id),
        _link("staged_batch", "e201_native_intake_inspect", staged.batch_id),
        _link("acceptance_decision", "c201_ui13_5", staged.decision_id),
    ]
    if decision is not None and decision.accepted_batch_id is not None:
        links.append(
            _link("native_batch", "e201_native_intake_inspect", decision.accepted_batch_id)
        )
    if staged.supersedes_batch_id is not None:
        links.append(_link("supersedes", "e201_native_intake_inspect", staged.supersedes_batch_id))
    return {
        "ref": ref.wire(),
        "etag": f'"{ref.digest}-{staged.state}"',
        "lifecycle": staged.state,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": omissions,
        "actions": [
            action(
                operations,
                grant,
                PROPOSE,
                blocked,
                "native acceptance reviewer",
                (extraction_ref(staged),),
            ),
        ],
        "links": links,
    }


def decision_state(
    decision: Decision, staged: StagedBatch | None, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    ref = decision_ref(decision)
    links = []
    if staged is not None:
        links.append(_link("coverage", "c201_ui13_2", str(staged.coverage["envelope"]["id"])))
    if decision.accepted_batch_id is not None:
        links.append(
            _link("native_batch", "e201_native_intake_inspect", decision.accepted_batch_id)
        )
    return {
        "ref": ref.wire(),
        "etag": f'"{ref.digest}"',
        "lifecycle": str(decision.document["decision"]),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": [f"blocked:{c}" for c in decision.document["blocked_claims"]],
        "actions": [],
        "links": links,
    }


def batch_state(
    batch: Mapping[str, Any], completeness: str, grant: GrantScope, now: datetime
) -> dict[str, Any]:
    ref = batch_ref(str(batch["id"]))
    return {
        "ref": ref.wire(),
        "etag": f'"{digest_of(dict(batch))}"',
        "lifecycle": "accepted",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available" if completeness == "complete_in_frame" else "partial",
        "omissions": [] if completeness == "complete_in_frame" else ["positive_observation_only"],
        "actions": [],
        "links": [
            _link("acceptance_decision", "c201_ui13_5", str(batch["acceptance_decision_ref"])),
            _link("coverage", "c201_ui13_2", str(batch["coverage_ref"])),
        ],
    }


def _ref_of(raw: Mapping[str, Any] | None) -> dict[str, str] | None:
    if raw is None:
        return None
    digest = raw.get("digest", {})
    hexed = digest.get("hex") if isinstance(digest, Mapping) else None
    kind = str(raw["kind"])
    return Ref(
        SCHEMA_OF.get(kind, SCHEMA_OF[COVERAGE_KIND]),
        kind,
        str(raw["id"]),
        str(raw.get("version", "1")),
        hexed,
    ).wire()


def history(
    events: Sequence[Event], operation_id: str, reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    """The record's events as E201 ``HistoryEntry`` values, in order."""
    return [
        {
            "sequence": event.sequence,
            "at": wire_time(event.at),
            "actor_display": actor_display(event.actor_id, reader, key),
            "action": event.action,
            "before_ref": _ref_of(event.before),
            "after_ref": _ref_of(event.after),
            "operation_id": operation_id,
            "evidence_refs": [],
            "outstanding_obligation_refs": [],
        }
        for event in events
    ]


def authored_document(draft: Draft, reader: GrantScope, key: DigestKey) -> dict[str, Any]:
    """The E201 ``AuthoredDocument`` of one ``RebaselineDraft`` version."""
    previous = None
    if draft.previous is not None:
        previous = Ref(SCHEMA_OF[REBASELINE_KIND], REBASELINE_KIND, *draft.previous).wire()
    return {
        "kind": REBASELINE_KIND,
        "artifact_ref": draft_ref(draft).wire(),
        "body": dict(draft.body),
        "created_at": wire_time(draft.created_at),
        "author_id": actor_display(draft.author_id, reader, key),
        "previous_ref": previous,
    }


def draft_state(draft: Draft, grant: GrantScope, now: datetime) -> dict[str, Any]:
    ref = draft_ref(draft)
    return {
        "ref": ref.wire(),
        "etag": f'"{draft.digest}"',
        "lifecycle": "proposed",
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": ["not_applied"],
        "actions": [],
        "links": [],
    }
