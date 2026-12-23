"""The book checks what a review target answers and binds each cited item to its role.

A target's subject ``ArtifactRef`` must name exactly the current candidate and each evidence
``ArtifactRef`` exactly the cited item, else ``review_target_invalid`` (503: the kind's owner
answered wrongly); every recorded decision is a C202 ``SemanticReviewDecision`` under the one schema
validator before it is recorded (closed members, the digest pattern), else
``decision_schema_invalid``. A target is asked for each cited item in the role it was cited in. One
reviewer records at most one decision per exact candidate version, and the decisions are read per
tenant. Nothing is recorded on any refusal. ADR-139 §§5, 6.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.review_decisions import (
    Locator,
    ReviewDecisionBook,
    ReviewRefusal,
    ReviewRequest,
    ReviewSubject,
    ReviewTargets,
)
from tests.support.source_catalog import (
    FIXTURE_KIND,
    FIXTURE_KIND_PERMISSION,
    FixtureReviewTarget,
    fixture_locator,
    review_input,
)

T0 = datetime(2030, 1, 1, tzinfo=UTC)
AUTHORITY = {"id": "grant", "version": "5", "kind": "ReviewerGrant", "schema_version": "1",
             "digest": "e" * 64}  # fmt: skip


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


def _record(
    book: ReviewDecisionBook,
    target: FixtureReviewTarget,
    body: dict[str, Any],
    reviewer: str = "reviewer",
    tenant: str = "tenant-a",
) -> Any:
    return book.record(
        ReviewTargets().with_target(FIXTURE_KIND, target), "synthetic", tenant, _request(body),
        reviewer_id=reviewer, permissions=frozenset({FIXTURE_KIND_PERMISSION}),
        authority=AUTHORITY, command_id="cmd", now=T0,
    )  # fmt: skip


class Answering(FixtureReviewTarget):
    """A fixture target whose subject or evidence answer the test rewrites."""

    def __init__(
        self,
        subject_changes: Mapping[str, Any] | None = None,
        evidence_changes: Mapping[str, Mapping[str, Any]] | None = None,
    ) -> None:
        super().__init__()
        self.subject_changes = dict(subject_changes or {})
        self.evidence_changes = dict(evidence_changes or {})

    def subject(self, realm: str, tenant_id: str | None, cited: Locator) -> ReviewSubject | None:
        found = super().subject(realm, tenant_id, cited)
        if found is None or not self.subject_changes:
            return found
        artifact = {**found.artifact, **self.subject_changes}
        return ReviewSubject(found.current, artifact, found.author_ids, found.rubric)

    def evidence(self, realm: str, tenant_id: str | None, cited: Locator, role: Any) -> Any:
        found = super().evidence(realm, tenant_id, cited, role)
        changes = self.evidence_changes.get(cited.id)
        return found if found is None or changes is None else {**found, **changes}


def _candidate(target: FixtureReviewTarget, hex_value: str = "d" * 64) -> dict[str, Any]:
    return target.add("profile-1", "2", hex_value, "author")


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        pytest.param(Answering({"version": "1"}),
                     ("unavailable", "review_target_invalid", "/input/candidate_ref"),
                     id="subject-names-another-version"),
        pytest.param(Answering({"digest": "f" * 64}),
                     ("unavailable", "review_target_invalid", "/input/candidate_ref"),
                     id="subject-names-another-digest"),
        pytest.param(Answering({"extra": "member"}),
                     ("unavailable", "decision_schema_invalid", None), id="subject-open-members"),
        pytest.param(Answering({"schema_version": ""}),
                     ("unavailable", "decision_schema_invalid", None), id="subject-empty-member"),
        pytest.param(Answering(evidence_changes={"impact": {"id": "other"}}),
                     ("unavailable", "review_target_invalid", "/input/impact_ref"),
                     id="evidence-names-another-item"),
        pytest.param(Answering(evidence_changes={"readout": {"digest": "0" * 64}}),
                     ("unavailable", "review_target_invalid", "/input/readout_refs/0"),
                     id="evidence-names-another-digest"),
        pytest.param(Answering(evidence_changes={"rubric": {"locator": "x"}}),
                     ("unavailable", "decision_schema_invalid", None), id="evidence-open-members"),
        pytest.param(Answering(evidence_changes={"rubric": {"schema_version": 1}}),
                     ("unavailable", "decision_schema_invalid", None), id="evidence-not-a-string"),
    ],
)  # fmt: skip
def test_a_wrong_target_answer_is_refused_and_records_nothing(
    target: FixtureReviewTarget, expected: tuple[str, str, str | None]
) -> None:
    book = ReviewDecisionBook()
    candidate = _candidate(target)
    with pytest.raises(ReviewRefusal) as raised:
        _record(book, target, review_input(candidate))
    assert (raised.value.kind, raised.value.code, raised.value.pointer) == expected
    assert book.decisions("synthetic", "tenant-a") == ()


def test_a_digest_outside_the_c202_pattern_is_never_recorded() -> None:
    """The review's own probe: a target whose candidate digest is not hex."""
    target = FixtureReviewTarget()
    book = ReviewDecisionBook()
    candidate = _candidate(target, "NOT-HEX")
    with pytest.raises(ReviewRefusal, match="decision_schema_invalid"):
        _record(book, target, review_input(candidate))
    assert book.decisions("synthetic", "tenant-a") == ()


def test_each_cited_item_is_asked_for_in_its_own_role() -> None:
    target = FixtureReviewTarget()
    book = ReviewDecisionBook()
    candidate = _candidate(target)
    _record(book, target, review_input(candidate))
    assert target.roles == [("rubric", "rubric"), ("readout", "readout"), ("impact", "impact")]


@pytest.mark.parametrize(
    ("field_name", "pointer"),
    [("readout_refs", "/input/readout_refs/0"), ("impact_ref", "/input/impact_ref")],
)
def test_a_rubric_cited_as_a_readout_or_impact_is_refused(field_name: str, pointer: str) -> None:
    target = FixtureReviewTarget()
    book = ReviewDecisionBook()
    candidate = _candidate(target)
    rubric = fixture_locator("rubric", "1", "a" * 64, "ReviewRubric")
    cited: Any = [rubric] if field_name == "readout_refs" else rubric
    with pytest.raises(ReviewRefusal) as raised:
        _record(book, target, review_input(candidate, **{field_name: cited}))
    assert (raised.value.code, raised.value.pointer) == ("evidence_unavailable", pointer)
    assert book.decisions("synthetic", "tenant-a") == ()


def test_one_reviewer_decides_one_candidate_version_once() -> None:
    target = FixtureReviewTarget()
    book = ReviewDecisionBook()
    candidate = _candidate(target)
    first = _record(book, target, review_input(candidate))
    for decision in ("approve", "reject"):
        with pytest.raises(ReviewRefusal) as raised:
            _record(book, target, review_input(candidate, decision))
        assert (raised.value.kind, raised.value.code) == ("conflict", "decision_already_recorded")
    assert book.decisions("synthetic", "tenant-a") == (first,)
    other = _record(book, target, review_input(candidate), reviewer="other")  # another reviewer
    newer = target.add("profile-1", "3", "e" * 64, "author")  # a new candidate version
    again = _record(book, target, review_input(newer, "reject"))
    assert book.decisions("synthetic", "tenant-a") == (first, other, again)


def test_decisions_are_read_per_tenant() -> None:
    target = FixtureReviewTarget()
    book = ReviewDecisionBook()
    candidate = _candidate(target)
    in_a = _record(book, target, review_input(candidate), tenant="tenant-a")
    in_b = _record(book, target, review_input(candidate), tenant="tenant-b")
    assert book.decisions("synthetic", "tenant-a") == (in_a,)
    assert book.decisions("synthetic", "tenant-b") == (in_b,)
    assert book.decisions("synthetic", None) == ()
