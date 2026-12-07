"""Origin rate state, stage capacity, rate-policy proposals and circuit actions over their seams.

The network facts come from a fixture acquisition owner; the queue and the workers are counted
from the kernel's own rows. A proposal is appended after exactly the latest one and grants nothing;
a circuit action has no declared transition and is always refused once its target resolves.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

import pytest

from engine.codec import parse
from engine.execution import Usage, claim
from engine.schemas import json_instance
from engine.workbench.commands import Ref
from tests.engine.workbench.jobs.support import problem, refusal_of
from tests.support.jobs import FixtureOrigins, FixtureReferences, install, origin_record
from tests.support.paths import REPO_ROOT

pytestmark = pytest.mark.pg
RATE = "c201_ui10_1"
CAPACITY = "c201_ui10_2"
PROPOSE = "c201_ui10_3"
CIRCUIT = "c201_ui10_4"
CANARY = Ref("urn:test:plans", "CanaryPlan", "canary-1", "1", "d" * 64)
EVIDENCE = Ref("urn:test:evidence", "SourceLimit", "limit-1")


class Origins:
    """Two visible origins, one of a hidden scope and one of another tenant, connected with a
    resolver that knows the first origin, its evidence and canary plan."""

    def __init__(self, http) -> None:
        self.http, self.world = http, http.world
        world = self.world
        self.name = f"origin-a-{world.uid}"
        self.root = f"ledger-job-{self.name}"
        world.admit(f"job-{self.name}")
        self.source = FixtureOrigins(
            (
                self.record(f"origin-b-{world.uid}"),
                self.record(self.name, lease_keys=(f"lease-job-{self.name}",)),
                self.record("origin-hidden", scope_id="hidden-scope"),
                self.record("origin-other", tenant_id="other-tenant"),
            )
        )
        self.origin = self.source.records[1].origin_ref
        known = {("origin", self.origin), ("source_limit_evidence", EVIDENCE),
                 ("canary_plan", CANARY)}  # fmt: skip
        self.references = FixtureReferences(known)
        world.owner.origin_source = self.source
        world.owner.rate_references = self.references
        http.mount.command_registry = install(world.owner)

    def record(self, name: str, **changes: Any):
        scope = changes.pop("scope_id", self.world.scope_id)
        tenant = changes.pop("tenant_id", self.world.tenant_id)
        return origin_record(scope, tenant, name, **changes)

    def draft(self, **changes: Any) -> dict[str, Any]:
        return {
            "origin_ref": self.origin.wire(),
            "expected_previous": None,
            "max_concurrency": 2,
            "max_requests": 60,
            "window_seconds": 60,
            "minimum_delay_ms": 500,
            "respect_retry_after": True,
            "source_limit_evidence_refs": [EVIDENCE.wire()],
            "canary_plan_ref": CANARY.wire(),
            **changes,
        }

    def propose(self, **changes: Any):
        response, _, _ = self.http.command(PROPOSE, self.draft(**changes), budget_root=self.root)
        return response

    def refused(self, **changes: Any) -> tuple[int, str]:
        before = self.latest()
        refusal = refusal_of(self.http, PROPOSE, self.draft(**changes), budget_root=self.root)
        assert self.latest() == before
        return refusal

    def latest(self) -> list[dict[str, Any]]:
        """The latest proposal the rate state serves for the next one to name."""
        actions = self.http.json(RATE, self.name)["state"]["actions"]
        return next(a for a in actions if a["operation_id"] == PROPOSE)["prerequisite_refs"]

    def circuit(self, ref: Ref, operation: str = CIRCUIT) -> tuple[int, str]:
        body = {"target_ref": ref.wire(), "checkpoint_ref": None, "basis_refs": []}
        return refusal_of(self.http, operation, body, budget_root=self.root)


@pytest.fixture
def origins(jobs_http) -> Origins:
    return Origins(jobs_http)


def test_the_rate_state_is_the_owners_facts_with_the_kernels_own_counts(origins):
    """Policy, window, requests and unknowns are exactly the source's; the queue is the origin's
    claimable jobs and the workers its unexpired claims, never another lane's."""
    other = f"job-lane-{origins.world.uid}"
    origins.world.admit(other)
    document = origins.http.json(RATE, origins.name)
    record = origins.source.records[1]
    fields = json_instance(
        parse((REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json").read_bytes())
    )["$defs"]["RateInspection"]["required"]
    rate = document["document"]
    assert set(rate) == set(fields)
    assert rate["origin_ref"] == record.origin_ref.wire()
    assert rate["policy_ref"] == record.policy_ref.wire()
    assert (rate["requests_in_window"], rate["window_seconds"]) == (4, 60)
    assert (rate["remaining_requests"], rate["retry_after"], rate["capacity"]) == (None,) * 3
    assert rate["unknown_codes"] == ["remaining_requests_unknown"]
    assert (rate["queue_depth"], rate["active_workers"]) == (1, 0)
    assert document["state"]["ref"] == record.origin_ref.wire()
    assert document["state"]["availability"] == "partial"
    with origins.world.admin() as conn:
        claim(conn, f"job-{origins.name}", "attempt-x", Usage.of(attempts=1),
              origins.world.context(conn))  # fmt: skip
    rate = origins.http.json(RATE, origins.name)["document"]
    assert (rate["queue_depth"], rate["active_workers"]) == (0, 1)
    with origins.world.admin() as conn:
        claim(conn, other, "attempt-y", Usage.of(attempts=1), origins.world.context(conn))
    assert origins.http.json(RATE, origins.name)["document"]["active_workers"] == 1


def test_another_tenants_or_hidden_scopes_origin_is_absent(origins):
    """A hidden origin answers exactly as a missing one and is in no capacity page."""
    for name in ("origin-hidden", "origin-other", "origin-none"):
        assert problem(origins.http.get(RATE, name)) == (404, "absent")
    page = origins.http.json(CAPACITY)
    shown = [item["origin_ref"]["id"] for item in page["items"]]
    assert shown == [origins.name, f"origin-b-{origins.world.uid}"]
    assert page["completeness"] == "complete_in_frame"


def test_capacity_pages_and_filters_by_origin(origins):
    first = origins.http.json(CAPACITY, query="limit=1")
    assert first["next_cursor"] is not None
    second = origins.http.json(CAPACITY, query=f"limit=1&cursor={first['next_cursor']}")
    assert [i["origin_ref"]["id"] for i in second["items"]] == [f"origin-b-{origins.world.uid}"]
    assert second["next_cursor"] is None
    only = origins.http.json(CAPACITY, query=f"filter_ref={origins.name}")
    assert [i["origin_ref"]["id"] for i in only["items"]] == [origins.name]


@pytest.mark.parametrize(
    "records",
    [
        pytest.param(None, id="unanswered"),
        pytest.param("count", id="negative-count"),
        pytest.param("naive", id="naive-time"),
        pytest.param("window", id="zero-window"),
        pytest.param("twice", id="one-identifier-twice"),
    ],
)
def test_an_incoherent_source_answer_is_never_shown(origins, records):
    """An unanswered source or a record outside the closed bounds is unknown current state."""
    good = origins.source.records[1]
    naive = good.observed_at.replace(tzinfo=None)
    origins.source.records = {
        None: None,
        "count": (origins.record(origins.name, requests_in_window=-1),),
        "naive": (origins.record(origins.name, observed_at=naive),),
        "window": (origins.record(origins.name, window_seconds=0),),
        "twice": (good, origins.record(origins.name, policy_ref=CANARY)),
    }[records]
    for response in (origins.http.get(RATE, origins.name), origins.http.get(CAPACITY)):
        assert problem(response) == (503, "current_authority_unknown")


def test_a_proposal_is_appended_after_exactly_the_latest_one(origins):
    """The first proposal names no previous one; the next names exactly the latest (served by
    the rate state). The same origin's draft naming another previous is refused (409)."""
    receipt = json.loads(origins.propose().content)
    assert (receipt["state"], receipt["producer_state"]) == ("succeeded", "succeeded")
    (first,) = origins.latest()
    assert receipt["target_ref"] == first == receipt["result_refs"][0]
    assert (first["kind"], first["version"]) == ("RatePolicyDraft", "1")
    assert origins.refused() == (409, "rate_policy_head_differs")
    assert origins.refused(expected_previous=CANARY.wire()) == (409, "rate_policy_head_differs")
    response = origins.propose(expected_previous=first, max_requests=30)
    assert response.status_code == 202, response.content
    (second,) = origins.latest()
    assert second["version"] == "2" and second["id"] != first["id"]


def test_a_replayed_proposal_is_not_appended_twice(origins):
    """The same key and body return the original receipt and append nothing."""
    response, if_match, key = origins.http.command(
        PROPOSE, origins.draft(), budget_root=origins.root
    )
    again, _, _ = origins.http.command(
        PROPOSE, origins.draft(), budget_root=origins.root, key=key, if_match=if_match
    )
    assert json.loads(again.content) == json.loads(response.content)
    assert origins.latest()[0]["version"] == "1"


def test_a_proposal_changes_no_limit_and_no_rate_state(origins):
    """A proposal grants nothing: the rate inspection and the root's ledger are unchanged."""
    before = origins.http.json(RATE, origins.name)["document"]
    ledger = origins.http.json("arch_c12_2", origins.root)["document"]
    assert origins.propose().status_code == 202
    assert origins.http.json(RATE, origins.name)["document"] == before
    assert origins.http.json("arch_c12_2", origins.root)["document"] == ledger


def test_proposals_are_kept_apart_by_tenant_realm_and_origin(origins):
    """One tenant's proposals are not another's previous ones, nor one origin's another's."""
    origins.propose()
    proposals = origins.world.owner.rate_proposals
    grant = origins.http.grant
    assert proposals.latest(grant, origins.origin) is not None
    assert proposals.latest(replace(grant, tenant_id="other-tenant"), origins.origin) is None
    assert proposals.latest(replace(grant, realm="production"), origins.origin) is None
    for change in ({"id": "origin-else"}, {"kind": "Else"}, {"schema_uri": "urn:test:else"}):
        assert proposals.latest(grant, replace(origins.origin, **change)) is None


def test_a_new_version_of_an_origin_continues_its_proposals(origins):
    """The origin's version moves: the latest proposal is still served and still the one the next
    must follow (409 for a restart), and each draft keeps the version it was resolved at."""
    origins.propose()
    (first,) = origins.latest()
    moved = replace(origins.origin, version="2", digest="e" * 64)
    records = origins.source.records
    origins.source.records = (records[0], replace(records[1], origin_ref=moved), *records[2:])
    origins.references.known.add(("origin", moved))
    assert origins.latest() == [first]
    again = {"origin_ref": moved.wire()}
    assert origins.refused(**again) == (409, "rate_policy_head_differs")
    assert origins.propose(**again, expected_previous=first).status_code == 202
    (second,) = origins.latest()
    assert second["version"] == "2"
    kept = origins.world.owner.rate_proposals.latest(origins.http.grant, origins.origin)
    assert kept.draft.origin_ref == moved


@pytest.mark.parametrize(
    ("missing", "refusal"),
    [
        pytest.param("origin", (404, "origin_absent"), id="origin"),
        pytest.param("source_limit_evidence", (422, "source_limit_evidence_unresolved"),
                     id="evidence"),
        pytest.param("canary_plan", (422, "canary_plan_unresolved"), id="canary-plan"),
        pytest.param(None, (503, "rate_references_unanswered"), id="unanswered"),
    ],
)  # fmt: skip
def test_a_proposal_with_an_unresolved_reference_appends_nothing(origins, missing, refusal):
    """Each reference must exist exactly for the caller now; no answer is unknown (503)."""
    known = origins.references.known
    origins.references.known = None if missing is None else {k for k in known if k[0] != missing}
    assert origins.refused() == refusal


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"max_concurrency": 33}, id="concurrency"),
        pytest.param({"max_requests": 0}, id="requests"),
        pytest.param({"window_seconds": 86401}, id="window"),
        pytest.param({"minimum_delay_ms": -1}, id="delay"),
        pytest.param({"max_requests": True}, id="boolean-count"),
        pytest.param({"respect_retry_after": False}, id="retry-after"),
        pytest.param({"canary_plan_ref": None}, id="no-canary"),
        pytest.param({"accepted": True}, id="another-member"),
    ],
)
def test_a_draft_outside_its_closed_shape_is_refused(origins, changes):
    assert origins.refused(**changes) == (400, "rate_policy_shape")


def test_a_circuit_action_resolves_its_target_then_names_the_missing_transition(origins):
    """Hidden and missing targets are one 404, another head is 409 and the exact target is 422:
    no circuit verb or transition is declared. Its action is shown unsupported."""
    assert origins.circuit(origins.origin) == (422, "circuit_transition_undeclared")
    assert origins.circuit(replace(origins.origin, version="2")) == (409, "origin_head_differs")
    for hidden in ("origin-hidden", "origin-other", "origin-none"):
        assert origins.circuit(replace(origins.origin, id=hidden)) == (404, "origin_absent")
    actions = origins.http.json(RATE, origins.name)["state"]["actions"]
    circuit = next(a for a in actions if a["operation_id"] == CIRCUIT)
    assert (circuit["state"], circuit["reason_code"]) == (
        "unsupported",
        "circuit_transition_undeclared",
    )


def test_without_its_resolver_a_proposal_is_never_installed(origins):
    """No resolver connected: the precondition is the protocol's typed 503 and the served action
    says why."""
    origins.world.owner.rate_references = None
    origins.http.mount.command_registry = install(origins.world.owner)
    assert origins.http.precondition(PROPOSE).status_code == 503
    actions = origins.http.json(RATE, origins.name)["state"]["actions"]
    proposal = next(a for a in actions if a["operation_id"] == PROPOSE)
    assert proposal["reason_code"] == "rate_references_unavailable"


def _faults(*_args: object) -> None:
    raise ValueError("fixture owner fault")


def test_a_faulty_origin_source_is_a_typed_refusal(origins):
    """The acquisition owner's seam raises something other than a timeout: both reads answer
    the typed 503 of an unanswered source, never an untyped server error (ADR-127 §5)."""
    origins.source.origins = _faults
    for response in (origins.http.get(RATE, origins.name), origins.http.get(CAPACITY)):
        assert problem(response) == (503, "current_authority_unknown")


def test_a_faulty_resolver_is_a_typed_refusal_that_releases_the_key(origins):
    """The rate-reference resolver raises: a typed 503 before anything is appended, and the
    same key is admitted again rather than held as an unknown outcome (ADR-127 §5)."""
    origins.references.resolve = _faults
    kept = origins.world.owner.rate_proposals.latest(origins.http.grant, origins.origin)
    draft = origins.draft()
    response, if_match, key = origins.http.command(PROPOSE, draft, budget_root=origins.root)
    assert problem(response) == (503, "dependency_unavailable")
    again, _, _ = origins.http.command(
        PROPOSE, draft, budget_root=origins.root, key=key, if_match=if_match
    )
    assert problem(again) == (503, "dependency_unavailable"), "released, not outcome_unknown"
    assert origins.world.owner.rate_proposals.latest(origins.http.grant, origins.origin) == kept
