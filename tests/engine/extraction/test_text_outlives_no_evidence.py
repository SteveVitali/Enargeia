"""No extracted text outlives its evidence (ADR-159 §1; review MAJOR-2, audit F1): a run's
segment literals, page labels and text representation are readable only while the evidence is
still retained, unaltered, not erased, withdrawn or superseded under F6, available, and the
processor admission permits; otherwise its text access, its locators and its document all say
so, consistently."""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from engine.extraction import ArtifactRetention, ExtractionRefusal, evidence_artifact
from engine.provenance import ProvenanceAuthority
from engine.use_policy import SourceHold
from tests.support.extraction import PDF, ExtractionWorld, ScriptedExtractor, ten_page_output
from tests.support.native_contracts import REALM
from tests.support.use_policy import R1


def executed(world: ExtractionWorld) -> Any:
    run = world.plan(world.observe(world.acquire(PDF)))
    return world.execute(run, ScriptedExtractor(ten_page_output(world, run)))


def _evidence(done: Any) -> str:
    return str(done.head["input_evidence_refs"][0]["id"])


def _lose(world: ExtractionWorld, evidence_id: str, how: str) -> None:
    """``f6:<state>``: F6 withholds the artifact; otherwise the evidence source's own set
    (``withdrawn``: no longer retained, ``altered``, ``restricted``)."""
    kind, _, state = how.partition(":")
    if kind == "f6":
        world.retention.states[evidence_id] = state
    else:
        getattr(world.source, how).add(evidence_id)


@pytest.mark.parametrize(
    ("how", "access", "resolution"),
    [
        pytest.param("withdrawn", "unavailable", "unavailable", id="no-longer-retained"),
        pytest.param("altered", "unavailable", "unavailable", id="no-longer-the-same-bytes"),
        pytest.param("f6:erased", "unavailable", "unavailable", id="f6-erased"),
        pytest.param("f6:withdrawn", "unavailable", "unavailable", id="f6-withdrawn"),
        pytest.param("f6:superseded_by_correction", "unavailable", "unavailable",
                     id="f6-superseded"),
        pytest.param("restricted", "restricted", "restricted", id="access-restricted"),
    ],
)  # fmt: skip
def test_text_access_follows_the_evidence(
    extraction: ExtractionWorld, how: str, access: str, resolution: str
) -> None:
    """Once the evidence is gone, altered, withheld under F6 or restricted, the run's text is
    not readable, and every locator of it (the region and the text range over the extracted
    representation) resolves no better than the document's availability."""
    world = extraction
    done = executed(world)
    assert world.extractions.text_access(REALM, done.run_id, tenant_id=world.tenant,
                                         now=world.tick()) == "permitted"  # fmt: skip
    _lose(world, _evidence(done), how)
    assert world.extractions.text_access(REALM, done.run_id, tenant_id=world.tenant,
                                         now=world.tick()) == access  # fmt: skip
    assert not world.extractions.text_permitted(REALM, done.run_id, tenant_id=world.tenant,
                                                now=world.now)  # fmt: skip
    for key in (1, 2):  # the region on page 9 and the text range over the representation
        found = world.extractions.resolve(REALM, f"{done.run_id}-segment-{key}-locator",
                                          tenant_id=world.tenant)  # fmt: skip
        assert found.status == resolution
    retained, readable = world.extractions.evidence_state(REALM, done.document_id,
                                                          tenant_id=world.tenant)  # fmt: skip
    assert (retained, readable) == (access != "unavailable", access != "restricted")


def test_f6_is_asked_about_the_evidence_artifact_as_the_tenant(
    extraction: ExtractionWorld,
) -> None:
    """The retention seam is asked about the evidence object's F6 artifact (an unversioned F2
    ``EvidenceObject``) as the document's tenant sees it."""
    world = extraction
    done = executed(world)
    world.retention.asked.clear()
    world.extractions.text_access(REALM, done.run_id, tenant_id=world.tenant, now=world.tick())
    artifact = ("unversioned_owned_record", "F2.EvidenceObject", _evidence(done))
    assert evidence_artifact(_evidence(done)) == artifact
    assert (artifact, world.tenant) in world.retention.asked


def test_withdrawn_evidence_cannot_be_observed_or_planned(extraction: ExtractionWorld) -> None:
    """Evidence F6 withdrew is not retained for any act: no observation, plan or review."""
    world = extraction
    evidence = world.acquire(PDF)
    world.retention.states[evidence] = "withdrawn"
    with pytest.raises(ExtractionRefusal) as caught:
        world.observe(evidence)
    assert caught.value.code == "evidence_not_retained"
    other = world.acquire(PDF + b"2")
    document = world.observe(other)
    world.retention.states[other] = "erased"
    with pytest.raises(ExtractionRefusal) as caught:
        world.plan(document)
    assert caught.value.code == "evidence_not_retained"


def test_an_admission_that_no_longer_permits_restricts_the_text(
    extraction: ExtractionWorld,
) -> None:
    """A protected hold on an acquired resource leaves the evidence retained but its text
    ``restricted``."""
    world = extraction
    done = executed(world)
    registry = world.acquisition.contracts.desk.policy
    hold = SourceHold("H1", frozenset({R1}), frozenset(), "protected", True, "collector",
                      world.now)  # fmt: skip
    registry.install_hold(hold, now=world.now)
    assert world.extractions.text_access(REALM, done.run_id, tenant_id=world.tenant,
                                         now=world.tick()) == "restricted"  # fmt: skip


def test_the_provenance_authority_is_a_retention_seam() -> None:
    """``engine.provenance.ProvenanceAuthority.artifact_withdrawal`` has the seam's signature,
    so the F6 authority connects without an adapter once a producer records evidence lineage
    (D-DISC04-8)."""
    seam = inspect.signature(ArtifactRetention.artifact_withdrawal)
    authority = inspect.signature(ProvenanceAuthority.artifact_withdrawal)
    assert list(seam.parameters) == list(authority.parameters)
    assert authority.parameters["tenant_id"].default is None
