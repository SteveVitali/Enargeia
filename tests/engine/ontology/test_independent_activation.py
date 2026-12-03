"""Author, evaluator and approver of a version are independent principals.

E201 ``x-semantic-guards``: "independent author/evaluator/approver and current authority checked
at effect boundary". Every principal who evaluated a candidate version (approved, rejected or
requested changes) is barred from activating it, not only the reviewer of the approval in force;
an abstention evaluates nothing. A later approval by another reviewer never lifts the bar.
REQ-P2-ONT-0001; ADR-124 §2.
"""

from __future__ import annotations

import pytest

from engine.ontology import OntologyRegistry, RegistryRefusal, activation_blockers
from tests.engine.ontology.support import (
    OPERATOR,
    REVIEWER,
    activate,
    approve,
    registered,
    state,
)
from tests.support.ontology import permits


def _refused(registry, operator):
    with pytest.raises(RegistryRefusal) as refused:
        activate(registry, "permits", operator=operator)
    return refused.value.kind, refused.value.code


def test_P02_the_first_reviewer_may_not_activate_after_a_second_approval():
    """Audit P02: REVIEWER approved, a colluder approved later (taking over as the approval in
    force) and REVIEWER then activated. The evaluator is never the approver."""
    registry = OntologyRegistry()
    registered(registry, permits())
    approve(registry, "permits", reviewer=REVIEWER)
    approve(registry, "permits", reviewer="principal-colluder")
    assert _refused(registry, REVIEWER) == ("forbidden", "independent_approval_required")
    assert state(registry, "permits").active is None
    activate(registry, "permits", operator=OPERATOR)  # an independent principal still may
    assert state(registry, "permits").lifecycle == "active"


def test_P02b_a_rejecting_reviewer_may_not_activate_after_someone_else_approves():
    registry = OntologyRegistry()
    registered(registry, permits())
    approve(registry, "permits", reviewer=REVIEWER, decision="reject")
    approve(registry, "permits", reviewer="principal-other")
    assert _refused(registry, REVIEWER) == ("forbidden", "independent_approval_required")
    assert state(registry, "permits").lifecycle == "reviewed"


def test_p3_every_approver_of_the_version_is_barred():
    """Review p3: r1 approved, r2 approved, r1 activated (only the in-force approver was
    barred)."""
    reg = OntologyRegistry()
    registered(reg, permits())
    approve(reg, "permits", reviewer="r1")
    approve(reg, "permits", reviewer="r2")
    for evaluator in ("r1", "r2"):
        assert _refused(reg, evaluator) == ("forbidden", "independent_approval_required")
    assert state(reg, "permits").lifecycle == "reviewed"


def test_a_request_for_changes_bars_its_reviewer_and_an_abstention_does_not():
    registry = OntologyRegistry()
    registered(registry, permits())
    approve(registry, "permits", reviewer="principal-asker", decision="request_changes")
    approve(registry, "permits", reviewer="principal-abstainer", decision="abstain")
    approve(registry, "permits", reviewer=REVIEWER)
    current = state(registry, "permits")
    head = current.head
    assert current.evaluators(head) == frozenset({"principal-asker", REVIEWER})

    def blockers(actor):
        return activation_blockers(current, head, actor, lambda ref: True, lambda ref: False)

    assert "independent_approval_required" in blockers("principal-asker")
    assert blockers("principal-abstainer") == []
    activate(registry, "permits", operator="principal-abstainer")
    assert state(registry, "permits").lifecycle == "active"


@pytest.mark.parametrize("cancelling", ["reject", "request_changes"])
def test_a_cancelled_approval_is_not_in_force_or_cited(cancelling):
    """An approval followed by a rejection or a request for changes is not in force: the head is
    a draft again and nothing names the cancelled approval as the one to cite (kills the
    ``approval-cancelled-by-reject`` and ``reject-clears-approval`` mutants)."""
    registry = OntologyRegistry()
    registered(registry, permits())
    approve(registry, "permits", reviewer=REVIEWER)
    approve(registry, "permits", reviewer="principal-second", decision=cancelling)
    current = state(registry, "permits")
    assert current.lifecycle == "draft"
    assert current.approval(current.head) is None
