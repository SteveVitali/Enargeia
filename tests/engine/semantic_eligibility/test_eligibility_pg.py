"""AC1/AC2 on PostgreSQL: the check and the real assertion handler inside the one canonical
transaction (TX-A) over the D201 two-scope world, judged at the database's own clock. Synthetic
fixture state only: the journey's chain with later expiries, its owners fixtures."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, accept_change
from engine.canonical_content import ContentHandlers
from engine.semantic_eligibility import EligibilityRefusal
from tests.support.canonical_commits import (
    D202_SCHEMA_ID,
    RETENTION,
    TENANT,
    CommitWorld,
    decoded,
    gates,
)
from tests.support.canonical_content import (
    content_validator,
    content_validators,
    sealed,
    staged_manifest,
    with_manifest,
)
from tests.support.semantic_eligibility import (
    ACTIVATION,
    RELATION,
    STATUS,
    AssertionWorld,
    Doc,
    standing_chain,
)

pytestmark = pytest.mark.pg

UNTIL = "2099-01-01T00:00:00Z"


@pytest.fixture
def assertions() -> AssertionWorld:
    chain = standing_chain(UNTIL)
    chain.tenant = TENANT
    return AssertionWorld(chain)


def change(world: CommitWorld, assertions: AssertionWorld) -> Doc:
    """The two-scope proposal over the journey's assertions citing the standing activation."""
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    body["assertion_effects"] = [
        assertions.standing_assertion(b, UNTIL) for b in (STATUS, RELATION)
    ]
    record = sealed("ContentManifest", "eligibility-content", copy.deepcopy(body))
    world.stage(record, "A", D202_SCHEMA_ID)
    return with_manifest(record["artifact"])


def accept(world: CommitWorld, proposal: Doc, assertions: AssertionWorld) -> Any:
    handlers = ContentHandlers().with_handler(assertions.handler())
    return accept_change(
        world.conn, decoded(proposal), tenant_id=TENANT, gates=gates(), retention_ref=RETENTION,
        validators=content_validators(content_validator(handlers)),
    )  # fmt: skip


def require(world: CommitWorld, assertions: AssertionWorld) -> Any:
    """The one check a caller runs first, on every path, in its own open transaction."""
    chain = assertions.chain
    act = chain.act(tenant_id=TENANT, now=world.now())
    return chain.check().require_current(world.conn, chain.ref(ACTIVATION), act)


def test_eligible_assertions_are_committed_to_their_owning_scopes(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    acceptance = accept(eligibility_world, change(eligibility_world, assertions), assertions)
    assert acceptance.members == (("A", 2), ("B", 2)) and not acceptance.replayed


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        ({"may_promote": False}, ("forbidden", "authority_denied")),
        ({"active": None}, ("unavailable", "active_head_unknown")),
        ({"generation": 4}, ("stale", "control_generation_changed")),
        ({"clock": None}, ("unavailable", "observation_clock_unknown")),
    ],
)
def test_a_refusal_reaches_the_caller_unchanged_and_writes_nothing(
    eligibility_world: CommitWorld, assertions: AssertionWorld, answers: Doc,
    expected: tuple[str, str],
) -> None:  # fmt: skip
    proposal = change(eligibility_world, assertions)
    before = eligibility_world.written()
    assertions.chain.answers = answers
    with pytest.raises(CommitRefusal) as caught:
        accept(eligibility_world, proposal, assertions)
    assert (caught.value.disposition, caught.value.code) == expected
    assert eligibility_world.written() == before
    assertions.chain.answers = {}  # the same transaction still accepts once it is eligible
    assert accept(eligibility_world, proposal, assertions).members == (("A", 2), ("B", 2))


def test_a_replayed_effect_is_judged_by_the_callers_own_call_not_by_the_kernel(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    """The kernel answers a completed effect with its original receipt and never dispatches the
    handler again: a caller that relied on that receipt alone would rely on an earlier answer.
    The one check refuses on that path as on the first (DATA02D runs it first, D-SEM04E-3)."""
    proposal = change(eligibility_world, assertions)
    require(eligibility_world, assertions)
    first = accept(eligibility_world, proposal, assertions)
    assertions.chain.answers = {"may_promote": False}
    asked = len(assertions.chain.asked)
    again = accept(eligibility_world, proposal, assertions)
    assert again.replayed and again.receipt_ref == first.receipt_ref
    assert len(assertions.chain.asked) == asked
    with pytest.raises(EligibilityRefusal) as caught:
        require(eligibility_world, assertions)
    assert caught.value.code == "authority_denied"


def test_no_other_writer_changes_a_scope_between_the_check_and_the_callers_commit(
    committed_scopes: Callable[[], Any], assertions: AssertionWorld
) -> None:
    caller, writer = CommitWorld(committed_scopes()), committed_scopes()
    writer.execute("SET lock_timeout = '300ms'")
    writer.commit()
    advance = "UPDATE g2_contract.control_scope SET policy_epoch = 4 WHERE scope_id = 'B'"
    require(caller, assertions)
    with pytest.raises(psycopg.errors.LockNotAvailable):
        writer.execute(advance)
    writer.rollback()
    caller.conn.commit()
    writer.execute(advance)
    writer.commit()
    with pytest.raises(EligibilityRefusal) as caught:
        require(caller, assertions)
    assert caught.value.code == "policy_epoch_changed"


@pytest.mark.parametrize(
    ("column", "value", "code"),
    [
        ("policy_epoch", 4, "policy_epoch_changed"),
        ("barrier_installed", True, "control_unavailable"),
        ("control_available", False, "control_unavailable"),
    ],
)
def test_one_changed_control_row_refuses(
    eligibility_world: CommitWorld, assertions: AssertionWorld, column: str, value: Any, code: str
) -> None:
    require(eligibility_world, assertions)
    eligibility_world.x(
        f"UPDATE g2_contract.control_scope SET {column} = %s WHERE scope_id = 'B'", value
    )
    with pytest.raises(EligibilityRefusal) as caught:
        require(eligibility_world, assertions)
    assert caught.value.code == code


def test_outside_a_transaction_nothing_is_judged(
    eligibility_world: CommitWorld, assertions: AssertionWorld
) -> None:
    now = eligibility_world.now()
    eligibility_world.conn.rollback()
    chain = assertions.chain
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(
            eligibility_world.conn, chain.ref(ACTIVATION), chain.act(tenant_id=TENANT, now=now)
        )
    assert caught.value.code == "transaction_required" and chain.asked == []
