"""SP-READ: current eligibility is judged now; the stored readout never changes."""

from __future__ import annotations

from tests.support.evaluation_design import REALM, plain_ref
from tests.support.evaluation_runs import RunWorld


def _current(world: RunWorld, run: object, index: int = 0) -> tuple[dict, list[str]]:  # type: ignore[type-arg]
    outcome = run.outcomes[index]  # type: ignore[attr-defined]
    return world.runs.current_readout(
        REALM,
        world.design.tenant,
        run,
        outcome,  # type: ignore[arg-type]
        world.design.tick(),
    )


def test_a_relabel_invalidates_current_reliance_without_rewriting_history(world: RunWorld) -> None:
    run = world.completed()
    stored = run.outcomes[0].readout.document()  # type: ignore[union-attr]
    document, reasons = _current(world, run)
    assert document["current_eligibility"] == "inconclusive" and not [
        r for r in reasons if r.startswith("invalidated")
    ]
    label = next(
        s
        for s in world.design.designs.labels_on(
            REALM, world.design.tenant, world.design.opportunity_ref(world.frame, "u2")["id"]
        )
    )
    world.label_truth("u2", "supported", supersedes_ref=plain_ref(label.head.ref))
    document, reasons = _current(world, run)
    assert document["current_eligibility"] == "invalidated"
    assert "invalidated:truth_changed:u2" in reasons
    assert run.outcomes[0].readout.document() == stored  # type: ignore[union-attr]
    assert stored["document"]["metrics"][0]["disposition"] == "inconclusive"


def test_a_revoked_artifact_invalidates_current_reliance(world: RunWorld) -> None:
    run = world.completed()
    arm = world.arms[2]
    world.artifacts.revoked.add(tuple(str(arm[n]) for n in ("schema_uri", "kind", "id", "version",
                                                            "digest")))  # fmt: skip
    document, reasons = _current(world, run)
    assert document["current_eligibility"] == "invalidated"
    assert "invalidated:artifact_not_current:/arm_refs/2" in reasons
