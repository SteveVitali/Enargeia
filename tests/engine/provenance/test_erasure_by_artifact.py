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
    disposition,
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


# --- ADR-135 §3: the strongest state of the bytes is the one reported -----------------------


def test_the_strongest_sibling_state_is_reported(policy_world: World) -> None:
    """LM-A (it sorts first) is superseded by a correction run; its sibling LM-B, the same
    output bytes, is erased by its own disposition. The bytes are erased, so every reading says
    erased, never the weaker 'corrected' of the first manifest found."""
    found = authority(policy_world.registry)
    keep(found)
    found.record_disposition(disposition("RD-del", decision="delete", precision="none"))
    found.lineage.record(manifest("LM-A"))
    found.lineage.record(manifest("LM-B", output=assertion("out-LM-A"), retention="RD-del"))
    found.barriers.propose(barrier("B", gates=("serve",)))
    found.install_barrier("B", rv("B"), [evidence()], T0)
    found.start_run("RUN", directive(actions=("correct",)), "B", budget(), T0)
    assert found.artifact_withdrawal(OUT_A) == "erased"
    assert found.withdrawal(rv("LM-A")) == "erased"
    assert found.replay(rv("LM-A"), "tenant-a", T0).state == "erased"
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Withheld) and released.reason == "erased"
    with pytest.raises(RecordRejected) as refused:
        found.lineage.record(manifest("LM-C", output=assertion("out-LM-A")))
    assert refused.value.code == "output_erased"


# --- ADR-135 §2: only erasure crosses tenants -----------------------------------------------


def _two_tenants(
    world: World, actions: tuple[str, ...], *, complete: bool = False
) -> ProvenanceAuthority:
    """Tenant-a's private LM-A and tenant-b's private LM-B name the same output bytes; a run of
    ``actions`` over LM-B behind tenant-b's own barrier (advanced to completion if asked)."""
    found = authority(world.registry, adapters=all_adapters(), semantic=CompleteSemantic())
    keep(found)
    found.lineage.record(manifest("LM-A", origin="tenant_private", tenant_id="tenant-a"))
    found.lineage.record(
        manifest("LM-B", origin="tenant_private", tenant_id="tenant-b",
                 output=assertion("out-LM-A"))
    )  # fmt: skip
    found.barriers.propose(
        barrier("B", gates=("serve",), precision="tenant_use", resources=(), tenant_id="tenant-b")
    )
    found.install_barrier("B", rv("B"), [evidence()], T0)
    run = found.start_run("RUN", directive(actions=actions, affected=("LM-B",)), "B", budget(), T0)
    if complete:
        assert found.advance("RUN", run.revision, T0).state == "completed_with_limits"
    return found


@pytest.mark.parametrize(
    ("actions", "state"),
    [(("restrict",), "withdrawn"), (("correct",), "superseded_by_correction")],
)
def test_another_tenants_withdrawal_or_correction_neither_withholds_nor_is_reported(
    policy_world: World, actions: tuple[str, ...], state: str
) -> None:
    """Tenant-b's run on its own LM-B withholds tenant-b's view of the bytes only: tenant-a's
    LM-A releases, replays and restores as before, says nothing of LM-B's state, and tenant-a
    may record a new manifest of those bytes."""
    found = _two_tenants(policy_world, actions)
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Binding) and released.executable
    replay = found.replay(rv("LM-A"), "tenant-a", T0)
    assert (replay.state, replay.reasons) == ("available", ())
    (verdict,) = found.restore([SnapshotItem(OUT_A, rv("LM-A"))], "tenant-a", T0)
    assert (verdict.outcome, verdict.reasons) == ("rebuild_eligible", ())
    assert found.withdrawal(rv("LM-A")) is None
    assert found.artifact_withdrawal(OUT_A, "tenant-a") is None
    found.lineage.record(
        manifest("LM-C", origin="tenant_private", tenant_id="tenant-a",
                 output=assertion("out-LM-A"))
    )  # fmt: skip
    # Tenant-b still sees its own state, on its own manifest and on a shared one of the bytes.
    assert found.artifact_withdrawal(OUT_A, "tenant-b") == state
    assert found.withdrawal(rv("LM-B")) == state
    found.lineage.record(manifest("LM-S", output=assertion("out-LM-A")))
    assert found.withdrawal(rv("LM-S"), "tenant-b") == state
    assert found.withdrawal(rv("LM-S"), "tenant-a") is None
    assert found.replay(rv("LM-S"), "tenant-a", T0).state == "available"
    assert found.replay(rv("LM-S"), "tenant-b", T0).state != "available"


def test_another_tenants_withdrawal_does_not_withhold_a_closure_input(policy_world: World) -> None:
    """Tenant-a's LM-L uses the bytes as a plain input: tenant-b's withdrawal does not reach it."""
    found = _two_tenants(policy_world, ("restrict",))
    found.lineage.record(
        manifest("LM-L", origin="tenant_private", tenant_id="tenant-a",
                 inputs=[lineage_input(assertion("out-LM-A"))])
    )  # fmt: skip
    released = _serve(found, policy_world, "LM-L")
    assert isinstance(released, Binding) and released.executable
    replay = found.replay(rv("LM-L"), "tenant-a", T0)
    assert "input_withdrawn" not in replay.reasons


def test_a_tenant_still_sees_its_own_withdrawal_of_the_bytes(policy_world: World) -> None:
    """Tenant-b's restrict on its LM-B withholds the bytes from tenant-b everywhere it may look:
    a shared manifest of them at release, and its own closure that uses them as an input."""
    found = _two_tenants(policy_world, ("restrict",))
    found.lineage.record(manifest("LM-S", output=assertion("out-LM-A")))
    found.lineage.record(
        manifest("LM-M", origin="tenant_private", tenant_id="tenant-b",
                 inputs=[lineage_input(assertion("out-LM-A"))])
    )  # fmt: skip
    tenant_b = ReleaseAudience("tenant-b", frozenset({"tenant-b"}), frozenset({"pull_api"}))
    released = found.release(
        rv("LM-S"), None, act="serve", stage="serve", release=tenant_b,
        evidence_locator="synthetic://evaluation", now=T0,
    )  # fmt: skip
    assert isinstance(released, Withheld) and released.reason == "withdrawn"
    replay = found.replay(rv("LM-M"), "tenant-b", T0)
    assert "input_withdrawn" in replay.reasons


def test_a_same_tenant_sibling_withdrawal_still_holds(policy_world: World) -> None:
    """Tenant-a's restrict on its LM-A2 withholds tenant-a's LM-A, the same bytes: the tenant
    filter only hides other tenants' manifests (ADR-135 §2)."""
    found = authority(policy_world.registry)
    keep(found)
    for name in ("LM-A", "LM-A2"):
        found.lineage.record(
            manifest(name, origin="tenant_private", tenant_id="tenant-a",
                     output=assertion("out-LM-A"))
        )  # fmt: skip
    found.barriers.propose(
        barrier("B", gates=("serve",), precision="tenant_use", resources=(), tenant_id="tenant-a")
    )
    found.install_barrier("B", rv("B"), [evidence()], T0)
    found.start_run("RUN", directive(actions=("restrict",), affected=("LM-A2",)), "B", budget(), T0)
    assert found.withdrawal(rv("LM-A")) == "withdrawn"
    assert found.artifact_withdrawal(OUT_A) is None  # a tenantless caller sees no tenant's run
    assert found.artifact_withdrawal(OUT_A, "tenant-a") == "withdrawn"
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Withheld) and released.reason == "withdrawn"
    # Nor may a new tenant-a manifest claim them (its own tenant's view, ADR-135 §2).
    with pytest.raises(RecordRejected) as refused:
        found.lineage.record(
            manifest("LM-C", origin="tenant_private", tenant_id="tenant-a",
                     output=assertion("out-LM-A"))
        )  # fmt: skip
    assert refused.value.code == "output_withdrawn"


def test_another_tenants_erasure_erases_the_bytes(policy_world: World) -> None:
    """Erasure governs the bytes whoever's manifest names them (ADR-134 §1, kept by ADR-135 §2):
    the answer says only that the bytes are erased, never whose run or manifest erased them."""
    found = _two_tenants(policy_world, ("delete",), complete=True)
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Withheld)
    assert (released.reason, released.barriers) == ("erased", ())
    assert found.replay(rv("LM-A"), "tenant-a", T0).state == "erased"
    with pytest.raises(RecordRejected) as refused:
        found.lineage.record(
            manifest("LM-C", origin="tenant_private", tenant_id="tenant-a",
                     output=assertion("out-LM-A"))
        )  # fmt: skip
    assert refused.value.code == "output_erased"
    assert "LM-B" not in str(refused.value) and "RUN" not in str(refused.value)


# --- ADR-135 §4: replay follows release's strongest state -----------------------------------


def test_replay_of_a_withdrawn_and_corrected_manifest_says_withdrawn(policy_world: World) -> None:
    """LM-A is restricted and corrected: release says withdrawn (the stronger state), so replay
    is unavailable with the withdrawal, not 'corrected' (which would drop it)."""
    found = authority(policy_world.registry)
    keep(found)
    found.lineage.record(manifest("LM-A"))
    for number, action in (("1", "restrict"), ("2", "correct")):
        found.barriers.propose(
            barrier(f"B{number}", gates=("serve",), directive_id=f"DIR-{number}")
        )
        found.install_barrier(f"B{number}", rv(f"B{number}"), [evidence()], T0)
        found.start_run(
            f"RUN-{number}", directive(f"DIR-{number}", actions=(action,)), f"B{number}",
            budget(), T0,
        )  # fmt: skip
    released = _serve(found, policy_world, "LM-A")
    assert isinstance(released, Withheld) and released.reason == "withdrawn"
    replay = found.replay(rv("LM-A"), "tenant-a", T0)
    assert replay.state == "unavailable"
    assert {"withdrawn", "superseded_by_correction"} <= set(replay.reasons)


def test_replay_of_a_corrected_manifest_with_a_withdrawn_input_is_unavailable(
    policy_world: World,
) -> None:
    """LM-O is corrected and its input LM-A is restricted: release says withdrawn, so replay
    says unavailable with input_withdrawn, not 'corrected'."""
    found = authority(policy_world.registry)
    keep(found)
    found.lineage.record(manifest("LM-A"))
    found.lineage.record(derived("LM-O", "LM-A"))
    for number, action, target in (("1", "restrict", "LM-A"), ("2", "correct", "LM-O")):
        found.barriers.propose(
            barrier(f"B{number}", gates=("serve",), directive_id=f"DIR-{number}")
        )
        found.install_barrier(f"B{number}", rv(f"B{number}"), [evidence()], T0)
        found.start_run(
            f"RUN-{number}", directive(f"DIR-{number}", actions=(action,), affected=(target,)),
            f"B{number}", budget(), T0,
        )  # fmt: skip
    released = _serve(found, policy_world, "LM-O")
    assert isinstance(released, Withheld) and released.reason == "withdrawn"
    replay = found.replay(rv("LM-O"), "tenant-a", T0)
    assert replay.state == "unavailable"
    assert {"input_withdrawn", "superseded_by_correction"} <= set(replay.reasons)
