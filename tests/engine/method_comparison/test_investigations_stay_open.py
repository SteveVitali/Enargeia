"""An investigation keeps what it holds and always takes new evidence (ADR-262 §1, §5, §6)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest

from engine.evaluation_runs import RunRefusal
from engine.method_comparison import InvestigationDraft, InvestigationState, registry
from tests.support.evaluation_design import AUTHOR, ext_ref, plain_ref
from tests.support.method_comparison import (
    READER,
    SUPPORTED,
    ComparisonWorld,
    claimable_world,
    comparison_world,
    next_study,
    refused,
)

FOUND = ext_ref("Finding", "contrary-0")


@pytest.fixture
def world() -> ComparisonWorld:
    return comparison_world("A")


def _finding(world: ComparisonWorld, name: str) -> dict[str, Any]:
    return world.base.evidence.hold("basis", ext_ref("Finding", name))


def _revise_acceptance(world: ComparisonWorld) -> None:
    design = world.base.design
    held = design.designs.record(
        world.realm, design.refs["promotion"]["id"], tenant_id=world.tenant
    )
    assert held is not None
    revised = {"version": "2", "expected_previous": plain_ref(held.head.ref)}
    design.author(held.kind, held.head.body() | revised, AUTHOR)


def _recorded(world: ComparisonWorld) -> tuple[Any, InvestigationDraft, InvestigationState]:
    """A recorded rejection citing the three arms' readouts and one contrary finding."""
    run = world.reviewed()
    world.base.evidence.hold("basis", FOUND)
    draft = world.draft(run, contrary_refs=(FOUND,))
    return run, draft, world.investigate(draft)


Act = Callable[[ComparisonWorld, Any], Any]
# What happened since, and what the read then names of the held evidence.
SINCE: dict[str, tuple[Act, tuple[str, ...]]] = {
    "lock": (lambda w, run: w.base.lock(run), ("evidence_refs:superseded:StudyReadout",)),
    "invalidation": (
        lambda w, run: w.base.invalidate(run), ("evidence_refs:superseded:StudyReadout",)
    ),
    "superseded finding": (
        lambda w, run: w.base.evidence.supersede("basis", FOUND),
        ("contrary_refs:superseded:Finding:contrary-0@",),
    ),
    "withdrawn finding": (
        lambda w, run: w.base.evidence.drop("basis", FOUND),
        ("contrary_refs:absent:Finding:contrary-0@",),
    ),
    "revised acceptance": (
        lambda w, run: _revise_acceptance(w), ("acceptance_refs:superseded:PromotionPredicate:",)
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", SINCE)
@pytest.mark.parametrize("actor", [AUTHOR, READER])
def test_contrary_evidence_is_appended_whatever_happened_to_the_held(
    world: ComparisonWorld, name: str, actor: str
) -> None:
    """AUTHOR may only add evidence, READER recorded the investigation: both keep every held
    reference at its exact version, and the read names the ones no longer current."""
    act, named = SINCE[name]
    run, draft, first = _recorded(world)
    assert world.comparisons.basis_changes(world.realm, first, world.compared(run)) == ()
    act(world, run)
    added = _finding(world, "contrary-1")
    second = world.investigate(
        replace(draft, contrary_refs=(FOUND, added)), actor=actor,
        investigation_id=first.investigation_id, expected=first.head.ref,
    )  # fmt: skip
    body, held = second.head.body, first.head.body
    assert body["contrary_refs"] == [FOUND, added]
    assert (body["evidence_refs"], body["acceptance_refs"]) == (
        held["evidence_refs"], held["acceptance_refs"]
    )  # fmt: skip
    assert (body["decided_by"], body["decided_in"]) == (READER, "1")
    changes = world.comparisons.basis_changes(world.realm, second, world.compared(run))
    assert len(changes) == len(named)
    assert all(c.startswith(n) for c, n in zip(changes, named, strict=True))


def test_the_new_readouts_are_added_beside_the_held_ones(world: ComparisonWorld) -> None:
    run, draft, first = _recorded(world)
    world.base.lock(run)
    now = tuple(arm.readout_ref for arm in world.compared(run).arms)
    known: dict[str, Any] = {"investigation_id": first.investigation_id, "actor": AUTHOR}
    with refused("invalid", "investigation_evidence_dropped"):
        world.investigate(replace(draft, evidence_refs=now), expected=first.head.ref, **known)
    both = (*draft.evidence_refs, now[0])
    second = world.investigate(replace(draft, evidence_refs=both), expected=first.head.ref, **known)
    assert second.head.body["evidence_refs"] == [dict(r) for r in both]


def test_only_a_new_reference_must_be_current(world: ComparisonWorld) -> None:
    """The first of each pair is held and kept; the same kind of stale reference is refused when
    it is new, in every member, and so is one whose owner cannot answer."""
    run, draft, first = _recorded(world)
    known: dict[str, Any] = {
        "investigation_id": first.investigation_id, "expected": first.head.ref
    }  # fmt: skip
    gone, acceptance = _finding(world, "gone"), draft.acceptance_refs
    world.base.evidence.supersede("basis", gone)
    for change in (
        {"contrary_refs": (FOUND, gone)},
        {"evidence_refs": (*draft.evidence_refs, gone)},
        {"acceptance_refs": (*acceptance, gone)},
    ):
        with refused("conflict", "basis_superseded"):
            world.investigate(replace(draft, **change), **known)
    with refused("absent", "basis_unresolved"):
        world.investigate(
            replace(draft, contrary_refs=(FOUND, ext_ref("Finding", "none"))), **known
        )
    world.base.evidence.fails = {"basis"}
    with refused("unavailable", "basis_authority_unknown"):
        world.investigate(replace(draft, contrary_refs=(FOUND, ext_ref("Finding", "any"))), **known)
    # The owner that cannot answer is not asked about what is held.
    more = (*draft.limitations, "one jurisdiction")
    assert world.investigate(replace(draft, limitations=more), **known).head.body["limitations"]
    state = world.comparisons.investigations(
        world.realm, first.comparison_id, tenant_id=world.tenant
    )[0]
    assert world.comparisons.basis_changes(world.realm, state, world.compared(run)) == (
        f"contrary_refs:unknown:Finding:contrary-0@{FOUND['version']}",
    )


def test_an_earlier_readout_is_no_new_evidence(world: ComparisonWorld) -> None:
    run = world.reviewed()
    stale = world.draft(run)
    world.base.lock(run)
    with refused("conflict", "basis_superseded"):
        world.investigate(stale)
    assert world.investigate(world.draft(run)).head.body["action"] == "reject"


def test_a_held_finding_is_not_new_as_a_contrary_one(world: ComparisonWorld) -> None:
    """It was resolved as evidence at that exact version; another version of it is new."""
    run = world.reviewed()
    found = _finding(world, "finding-1")
    draft = world.draft(run)
    draft = replace(draft, evidence_refs=(*draft.evidence_refs, found))
    first = world.investigate(draft)
    world.base.evidence.supersede("basis", found)
    known: dict[str, Any] = {
        "investigation_id": first.investigation_id, "expected": first.head.ref
    }  # fmt: skip
    with refused("absent", "basis_unresolved"):
        world.investigate(replace(draft, contrary_refs=(found | {"version": "9"},)), **known)
    second = world.investigate(replace(draft, contrary_refs=(found,)), **known)
    assert second.head.body["contrary_refs"] == [found]


def _known(state: InvestigationState) -> dict[str, Any]:
    return {"investigation_id": state.investigation_id, "expected": state.head.ref}


@pytest.mark.parametrize(
    "change", [{"digest": "b" * 64}, {"schema_uri": "urn:enargeia:test:other"}, {"version": "2"}],
    ids=["digest", "schema", "version"],
)  # fmt: skip
def test_a_reference_is_held_only_member_for_member(
    world: ComparisonWorld, change: dict[str, Any]
) -> None:
    """The head's finding under another digest is another finding, which nobody holds."""
    _, draft, first = _recorded(world)
    with refused("absent", "basis_unresolved"):
        world.investigate(replace(draft, contrary_refs=(FOUND, FOUND | change)), **_known(first))


def test_held_evidence_is_no_acceptance_and_acceptance_no_evidence(
    world: ComparisonWorld,
) -> None:
    """Each was resolved as what it was cited for, by that role's owner."""
    _, draft, first = _recorded(world)
    held, accepted = draft.evidence_refs[0], draft.acceptance_refs[0]
    for change in (
        {"acceptance_refs": (*draft.acceptance_refs, held)},
        {"evidence_refs": (*draft.evidence_refs, accepted)},
        {"contrary_refs": (*draft.contrary_refs, accepted)},
    ):
        with refused("absent", "basis_unresolved"):
            world.investigate(replace(draft, **change), **_known(first))


UNTYPED: dict[str, tuple[Any, str, str]] = {
    "no kind": ({n: v for n, v in FOUND.items() if n != "kind"}, "required", "/kind"),
    "another member": (FOUND | {"locator": "elsewhere"}, "additional_property", "/locator"),
    "a null version": (FOUND | {"version": None}, "type", "/version"),
    "a number": (FOUND | {"id": 7}, "type", "/id"),
    "a short digest": (FOUND | {"digest": "b"}, "pattern", "/digest"),
    "no version": (
        {n: FOUND[n] for n in ("schema_uri", "kind", "id")}, "unversioned_ref", ""
    ),
    "a name": ("contrary-0", "type", ""),
}  # fmt: skip


@pytest.mark.parametrize("name", UNTYPED)
@pytest.mark.parametrize("member", ["evidence_refs", "contrary_refs", "acceptance_refs"])
def test_an_added_reference_is_typed_before_it_is_used(
    world: ComparisonWorld, member: str, name: str
) -> None:
    """Whether the head holds something like it or not, and nothing is recorded or asked."""
    ref, code, below = UNTYPED[name]
    _, draft, first = _recorded(world)
    held = getattr(draft, member)
    asked = list(world.base.evidence.asked)
    with pytest.raises(RunRefusal) as caught:
        world.investigate(replace(draft, **{member: (*held, ref)}), **_known(first))
    found = caught.value
    assert (found.kind, found.code) == ("invalid", code)
    assert found.pointer == f"/{member}/{len(held)}{below}"
    assert world.base.evidence.asked == asked
    (state,) = world.comparisons.investigations(
        world.realm, first.comparison_id, tenant_id=world.tenant
    )
    assert state.versions == first.versions


@pytest.mark.parametrize("member", ["baseline_ref", "candidate_ref", "alternative_refs"])
def test_every_other_reference_is_typed_too(world: ComparisonWorld, member: str) -> None:
    draft = world.draft(world.reviewed())
    held = getattr(draft, member)
    bad = {"id": "x"}
    with refused("invalid", "required"):
        world.investigate(replace(draft, **{member: (bad,) if type(held) is tuple else bad}))


@pytest.mark.parametrize("name", ["no version", "no kind"])
@pytest.mark.parametrize(
    ("member", "action"),
    [
        ("next_study_ref", {"action": "continue", "candidate_ref": None}),
        ("proposal_ref", {"action": "adopt"}),
    ],
)
def test_what_the_next_action_rests_on_is_typed_before_it_is_looked_up(
    world: ComparisonWorld, member: str, action: dict[str, Any], name: str
) -> None:
    """Refused for its form at its own member, never as a study or proposal nobody holds."""
    ref, code, below = UNTYPED[name]
    draft = world.draft(world.reviewed(), **action, **{member: ref})
    with pytest.raises(RunRefusal) as caught:
        world.investigate(draft)
    assert (caught.value.kind, caught.value.code) == ("invalid", code)
    assert caught.value.pointer == f"/{member}{below}"


def test_a_decision_still_rests_on_what_is_current(world: ComparisonWorld) -> None:
    """After the lock the arm is given up only on its own readout as it is now, beside the held
    one, and the next study is judged now."""
    run, draft, first = _recorded(world)
    world.base.lock(run, index=2)
    known: dict[str, Any] = {"investigation_id": first.investigation_id}
    narrower = replace(draft, question="a narrower question")
    with refused("invalid", "rejection_evidence_missing"):
        world.investigate(narrower, expected=first.head.ref, **known)
    agent = world.compared(run).arms[2].readout_ref
    second = world.investigate(
        replace(narrower, evidence_refs=(*draft.evidence_refs, agent)),
        expected=first.head.ref, **known,
    )  # fmt: skip
    assert second.head.body["decided_in"] == "2"
    onward = replace(
        narrower, evidence_refs=(*draft.evidence_refs, agent), action="continue",
        candidate_ref=None, next_study_ref=ext_ref("StudyProtocolV1", "none"),
    )  # fmt: skip
    with refused("absent", "study_protocol_unresolved"):
        world.investigate(onward, expected=second.head.ref, **known)
    third = world.investigate(
        replace(onward, next_study_ref=next_study(world)), expected=second.head.ref, **known
    )
    assert third.head.body["action"] == "continue"


def test_an_adoption_is_judged_again_when_it_is_decided_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Evidence is added beside an adoption that fell; deciding it again is refused."""
    world = claimable_world(monkeypatch)
    run = world.lock_all(world.reviewed(SUPPORTED))
    approved = world.propose(run, decision="approve")
    draft = world.draft(run, action="adopt", candidate_ref=run.outcomes[0].binding.ref,
                        proposal_ref=approved.review.ref)  # fmt: skip
    first = world.investigate(draft)
    world.base.invalidate(run)
    known: dict[str, Any] = {"investigation_id": first.investigation_id}
    more = replace(draft, contrary_refs=(_finding(world, "contrary-1"),))
    second = world.investigate(more, actor=AUTHOR, expected=first.head.ref, **known)
    with refused("invalid", "adoption_unsupported"):
        world.investigate(replace(more, rationale="again"), expected=second.head.ref, **known)


FIRST = "both studies searched: the arm wins on u1"


@pytest.mark.parametrize(
    "stated",
    ["nothing found", FIRST + "0", FIRST[:-1], "", None, "again: " + FIRST],
    ids=["replaced", "last word changed", "shortened", "emptied", "removed", "prefixed"],
)
def test_a_stated_search_is_never_overwritten(world: ComparisonWorld, stated: Any) -> None:
    draft = world.draft(
        world.reviewed(), contrary_search=FIRST, contrary_refs=(_finding(world, "contrary-1"),)
    )
    first = world.investigate(draft)
    code = {"": "investigation_member_missing", None: "investigation_evidence_dropped"}.get(
        stated, "contrary_search_overwritten"
    )
    with refused("invalid", code):
        world.investigate(
            replace(draft, contrary_search=stated), investigation_id=first.investigation_id,
            expected=first.head.ref,
        )  # fmt: skip


@pytest.mark.parametrize("held", [None, FIRST])
@pytest.mark.parametrize("more", ["\na third study: nothing", " and on u2"])
def test_a_stated_search_is_continued(world: ComparisonWorld, held: str | None, more: str) -> None:
    draft = world.draft(
        world.reviewed(), contrary_search=held, contrary_refs=(_finding(world, "contrary-1"),)
    )
    first = world.investigate(draft)
    stated = (held or "a first search:") + more
    second = world.investigate(
        replace(draft, contrary_search=stated), investigation_id=first.investigation_id,
        expected=first.head.ref,
    )  # fmt: skip
    assert second.head.body["contrary_search"] == stated


def test_an_unstorable_text_burns_no_command(world: ComparisonWorld) -> None:
    run = world.reviewed()
    draft = world.draft(run)
    with refused("invalid", "investigation_text"):
        world.investigate(replace(draft, question="a\ud800"), command="cmd-1")
    assert world.investigate(draft, command="cmd-1").head.command_id == "cmd-1"
    with refused("invalid", "lone_surrogate"):
        world.propose(run, reason="a\ud800", command="cmd-2")
    assert world.propose(run, command="cmd-2").review.command_id == "cmd-2"


@pytest.mark.parametrize("act", ["investigate", "propose"])
def test_an_untyped_failure_before_the_record_burns_no_command(
    world: ComparisonWorld, monkeypatch: pytest.MonkeyPatch, act: str
) -> None:
    run = world.reviewed()
    draft = world.draft(run)

    def acted() -> Any:
        if act == "investigate":
            return world.investigate(draft, command="cmd-1")
        return world.propose(run, command="cmd-1")

    with monkeypatch.context() as patched:
        patched.setattr(registry, "_recorded", _fails)
        with pytest.raises(ValueError, match="synthetic"):
            acted()
    assert acted()
    with refused("conflict", "command_reused"):
        if act == "investigate":
            acted()
        else:
            world.propose(run, index=1, command="cmd-1")


def _fails(*args: Any) -> Any:
    raise ValueError("synthetic: the record cannot be hashed")


def test_a_study_another_run_binds_before_the_write_is_not_continued(
    world: ComparisonWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The judged state covers the compared run and the designs, not the tenant's other runs."""
    run = world.reviewed()
    study = next_study(world)
    draft = world.draft(run, action="continue", candidate_ref=None, next_study_ref=study)
    judged, runs = registry._judged_twice, world.base.runs

    def late(*args: Any) -> Any:
        found = judged(*args)
        body = dict(run.request.body) | {"study_protocol_ref": study}
        key = (world.realm, world.tenant, "run-other")
        runs._runs[key] = replace(
            run, run_id="run-other", state="admitted", outcomes=(),
            request=replace(run.request, body=body),
        )  # fmt: skip
        runs._order.append(key)
        return found

    with monkeypatch.context() as patched:
        patched.setattr(registry, "_judged_twice", late)
        with refused("conflict", "study_not_prospective"):
            world.investigate(draft)
    held = world.comparisons.investigations(
        world.realm, draft.comparison_id, tenant_id=world.tenant
    )
    assert held == ()


def test_evidence_is_added_after_the_next_study_was_run(
    world: ComparisonWorld, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The recorded next study was bound as planned: the record still takes evidence."""
    run = world.reviewed()
    draft = world.draft(
        run, action="continue", candidate_ref=None, next_study_ref=next_study(world)
    )
    first = world.investigate(draft)
    monkeypatch.setattr(type(world.comparisons), "_already_bound", lambda *args: True)
    second = world.investigate(
        replace(draft, contrary_refs=(_finding(world, "contrary-1"),)),
        investigation_id=first.investigation_id, expected=first.head.ref,
    )  # fmt: skip
    assert len(second.versions) == 2


@pytest.mark.parametrize("name", ["lock", "invalidation"])
def test_evidence_is_added_when_the_rejected_arms_own_readout_moved(
    world: ComparisonWorld, name: str
) -> None:
    """The rejection cited exactly its own arm's readout. Another member may still add to it, and
    only a new decision has to cite what that arm shows now."""
    run = world.reviewed()
    own = run.outcomes[2].head_readout
    assert own is not None
    draft = world.draft(
        run, candidate_ref=run.outcomes[2].binding.ref, evidence_refs=(plain_ref(own.ref),)
    )
    first = world.investigate(draft)
    act = world.base.lock if name == "lock" else world.base.invalidate
    act(run, index=2)
    later = _finding(world, "contrary-1")
    second = world.investigate(
        replace(draft, contrary_refs=(later,)), actor=READER,
        investigation_id=first.investigation_id, expected=first.head.ref,
    )  # fmt: skip
    assert second.head.body["contrary_refs"] == [later]
    with refused("invalid", "rejection_evidence_missing"):
        world.investigate(draft)
