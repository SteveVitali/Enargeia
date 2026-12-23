"""The sole review-decision book records independent, exact, typed decisions only.

Each refusal comes before any change and in the documented order: an unrepresentable decision, an
inexact reference, an unlanded kind (no registered target), a missing kind permission, an absent
or changed candidate, self review, the wrong rubric, unavailable evidence, the kind's own
validator. A recorded decision is the C202 ``SemanticReviewDecision`` (checked by the one schema
validator), its reviewer, authority, independence, time and identity are the server's, and it is
never an activation. AC3; ADR-138.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.codec import owner_digest
from engine.review_decisions import (
    DECISIONS,
    Locator,
    ReviewDecisionBook,
    ReviewRefusal,
    ReviewRequest,
    ReviewTargets,
)
from engine.schemas import C202, schema_validator
from tests.support.source_catalog import (
    FIXTURE_KIND,
    FIXTURE_KIND_PERMISSION,
    FixtureReviewTarget,
    review_input,
)

T0 = datetime(2030, 1, 1, tzinfo=UTC)
AUTHORITY = {"id": "grant", "version": "5", "kind": "ReviewerGrant", "schema_version": "1",
             "digest": "e" * 64}  # fmt: skip
PERMISSIONS = frozenset({FIXTURE_KIND_PERMISSION})


def _locator(ref: dict[str, Any]) -> Locator:
    return Locator(ref["schema_uri"], ref["kind"], ref["id"], ref.get("version"), ref.get("digest"))


def _request(body: dict[str, Any]) -> ReviewRequest:
    return ReviewRequest(
        _locator(body["candidate_ref"]),
        body["decision"],
        _locator(body["rubric_ref"]),
        tuple(_locator(r) for r in body["readout_refs"]),
        _locator(body["impact_ref"]),
        tuple(_locator(r) for r in body["remaining_obligation_refs"]),
    )


def _world() -> tuple[ReviewDecisionBook, ReviewTargets, FixtureReviewTarget, dict[str, Any]]:
    target = FixtureReviewTarget()
    candidate = target.add("profile-1", "2", "d" * 64, "author")
    return (
        ReviewDecisionBook(),
        ReviewTargets().with_target(FIXTURE_KIND, target),
        target,
        candidate,
    )


def _record(
    book: ReviewDecisionBook,
    targets: ReviewTargets,
    body: dict[str, Any],
    reviewer: str = "reviewer",
    permissions: frozenset[str] = PERMISSIONS,
) -> Any:
    return book.record(
        targets, "synthetic", "tenant-a", _request(body), reviewer_id=reviewer,
        permissions=permissions, authority=AUTHORITY, command_id="cmd", now=T0,
    )  # fmt: skip


@pytest.mark.parametrize(("given", "recorded"), sorted(DECISIONS.items()))
def test_a_recorded_decision_is_the_exact_c202_document(given: str, recorded: str) -> None:
    book, targets, _, candidate = _world()
    record = _record(book, targets, review_input(candidate, given))
    body = record.body()
    result = schema_validator().validate(
        body, C202.uri, "/$defs/SemanticReviewDecision", version=C202.version, digest=C202.sha256
    )
    assert result.valid, result
    assert body["decision"] == recorded
    assert body["subject_ref"] == {
        "id": "profile-1", "version": "2", "kind": FIXTURE_KIND, "schema_version": "1",
        "digest": "d" * 64,
    }  # fmt: skip
    assert (body["reviewer_id"], body["independent_of_author"]) == ("reviewer", True)
    assert body["reviewer_authority_ref"] == AUTHORITY
    assert body["canonical_activation"] is False and body["decided_at"] == "2030-01-01T00:00:00Z"
    assert [e["id"] for e in body["evidence_refs"]] == ["rubric", "readout", "impact"]
    subject = {**body, "artifact": {k: v for k, v in body["artifact"].items() if k != "digest"}}
    assert owner_digest("logical-artifact/1", subject).hex == body["artifact"]["digest"]
    assert (
        book.decisions("synthetic", "tenant-a") == (record,)
        and book.decisions("production", "tenant-a") == ()
    )


def test_two_decisions_on_one_candidate_are_two_records() -> None:
    book, targets, _, candidate = _world()
    first = _record(book, targets, review_input(candidate))
    second = _record(book, targets, review_input(candidate, "reject"), reviewer="other")
    assert (
        first.locator.id != second.locator.id and len(book.decisions("synthetic", "tenant-a")) == 2
    )


def test_remaining_obligations_are_required_unresolveds() -> None:
    book, targets, _, candidate = _world()
    remaining = [{"schema_uri": "urn:x", "kind": "Duty", "id": "d-1"}]
    exact = {"schema_uri": "urn:x", "kind": "Duty", "id": "d-2", "version": "3",
             "digest": "f" * 64}  # fmt: skip
    body = _record(
        book, targets, review_input(candidate, remaining_obligation_refs=[*remaining, exact])
    )
    assert body.body()["required_unresolveds"] == ["urn:x Duty:d-1", f"urn:x Duty:d-2@3#{'f' * 64}"]


def test_a_recorded_decision_cannot_be_changed_through_the_record() -> None:
    book, targets, _, candidate = _world()
    record = _record(book, targets, review_input(candidate))
    with pytest.raises(TypeError):
        record.document["decision"] = "reject"  # type: ignore[index]
    copy = record.body()
    copy["decision"] = "reject"
    assert book.decisions("synthetic", "tenant-a")[0].body()["decision"] == "reviewed"


def _refusal(changes: Any) -> tuple[str, str, str | None]:
    book, targets, target, candidate = _world()
    body = review_input(candidate)
    kwargs: dict[str, Any] = {}
    changes(body, target, kwargs)
    with pytest.raises(ReviewRefusal) as raised:
        _record(book, kwargs.pop("targets", targets), body, **kwargs)
    assert book.decisions("synthetic", "tenant-a") == ()
    return raised.value.kind, raised.value.code, raised.value.pointer


def _drop_digest(body: dict[str, Any], field_name: str) -> None:
    body[field_name] = {k: v for k, v in body[field_name].items() if k not in ("version", "digest")}


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        pytest.param(lambda b, t, k: b.update(decision="abstain"),
                     ("invalid", "decision_unrepresentable", "/input/decision"), id="abstain"),
        pytest.param(lambda b, t, k: _drop_digest(b, "candidate_ref"),
                     ("invalid", "reference_not_exact", "/input/candidate_ref"), id="candidate"),
        pytest.param(lambda b, t, k: _drop_digest(b, "impact_ref"),
                     ("invalid", "reference_not_exact", "/input/impact_ref"), id="impact"),
        pytest.param(lambda b, t, k: k.update(targets=ReviewTargets()),
                     ("unavailable", "review_kind_unavailable", "/input/candidate_ref"),
                     id="unlanded-kind"),
        pytest.param(lambda b, t, k: k.update(permissions=frozenset()),
                     ("forbidden", "kind_permission_missing", None), id="kind-permission"),
        pytest.param(lambda b, t, k: b["candidate_ref"].update(id="absent"),
                     ("absent", "review_subject_absent", "/input/candidate_ref"), id="absent"),
        pytest.param(lambda b, t, k: b["candidate_ref"].update(version="1"),
                     ("conflict", "candidate_changed", "/input/candidate_ref"), id="changed"),
        pytest.param(lambda b, t, k: b["candidate_ref"].update(digest="f" * 64),
                     ("conflict", "candidate_changed", "/input/candidate_ref"), id="digest"),
        pytest.param(lambda b, t, k: k.update(reviewer="author"),
                     ("forbidden", "self_review", None), id="self-review"),
        pytest.param(lambda b, t, k: b["rubric_ref"].update(version="2"),
                     ("invalid", "rubric_mismatch", "/input/rubric_ref"), id="rubric"),
        pytest.param(lambda b, t, k: t.evidence_ids.discard("readout"),
                     ("invalid", "evidence_unavailable", "/input/readout_refs/0"),
                     id="evidence"),
        pytest.param(lambda b, t, k: t.refusals.append("profile_unresolved_grain"),
                     ("invalid", "profile_unresolved_grain", None), id="kind-validator"),
    ],
)  # fmt: skip
def test_each_refusal_comes_before_any_change(change: Any, expected: tuple[str, ...]) -> None:
    assert _refusal(change) == expected


def test_an_author_may_review_where_the_kind_does_not_require_independence() -> None:
    book, targets, target, candidate = _world()
    target.independent = False
    record = _record(book, targets, review_input(candidate), reviewer="author")
    assert record.body()["independent_of_author"] is False


def test_a_kind_has_one_target_owner() -> None:
    targets = ReviewTargets().with_target(FIXTURE_KIND, FixtureReviewTarget())
    assert targets.kinds == (FIXTURE_KIND,)
    with pytest.raises(ValueError):
        targets.with_target(FIXTURE_KIND, FixtureReviewTarget())
    with pytest.raises(ValueError):
        ReviewTargets().with_target("", FixtureReviewTarget())


def test_an_unlanded_kind_is_refused_before_its_references_are_read() -> None:
    """No early scope: with no target registered nothing about the candidate is consulted."""

    class Exploding(FixtureReviewTarget):
        def subject(self, *args: Any) -> Any:
            raise AssertionError("an unregistered kind's subject was read")

    book, _, _, candidate = _world()
    targets = ReviewTargets().with_target("OtherKind", Exploding())
    with pytest.raises(ReviewRefusal, match="review_kind_unavailable"):
        _record(book, targets, review_input(candidate))
    assert replace(_request(review_input(candidate))).candidate.kind == FIXTURE_KIND
