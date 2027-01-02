"""AC1/AC3: every C202 ``x_review_mutation_guards`` row refuses before any effect.

``closure_changed`` is the fixture program owner's answer, not a comparison of this check: the
whole R1-rule row and the first half of R1-dependency are the program owner's to refuse
(``SemanticPrograms.rejudge``; over the landed owner in ``test_landed_owners.py``), and the check
refuses because that owner does. Every other code here is the check's or the handler's own.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.schemas import C202
from engine.semantic_eligibility import EligibilityRefusal
from tests.support.paths import REPO_ROOT
from tests.support.semantic_eligibility import (
    ACTIVATION,
    EVALUATION,
    JOIN,
    NOW,
    PROGRAM,
    STATUS,
    AssertionWorld,
    FakeConnection,
    JourneyChain,
    content_context,
    item,
    production_chain,
)

MODEL = {"kind": "ModelProgramVersion", "id": "model-x", "version": "1", "schema_version": "1",
         "digest": "d" * 64}  # fmt: skip


def activation_code(chain: JourneyChain, connection: Any, ref: Any = None) -> str:
    with pytest.raises(EligibilityRefusal) as caught:
        chain.check().require_current(connection, ref or chain.ref(ACTIVATION), chain.act())
    return caught.value.code


def rule(chain: JourneyChain, connection: Any) -> set[str]:
    chain.change("preserve-native", lambda b: b.update(rule_id="another"))
    return {activation_code(chain, connection)}


def join(chain: JourneyChain, connection: Any) -> set[str]:
    codes = set()
    original = copy.deepcopy(chain.records[JOIN])
    for edit in (
        lambda b: b["key_pairs"][0].update(namespace="another"),
        lambda b: b.update(cardinality="many_many"),
        lambda b: b["valid_extent_rule_ref"].update(digest="e" * 64),
        lambda b: b["relation_predicate_ref"].update(id="predicate.same_operator"),
    ):
        chain.records[JOIN] = copy.deepcopy(original)
        chain.change(JOIN, edit)
        chain.answers["require_program_current"] = None  # the check's own link, not the closure's
        codes.add(activation_code(chain, connection))
    return codes


def model(chain: JourneyChain, connection: Any) -> set[str]:
    chain.reseal(PROGRAM, lambda b: b["model_program_refs"].append(dict(MODEL)))
    codes = {activation_code(chain, connection)}  # not an entry of the pinned manifest
    chain.reseal("dependency-closure-1", lambda b: b["entries"].append(
        {"ref": dict(MODEL), "role": "dependency", "schema_def": "ModelProgramVersion",
         "requires": []}))  # fmt: skip
    codes.add(activation_code(chain, connection))  # behind a program that says deterministic
    chain.reseal(PROGRAM, lambda b: b.update(deterministic=False))
    return codes | {activation_code(chain, connection)}  # and never allowed by the policy


def executable(chain: JourneyChain, connection: Any) -> set[str]:
    chain.change(PROGRAM, lambda b: b["mapping_edges"][0].update(relation="approximate"))
    codes = {activation_code(chain, connection)}
    chain.records[PROGRAM]["mapping_edges"][0]["relation"] = "source_broader_than_target"
    chain.change("emit-native-status", lambda b: b.update(action={"op": "abstain", "reason": "x"}))
    codes.add(activation_code(chain, connection))
    chain.answers["require_program_current"] = None  # the handler's own link, not the closure's
    world = AssertionWorld(chain)
    with pytest.raises(CommitRefusal) as caught:
        world.handler().judge(connection, content_context(), (item(world.assertion(STATUS)),))
    return codes | {f"handler:{caught.value.code}"}


def authority(chain: JourneyChain, connection: Any) -> set[str]:
    codes = set()
    for name, answer in (("may_promote", False), ("generation", 4)):
        chain.answers = {name: answer}
        codes.add(activation_code(chain, connection))
    chain.answers = {}
    connection.rows["B"] = (4, True, False)
    return codes | {activation_code(chain, connection)}


def dependency(chain: JourneyChain, connection: Any) -> set[str]:
    chain.change("operators-1", lambda b: b["operators"][0]["implementation_ref"].update(
        digest="f" * 64))  # fmt: skip
    codes = {activation_code(chain, connection)}

    def unpin(body: dict[str, Any]) -> None:
        body["entries"] = [e for e in body["entries"] if e["ref"]["id"] != "emit-native-status"]

    chain.reseal("dependency-closure-1", unpin)
    return codes | {activation_code(chain, connection)}


def preload(chain: JourneyChain, connection: Any) -> set[str]:
    codes = set()
    for kind in ("NativePreservationProfile", "ConsumerReceipt"):
        codes.add(activation_code(chain, connection, chain.ref(ACTIVATION) | {"kind": kind}))
    return codes


def time(chain: JourneyChain, connection: Any) -> set[str]:
    world = AssertionWorld(chain)
    later = NOW + timedelta(hours=1, minutes=40)  # 14:00
    body = world.assertion(STATUS, produced_at="2026-11-12T14:00:00Z")
    kept = world.handler().judge(connection, content_context(later), (item(body),))
    assert kept.owners == {item(body).key: "A"}  # the replay keeps the 12:00 observation
    for bound in ("lower", "upper"):
        body["observation_clocks"][0]["clock"][bound] = "2026-11-12T14:00:00Z"
    with pytest.raises(CommitRefusal) as caught:
        world.handler().judge(connection, content_context(later), (item(body),))
    return {caught.value.code}


def truth(chain: JourneyChain, connection: Any) -> set[str]:
    live = production_chain()
    live.reseal(EVALUATION, lambda b: b.update(chain.records[EVALUATION] | {
        "artifact": b["artifact"], "result": "unexecuted",
        "evidence_class": "design_expected_unexecuted", "completed_at": None}))  # fmt: skip
    return {activation_code(live, connection)}


def f1act(chain: JourneyChain, connection: Any) -> set[str]:
    world, codes = AssertionWorld(chain), set()
    for gate, scope in (("store", "derive"), ("derive", "store"), ("store", "store")):
        body = world.assertion(STATUS)
        body["current_policy_binding"]["gate_act"] = gate
        body["current_policy_binding"]["f1_evaluation"]["request_scope"]["act"] = scope
        with pytest.raises(CommitRefusal) as caught:
            world.handler().judge(connection, content_context(), (item(body),))
        codes.add(caught.value.code)
    return codes


GUARDS: dict[str, tuple[Callable[[JourneyChain, Any], set[str]], set[str]]] = {
    "R1-rule": (rule, {"closure_changed"}),
    "R1-join": (join, {"record_not_exact"}),
    "R1-model": (model, {"dependency_not_pinned", "deterministic_mismatch", "model_not_allowed"}),
    "R1-executable": (
        executable, {"record_not_exact", "closure_changed", "handler:record_not_exact"},
    ),
    "R1-authority": (
        authority, {"authority_denied", "control_generation_changed", "policy_epoch_changed"},
    ),
    "R1-dependency": (dependency, {"closure_changed", "dependency_not_pinned"}),
    "R1-preload": (preload, {"not_an_activation"}),
    "R1-time": (time, {"observation_clock_rewritten"}),
    "R1-truth": (truth, {"evaluation_unexecuted"}),
    "R1-f1act": (f1act, {"use_act_mismatch"}),
}  # fmt: skip


@pytest.mark.parametrize("guard", GUARDS)
def test_a_mutation_guard_refuses(
    chain: JourneyChain, connection: FakeConnection, guard: str
) -> None:
    mutate, codes = GUARDS[guard]
    assert mutate(chain, connection) == codes


def test_the_guards_are_exactly_the_contracts() -> None:
    from engine.codec import load_pinned_views

    raw = (REPO_ROOT / C202.path).read_bytes()
    rows = load_pinned_views(raw, C202.sha256, C202.path).plain["x_review_mutation_guards"]
    assert [r["id"] for r in rows] == list(GUARDS)
    assert all(r["expected"].startswith("reject before output/commit") for r in rows)


def test_a_self_approved_environment_is_not_an_activation(
    chain: JourneyChain, connection: FakeConnection
) -> None:
    chain.reseal(ACTIVATION, lambda b: b.update(environment="self_approved"))
    assert activation_code(chain, connection) == "record_malformed"
