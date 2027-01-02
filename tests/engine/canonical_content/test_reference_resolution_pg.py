"""The union's references resolved against the accepted base snapshot through the transaction
(ADR-193 §1): only an exact artifact, accepted in a readable scope at or below the base cut,
resolves; an unknown closure refuses the whole change before any handler runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, accept_change
from engine.canonical_content import (
    ContentContext,
    ContentHandlers,
    ContentItem,
    Judgement,
    accepted_in_base,
    effect_key,
)
from engine.codec import VersionRef
from tests.support.canonical_commits import (
    D201_SCHEMA_ID,
    D202_SCHEMA_ID,
    RETENTION,
    TENANT,
    CommitWorld,
    accepted_proposal,
    decoded,
    gates,
    refingerprint,
)
from tests.support.canonical_content import (
    RuleOwners,
    content_validator,
    content_validators,
    sealed,
    staged_manifest,
    trace_rule,
)

pytestmark = pytest.mark.pg

RELATION = '["assertion_effects","expected-scoped-relation"]'
STATUS = '["assertion_effects","expected-status"]'


def old(world: CommitWorld, artifact_id: str, scope: str = "A", accepted: int | None = 1) -> Any:
    """A record staged in ``scope`` (accepted there at ``accepted``, or only staged): its ref."""
    record = sealed("AssertionVersion", artifact_id, {"note": artifact_id})
    ref = world.stage(record, scope, D201_SCHEMA_ID)
    if accepted is not None:
        world.x(
            "INSERT INTO engine_p2.accepted_artifact VALUES (%s, %s, %s, %s, %s)",
            scope, ref.kind, ref.id, ref.version, accepted,
        )  # fmt: skip
    return ref


def test_only_an_exact_record_accepted_in_a_readable_scope_by_the_cut_resolves(
    content_world: CommitWorld,
) -> None:
    content_world.base_commit("A", 2)
    exact = old(content_world, "old-exact")
    later = old(content_world, "old-later", accepted=2)
    staged = old(content_world, "old-staged", accepted=None)
    hidden = old(content_world, "old-hidden", scope="B")
    other = VersionRef(exact.kind, exact.id, exact.version, "f" * 64)
    found = accepted_in_base(content_world.conn, ["A"], (("A", 1), ("B", 1)))
    assert found((exact, later, staged, hidden, other)) == frozenset({exact})
    wider = accepted_in_base(content_world.conn, ["A", "B"], (("A", 2), ("B", 1)))
    assert wider((exact, later, staged, hidden)) == frozenset({exact, later, hidden})


@dataclass
class ClosureOwners:
    """The fixture closure handler: every closure owned by ``owner``."""

    owner: str = "A"
    category: str = "closure_refs"
    handler: VersionRef = field(
        default_factory=lambda: VersionRef("ContentHandler", "fixture-closures", "1", "b" * 64)
    )
    seen: list[tuple[str, ...]] = field(default_factory=list)

    def judge(
        self, conn: Any, context: ContentContext, items: tuple[ContentItem, ...]
    ) -> Judgement:
        self.seen.append(tuple(i.key for i in items))
        return Judgement({i.key: self.owner for i in items})


def closing(world: CommitWorld, target: Any) -> tuple[dict[str, Any], str]:
    """The proposal naming the inline manifest with one more item, a closure of ``target``, and
    an allocation of all three keys; the closure's key."""
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    body["closure_refs"] = [target.to_json()]
    manifest = sealed("ContentManifest", "dcore-closing", body)
    world.stage(manifest, "A", D202_SCHEMA_ID)
    key = effect_key("closure_refs", target.to_json())
    rows = [(RELATION, "B"), (STATUS, "A"), (key, "A")]
    allocation = world.stage_sealed(
        "EffectAllocationManifest", "dcore-closing-allocation",
        {"form": "inline", "complete": True,
         "allocations": [{"effect_key": k, "owning_scope_id": o} for k, o in rows]},
    )  # fmt: skip
    proposal = accepted_proposal()
    proposal["effect"]["proposed_content_manifest"] = dict(manifest["artifact"])
    proposal["effect"]["allocation_manifest_ref"] = dict(allocation)
    return refingerprint(proposal), key


def handlers(closures: ClosureOwners, assertions: RuleOwners) -> Any:
    return content_validators(
        content_validator(ContentHandlers().with_handler(assertions).with_handler(closures))
    )


def test_a_closure_of_a_record_accepted_in_the_base_is_accepted(
    content_world: CommitWorld,
) -> None:
    proposal, key = closing(content_world, old(content_world, "old-A"))
    closures = ClosureOwners()
    acceptance = accept_change(
        content_world.conn, decoded(proposal), tenant_id=TENANT,
        validators=handlers(closures, RuleOwners(trace_rule())), gates=gates(),
        retention_ref=RETENTION,
    )  # fmt: skip
    assert acceptance.members == (("A", 2), ("B", 2))
    assert closures.seen == [(key,)]


@pytest.mark.parametrize(
    "target",
    ["unknown", "staged-only", "later-commit", "other-digest"],
)
def test_an_unknown_closure_refuses_the_whole_change_before_any_handler(
    content_world: CommitWorld, target: str
) -> None:
    content_world.base_commit("A", 2)
    if target == "unknown":
        ref = VersionRef("AssertionVersion", "nowhere", "1", "0" * 64)
    elif target == "staged-only":
        ref = old(content_world, "old-staged", accepted=None)
    elif target == "later-commit":
        ref = old(content_world, "old-later", accepted=2)
    else:
        held = old(content_world, "old-A")
        ref = VersionRef(held.kind, held.id, held.version, "f" * 64)
    proposal, _ = closing(content_world, ref)
    content_world.x("SELECT 1")
    before = content_world.written()
    closures, assertions = ClosureOwners(), RuleOwners(trace_rule())
    with pytest.raises(CommitRefusal) as caught:
        accept_change(
            content_world.conn, decoded(proposal), tenant_id=TENANT,
            validators=handlers(closures, assertions), gates=gates(), retention_ref=RETENTION,
        )  # fmt: skip
    assert (caught.value.code, caught.value.disposition) == ("closure_unknown", "invalid")
    assert (closures.seen, assertions.seen) == ([], [])
    assert content_world.written() == before
