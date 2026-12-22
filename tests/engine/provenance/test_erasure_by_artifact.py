"""Erasure, withdrawal and supersession hold for the output bytes, not one manifest version.

A completed delete run, a withdrawing run or a correction names manifest versions; what it
removes or supersedes is their output artifact. Another manifest naming the same output, a
closure that uses those bytes as an input and a snapshot item that pairs them with another
manifest are all withheld, and a new manifest cannot claim them again (ADR-134 §§1, 3).
"""

from __future__ import annotations

import pytest

from engine.provenance import (
    ProvenanceAuthority,
    RecordRejected,
    SnapshotItem,
    Withheld,
    artifact_key,
)
from engine.use_policy import Binding, ReleaseAudience
from tests.support.provenance import (
    CompleteSemantic,
    all_adapters,
    assertion,
    authority,
    barrier,
    budget,
    derived,
    directive,
    keep,
    lineage_input,
    manifest,
    permit_for,
    rv,
)
from tests.support.use_policy import T0, World, evidence

AUDIENCE = ReleaseAudience("tenant-a", frozenset({"tenant-a"}), frozenset({"pull_api"}))
OUT_A = artifact_key(assertion("out-LM-A"))


def _serve(found: ProvenanceAuthority, world: World, ref: str) -> object:
    return found.release(
        rv(ref), permit_for(world, ref), act="serve", stage="serve", release=AUDIENCE,
        evidence_locator="synthetic://evaluation", now=T0,
    )  # fmt: skip


def _completed(world: World, actions: tuple[str, ...]) -> ProvenanceAuthority:
    """LM-A recorded, a run of ``actions`` over it completed and its barrier retired."""
    found = authority(world.registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN", directive(actions=actions), "B", budget(), T0)
    assert found.advance("RUN", run.revision, T0).state == "completed_with_limits"
    found.barriers.retire(
        "B", expected=rv("B", "2"), superseding_basis=[evidence()], rechecks_passed=True,
        control=found.control, now=T0,
    )  # fmt: skip
    return found


def _sibling(found: ProvenanceAuthority) -> None:
    """LM-B: another manifest whose output is LM-A's output bytes."""
    found.lineage.record(manifest("LM-B", output=assertion("out-LM-A")))


# --- NEW-1: erasure by artifact -------------------------------------------------------------


def test_a_sibling_manifest_of_erased_bytes_is_withheld_everywhere(policy_world: World) -> None:
    """LM-B named the same output before LM-A's delete completed: its release, replay and
    restore are erased too, although no directive names LM-B."""
    found = authority(policy_world.registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    _sibling(found)
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN", directive(actions=("delete",)), "B", budget(), T0)
    found.advance("RUN", run.revision, T0)
    found.barriers.retire(
        "B", expected=rv("B", "2"), superseding_basis=[evidence()], rechecks_passed=True,
        control=found.control, now=T0,
    )  # fmt: skip
    released = _serve(found, policy_world, "LM-B")
    assert isinstance(released, Withheld) and released.reason == "erased"
    assert found.withdrawal(rv("LM-B")) == "erased"
    assert found.replay(rv("LM-B"), "tenant-a", T0).state == "erased"
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-B"))], "tenant-a", T0)
    assert verdict.outcome == "withheld" and "erased" in verdict.reasons


@pytest.mark.parametrize(
    ("actions", "code"),
    [(("delete",), "output_erased"), (("restrict",), "output_withdrawn"),
     (("correct",), "output_superseded_by_correction")],
)  # fmt: skip
def test_a_new_manifest_cannot_claim_withheld_bytes_again(
    policy_world: World, actions: tuple[str, ...], code: str
) -> None:
    found = _completed(policy_world, actions)
    with pytest.raises(RecordRejected) as refused:
        _sibling(found)
    assert refused.value.code == code
    assert found.lineage.get(rv("LM-B")) is None
    # The manifest that was itself named is still the same record (idempotent, not refused).
    assert found.lineage.record(manifest("LM-A")).ref == rv("LM-A")


def test_a_new_rebuilt_output_is_recorded_and_releasable(policy_world: World) -> None:
    """Lifting a withdrawal is a rebuilt output: a new artifact version records and releases."""
    found = _completed(policy_world, ("restrict",))
    found.lineage.record(manifest("LM-B", output=assertion("out-LM-A", "2")))
    released = _serve(found, policy_world, "LM-B")
    assert isinstance(released, Binding) and released.executable


def test_erased_bytes_used_as_an_input_withhold_the_closure(policy_world: World) -> None:
    """A root that names LM-A's erased output as a plain input (no parent manifest) is withheld,
    as a derivation through LM-A is."""
    found = _completed(policy_world, ("delete",))
    found.lineage.record(manifest("LM-L", inputs=[lineage_input(assertion("out-LM-A"))]))
    released = _serve(found, policy_world, "LM-L")
    assert isinstance(released, Withheld) and released.reason == "erased"
    replay = found.replay(rv("LM-L"), "tenant-a", T0)
    assert replay.state == "unavailable" and "input_withdrawn" in replay.reasons


def test_a_restore_item_must_be_its_manifests_output(policy_world: World) -> None:
    """The snapshot's pairing is checked, never trusted: erased bytes paired with a clean
    manifest, and any mismatched pair, are withheld."""
    found = _completed(policy_world, ("delete",))
    found.lineage.record(manifest("LM-Z", resources=("R2",)))
    clean = artifact_key(assertion("out-LM-Z"))
    verdicts = found.restore(
        [SnapshotItem(OUT_A, rv("LM-Z")), SnapshotItem(clean, rv("LM-Z"))], "tenant-a", T0
    )
    assert [(v.outcome, v.reasons) for v in verdicts] == [
        ("withheld", ("artifact_not_the_manifests",)),
        ("rebuild_eligible", ()),
    ]


def test_withdrawn_bytes_withhold_a_sibling_manifest(policy_world: World) -> None:
    found = authority(policy_world.registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A"))
    _sibling(found)
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    found.start_run("RUN", directive(actions=("restrict",)), "B", budget(), T0)
    found.barriers.retire(
        "B", expected=rv("B", "2"), superseding_basis=[evidence()], rechecks_passed=True,
        control=found.control, now=T0,
    )  # fmt: skip
    released = _serve(found, policy_world, "LM-B")
    assert isinstance(released, Withheld) and released.reason == "withdrawn"
    assert found.artifact_withdrawal(OUT_A) == "withdrawn"


# --- MINOR-B: a correction supersedes the old body everywhere -------------------------------


def test_a_completed_correction_withholds_the_old_body(policy_world: World) -> None:
    found = _completed(policy_world, ("correct",))
    assert found.replay(rv("LM-A"), "tenant-a", T0).state == "corrected"
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-A"))], "tenant-a", T0)
    assert (verdict.outcome, verdict.reasons) == ("withheld", ("superseded_by_correction",))
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Withheld) and released.reason == "superseded"


def test_a_correction_in_flight_withholds_restore(policy_world: World) -> None:
    """A serve-only barrier fronts the run; restore is withheld by the directive itself."""
    found = authority(policy_world.registry)
    keep(found)
    found.lineage.record(manifest("LM-A"))
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    found.start_run("RUN", directive(actions=("replace",)), "B", budget(), T0)
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-A"))], "tenant-a", T0)
    assert verdict.outcome == "withheld" and "superseded_by_correction" in verdict.reasons


def test_what_was_derived_from_a_corrected_body_is_withheld(policy_world: World) -> None:
    found = _completed(policy_world, ("correct",))
    found.lineage.record(derived("LM-O", "LM-A"))
    replay = found.replay(rv("LM-O"), "tenant-a", T0)
    assert replay.state == "unavailable" and "input_superseded" in replay.reasons
    released = _serve(found, policy_world, "LM-O")
    assert isinstance(released, Withheld) and released.reason == "superseded"


def test_a_sibling_of_a_corrected_body_replays_as_corrected(policy_world: World) -> None:
    found = authority(policy_world.registry)
    keep(found)
    found.lineage.record(manifest("LM-A"))
    _sibling(found)
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    found.start_run("RUN", directive(actions=("correct",)), "B", budget(), T0)
    replay = found.replay(rv("LM-B"), "tenant-a", T0)
    assert (replay.state, replay.reasons) == ("corrected", ("superseded_by_correction",))
    assert rv("LM-B") not in found.corrected()  # by its bytes, not by the directive's names
