"""AC1: the current processor permission of a model program is the admission desk's recorded
use review of the external processing act, judged again now by the one evaluator."""

from __future__ import annotations

from datetime import UTC, datetime

from engine.task_configuration import (
    PROCESSOR_SCOPE_VERSION,
    DeskProcessorAuthority,
    processor_authority_ref,
)
from engine.use_policy import body_sha256
from tests.support.native_contracts import REALM, contract_world


def test_the_desk_review_of_external_processing_permits_exactly() -> None:
    world = contract_world(datetime.now(UTC), native_acts=("process_external", "store"))
    authority = DeskProcessorAuthority(world.desk)
    review = world.desk.review(REALM, world.native_reviews["process_external"])
    assert review is not None
    exact = processor_authority_ref(review)
    assert exact == {
        "id": review.evaluation.id,
        "version": PROCESSOR_SCOPE_VERSION,
        "kind": "UseScope",
        "schema_version": "1",
        "digest": body_sha256(review.scope),
    }
    now = review.at
    assert authority.judge(REALM, world.tenant, exact, now) == "permit"
    for wrong, reason in (
        (exact | {"digest": "f" * 64}, "processor_not_exact"),
        (exact | {"version": "2"}, "processor_not_exact"),
        (exact | {"kind": "Other"}, "processor_wrong_kind"),
        (exact | {"id": "use-eval-absent"}, "processor_unknown"),
    ):
        assert authority.judge(REALM, world.tenant, wrong, now) == reason
    assert authority.judge(REALM, "tenant-other", exact, now) == "processor_unknown"


def test_a_review_of_another_act_is_no_processor_permission() -> None:
    world = contract_world(datetime.now(UTC), native_acts=("process_external", "store"))
    authority = DeskProcessorAuthority(world.desk)
    review = world.desk.review(REALM, world.native_reviews["store"])
    assert review is not None
    judged = authority.judge(REALM, world.tenant, processor_authority_ref(review), review.at)
    assert judged == "processor_act_store"
