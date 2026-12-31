"""Every change the database tests use, as far as it goes without a database: it decodes, its
content assembles, the real assertion handler judges it, and the act may or may not write it. A
case that is itself wrong fails here, not first on a server."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_commits import acceptance as kernel
from engine.canonical_content import ContentContext, ContentLimits, assemble
from engine.semantic_acceptance.accepted_content import ChangeContent, Proposed
from engine.semantic_acceptance.act import _require_writable, _retention_id
from engine.semantic_eligibility import Act, EligibilityRefusal
from tests.support.bound_uses import ACTS, BoundUses
from tests.support.canonical_commits import EPOCH, TENANT, gates
from tests.support.change_cases import (
    STALE_OR_INCOMPLETE,
    Staging,
    another_activation,
    no_activation,
    on_heads,
    other_effect,
    rebind,
    supersede,
    two_retentions,
)
from tests.support.semantic_acceptance import IDENTITIES, UNTIL, at_epoch, change
from tests.support.semantic_eligibility import AssertionWorld, FakeConnection

NOW = datetime(2026, 12, 31, 9, tzinfo=UTC)


def judged(
    assertions: AssertionWorld, epoch: int = EPOCH, **changes: Any
) -> tuple[Any, ChangeContent]:
    """The staged change, its content judged by the real handler as the kernel does."""
    world: Any = Staging()
    proposal = change(world, assertions, **changes)
    union = assemble(world.staged[-1], lambda _: None, ContentLimits())
    assert union.base_snapshot == proposal.input_vector
    context = ContentContext(proposal, union, TENANT, NOW)
    connection: Any = FakeConnection({s: (epoch, True, False) for s in "AB"})
    found = assertions.handler().judge(connection, context, union.items)
    bodies = {i.body["effect_id"]: Proposed(found.owners[i.key], dict(i.body)) for i in union.items}
    return proposal, ChangeContent(bodies)


@pytest.mark.parametrize("edit", [e for e, _ in STALE_OR_INCOMPLETE] + [other_effect])
def test_the_content_of_an_edited_change_is_eligible(assertions: AssertionWorld, edit: Any) -> None:
    """So what refuses it on the database is the edited member."""
    proposal, content = judged(assertions, edit=edit)
    if edit is no_activation:
        assert proposal.effect()["activation_refs"] == []
        return
    _require_writable(content, proposal, IDENTITIES)
    if edit is two_retentions:
        with pytest.raises(CommitRefusal, match="retention_not_one"):
            _retention_id(proposal)
    else:
        assert _retention_id(proposal) == "scenario-retention"


def test_a_later_change_on_the_heads_of_the_first_is_eligible(assertions: AssertionWorld) -> None:
    heads = dict.fromkeys("AB", ("the-first-change", 2))
    proposal, content = judged(assertions, edit=on_heads(heads), name="later-content", base=2)
    assert {cut[1] for cut in proposal.input_vector} == {2} and proposal.group_id == "G3"
    assert {(h.version, h.revision) for h in proposal.expected_heads} == {heads["A"]}
    _require_writable(content, proposal, IDENTITIES)


def code_of(content: ChangeContent, proposal: Any, named: Any = IDENTITIES) -> str:
    with pytest.raises(CommitRefusal) as caught:
        _require_writable(content, proposal, named)
    return caught.value.code


def test_only_the_missing_owner_of_closures_refuses_a_replacement(
    assertions: AssertionWorld,
) -> None:
    proposal, content = judged(assertions, contents=supersede)
    assert code_of(content, proposal) == "closure_unowned"


def test_content_nobody_writes_is_refused_whole(assertions: AssertionWorld) -> None:
    proposal, content = judged(assertions)
    others = ChangeContent(content.assertions, ("membership_plans",))
    assert code_of(others, proposal) == "content_rows_unowned"
    _require_writable(others, proposal, IDENTITIES, {"membership_plans": ()})  # its rows' owner
    two = ChangeContent(content.assertions, ("membership_plans", "support_attachments"))
    with pytest.raises(CommitRefusal, match=r"content_rows_unowned: support_attachments$"):
        _require_writable(two, proposal, IDENTITIES, {"membership_plans": ()})
    one = {"expected-status": IDENTITIES["expected-status"]}
    assert code_of(content, proposal, one) == "identity_set_differs"


def test_the_change_names_exactly_the_activations_its_assertions_cite(
    assertions: AssertionWorld,
) -> None:
    proposal, content = judged(assertions, edit=another_activation)
    assert code_of(content, proposal) == "activation_set_differs"
    stated = proposal.effect()["activation_refs"]
    _require_writable(content, proposal, IDENTITIES, {"support_attachments": stated[1:]})
    extra = {"support_attachments": [stated[0] | {"id": "activation-3"}]}
    with pytest.raises(CommitRefusal, match="activation_set_differs"):
        _require_writable(content, proposal, IDENTITIES, extra)


def test_an_unknown_activation_is_absent(assertions: AssertionWorld) -> None:
    """What the database test of an activation nobody cites expects of the check."""
    proposal, _ = judged(assertions, edit=another_activation)
    act = Act(assertions.chain.realm, TENANT, proposal.owning_scopes, assertions.handler().effect,
              NOW, proposal.read_only_scopes)  # fmt: skip
    connection: Any = FakeConnection()
    check, refs = assertions.chain.check(), proposal.effect()["activation_refs"]
    assert check.require_current(connection, refs[0], act)
    with pytest.raises(EligibilityRefusal) as caught:
        check.require_current(connection, refs[1], act)
    assert caught.value.kind == "absent"


def test_the_real_gate_permits_every_binding_of_the_bound_change(
    assertions: AssertionWorld,
) -> None:
    """The kernel's own judgement of each participant's and each read binding."""
    uses, world = BoundUses(until=UNTIL), Staging()
    bound = {act: uses.record(act) for act in ACTS}
    epoch = bound["store"]["current_policy_epoch_at_gate"]
    at_epoch(world, assertions, epoch)  # type: ignore[arg-type]
    proposal, content = judged(assertions, epoch, edit=rebind(bound))
    _require_writable(content, proposal, IDENTITIES)
    current = gates(uses.gate())  # type: ignore[arg-type]
    for participant in proposal.participants:
        for binding in participant.bindings:
            kernel._judge(current, binding, participant.scope_id, TENANT, NOW)
    epochs = {scope: int(epoch) for scope in "AB"}
    kernel._check_read_bindings(proposal, current, epochs, TENANT, NOW)
    another = {"id": "keep-forever", "version": "1"}
    changed = change(world, assertions, name="another",  # type: ignore[arg-type]
                     edit=rebind(bound, retention_ref=another))  # fmt: skip
    with pytest.raises(CommitRefusal, match="use_denied"):
        kernel._check_read_bindings(changed, current, epochs, TENANT, NOW)
    assert epoch != EPOCH
