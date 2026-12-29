"""The labelers and the adjudicator of a claim stay separate in both orders (ADR-227): an
adjudicator of any form of the claim, or a principal who read a label of it under the adjudicator
standing, never labels it; a labeler of any form never adjudicates it; only labels that count open
the set to an adjudicator (AC2)."""

from __future__ import annotations

from engine.evaluation_design import RecordState
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    ADJUDICATOR,
    LABELER,
    OTHER,
    REALM,
    VALIDATOR,
    DesignWorld,
    ext_ref,
)

DISAGREE = {"verdict": "unsupported", "original_truth_verdict": "contradicted"}
FORMS = (ext_ref("RelationClaim", "claim-1"), ext_ref("RelationClaim", "claim-1", None))


def _closed(world: DesignWorld) -> tuple[RecordState, RecordState, RecordState]:
    """A frozen frame whose two appointed labelers disagree, and an appointed adjudicator."""
    frame = world.frozen()
    first = world.label(frame)
    second = world.label(frame, VALIDATOR, **DISAGREE)
    world.appoint(ADJUDICATOR, "adjudicator")
    return frame, first, second


def _readouts(*labels: RecordState) -> list[dict[str, object]]:
    return [dict(s.head.ref) for s in labels]


def _read(world: DesignWorld, label: RecordState, reader: str) -> RecordState | None:
    return world.designs.read_label(
        REALM, label.record_id, tenant_id=world.tenant, reader=reader, now=world.tick()
    )


def _refused_label(world: DesignWorld, frame: RecordState, actor: str, claim: dict[str, object]):  # type: ignore[no-untyped-def]
    found = refusal(lambda: world.label(frame, actor, claim_ref=claim))
    return found.kind, found.code


# --- adjudicate, then label -------------------------------------------------------------------


def test_an_adjudicator_of_the_claim_never_labels_any_form_of_it(world: DesignWorld) -> None:
    frame, first, second = _closed(world)
    world.adjudicate(first, _readouts(first, second))  # never read a verdict
    for claim in FORMS:
        assert _refused_label(world, frame, ADJUDICATOR, claim) == (
            "forbidden",
            "labeler_adjudicated_claim",
        )
    standing = world.designs.standing(REALM, first)
    assert (standing["labelers"], standing["independent_labelers"]) == (2, 2)
    # Another claim of the opportunity is another set.
    other = world.label(frame, ADJUDICATOR, claim_ref=ext_ref("RelationClaim", "claim-2"))
    assert other.lifecycle == "recorded"


def test_a_non_settling_adjudication_also_separates(world: DesignWorld) -> None:
    frame, first, second = _closed(world)
    world.adjudicate(first, _readouts(first, second), decision="abstain")
    assert _refused_label(world, frame, ADJUDICATOR, FORMS[0])[1] == "labeler_adjudicated_claim"


# --- read, then label -------------------------------------------------------------------------


def test_a_principal_who_read_a_verdict_never_labels_the_claim(world: DesignWorld) -> None:
    frame, first, second = _closed(world)
    read = _read(world, first, ADJUDICATOR)
    assert read is not None and read.record_id == first.record_id
    for claim in FORMS:
        assert _refused_label(world, frame, ADJUDICATOR, claim) == (
            "forbidden",
            "labeler_read_verdicts",
        )
    standing = world.designs.standing(REALM, first)
    assert (standing["labelers"], standing["independent_labelers"]) == (2, 2)
    # The reader still adjudicates the set it read: it labeled none of it.
    state, _ = world.adjudicate(first, _readouts(first, second))
    assert state.lifecycle == "adjudicated:approve"


def test_after_deciding_the_adjudicator_reads_and_never_labels(world: DesignWorld) -> None:
    frame, first, second = _closed(world)
    world.adjudicate(second, _readouts(first, second))
    world.authorities.appointed.discard((LABELER, "labeler"))  # the set no longer disagrees
    assert _read(world, first, ADJUDICATOR) is not None  # readable after deciding
    assert _refused_label(world, frame, ADJUDICATOR, FORMS[1])[1] == "labeler_adjudicated_claim"


def test_only_a_served_read_by_another_principal_is_recorded(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    world.appoint(ADJUDICATOR, "adjudicator")
    assert _read(world, first, ADJUDICATOR) is None  # not closed: nothing was read
    own = _read(world, first, LABELER)
    assert own is not None and own.record_id == first.record_id
    # The labeler reading its own label still supersedes it.
    replaced = world.label(frame, LABELER, supersedes_ref=dict(first.head.ref), **DISAGREE)
    assert replaced.lifecycle == "recorded"
    # The refused reader read nothing: it is an independent second labeler.
    second = world.label(frame, ADJUDICATOR)
    assert second.lifecycle == "recorded"
    assert world.designs.standing(REALM, second)["independent_labelers"] == 2


def test_read_label_answers_only_the_tenants_labels(world: DesignWorld) -> None:
    frame, first, _ = _closed(world)
    assert world.designs.read_label(
        REALM, first.record_id, tenant_id=OTHER, reader=ADJUDICATOR, now=world.tick()
    ) is None  # fmt: skip
    assert world.designs.read_label(
        REALM, frame.record_id, tenant_id=world.tenant, reader=ADJUDICATOR, now=world.tick()
    ) is None  # a frame is not a label  # fmt: skip
    assert world.designs.read_label(
        REALM, "label-unknown", tenant_id=world.tenant, reader=ADJUDICATOR, now=world.tick()
    ) is None  # fmt: skip
    # None of those reads served a verdict: the adjudicator, which read nothing, still labels.
    assert world.label(frame, ADJUDICATOR).lifecycle == "recorded"


# --- label, then adjudicate -------------------------------------------------------------------


def test_a_labeler_of_any_form_never_adjudicates_the_claim(world: DesignWorld) -> None:
    frame, first, second = _closed(world)
    world.appoint(VALIDATOR, "adjudicator")
    found = refusal(lambda: world.adjudicate(first, _readouts(first, second), actor=VALIDATOR))
    assert (found.kind, found.code) == ("forbidden", "adjudicator_not_independent")
    assert _read(world, first, VALIDATOR) is None  # nor reads the other labeler's verdict
    # A superseded label keeps its principal a labeler of the set.
    replaced = world.label(frame, LABELER, supersedes_ref=dict(first.head.ref))
    world.appoint(LABELER, "adjudicator")
    found = refusal(lambda: world.adjudicate(second, _readouts(replaced, second), actor=LABELER))
    assert found.code == "adjudicator_not_independent"


# --- what opens the set to an adjudicator ------------------------------------------------------


def test_a_model_proxy_disagreement_never_opens_the_human_label(world: DesignWorld) -> None:
    frame = world.frozen()
    human = world.label(frame)
    world.label(frame, VALIDATOR, truth_basis="model_proxy", **DISAGREE)
    world.appoint(ADJUDICATOR, "adjudicator")
    assert not world.designs.label_readable(REALM, human, ADJUDICATOR, world.tick())
    assert _read(world, human, ADJUDICATOR) is None


def test_a_synthetic_expected_disagreement_never_opens_the_human_label(world: DesignWorld) -> None:
    frame = world.frozen()
    human = world.label(frame)
    world.label(frame, VALIDATOR, truth_basis="synthetic_expected", **DISAGREE)
    world.appoint(ADJUDICATOR, "adjudicator")
    assert not world.designs.label_readable(REALM, human, ADJUDICATOR, world.tick())


def test_a_revoked_labelers_disagreement_never_opens_the_human_label(world: DesignWorld) -> None:
    _, first, _ = _closed(world)
    assert world.designs.label_readable(REALM, first, ADJUDICATOR, world.tick())  # control
    world.authorities.appointed.discard((VALIDATOR, "labeler"))
    assert not world.designs.label_readable(REALM, first, ADJUDICATOR, world.tick())
    assert _read(world, first, ADJUDICATOR) is None
