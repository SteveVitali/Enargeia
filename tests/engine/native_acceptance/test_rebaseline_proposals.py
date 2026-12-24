"""Rebaseline proposals (c201_ui13_8): an immutable E201 ``RebaselineDraft`` version of the exact
current version of one of the tenant's streams, naming an exact recorded checkpoint of a run of
that stream by its C201 envelope identity and content digest; a revision names the draft's current
head. Every other reference is refused before anything is recorded (C201-UI13; ADR-170 §4)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.acquisition import SCHEMA_OF as ACQUISITION_SCHEMA_OF
from engine.native_acceptance import AcceptanceRefusal
from engine.native_acceptance.documents import content_digest
from engine.native_acceptance.vocabulary import REBASELINE_KIND
from engine.native_contracts import STREAM_KIND, STREAM_SCHEMA
from tests.support.native_acceptance import IntakeWorld, permits
from tests.support.native_contracts import REALM

Doc = dict[str, Any]


def _body(world: IntakeWorld) -> Doc:
    run = world.staged_run(permits(1))
    checkpoint = run.checkpoints[-1]
    return {
        "name": "rebaseline permits", "version": "1", "expected_previous": None,
        "stream_ref": {"schema_uri": STREAM_SCHEMA, "kind": STREAM_KIND,
                       **world.acquisition.stream_ref()},
        "previous_checkpoint_ref": {"schema_uri": ACQUISITION_SCHEMA_OF["Checkpoint"],
                                    "kind": "Checkpoint", "id": checkpoint["envelope"]["id"],
                                    "version": "1", "digest": content_digest(dict(checkpoint))},
        "new_frame": {"id": "frame-new", "kind": "full_snapshot"},
        "reason": "the publisher migrated the dataset", "reconciliation_keys": ["PERMIT_NUM"],
        "expected_missingness": "unknown", "source_change_evidence": [], "max_partitions": 4,
        "max_bytes": 100000,
    }  # fmt: skip


def _author(world: IntakeWorld, body: Doc, command_id: str = "rebaseline-1") -> Any:
    return world.intake.author_rebaseline(
        REALM, body, tenant_id=world.tenant, actor="engineer", command_id=command_id,
        now=world.tick(),
    )  # fmt: skip


def test_an_exact_stream_and_checkpoint_record_one_immutable_version(
    comparable_world: IntakeWorld,
) -> None:
    world = comparable_world
    body = _body(world)
    draft = _author(world, body)
    assert (draft.version, draft.previous, draft.body) == ("1", None, body)
    assert _author(world, body) == draft  # the same command records nothing new
    revision = body | {
        "expected_previous": {"kind": REBASELINE_KIND, "id": draft.draft_id,
                              "version": draft.version, "digest": draft.digest},
    }  # fmt: skip
    second = _author(world, revision, "rebaseline-2")
    assert (second.draft_id, second.version) == (draft.draft_id, "2")
    assert second.previous == (draft.draft_id, "1", draft.digest)


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: {"stream_ref": b["stream_ref"] | {"kind": "StreamContract"}},
         "rebaseline_stream_unknown"),
        (lambda b: {"stream_ref": b["stream_ref"] | {"schema_uri": "urn:other"}},
         "rebaseline_stream_unknown"),
        (lambda b: {"stream_ref": b["stream_ref"] | {"id": "stream-elsewhere"}},
         "rebaseline_stream_unknown"),
        (lambda b: {"stream_ref": b["stream_ref"] | {"version": "0"}},
         "rebaseline_stream_not_current"),
        (lambda b: {"previous_checkpoint_ref": b["previous_checkpoint_ref"] | {"kind": "RunPlan"}},
         "rebaseline_checkpoint_unknown"),
        (lambda b: {"previous_checkpoint_ref": b["previous_checkpoint_ref"]
                    | {"schema_uri": STREAM_SCHEMA}},
         "rebaseline_checkpoint_unknown"),
        (lambda b: {"previous_checkpoint_ref": b["previous_checkpoint_ref"]
                    | {"digest": "0" * 64}},
         "rebaseline_checkpoint_unknown"),
        (lambda b: {"previous_checkpoint_ref": b["previous_checkpoint_ref"] | {"id": "x"}},
         "rebaseline_checkpoint_unknown"),
    ],
    ids=["stream-kind", "stream-schema", "stream-id", "stream-version", "checkpoint-kind",
         "checkpoint-schema", "checkpoint-digest", "checkpoint-id"],
)  # fmt: skip
def test_any_other_reference_is_refused_before_anything_is_recorded(
    comparable_world: IntakeWorld, change: Any, code: str
) -> None:
    world = comparable_world
    body = _body(world)
    with pytest.raises(AcceptanceRefusal) as refused:
        _author(world, body | change(body))
    assert refused.value.code == code
    assert _author(world, body).version == "1"  # nothing was recorded by the refusal


def test_a_revision_must_name_the_current_head(comparable_world: IntakeWorld) -> None:
    world = comparable_world
    body = _body(world)
    draft = _author(world, body)
    stale = {"kind": REBASELINE_KIND, "id": draft.draft_id, "version": "0", "digest": draft.digest}
    with pytest.raises(AcceptanceRefusal) as refused:
        _author(world, body | {"expected_previous": stale}, "rebaseline-2")
    assert refused.value.code == "rebaseline_head_changed"
    absent = stale | {"id": "rebaseline-none", "version": "1"}
    with pytest.raises(AcceptanceRefusal) as refused:
        _author(world, body | {"expected_previous": absent}, "rebaseline-3")
    assert refused.value.code == "rebaseline_absent"
