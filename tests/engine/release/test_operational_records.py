"""Operational records keep their evidence class: no paper operational pass, no fixture record
standing in for staging, and incidents resolve only after an observed canary and review
(OPS04 AC4; G5 §§4-6)."""

from __future__ import annotations

import pytest

from engine.release import (
    DESIGN,
    FIXTURE,
    LIVE,
    STAGING,
    OperationalBook,
    OperationalRefused,
    measured_only,
)
from engine.release.evidence import EvidenceClassError
from tests.engine.release.support import T0

SUBJECT = "release:" + "a" * 64


@pytest.fixture
def book():
    return OperationalBook()


def passed(book, kind="canary", subject=SUBJECT, evidence_class=STAGING, **kw):
    return book.record(
        kind, subject, evidence_class, observed=True, outcome="passed", observer_id="observer",
        at=T0, evidence_refs=("readout-1",), **kw,
    )  # fmt: skip


def test_a_design_record_is_never_observed_and_never_passes(book):
    book.record("canary", SUBJECT, DESIGN, observed=False, outcome="passed",
                observer_id="planner", at=T0)  # fmt: skip
    assert not book.passes("canary", SUBJECT, DESIGN)
    with pytest.raises(OperationalRefused, match="design_never_observed"):
        book.record("canary", SUBJECT, DESIGN, observed=True, outcome="passed",
                    observer_id="planner", at=T0, evidence_refs=("x",))  # fmt: skip


def test_a_fixture_pass_never_satisfies_staging_or_live(book):
    passed(book, evidence_class=FIXTURE)
    assert book.passes("canary", SUBJECT, FIXTURE)
    assert not book.passes("canary", SUBJECT, STAGING)
    assert not book.passes("canary", SUBJECT, LIVE)
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        book.require_pass("canary", SUBJECT, STAGING)


def test_an_unobserved_record_never_passes(book):
    book.record("migration", SUBJECT, STAGING, observed=False, outcome="passed",
                observer_id="o", at=T0)  # fmt: skip
    assert not book.passes("migration", SUBJECT, STAGING)


def test_an_observed_record_needs_its_evidence(book):
    with pytest.raises(OperationalRefused, match="evidence_required"):
        book.record("canary", SUBJECT, STAGING, observed=True, outcome="passed",
                    observer_id="o", at=T0)  # fmt: skip


def test_a_later_failure_withdraws_an_earlier_pass(book):
    passed(book)
    book.record("canary", SUBJECT, STAGING, observed=True, outcome="failed",
                observer_id="o", at=T0, evidence_refs=("readout-2",))  # fmt: skip
    assert not book.passes("canary", SUBJECT, STAGING)
    passed(book)
    assert book.passes("canary", SUBJECT, STAGING)


def test_a_pass_is_for_its_exact_kind_and_subject(book):
    passed(book)
    assert not book.passes("canary", "release:" + "b" * 64, STAGING)
    assert not book.passes("release", SUBJECT, STAGING)


def test_a_restore_names_its_runbook(book):
    with pytest.raises(OperationalRefused, match="runbook_required"):
        passed(book, kind="restore")
    assert passed(book, kind="restore", runbook="RB1").runbook == "RB1"
    with pytest.raises(OperationalRefused, match="runbook_required"):
        passed(book, kind="restore", runbook="RB8")


def test_closed_vocabularies(book):
    with pytest.raises(OperationalRefused, match="kind_unknown"):
        passed(book, kind="vibes")
    with pytest.raises(EvidenceClassError):
        passed(book, evidence_class="agent")
    with pytest.raises(OperationalRefused, match="outcome_unknown"):
        book.record("canary", SUBJECT, STAGING, observed=True, outcome="ok",
                    observer_id="o", at=T0, evidence_refs=("r",))  # fmt: skip
    with pytest.raises(OperationalRefused, match="observed_not_boolean"):
        book.record("canary", SUBJECT, STAGING, observed=1, outcome="passed",
                    observer_id="o", at=T0, evidence_refs=("r",))  # fmt: skip


def walk(book, *states, evidence_class=STAGING):
    for state in states:
        book.advance("incident-1", state, "operator", T0, evidence_class=evidence_class)


def test_an_incident_resolves_only_after_an_observed_canary_and_review(book):
    book.detect("incident-1", SUBJECT, "P1", "operator", T0)
    walk(book, "contained", "assessed", "recovering", "scoped_canary")
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        walk(book, "resolved")
    passed(book, evidence_class=FIXTURE)
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        walk(book, "resolved")
    passed(book)
    with pytest.raises(OperationalRefused, match="review_unobserved"):
        walk(book, "resolved")
    passed(book, kind="incident_review", subject="incident-1")
    walk(book, "resolved")
    assert book.incident("incident-1").state == "resolved"
    assert [s for s, _, _ in book.incident("incident-1").history][-1] == "resolved"


def test_incident_transitions_are_g5s(book):
    book.detect("incident-1", SUBJECT, "P0", "operator", T0)
    with pytest.raises(OperationalRefused, match="transition_undeclared"):
        walk(book, "recovering")
    walk(book, "awaiting_authority", "contained")
    with pytest.raises(OperationalRefused, match="incident_exists"):
        book.detect("incident-1", SUBJECT, "P0", "operator", T0)
    with pytest.raises(OperationalRefused, match="severity_unknown"):
        book.detect("incident-2", SUBJECT, "P9", "operator", T0)


def test_only_measured_metrics_count_as_measured():
    observations = [{"status": "measured"}, {"status": "synthetic"}, {"status": "unknown"}]
    assert measured_only(observations) == ({"status": "measured"},)
