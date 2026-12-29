"""A compatibility matrix claims no evidence class above fixture, however it was built
(ADR-223 §6): its constructor refuses an unmintable class and ``require_verified`` checks the
class of the matrix it is given again."""

from __future__ import annotations

import pytest

from engine.release import FIXTURE, HUMAN, LIVE, STAGING, build_matrix
from engine.release.compatibility import (
    CompatibilityMatrix,
    CompatibilityRefused,
    Entry,
    require_verified,
)
from engine.release.evidence import EvidenceClassError

PYTHON = Entry("python", "runtime", "3.13.18", None, "3.13.18", "verified", None)


@pytest.mark.parametrize("evidence_class", [STAGING, LIVE, HUMAN])
def test_a_directly_built_matrix_cannot_claim_an_observed_class(evidence_class):
    """Re-review MINOR-1: the probe's ``CompatibilityMatrix(..., "live")``."""
    with pytest.raises(EvidenceClassError, match="evidence_owner_unconnected"):
        CompatibilityMatrix((PYTHON,), None, evidence_class)


@pytest.mark.parametrize("evidence_class", [STAGING, LIVE, HUMAN])
def test_reliance_refuses_a_matrix_whose_class_was_forced(evidence_class):
    m = CompatibilityMatrix((PYTHON,), None, FIXTURE)
    object.__setattr__(m, "evidence_class", evidence_class)
    with pytest.raises(CompatibilityRefused, match="evidence_owner_unconnected"):
        require_verified(m, ["python"], evidence_class=evidence_class)


def test_reliance_refuses_anything_but_a_matrix():
    class Lookalike(CompatibilityMatrix):
        __slots__ = ()

    with pytest.raises(CompatibilityRefused, match="matrix_not_minted"):
        require_verified(Lookalike((PYTHON,), None, FIXTURE), ["python"], evidence_class=FIXTURE)


def test_a_minted_fixture_matrix_still_relies_at_fixture():
    m = build_matrix(lock=None, python_version_file="3.13.18", runtime="3.13.18", installed={})
    require_verified(m, ["python"], evidence_class=FIXTURE)
