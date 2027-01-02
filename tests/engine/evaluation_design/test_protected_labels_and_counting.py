"""Labels after repair round 1 (ADR-226): protected verdicts, label sets keyed by the claim's
complete typed identity with independence over every form of it, the labels that count toward a
disagreement, exact readouts, contrary evidence read by the labeler, unknown evidence named, and a
command id that names one record (AC2)."""

from __future__ import annotations

from engine.evaluation_design import LABEL_KIND, RUBRIC_KIND
from tests.engine.evaluation_design.support import refusal
from tests.support.evaluation_design import (
    ADJUDICATOR,
    AUTHOR,
    LABELER,
    REALM,
    VALIDATOR,
    DesignWorld,
    ext_ref,
    rubric_body,
)

DISAGREE = {"verdict": "unsupported", "original_truth_verdict": "contradicted"}


def _disagreement(world: DesignWorld):  # type: ignore[no-untyped-def]
    frame = world.frozen()
    first = world.label(frame)
    second = world.label(frame, VALIDATOR, **DISAGREE)
    return frame, first, second


def _readouts(*labels) -> list:  # type: ignore[no-untyped-def]
    return [dict(s.head.ref) for s in labels]


# --- protected reads --------------------------------------------------------------------------


def test_only_the_labeler_reads_a_label_before_labeling_closes(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    now = world.tick()
    assert world.designs.label_readable(REALM, first, LABELER, now)
    assert not world.designs.label_readable(REALM, first, VALIDATOR, now)  # the second read
    assert not world.designs.label_readable(REALM, first, AUTHOR, now)
    world.appoint(ADJUDICATOR, "adjudicator")
    assert not world.designs.label_readable(REALM, first, ADJUDICATOR, now)  # not yet closed


def test_an_appointed_independent_adjudicator_reads_once_labeling_closed(
    world: DesignWorld,
) -> None:
    _, first, second = _disagreement(world)
    now = world.tick()
    assert not world.designs.label_readable(REALM, first, ADJUDICATOR, now)  # not appointed
    world.appoint(ADJUDICATOR, "adjudicator")
    assert world.designs.label_readable(REALM, first, ADJUDICATOR, now)
    assert not world.designs.label_readable(REALM, first, VALIDATOR, now)  # a labeler of the set
    judge = world.authorities.judge

    def unknown_adjudicator(realm, tenant_id, principal_id, role, *rest):  # type: ignore[no-untyped-def]
        if role == "adjudicator":
            return None
        return judge(realm, tenant_id, principal_id, role, *rest)

    world.authorities.judge = unknown_adjudicator  # type: ignore[method-assign]
    found = refusal(lambda: world.designs.label_readable(REALM, first, ADJUDICATOR, now))
    assert (found.kind, found.code) == ("unavailable", "adjudicator_authority_unknown")
    world.authorities.judge = judge  # type: ignore[method-assign]
    world.adjudicate(first, _readouts(first, second))
    world.authorities.appointed.discard((LABELER, "labeler"))  # labeling no longer disagrees
    assert world.designs.label_readable(REALM, first, ADJUDICATOR, world.tick())  # decided it


# --- label sets and independence --------------------------------------------------------------


def test_another_form_of_the_claim_keeps_the_adjudicator_a_labeler(world: DesignWorld) -> None:
    frame, first, second = _disagreement(world)
    world.label(frame, ADJUDICATOR, claim_ref=ext_ref("RelationClaim", "claim-1", None))
    world.appoint(ADJUDICATOR, "adjudicator")
    found = refusal(lambda: world.adjudicate(first, _readouts(first, second)))
    assert (found.kind, found.code) == ("forbidden", "adjudicator_not_independent")
    assert not world.designs.label_readable(REALM, first, ADJUDICATOR, world.tick())


def test_each_complete_typed_identity_is_its_own_label_set(world: DesignWorld) -> None:
    frame = world.frozen()
    world.label(frame)
    unversioned = world.label(frame, claim_ref=ext_ref("RelationClaim", "claim-1", None))
    assert unversioned.lifecycle == "recorded"  # not a second current label of one set
    found = refusal(lambda: world.label(frame))
    assert found.code == "label_exists_use_supersedes"


# --- what counts toward a disagreement --------------------------------------------------------


def test_a_revoked_labeler_never_counts(world: DesignWorld) -> None:
    _, first, second = _disagreement(world)
    world.appoint(ADJUDICATOR, "adjudicator")
    world.authorities.appointed.discard((VALIDATOR, "labeler"))
    found = refusal(lambda: world.adjudicate(first, _readouts(first, second)))
    assert (found.kind, found.code) == ("conflict", "no_disagreement")


def test_a_model_proxy_never_counts(world: DesignWorld) -> None:
    frame = world.frozen()
    first = world.label(frame)
    proxy = world.label(frame, VALIDATOR, truth_basis="model_proxy", **DISAGREE)
    world.appoint(ADJUDICATOR, "adjudicator")
    found = refusal(lambda: world.adjudicate(first, _readouts(first, proxy)))
    assert (found.kind, found.code) == ("conflict", "no_disagreement")


def test_an_unknown_labeler_appointment_refuses_the_adjudication(world: DesignWorld) -> None:
    _, first, second = _disagreement(world)
    world.appoint(ADJUDICATOR, "adjudicator")
    judged: list[str] = []

    def judge(realm, tenant_id, principal_id, role, authority_ref, rubric_ref, now):  # type: ignore[no-untyped-def]
        judged.append(role)
        return None if role == "labeler" else "appointed"

    world.authorities.judge = judge  # type: ignore[method-assign]
    found = refusal(lambda: world.adjudicate(first, _readouts(first, second)))
    assert (found.kind, found.code) == ("unavailable", "labeler_authority_unknown")


def test_an_extra_readout_is_refused(world: DesignWorld) -> None:
    frame, first, second = _disagreement(world)
    world.appoint(ADJUDICATOR, "adjudicator")
    other = world.label(frame, AUTHOR, claim_ref=ext_ref("RelationClaim", "claim-2"))
    found = refusal(lambda: world.adjudicate(first, _readouts(first, second, other)))
    assert found.code == "labels_unaccounted"


# --- evidence ---------------------------------------------------------------------------------


def test_contrary_evidence_the_labeler_cannot_read_is_refused(world: DesignWorld) -> None:
    frame = world.frozen()
    world.evidence.inaccessible.add("contrary-hidden")
    contrary = [ext_ref("EvidenceSpan", "contrary-hidden")]
    found = refusal(lambda: world.label(frame, contrary_refs=contrary))
    assert (found.kind, found.code, found.pointer) == (
        "invalid",
        "evidence_inaccessible",
        "/contrary_refs/0",
    )


def test_evidence_whose_access_is_unknown_is_named_never_dropped(world: DesignWorld) -> None:
    frame = world.frozen()
    label = world.label(frame, contrary_refs=[ext_ref("EvidenceSpan", "contrary")])
    world.evidence.unknown = True
    omissions = world.designs.evidence_omissions(REALM, label, LABELER, world.tick())
    assert omissions == [
        "evidence_access_unknown:/evidence_refs/0",
        "evidence_access_unknown:/contrary_refs/0",
    ]


# --- one record per command -------------------------------------------------------------------


def test_a_reused_command_id_never_overwrites_a_record(world: DesignWorld) -> None:
    frame = world.frozen()
    reused = frame.versions[0].command_id
    found = refusal(
        lambda: world.designs.create(
            REALM, "FrameDraft", world.frame_body(), tenant_id=world.tenant, actor=AUTHOR,
            command_id=reused, operation_id="fixture", now=world.tick(),
        )
    )  # fmt: skip
    assert (found.kind, found.code) == ("conflict", "command_reused")
    state = world.designs.record(REALM, frame.record_id, tenant_id=world.tenant)
    assert state is not None and state.lifecycle == "frozen"
    rubric = world.designs.records(REALM, RUBRIC_KIND, tenant_id=world.tenant)[0]
    found = refusal(
        lambda: world.designs.create(
            REALM, RUBRIC_KIND, rubric_body(), tenant_id=world.tenant, actor=AUTHOR,
            command_id=rubric.versions[0].command_id, operation_id="fixture", now=world.tick(),
        )
    )  # fmt: skip
    assert found.code == "command_reused"
    authored = world.designs.records(REALM, "StrataPolicy", tenant_id=world.tenant)[0]
    found = refusal(
        lambda: world.designs.author(
            REALM, "StrataPolicy", authored.head.body(), tenant_id=world.tenant, actor=AUTHOR,
            command_id=authored.versions[0].command_id, operation_id="fixture", now=world.tick(),
        )
    )  # fmt: skip
    assert found.code == "command_reused"
    assert len(world.designs.records(REALM, LABEL_KIND, tenant_id=world.tenant)) == 0
