"""An appointed budget authority records a budget decision through the HTTP route.

The decision restates the root's approved limits under a source gate and is what the adoption gate
then rests on: the worker and reconciliation accept the root they refused before. Every missing
authority, evidence or exact head refuses before anything is kept. The appointment and the
evidence are fixtures (no human decision is claimed); the shipped runtime connects neither.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace
from datetime import timedelta
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import (
    BUDGET_DIMENSIONS,
    Appointment,
    Limits,
    budget_adoption,
    canonical_digest,
)
from engine.workbench.commands import CommandRefusal, Ref, submit
from engine.workbench.jobs import budget_decisions
from tests.engine.workbench.jobs.support import hide_latest_decision, problem, refusal_of
from tests.engine.workbench.support import T0
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import BUDGET_OWNER, FixtureEvidence, context_body
from tests.support.paths import REPO_ROOT

pytestmark = pytest.mark.pg
RECORD = "arch_c12_5"
REVISE = "c201_ui16_6"
REVIEW = Ref("urn:test:reviews", "Review", "review-1", "1", "c" * 64)
J1_CONTRACT = "docs/research/J1_artifacts/P01_contract.json"


class Decider:
    """One unadopted root with known cash, a fixture appointment and fixture evidence."""

    def __init__(self, http, **cash: Any) -> None:
        self.http, self.world = http, http.world
        self.job, self.root = f"job-{self.world.uid}", f"ledger-job-{self.world.uid}"
        self.principal = http.context.principal_id
        known = {"cash_minor_units": 500, "cash_currency": "USD"} | cash
        self.world.admit(self.job, **known)
        self.evidence = FixtureEvidence(required=(REVIEW,))
        self.world.owner.decision_evidence = self.evidence
        self.appoint(self.principal, BUDGET_OWNER)

    def appoint(self, *principals: str) -> None:
        """Appoint ``principals`` budget owners of the world's tenant, each an active member."""
        for principal in principals:
            self.world.member(principal)
        self.world.owner.budget_owners = self.world.appointed(*principals)
        self.world.worker.budget_owners = self.world.appointed(*principals)

    def state(self):
        return self.http.json("arch_c12_2", self.root)

    def action(self):
        actions = self.state()["state"]["actions"]
        return next(a for a in actions if a["operation_id"] == RECORD)

    def revision(self) -> str:
        """The ``expected_revision`` the budget read serves."""
        served = self.action()["prerequisite_refs"]
        return served[0]["version"] if served else "none"

    def body(self, **changes: Any) -> dict[str, Any]:
        state = self.state()
        approved = state["document"]["approved_limits"]
        limits = [
            {"dimension": d, "new_limit": approved[d], "unit": "count", "currency": None}
            for d in BUDGET_DIMENSIONS
        ]
        cash = {"dimension": "cash_minor_units", "new_limit": approved["cash_minor_units"],
                "unit": "minor_currency", "currency": approved["cash_currency"]}  # fmt: skip
        return {
            "root_ref": state["state"]["ref"],
            "expected_revision": self.revision(),
            "limits": [*limits, *([] if approved["cash_minor_units"] is None else [cash])],
            "expires_at": approved["expires_at"],
            "review_refs": [REVIEW.wire()],
            "preserve_spent_and_reserved": True,
            **changes,
        }

    def record(self, operation_id: str = RECORD):
        response, _, _ = self.http.command(operation_id, self.body(), budget_root=self.root)
        assert response.status_code == 202, response.content
        return json.loads(response.content)

    def refused(self, *, root: str | None = None, **changes: Any) -> tuple[int, str]:
        """The refusal of one decision, with nothing recorded by it."""
        before = self.recorded()
        refusal = refusal_of(self.http, RECORD, self.body(**changes), budget_root=root or self.root)
        assert self.recorded() == before
        return refusal

    def recorded(self) -> int:
        return self.world.value(
            "SELECT (SELECT count(*) FROM j1_contract.budget_decision WHERE root_ledger_id=%s)"
            " + (SELECT count(*) FROM j1_contract.document WHERE record_type="
            "'J1.BudgetDecision' AND body->>'root_budget_id'=%s)",
            self.root,
            self.root,
        )

    def adoption(self):
        with self.world.admin() as conn:
            return budget_adoption(conn, self.root, self.world.owner.budget_owners)


@pytest.fixture
def decider(jobs_http) -> Decider:
    return Decider(jobs_http)


def test_a_recorded_decision_lets_the_worker_claim_the_root_it_refused(decider):
    """The worker skips the unadopted root; after the appointed authority's decision is recorded
    through the route it dispatches the job, under the same untouched limits and spend."""
    world = decider.world
    assert world.worker.run_once().skipped == ((decider.job, "budget_unadopted"),)
    assert decider.action()["state"] == "available"
    before = decider.state()["document"]
    receipt = decider.record()
    assert (receipt["state"], receipt["job_id"]) == ("succeeded", None)
    assert decider.state()["document"] == before
    adoption = decider.adoption()
    assert (adoption.reason, adoption.revision) == ("adopted", 0)
    tick = world.worker.run_once()
    assert [(d.job_id, d.state) for d in tick.dispatched] == [(decider.job, "succeeded")]


def test_the_recorded_document_is_the_complete_exact_decision(decider):
    """The document is the closed J1 record: revision 0 under the limits' adoption reference, the
    caller as its authority, the server's source gate and the ledger's own amounts."""
    receipt = decider.record()
    limits = decider.state()["document"]["approved_limits"]
    document_id = limits["adoption_ref"]
    body, digest, tenant = decider.world.value(
        "SELECT body, body_sha256, tenant_id FROM j1_contract.document WHERE document_id=%s",
        document_id,
    )
    design = json.loads((REPO_ROOT / J1_CONTRACT).read_bytes())["design_schema"]
    assert set(body) == set(design["$defs"]["BudgetDecision"]["required"])
    assert digest == canonical_digest(body) and tenant == decider.world.tenant_id
    cash = {"value": 0, "currency": "USD", "unit": "minor_currency"}
    assert body == {
        "root_budget_id": decider.root,
        "current_root_budget_id": decider.root,
        "revision": 0,
        "authority_ref": decider.principal,
        "scope_ref": decider.world.scope_id,
        "expires_at": body["expires_at"],
        "source_gate_ref": "source-gate:fixture",
        "limits_ref": f"limits:{decider.root}",
        "cash_currency": "USD",
        "cash_limit": cash | {"value": 500},
        "cash_spent": cash,
        "cash_reserved": cash,
        "cash_next": cash,
        "request_limit": limits["requests"],
        "request_spent": 0,
        "request_reserved": 0,
        "request_next": 0,
        "review_seconds_limit": limits["review_seconds"],
        "review_seconds_spent": 0,
        "review_seconds_reserved": 0,
        "review_seconds_next": 0,
    }
    decision = {"schema_uri": "urn:enargeia:schema:J1:1.0.0", "kind": "J1.BudgetDecision",
                "id": decider.root, "version": "0", "digest": digest}  # fmt: skip
    assert receipt["result_refs"] == [decision, REVIEW.wire()]
    assert receipt["audit_ref"]["id"] == document_id


def test_the_budget_read_serves_the_revision_the_next_decision_must_name(decider):
    """Before any decision no prerequisite is served (``none``); afterwards the latest decision
    is, and a second decision naming it is revision 1, superseding the first."""
    assert decider.action()["prerequisite_refs"] == []
    decider.record()
    (first,) = decider.action()["prerequisite_refs"]
    assert (first["kind"], first["version"]) == ("J1.BudgetDecision", "0")
    assert decider.refused(expected_revision="none") == (412, "budget_revision_differs")
    decider.record(REVISE)
    assert decider.revision() == "1"
    assert (decider.adoption().reason, decider.adoption().revision) == ("adopted", 1)


def test_reconciliation_accepts_the_root_again_after_a_recorded_decision(decider):
    """A superseding decision by an unappointed authority un-adopts the root, so reconciliation
    is refused; the appointed authority's next revision lets it run."""
    world, http = decider.world, decider.http
    decider.record()
    world.handler.script[decider.job] = ["unknown"]
    world.worker.run_once()
    world.adopt(decider.root, authority="principal-unappointed", revision=1)
    held = http.target(decider.job)
    assert refusal_of(http, "arch_c11_8", held, decider.job, budget_root=decider.root) == (
        409,
        "budget_unadopted",
    )
    assert decider.record(REVISE)["result_refs"][0]["version"] == "2"
    response, _, _ = http.command(
        "arch_c11_8", http.target(decider.job), decider.job, budget_root=decider.root
    )
    assert response.status_code == 202, response.content
    assert world.reconciler.lookups == [decider.job]


def test_an_unappointed_caller_records_nothing(decider):
    decider.appoint(BUDGET_OWNER)
    assert decider.refused() == (403, "budget_owner_unappointed")
    assert decider.action()["reason_code"] == "budget_owner_unappointed"


def test_without_connected_evidence_nothing_is_recorded(decider):
    decider.world.owner.decision_evidence = None
    assert decider.refused() == (503, "source_gate_unavailable")
    assert decider.action()["reason_code"] == "source_gate_unavailable"


def _times_out(*_args: object) -> None:
    raise TimeoutError


@pytest.mark.parametrize(
    ("change", "refusal"),
    [
        pytest.param({"gate": None}, (503, "source_gate_unavailable"), id="no-gate"),
        pytest.param({"gate": ""}, (503, "source_gate_unavailable"), id="empty-gate"),
        pytest.param({"source_gate": _times_out}, (503, "source_gate_unavailable"), id="gate-lost"),
        pytest.param({"required": ()}, (422, "decision_reviews_unresolved"), id="other-reviews"),
        pytest.param({"reviews": lambda *_: None}, (503, "decision_reviews_unanswered"),
                     id="reviews-unknown"),
        pytest.param({"reviews": _times_out}, (503, "decision_reviews_unanswered"),
                     id="reviews-lost"),
    ],
)  # fmt: skip
def test_a_gate_or_review_that_does_not_resolve_records_nothing(decider, change, refusal):
    """No current source gate, reviews other than the required ones, or no answer: refused."""
    for name, value in change.items():
        setattr(decider.evidence, name, value)
    assert decider.refused() == refusal


@pytest.mark.parametrize(
    "cash",
    [
        pytest.param({"cash_minor_units": None, "cash_currency": None}, id="unset-cash"),
        pytest.param({"cash_currency": "EUR"}, id="unsupported-currency"),
    ],
)
def test_a_root_without_known_cash_is_never_decided(jobs_http, cash):
    """A decision states known cash in a supported currency; a root without it refuses."""
    decider = Decider(jobs_http, **cash)
    assert decider.refused() == (422, "cash_unset")
    assert decider.action()["reason_code"] == "cash_unset"


def test_a_decision_restates_every_limit_exactly_once(decider):
    """A missing, repeated or foreign-unit limit is not a restatement of the approved limits."""
    complete = decider.body()["limits"]
    assert decider.refused(limits=complete[1:]) == (422, "limits_incomplete")
    assert decider.refused(limits=[*complete, complete[0]]) == (422, "limits_incomplete")
    major = [*complete[:-1], complete[-1] | {"unit": "USD"}]
    assert decider.refused(limits=major) == (422, "cash_unit_differs")


def test_a_decision_runs_only_under_its_own_root(decider):
    decider.world.admit("job-elsewhere")
    assert decider.refused(root="ledger-job-elsewhere") == (409, "budget_root_differs")


def _before_the_lock(monkeypatch: Any, change: Any) -> None:
    """Run ``change`` after the command resolved the root and before its act holds it (declared
    fault-injection seam: ``budget_decisions.lock_root``)."""
    lock = budget_decisions.lock_root

    def locked(*args: Any):
        change()
        return lock(*args)

    monkeypatch.setattr(budget_decisions, "lock_root", locked)


def test_a_root_that_moved_before_the_act_is_not_decided(decider, monkeypatch):
    """The ledger changes after resolution: the head named is no longer current (409)."""

    def moved() -> None:
        with decider.world.admin() as conn:
            conn.execute(
                "UPDATE j1_contract.root_budget SET updated_at = clock_timestamp()"
                " WHERE ledger_id = %s",
                (decider.root,),
            )

    _before_the_lock(monkeypatch, moved)
    assert decider.refused() == (409, "budget_head_differs")


def test_current_control_is_checked_again_in_the_act(decider, monkeypatch):
    """Control lost after admission: the decision is refused and nothing is kept."""
    lock = budget_decisions.lock_root

    def denied(conn: Any, ledger_id: str, owners: Any, context: Any) -> Any:
        return lock(conn, ledger_id, owners, replace(context, control=CONTROL_UNAVAILABLE))

    monkeypatch.setattr(budget_decisions, "lock_root", denied)
    assert decider.refused() == (503, "control_unavailable")


def test_records_that_are_no_longer_current_are_not_cited(decider):
    """A superseded use evaluation of the root's documents refuses the decision (409)."""
    with decider.world.admin() as conn:
        conn.execute(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " SELECT storage_id || '-next', record_type, object_id, version_key, 1, tenant_id,"
            " scope_id, knowledge_sequence, body, body_sha256, validator_contract_sha256, now(),"
            " retention_disposition_ref FROM g2_contract.validated_record WHERE storage_id = %s",
            (decider.world.authority.policy_binding_id,),
        )
    assert decider.refused() == (409, "decision_policy_superseded")


def test_a_slow_gate_holds_the_root_only_for_its_bound(decider):
    """The evidence owner answers late: the root it was asked about is free again before it does
    (the server ended the idle act), so no claim waits for it, and its late answer records
    nothing."""
    freed = []

    def until_the_root_is_free() -> None:
        with decider.world.cluster.role_conn(decider.world.db.name, None) as watcher:
            watcher.autocommit = True
            end = time.monotonic() + 15
            while time.monotonic() < end and not freed:
                row = watcher.execute(
                    "SELECT 1 FROM j1_contract.root_budget WHERE ledger_id = %s"
                    " FOR UPDATE SKIP LOCKED",
                    (decider.root,),
                ).fetchone()
                freed.extend([] if row is None else [decider.root])
                time.sleep(0.05)

    decider.evidence.asked = until_the_root_is_free
    assert decider.refused() == (503, "source_gate_unavailable")
    assert freed == [decider.root]


def test_an_adoption_identity_already_used_is_not_overwritten(decider):
    """The limits' adoption reference names another document: no decision is recorded."""
    reference = decider.state()["document"]["approved_limits"]["adoption_ref"]
    with decider.world.admin() as conn:
        CoreContractRows(conn, integrated=True, seed=False).document(
            reference,
            "J1.WaitOutcome",
            {"work_id": "other"},
            tenant_id=decider.world.tenant_id,
            policy=decider.world.authority.policy_binding_id,
            retention=decider.world.authority.retention_disposition_id,
        )
    assert decider.refused() == (409, "decision_identity_used")


def test_no_decision_follows_one_the_caller_cannot_read(decider):
    """The latest decision is hidden by row security: its revision is still the one to name (an
    older one is stale, 412), and even that is refused 503 with nothing recorded or overwritten."""
    decider.record()
    approved = Limits.from_json(decider.state()["document"]["approved_limits"])
    hide_latest_decision(decider.world, decider.root, approved)
    assert decider.action()["reason_code"] == "decision_unreadable"
    assert decider.action()["prerequisite_refs"] == []
    for stale in ("none", "0"):
        assert decider.refused(expected_revision=stale) == (412, "budget_revision_differs")
    assert decider.refused(expected_revision="1") == (503, "decision_unreadable")
    adoption = decider.adoption()
    assert (adoption.reason, adoption.revision) == ("decision_invalid", 1)


def test_a_decision_the_gate_would_not_accept_is_not_kept(decider):
    """Only a later revision exists (the adoption reference was never recorded), so the next one
    would not adopt the root: it is refused and rolled back."""
    decider.world.adopt(decider.root, revision=1)
    assert decider.refused() == (409, "budget_unadopted")


def test_two_concurrent_decisions_record_exactly_one(decider):
    """Two commands name the same revision at once: the second waits for the root the first
    holds and is then stale (412); one revision is recorded."""
    http, world = decider.http, decider.world
    body, waiting = decider.body(), threading.Event()

    def until_the_other_waits() -> None:
        with world.cluster.role_conn(world.db.name, None) as watcher:
            watcher.autocommit = True
            end = time.monotonic() + 1.5
            while time.monotonic() < end and not waiting.is_set():
                row = watcher.execute(
                    "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()"
                    " AND wait_event_type = 'Lock'"
                ).fetchone()
                if row is not None and row[0]:
                    waiting.set()
                time.sleep(0.02)

    decider.evidence.asked = until_the_other_waits
    sent = {
        "context": context_body(http.tenant, decider.root),
        "input": body,
    }
    commands = []
    for number in (1, 2):
        moment = T0 + timedelta(seconds=number)
        http.mount.now = lambda moment=moment: moment
        admission = json.loads(http.precondition(RECORD).content)["admission_etag"]
        commands.append((f"key-race-{number}", admission))
    outcomes: list[tuple[int, str]] = []

    def run(key: str, if_match: str) -> None:
        try:
            submit(http.mount.commands(), http.context, RECORD, (), key, if_match,
                   json.dumps(sent).encode())  # fmt: skip
            outcomes.append((202, "recorded"))
        except CommandRefusal as refusal:
            outcomes.append((refusal.status, refusal.guard))

    threads = [threading.Thread(target=run, args=command) for command in commands]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    assert sorted(outcomes) == [(202, "recorded"), (412, "budget_revision_differs")]
    assert waiting.is_set()  # they really overlapped
    assert decider.recorded() == 2  # one row and its one document
    assert decider.adoption().revision == 0


def test_an_appointment_for_another_tenant_decides_nothing_here(decider):
    """The caller is appointed budget owner of another tenant only: its own tenant's root is not
    its to decide (403), and the read says so."""
    owners = frozenset({Appointment("other-tenant", decider.principal)})
    decider.world.owner.budget_owners = owners
    assert decider.refused() == (403, "budget_owner_unappointed")
    assert decider.action()["reason_code"] == "budget_owner_unappointed"


def test_an_appointed_owner_who_is_no_member_decides_nothing(decider):
    """An appointed caller whose membership in the root's tenant is revoked: 403, nothing
    recorded, and the read says so."""
    decider.world.member(decider.principal, state="revoked")
    assert decider.refused() == (403, "budget_owner_not_member")
    assert decider.action()["reason_code"] == "budget_owner_not_member"


def _faults(*_args: object) -> None:
    raise ValueError("fixture evidence fault")


@pytest.mark.parametrize("question", ["source_gate", "reviews"])
def test_a_faulty_evidence_seam_is_a_typed_refusal_that_releases_the_key(decider, question):
    """The source-gate owner's seam raises something other than a timeout: a typed 503 before
    anything is written, and the key is released (the same key is admitted again), never held
    as an unknown outcome (ADR-127 §5)."""
    setattr(decider.evidence, question, _faults)
    before = decider.recorded()
    body = decider.body()
    response, if_match, key = decider.http.command(RECORD, body, budget_root=decider.root)
    assert problem(response) == (503, "dependency_unavailable")
    again, _, _ = decider.http.command(
        RECORD, body, budget_root=decider.root, key=key, if_match=if_match
    )
    assert problem(again) == (503, "dependency_unavailable"), "released, not outcome_unknown"
    assert decider.recorded() == before
