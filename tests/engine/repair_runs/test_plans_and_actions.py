"""What a plan, its containment and an action must say before anything is stored of them."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import whole_scope
from engine.codec import owner_digest
from engine.provenance import LAYER_IDS
from engine.repair_runs import (
    LAYERS,
    SETTLED,
    NewPlan,
    checked_plan,
    containment_record,
    installed,
    plans,
    seal,
)
from engine.repair_runs import containment as containments
from engine.repair_runs import obligations as rules
from tests.support.canonical_commits import _d202, _e201
from tests.support.repair_runs import (
    CLEANED,
    DETECTED,
    FREE,
    ROOT_NODE,
    new_plan,
    node_plan,
    settled,
)

LATER = ("AssertionVersion", "accepted-since", "1")
MANIFEST = ("ContentManifest", "m", "1")


def code_of(work: Callable[[], Any]) -> str:
    with pytest.raises(CommitRefusal) as caught:
        work()
    return caught.value.code


def edited(**members: Any) -> Callable[[dict[str, Any]], None]:
    return lambda body: body.update(members)


def one(**members: Any) -> Callable[[dict[str, Any]], None]:
    return lambda body: body["obligations"][0].update(members)


# --- the plan ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (edited(cause="body_loss"), "plan_cause_differs"),
        (edited(base_snapshot=[{"scope_id": "A", "sequence": 9}]), "plan_base_differs"),
        (edited(impact_complete=True), "impact_overstated"),
        (edited(required_effect_count=11), "effect_count_differs"),
        (edited(cause="nobody"), "plan_malformed"),
        (lambda b: b["obligations"].pop(), "plan_malformed"),
        (one(layer="P02"), "layer_without_action"),
        (one(state="completed", evidence_refs=[CLEANED], completed_at="2026-11-12T12:30:00Z",
             next_action=None), "plan_claims_work"),
        (one(state="not_applicable", next_action=None), "action_without_evidence"),
        (one(next_action=None), "action_without_next_action"),
        (one(scope_ref=CLEANED), "layer_scope_uncovered"),
        (lambda b: b["obligations"].append(copy.deepcopy(b["obligations"][0])), "action_repeated"),
    ],
)  # fmt: skip
def test_a_plan_that_contradicts_itself_is_refused(change: Any, code: str) -> None:
    assert code_of(lambda: checked_plan(new_plan(change=change))) == code


def test_a_plan_and_its_containment_are_sealed_and_belong_together() -> None:
    good, other = new_plan(), new_plan(node_plan(held=(ROOT_NODE, FREE)))
    assert checked_plan(good).required == 12
    assert code_of(lambda: checked_plan(replace(good, containment=other.containment))) == (
        "plan_containment_differs"
    )
    changed = {**good.plan, "impact_complete": True}
    assert code_of(lambda: checked_plan(replace(good, plan=changed))) == "repair_record_digest"
    assert code_of(lambda: checked_plan(replace(good, plan=None))) == "plan_malformed"  # type: ignore[arg-type]
    assert code_of(lambda: checked_plan(good.plan)) == "plan_malformed"  # type: ignore[arg-type]


def test_nothing_is_repaired_where_nothing_changed() -> None:
    first_look = node_plan("limited_absence")
    assert code_of(lambda: checked_plan(new_plan(first_look, change=edited(
        cause="new_observation")))) == "nothing_to_repair"  # fmt: skip


def test_the_design_plans_own_digest_does_not_verify() -> None:
    """D-DATA00F1-3: a plan is an artifact like any other here, and this one's digest is a
    placeholder; the fixture is used for its shape alone."""
    body = _e201()["records"][174]["body"]
    assert owner_digest("logical-artifact/1", body).hex != body["artifact"]["digest"]


def test_the_request_identity_of_the_design_examples() -> None:
    """D202 schema examples 17, 18, 31 and 34: ``repair-effect/1`` covers the effect key, the plan
    and the root, and the transition and its run agree on it."""
    examples = _d202()["schema_examples"]
    for run, transition in ((17, 18), (31, 34)):
        body, step = examples[run]["instance"], examples[transition]["instance"]
        record = {m: body[m] for m in ("effect_key", "plan_ref", "root_budget_id")}
        found = owner_digest("repair-effect/1", record).hex
        assert found == body["request_fingerprint"] == step["request_fingerprint"]
        same = ("run_id", "plan_ref", "effect_key", "supersedes_effect_key", "root_budget_id")
        assert all(body[m] == step[m] for m in same)
        assert (step["revision"], step["to_state"]) == (body["state_revision"], body["state"])


# --- the containment --------------------------------------------------------------------------


def record_of(plan: Any) -> dict[str, Any]:
    return seal(containment_record(plan, [ROOT_NODE], detected_at=DETECTED), "RepairContainment",
                "c")  # fmt: skip


@pytest.mark.parametrize(
    "plan",
    [
        node_plan(), node_plan(known=(ROOT_NODE, FREE), complete=True),
        node_plan("source_correction", known=(ROOT_NODE, FREE), scopes=["B"], scope_of={FREE: "B"}),
        node_plan("conflict", known=(ROOT_NODE, FREE), domains=["exports"]),
        node_plan(None), whole_scope("A"), node_plan("historical_addition"),
    ],
)  # fmt: skip
def test_the_installed_record_blocks_what_the_containment_blocks(plan: Any) -> None:
    found = installed(record_of(plan))
    for node in (ROOT_NODE, FREE, LATER):
        for domain in (None, "exports", "evaluations"):
            assert found.blocks(node, domain) == plan.blocks(node, domain)
    assert found.effective == plan.effective


@pytest.mark.parametrize(
    ("plan", "roots", "named", "not_named"),
    [  # of what no graph reads (ADR-310 §2): the record's own words, each in its turn
        (node_plan(known=(ROOT_NODE, FREE)), [ROOT_NODE], [(ROOT_NODE, "A")],
         [(FREE, "A"), (MANIFEST, "A")]),
        (node_plan(known=(ROOT_NODE, FREE)), [MANIFEST], [(MANIFEST, "A")], [(LATER, "A")]),
        (node_plan(held=(ROOT_NODE, MANIFEST), known=(ROOT_NODE, FREE)), [ROOT_NODE],
         [(MANIFEST, "A")], [(LATER, "A")]),
        (node_plan(known=(ROOT_NODE, FREE), scopes=["B"]), [ROOT_NODE], [(MANIFEST, "B")],
         [(MANIFEST, "A")]),
        (node_plan(), [ROOT_NODE], [(MANIFEST, "A"), (FREE, "B")], []),
        (node_plan(None), [ROOT_NODE], [(MANIFEST, "A")], []),
        (whole_scope("A"), [], [(MANIFEST, "A"), (MANIFEST, "B")], []),
        (node_plan("historical_addition", held=(MANIFEST,)), [MANIFEST], [], [(MANIFEST, "A")]),
    ],
)  # fmt: skip
def test_what_a_record_names_is_narrower_than_what_it_does_not_call_clear(
    plan: Any, roots: Any, named: Any, not_named: Any
) -> None:
    body = containment_record(plan, roots, detected_at=DETECTED)
    found = installed(seal(body, "RepairContainment", "c"))
    assert all(found.names(node, scope) for node, scope in named)
    assert not any(found.names(node, scope) for node, scope in not_named)
    # whatever is named is held: the narrower question never hides less than it says
    assert all(found.blocks(node) for node, scope in named)


def test_a_containment_too_large_for_one_record_holds_everything(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = node_plan(known=(ROOT_NODE, FREE), complete=True)
    assert not installed(record_of(plan)).blocks(FREE)
    monkeypatch.setattr(containments, "NODES_MAX", 1)
    coarse = installed(record_of(plan))
    assert coarse.blocks(FREE) and coarse.whole and not coarse.selective_proof


@pytest.mark.parametrize(
    "members",
    [
        {"containment": "not_required"}, {"trigger": "nobody"}, {"clear": [list(ROOT_NODE)]},
        {"clear": [["AssertionVersion", "free"]]}, {"selective_proof": 1}, {"scopes": [""]},
        {"base": [{"scope_id": "A", "sequence": True}]}, {"extra": 1}, {"held": None},
        {"base": [{"scope_id": "A", "sequence": n} for n in (1, 2)]},
    ],
)  # fmt: skip
def test_a_containment_that_does_not_say_everything_is_none(members: dict[str, Any]) -> None:
    assert code_of(lambda: installed(record_of(node_plan()) | members)) == "containment_malformed"


# --- the actions ------------------------------------------------------------------------------


def action(layer: str = "P02") -> dict[str, Any]:
    body: dict[str, Any] = next(a for a in new_plan().plan["obligations"] if a["layer"] == layer)
    return copy.deepcopy(body)


def test_the_twelve_layers_are_those_of_f6() -> None:
    assert [layer[:3] for layer in LAYER_IDS] == list(LAYERS) and len(LAYERS) == 12


def test_the_states_of_an_action_and_of_an_f6_layer() -> None:
    """D202 has one word more than F6: ``not_applicable``."""
    from engine.provenance import LAYER_OUTCOME
    from engine.use_policy import enum_values

    design = _definition("RepairObligation")["properties"]["state"]["enum"]
    assert set(design) - set(enum_values(LAYER_OUTCOME, "properties", "state")) == {
        "not_applicable"
    }
    assert set(enum_values(LAYER_OUTCOME, "properties", "state")) <= set(design)


def _definition(name: str) -> Any:
    from engine.schemas import D202, schema_registry

    return schema_registry().lookup_uri(D202.uri, f"/$defs/{name}").body()


@pytest.mark.parametrize(
    ("layer", "state", "members", "code"),
    [
        ("P02", "completed", {"evidence_refs": []}, "action_without_evidence"),
        ("P02", "completed", {"completed_at": None}, "action_end_misstated"),
        ("P02", "failed", {"next_action": "again", "completed_at": "2026-11-12T12:30:00Z"},
         "action_end_misstated"),
        ("P02", "failed", {}, "action_without_next_action"),
        ("P02", "restricted_retained", {}, "retention_without_basis"),
        ("P02", "uncontrolled", {}, "controlled_copy_called_uncontrolled"),
        ("P12", "uncontrolled", {}, "controlled_copy_called_uncontrolled"),
        ("P08", "uncontrolled", {}, None), ("P01", "uncontrolled", {}, None),
        ("P02", "restricted_retained", {"basis_ref": CLEANED}, None),
        ("P02", "not_applicable", {}, None), ("P02", "done", {}, "action_malformed"),
    ],
)  # fmt: skip
def test_what_a_state_takes(layer: str, state: str, members: Any, code: str | None) -> None:
    body = settled(action(layer), state) | members
    if code is None:
        assert rules.require_action(body)["state"] in SETTLED
    else:
        assert code_of(lambda: rules.require_action(body)) == code


def test_sizes_are_bounded_before_any_work(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules, "conforming", lambda *a: pytest.fail("judged"))
    many = action() | {"evidence_refs": [CLEANED] * (rules.EVIDENCE_MAX + 1)}
    assert code_of(lambda: rules.require_action(many)) == "action_too_large"
    monkeypatch.setattr(rules, "ACTIONS_MAX", 11)
    plan: Any = new_plan().plan
    assert code_of(lambda: rules.planned_actions(plan)) == "plan_too_large"


@pytest.mark.parametrize(
    ("part", "members"),
    [
        ("plan", {"obligations": [{}] * (plans.ACTIONS_MAX + 1)}),
        ("plan", {"obligations": ({},) * (plans.ACTIONS_MAX + 1)}),
        ("plan", {"obligations": [{"target_refs": [CLEANED] * (plans.EVIDENCE_MAX + 1)}]}),
        ("plan", {"obligations": [{"evidence_refs": [CLEANED] * 1024}] * 14}),
        ("plan", {"base_snapshot": [{}] * (plans.NODES_MAX + 1)}),
        ("containment", {"clear": [list(FREE)] * (plans.NODES_MAX + 1)}),
        ("containment", {"scopes": ["A"] * (plans.NODES_MAX + 1)}),
    ],
)
def test_a_plan_too_large_is_refused_before_it_is_copied(
    monkeypatch: pytest.MonkeyPatch, part: str, members: dict[str, Any]
) -> None:
    good = new_plan()
    parts: dict[str, Any] = {part: dict(getattr(good, part)) | members}
    monkeypatch.setattr(plans, "plain_copy", lambda *a: pytest.fail("copied"))
    assert code_of(lambda: checked_plan(replace(good, **parts))) == "plan_too_large"


def test_a_plan_of_too_many_octets_is_refused_before_it_is_judged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    long = new_plan(change=lambda b: b["obligations"][0].update(next_action="x" * 900_000))
    monkeypatch.setattr(plans, "conforming", lambda *a: pytest.fail("judged"))
    assert code_of(lambda: checked_plan(long)) == "repair_record_too_large"


def test_a_new_plan_carries_every_owed_action() -> None:
    old = {("P02", "x"): settled(action() | {"action_id": "x"})}
    new = {("P02", "x"): action() | {"action_id": "x"}}
    assert rules.carried(old, new) == old  # settled stays settled for the same duty
    wider = {("P02", "x"): new["P02", "x"] | {"target_refs": [CLEANED]}}
    again = rules.carried(old, wider)["P02", "x"]
    assert (again["state"], again["evidence_refs"]) == ("pending", [CLEANED])
    assert code_of(lambda: rules.carried(wider, new)) == "action_dropped_by_plan"
    assert code_of(lambda: rules.carried(old, {})) == "action_dropped_by_plan"


def test_who_takes_over_has_every_action_and_its_evidence() -> None:
    key, other = ("P02", "x"), ("P03", "y")
    raw = action() | {"action_id": "x"}
    failed = settled(raw, "failed") | {"next_action": "erase it again"}
    idle = settled(action("P03") | {"action_id": "y"}, "not_applicable")
    old = {key: failed, other: idle}
    knows = raw | {"evidence_refs": [CLEANED]}
    lost = "/obligations/P02/x/evidence_refs/CleanupRecord/cleanup-1"
    assert rules.taken_over(old, {key: knows, other: action("P03")}) == ()
    assert rules.taken_over(old, {key: knows}) == ("/obligations/P03/y",)
    assert rules.taken_over(old, {key: raw, other: idle}) == (lost,)
    dismissed = settled(raw, "not_applicable")
    assert rules.taken_over(old, {key: dismissed, other: idle}) == ("/obligations/P02/x/state",)
    wider = {key: raw | {"target_refs": [CLEANED]}}
    assert rules.taken_over(wider, {key: raw}) == (
        "/obligations/P02/x/target_refs/CleanupRecord/cleanup-1",
    )


def test_a_refusal_names_the_first_places_only_and_writes_each_as_a_pointer() -> None:
    key = ("P02", "a/b~c")
    many = [CLEANED | {"id": f"c{n}"} for n in range(rules.LACKS_MAX + 5)]
    raw = action() | {"action_id": "a/b~c"}
    lacks = rules.taken_over({key: raw | {"evidence_refs": many}}, {key: raw})
    assert len(lacks) == rules.LACKS_MAX
    assert lacks[0] == "/obligations/P02/a~1b~0c/evidence_refs/CleanupRecord/c0"


def _evidence(count: int) -> list[dict[str, str]]:
    return [CLEANED | {"id": f"c{n}"} for n in range(count)]


def test_an_open_action_keeps_room_for_what_settles_it(monkeypatch) -> None:
    """Evidence is never dropped: without the room nobody could ever complete it."""
    most = rules.EVIDENCE_MAX - rules.SETTLING_ROOM
    full = action() | {"evidence_refs": _evidence(most)}
    assert rules.changed(action(), full) == full
    over = action() | {"evidence_refs": _evidence(most + 1)}
    assert code_of(lambda: rules.changed(full, over)) == "action_evidence_full"
    done = settled(full)
    assert rules.changed(full, done) == done
    held = action() | {"evidence_refs": _evidence(most + 5)}  # stored before there was this rule
    other = held | {"next_action": "look again"}
    assert rules.changed(held, other) == other
    more = held | {"evidence_refs": _evidence(rules.EVIDENCE_MAX - 1)}  # no room to lose
    assert rules.changed(held, more) == more
    assert rules.changed(more, settled(more))["state"] == "completed"
    assert code_of(
        lambda: rules.changed(more, held | {"evidence_refs": _evidence(rules.EVIDENCE_MAX + 1)})
    ) == ("action_too_large")
    monkeypatch.setattr(rules, "ACTION_OCTETS", rules.SETTLING_OCTETS + 500)
    assert code_of(
        lambda: rules.changed(action(), action() | {"evidence_refs": _evidence(20)})
    ) == ("action_evidence_full")


def _wide(count: int, targets: int = 0) -> Any:
    def change(body: dict[str, Any]) -> None:
        first = body["obligations"][0]
        first["target_refs"] = _evidence(targets)
        body["obligations"] += [
            first | {"action_id": f"more-{n}"} for n in range(count - len(body["obligations"]))
        ]
        body["required_effect_count"] = count

    return checked_plan(new_plan(change=change))


def test_a_plan_that_no_one_answer_could_hold_is_not_taken() -> None:
    """A person's plan: it would hold what it holds while nobody can open it to work on it."""
    plans.require_tellable(_wide(12))
    plans.require_tellable(_wide(200))
    for plan in (_wide(900), _wide(100, 40)):
        assert code_of(lambda plan=plan: plans.require_tellable(plan)) == "plan_cannot_be_told"


def test_a_plan_whose_action_has_no_room_is_read_and_is_not_taken_from_people() -> None:
    def full(body: dict[str, Any]) -> None:
        body["obligations"][0]["evidence_refs"] = _evidence(rules.EVIDENCE_MAX - 3)

    plan = checked_plan(new_plan(change=full))
    assert code_of(lambda: plans.require_tellable(plan)) == "action_evidence_full"


def test_a_plan_is_only_what_newplan_says() -> None:
    plan = new_plan()
    assert isinstance(plan, NewPlan) and checked_plan(plan).body == plan.plan
