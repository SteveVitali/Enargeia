"""The run documents are exactly their contracts (AC-AUTH; F2 design schema, C201): every
``RunPlan``, ``PartitionPlan``, ``FetchAttempt``, ``EvidenceObject``, ``TemporalAvailability``
and ``Checkpoint`` a run records validates against the pinned definition through the one
validator, the state machines and enums are the contracts' own, and the closed E201 inputs the
workbench decodes have exactly the contracts' members. Structural only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.acquisition import (
    RUN_CAPABILITIES,
    SCHEMA_OF,
    vocabulary,
)
from engine.workbench.acquisition.owner import (
    DISPOSITION_MEMBERS,
    DISPOSITIONS,
    REPLAY_MEMBERS,
    REPLAY_MODES,
    RESIDUALS,
    SCHEDULE_MEMBERS,
)
from tests.engine.acquisition.support import c201_defs, e201_defs, f2_document, problems
from tests.support.acquisition import (
    EXPORT,
    AcquisitionWorld,
    RangeFile,
    Scripted,
    acquisition_world,
    ok,
    page,
)
from tests.support.native_contracts import REALM

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _finished(world: AcquisitionWorld) -> Any:
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [Scripted(503, (), (b"",))]
    run = world.plan()
    world.step(run.run_id)
    return world.view(run.run_id)


def test_every_recorded_run_document_validates_against_its_pinned_contract(
    acquisition: AcquisitionWorld,
) -> None:
    view = _finished(acquisition)
    assert problems(view.plan, "F2", "RunPlan") == []
    for partition in view.partitions:
        assert problems(partition, "F2", "PartitionPlan") == []
    assert len(view.attempts) == 2
    for attempt in view.attempts:
        assert problems(attempt, "F2", "FetchAttempt") == []
    for checkpoint in view.checkpoints:
        assert problems(checkpoint, "C201", "Checkpoint") == []
    (evidence,) = acquisition.runs.evidence_list(REALM, tenant_id=acquisition.tenant)
    assert problems(dict(evidence.document), "F2", "EvidenceObject") == []
    availability = acquisition.runs.availability(
        REALM, evidence.evidence_id, tenant_id=acquisition.tenant
    )
    assert problems(availability, "F2", "TemporalAvailability") == []


def test_a_ranged_run_records_valid_documents_with_its_validator_bound() -> None:
    world = acquisition_world(
        T0,
        templates=(EXPORT,),
        capabilities=("bulk", "range_resume"),
        wire_bytes=64,
        decoded_bytes=64,
    )
    world.exchange.files["/exports/permits.json"] = RangeFile(b"x" * 150)
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.state == "staged" and len(view.checkpoints) == 3
    for checkpoint in view.checkpoints:
        assert problems(checkpoint, "C201", "Checkpoint") == []
        assert checkpoint["validator_ref"]["kind"] == "source_observation"
        assert checkpoint["consistency"] == "immutable_object"


def test_a_mutated_document_is_rejected_by_the_oracle(acquisition: AcquisitionWorld) -> None:
    """A seeded control: the oracle fails a checkpoint with an unknown consistency class."""
    view = _finished(acquisition)
    broken = dict(view.checkpoints[0]) | {"consistency": "eventually"}
    assert problems(broken, "C201", "Checkpoint") != []


def test_the_state_machines_are_the_f2_contracts() -> None:
    machines = f2_document()["state_machines"]
    assert tuple(machines["run"]["normal"]) == vocabulary.RUN_NORMAL
    assert tuple(machines["run"]["terminal"]) == vocabulary.RUN_TERMINAL
    assert tuple(machines["partition"]["normal"]) == vocabulary.PARTITION_NORMAL
    assert tuple(machines["partition"]["alternatives"]) == vocabulary.PARTITION_ALTERNATIVES


def test_the_checkpoint_consistency_and_capabilities_are_the_c201_contracts() -> None:
    defs = c201_defs()
    consistency = defs["Checkpoint"]["properties"]["consistency"]["enum"]
    assert tuple(consistency) == vocabulary.CONSISTENCY
    names = set(defs["Capability"]["properties"]["name"]["enum"])
    assert set(RUN_CAPABILITIES) <= names and "range_resume" in names


@pytest.mark.parametrize(
    ("members", "definition"),
    [
        pytest.param(SCHEDULE_MEMBERS, "ScheduleDraft", id="schedule"),
        pytest.param(REPLAY_MEMBERS, "ReplayRequest", id="replay"),
        pytest.param(DISPOSITION_MEMBERS, "DispositionRequest", id="disposition"),
    ],
)
def test_the_decoded_inputs_have_exactly_the_e201_members(
    members: tuple[str, ...], definition: str
) -> None:
    assert members == tuple(e201_defs()[definition]["properties"])


def test_the_decoded_enums_are_the_e201_enums() -> None:
    defs = e201_defs()
    assert tuple(defs["ReplayRequest"]["properties"]["mode"]["enum"]) == REPLAY_MODES
    disposition = defs["DispositionRequest"]["properties"]
    assert tuple(disposition["disposition"]["enum"]) == DISPOSITIONS
    assert tuple(disposition["residual_policy"]["enum"]) == RESIDUALS
    assert defs["ScheduleDraft"]["properties"]["coalesce_missed"] == {"const": True}


def test_the_schema_uris_name_the_pinned_contracts() -> None:
    """Each record kind names its producer's exact contract URI (no URI is invented)."""
    assert SCHEMA_OF["Checkpoint"] == "urn:enargeia:phase2:c201:candidate:1#/$defs/Checkpoint"
    assert SCHEMA_OF["RunPlan"] == "urn:enargeia:schema:F2:1.0.0#/$defs/RunPlan"
    assert SCHEMA_OF["RefreshSchedule"] == (
        "urn:enargeia:phase2:E201:contracts:1#/$defs/ScheduleDraft"
    )
