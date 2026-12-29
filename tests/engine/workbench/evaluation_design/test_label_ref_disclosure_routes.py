"""No verdict is recoverable from what the corpus, workload or precondition serve (ADR-228): a
label's ref, its digest-cut ETag and its evidence omissions reach only its labeler, and an
adjudicator who may read it is handed its head only through a recorded read. The corpus shape is
the same before and after labeling closes. The workload names the reader's own labels on every
opportunity of the frame, each once after supersession (AC2)."""

from __future__ import annotations

import itertools
import json
import re
from typing import Any

from engine.evaluation_design import LABEL_KIND
from engine.evaluation_design.documents import digest_of
from engine.evaluation_design.vocabulary import TRUTH_VERDICTS, VERDICTS
from tests.engine.workbench.evaluation_design.support import (
    WORKLOADS,
    DesignRouteWorld,
    body_of,
    command_target,
)
from tests.support import evaluation_design as s
from tests.support.source_catalog import REALM

DISAGREE = {"verdict": "unsupported", "original_truth_verdict": "contradicted"}
HEX = re.compile(r"[0-9a-f]{32,64}")


def _disagreeing(world: DesignRouteWorld) -> tuple[dict[str, Any], dict[str, Any]]:
    first = body_of(world.label())["target_ref"]
    second = body_of(world.label("validator", **DISAGREE))["target_ref"]
    return first, second


def _served(world: DesignRouteWorld, who: str) -> list[Any]:
    """Every corpus and workload document ``who`` can read without reading a label."""
    frame = world.refs["frame"]["id"]
    served: list[Any] = [world.corpus(who), world.json(WORKLOADS, who)]
    served.append(world.json(f"{WORKLOADS}/{frame}", who))
    served.append(world.json(f"{WORKLOADS}/{frame}/history", who))
    for item in world.corpus(who):
        if item["kind"] == "EvaluationOpportunity" and item["state"]["lifecycle"] != "omitted":
            served.append(world.json(f"{WORKLOADS}/{item['state']['ref']['id']}", who))
    return served


def _timeless(value: Any) -> Any:
    """``value`` without its read times (each read observes the service clock) and the page
    snapshot refs digested over them."""
    if isinstance(value, dict):
        return {
            k: _timeless(v) for k, v in value.items() if k not in ("observed_at", "snapshot_ref")
        }
    if isinstance(value, list):
        return [_timeless(v) for v in value]
    return value


def _precondition(world: DesignRouteWorld, who: str, label_id: str) -> Any:
    session, signed = world.sessions[who]
    target = command_target(signed.tenant_id, "e201_evaluation_labels_decide", label_id)
    return session.precondition(target)


def test_a_dictionary_over_the_served_corpus_recovers_no_verdict(
    design_routes: DesignRouteWorld,
) -> None:
    """The re-review's probe H4: after two labelers disagree, the appointed adjudicator reads only
    the corpus and workloads, then tries every (verdict, original truth verdict, active seconds)
    against every digest they serve."""
    world = design_routes
    world.frozen()
    first, second = _disagreeing(world)
    world.appoint("adjudicator", "adjudicator")
    served = json.dumps(_served(world, "adjudicator"))
    digests = set(HEX.findall(served))
    recovered = []
    known = world.label_body()  # every member but the guessed ones is known to the adjudicator
    for label in (first, second):
        state = world.designs.record(REALM, label["id"], tenant_id=world.tenant)
        assert state is not None
        guesses = itertools.product(VERDICTS, TRUTH_VERDICTS, range(300))
        dictionary = {
            digest_of(
                LABEL_KIND,
                label["id"],
                "1",
                known | {"verdict": v, "original_truth_verdict": t, "active_seconds": a},
            ): (v, t, a)
            for v, t, a in guesses
        }
        # The attack is sound: the label's real digest is in the dictionary.
        assert dictionary[state.head.ref["digest"]][:2] == (
            state.head.body()["verdict"],
            state.head.body()["original_truth_verdict"],
        )
        recovered += [
            guess
            for digest, guess in dictionary.items()
            if digest in digests or digest[:32] in served
        ]
    assert recovered == []
    # Having learned nothing (no corpus or workload read is a recorded read), the adjudicator
    # may still label blind, and counts as independent.
    third = world.label("adjudicator")
    assert third.status_code == 202, third.content
    label = world.designs.record(REALM, first["id"], tenant_id=world.tenant)
    assert label is not None
    assert world.designs.standing(REALM, label)["independent_labelers"] == 3


def test_the_corpus_shape_does_not_reveal_that_labeling_has_closed(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.frozen()
    world.appoint("adjudicator", "adjudicator")
    cited = [s.ext_ref("EvidenceSpan", "span-1"), s.ext_ref("EvidenceSpan", "span-hidden")]
    first = body_of(world.label(evidence_refs=cited))["target_ref"]
    world.evidence.inaccessible.add("span-hidden")  # an omission the adjudicator could be named
    readers = ("adjudicator", "author", "freezer")
    before = {who: _timeless(_served(world, who)) for who in readers}
    body_of(world.label("validator", **DISAGREE))  # labeling closes: two appointed disagree
    after = {who: _timeless(_served(world, who)) for who in readers}
    assert after == before
    assert first["id"] not in json.dumps(after)


def test_the_precondition_hands_a_label_head_only_through_a_recorded_read(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.frozen()
    first = body_of(world.label())["target_ref"]
    world.appoint("adjudicator", "adjudicator")
    # Before labeling closes, the appointed adjudicator may not read the label: no head, no ETag.
    refused = _precondition(world, "adjudicator", first["id"])
    assert refused.status_code == 404, refused.content
    assert body_of(refused)["code"] == "absent"
    assert first["digest"][:32] not in refused.content.decode()
    unknown = _precondition(world, "adjudicator", "label-unknown")
    assert (unknown.status_code, body_of(unknown)["code"]) == (404, "absent")
    second = body_of(world.label("validator", **DISAGREE))["target_ref"]
    for who in ("author", "freezer", "validator"):  # unappointed, or a labeler of the set
        hidden = _precondition(world, who, first["id"])
        assert hidden.status_code == 404, (who, hidden.content)
        assert first["digest"][:32] not in hidden.content.decode()
    # Labeling has closed: the adjudicator is handed the head, and the hand-over is a read.
    handed = _precondition(world, "adjudicator", first["id"])
    assert handed.status_code == 200, handed.content
    assert body_of(handed)["owner_head_refs"] == [first]
    assert world.label("adjudicator").status_code == 403
    # The labeler is handed its own label's head.
    own = _precondition(world, "validator", second["id"])
    assert own.status_code == 200 and body_of(own)["owner_head_refs"] == [second]


def test_a_refused_precondition_records_no_read(design_routes: DesignRouteWorld) -> None:
    world = design_routes
    world.frozen()
    first = body_of(world.label())["target_ref"]
    world.appoint("adjudicator", "adjudicator")
    assert _precondition(world, "adjudicator", first["id"]).status_code == 404
    # Not a reader of the verdict: the appointed adjudicator labels as the second labeler.
    assert world.label("adjudicator", **DISAGREE).status_code == 202


def _own_omissions(world: DesignRouteWorld, label_id: str) -> list[str]:
    status = world.json(f"{WORKLOADS}/{world.refs['frame']['id']}", who="labeler")
    return [o for o in status["state"]["omissions"] if f":{label_id}:" in o]


def test_the_workload_names_own_labels_on_every_opportunity_once(
    design_routes: DesignRouteWorld,
) -> None:
    world = design_routes
    world.frozen()
    cited = [s.ext_ref("EvidenceSpan", "span-1"), s.ext_ref("EvidenceSpan", "span-hidden")]
    # A label on the frame's last opportunity (every opportunity is walked).
    late = body_of(world.label(opportunity_ref=world.opportunity_ref(3), evidence_refs=cited))
    # A label superseded once, beside its successor.
    first = body_of(world.label(evidence_refs=cited))["target_ref"]
    successor = body_of(world.label(evidence_refs=cited, supersedes_ref=first, active_seconds=121))[
        "target_ref"
    ]
    world.evidence.inaccessible.add("span-hidden")  # hidden from the labeler after labeling
    for label in (late["target_ref"], first, successor):  # each named exactly once
        assert _own_omissions(world, label["id"]) == [
            f"evidence_inaccessible:{label['id']}:/evidence_refs/1"
        ]
    # Another member is named none of them.
    other = world.json(f"{WORKLOADS}/{world.refs['frame']['id']}", who="validator")
    assert not [o for o in other["state"]["omissions"] if o.startswith("evidence_inaccessible")]
