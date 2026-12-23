"""Retention dispositions and residual evidence: kept only where the actual disposition permits."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest

from engine.provenance import (
    RecordRejected,
    Residual,
    accept_disposition,
    disposition_problems,
    residual_refusal,
)
from tests.support.provenance import disposition, rv
from tests.support.use_policy import DAY, T0


@pytest.mark.parametrize(
    ("raw", "problem"),
    [
        pytest.param(
            disposition("D") | {"basis_evidence": []},
            "retain_needs_basis_evidence",
            id="retain-without-basis",
        ),
        pytest.param(
            disposition("D", review_at=None),
            "retain_needs_finite_review_at",
            id="retain-without-review",
        ),
        pytest.param(
            disposition("D", decision="delete") | {"retained_fields_or_classes": ["coarse_scope"]},
            "delete_keeps_no_retained_class",
            id="delete-keeps-residual",
        ),
        pytest.param(
            disposition("D", decision="requires_decision") | {"conflicts": []},
            "requires_decision_names_its_conflict_or_unknown_owner",
            id="undecided-without-conflict",
        ),
        pytest.param(
            disposition("D", precision="coarse"),
            "precision_coarse_forbids_subject_selector",
            id="coarse-lists-subject-ids",
        ),
        pytest.param(
            disposition("D", precision="none", retained=("payload", "lookup_hash")),
            "precision_none_forbids_lookup_hash",
            id="none-lists-a-hash",
        ),
        pytest.param(
            disposition("D", precision="none", retained=("coarse_scope",)),
            "precision_none_forbids_coarse_scope",
            id="none-lists-coarse-residual",
        ),
        pytest.param(
            disposition("D", review_at=T0 + 9 * DAY, hard_expiry=T0 + DAY),
            "review_after_hard_expiry",
            id="review-after-expiry",
        ),
    ],
)
def test_disposition_invariants(raw: dict[str, Any], problem: str) -> None:
    """The F6 disposition invariants the schema cannot state (each one alone)."""
    assert problem in disposition_problems(raw)
    with pytest.raises(RecordRejected):
        accept_disposition(raw)


def _residual(kind: str, disposition_id: str = "D") -> Residual:
    return Residual(kind, rv(disposition_id), "synthetic residual")


@pytest.mark.parametrize(
    ("raw", "kind", "now", "refusal"),
    [
        pytest.param(
            disposition("D", precision="coarse", retained=("coarse_scope", "process_outcome")),
            "lookup_hash",
            T0,
            "precision_coarse_forbids_lookup_hash",
            id="hash-under-coarse",
        ),
        pytest.param(
            disposition("D", precision="coarse", retained=("coarse_scope", "process_outcome")),
            "subject_selector",
            T0,
            "precision_coarse_forbids_subject_selector",
            id="subject-id-under-coarse",
        ),
        pytest.param(
            disposition("D", precision="none", retained=("payload",)),
            "coarse_scope",
            T0,
            "precision_none_forbids_coarse_scope",
            id="anything-under-none",
        ),
        pytest.param(
            disposition("D"), "lookup_hash", T0, "class_not_retained", id="class-not-listed"
        ),
        pytest.param(
            disposition("D", decision="delete"),
            "coarse_scope",
            T0,
            "disposition_does_not_retain",
            id="delete-disposition",
        ),
        pytest.param(
            disposition("D", review_at=T0 + DAY),
            "subject_selector",
            T0 + 2 * DAY,
            "review_overdue",
            id="review-overdue",
        ),
        pytest.param(
            disposition("D", review_at=T0 + DAY, hard_expiry=T0 + 2 * DAY),
            "subject_selector",
            T0 + 3 * DAY,
            "hard_expiry_passed",
            id="hard-expiry",
        ),
    ],
)
def test_a_residual_needs_its_actual_disposition(
    raw: dict[str, Any], kind: str, now: Any, refusal: str
) -> None:
    """Tombstone/hash/residual evidence only if the actual disposition permits it now (AC2)."""
    held = accept_disposition(raw)  # itself valid: the refusal is the residual's
    assert residual_refusal(_residual(kind), held, now) == refusal


def test_permitted_residuals_by_precision() -> None:
    """Subject precision keeps listed subject residuals; coarse keeps only coarse ones."""
    subject = accept_disposition(disposition("D"))
    coarse = accept_disposition(
        disposition("D", precision="coarse", retained=("coarse_scope", "process_outcome"))
    )
    assert residual_refusal(_residual("subject_selector"), subject, T0) is None
    assert residual_refusal(_residual("coarse_scope"), coarse, T0) is None
    assert residual_refusal(_residual("process_outcome"), coarse, T0 + timedelta(days=29)) is None


def test_a_residual_naming_another_disposition_is_refused() -> None:
    held = accept_disposition(disposition("D"))
    assert residual_refusal(_residual("subject_selector", "OTHER"), held, T0) == (
        "disposition_missing"
    )
    assert residual_refusal(_residual("subject_selector"), None, T0) == "disposition_missing"


def test_an_unknown_residual_kind_is_refused() -> None:
    with pytest.raises(ValueError):
        Residual("audit_label", rv("D"), "an 'audit' label is no exemption")
