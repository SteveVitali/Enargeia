"""Work assignment through the shared command protocol: one more observation, nothing settled.

An assignment appends the next immutable ``J1.WorkItem`` document and moves the row's head from
exactly the head the caller named, while the item's actual owners are held. Completion is granted
only from their fresh state and recorded receipts; otherwise the work waits at its original age.
"""

from __future__ import annotations

import json

import psycopg
import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.execution import Usage, claim
from engine.workbench.commands import CommandRefusal, Ref
from engine.workbench.jobs import work_assignment
from tests.engine.workbench.jobs.support import problem, refusal_of
from tests.support.database.contract_rows import CoreContractRows
from tests.support.jobs import build_world
from tests.support.work_items import FIRST_DETECTED, WorkRows, job_ref

pytestmark = pytest.mark.pg
ASSIGN = "c201_ui16_7"
READ = "c201_ui16_5"
DUE = "2999-01-01T00:00:00Z"


class Work:
    """One work item over a job of its own root, with an eligible owner (synthetic)."""

    def __init__(self, http, *, done: bool = True) -> None:
        self.http, self.world, self.rows = http, http.world, WorkRows(http.world)
        self.job, self.id = f"job-{self.world.uid}", f"work-{self.world.uid}"
        self.root = f"ledger-{self.job}"
        self.world.admit(self.job)
        if done:
            self.world.adopt(self.root)
            self.world.worker.run_once()
        self.rows.item(self.id, self.job)
        self.owner = self.rows.principal(f"owner-{self.world.uid}")

    def item(self):
        (found,) = self.http.json(READ, query=f"filter_ref={self.id}")["items"]
        return found

    def ref(self, work_id=None):
        page = self.http.json(READ, query=f"filter_ref={work_id or self.id}")
        return page["items"][0]["evidence_refs"][0]

    def receipt(self):
        """The job's recorded attempt outcome, as its effects read shows it."""
        refs = self.http.job(self.job)["document"]["effects"][0]["receipt_refs"]
        return next(ref for ref in refs if ref["id"].endswith("#outcome"))

    def body(self, **changes):
        return {
            "obligation_ref": self.ref(),
            "owner_id": self.owner,
            "next_due_at": DUE,
            "disposition": "assigned",
            "effect_receipt_refs": [],
            "remaining_children": [],
            **changes,
        }

    def send(self, **changes):
        response, _, _ = self.http.command(ASSIGN, self.body(**changes), budget_root=self.root)
        assert response.status_code == 202, response.content
        return json.loads(response.content)

    def refused(self, *, root=None, **changes):
        return refusal_of(self.http, ASSIGN, self.body(**changes), budget_root=root or self.root)

    def documents(self):
        return self.world.value(
            "SELECT count(*) FROM j1_contract.document WHERE record_type='J1.WorkItem'"
            " AND body->>'work_id'=%s",
            self.id,
        )


@pytest.fixture
def work(jobs_http):
    return Work(jobs_http)


@pytest.fixture
def open_work(jobs_http):
    return Work(jobs_http, done=False)


def test_an_assignment_appends_one_observation_and_touches_no_effect_owner(work):
    """The next observation names the owner and the next readout; the trigger, duty, action,
    effects and first detection are the original ones, the earlier document is untouched and
    every row of the job and its root is unchanged."""
    before, first = work.item(), work.ref()
    owners = (
        "SELECT (SELECT row_to_json(j)::text FROM j1_contract.job j WHERE job_id=%s),"
        " (SELECT row_to_json(b)::text FROM j1_contract.root_budget b WHERE ledger_id=%s),"
        " (SELECT row_to_json(w)::text FROM g2_contract.worker_lease w WHERE job_id=%s),"
        " (SELECT count(*) FROM j1_contract.document WHERE record_type LIKE 'G4.%%')"
    )
    held = work.world.value(owners, work.job, work.root, work.job)
    receipt = work.send()
    after = work.item()
    assert (receipt["state"], receipt["job_id"]) == ("succeeded", None)
    assert receipt["target_ref"] == receipt["result_refs"][0] == work.ref()
    assert receipt["audit_ref"]["kind"] == "J1.WorkItem"
    assert (work.ref()["version"], first["version"]) == ("1", "0")
    changed = {k for k in after["work"] if after["work"][k] != before["work"][k]}
    assert changed == {"owner_id", "owner_missing_reason", "status", "reason_code",
                       "next_readout_at", "observation_revision"}  # fmt: skip
    assert after["work"]["owner_id"] == work.owner
    assert (after["work"]["status"], after["work"]["reason_code"]) == ("triaged", "ASSIGNED")
    assert after["work"]["next_readout_at"] == DUE
    assert after["work"]["first_detected_at"] == FIRST_DETECTED
    assert work.documents() == 2
    assert work.world.value(owners, work.job, work.root, work.job) == held


@pytest.mark.parametrize(
    ("disposition", "status", "reason"),
    [
        pytest.param("waiting", "waiting", "WAITING", id="waiting"),
        pytest.param("escalated", "waiting", "ESCALATED", id="escalated"),
        pytest.param("failed", "reopened", "ATTEMPT_FAILED", id="failed"),
    ],
)
def test_no_other_disposition_claims_progress(open_work, disposition, status, reason):
    """A waiting, escalated or failed disposition never shows the work as started or done."""
    open_work.send(disposition=disposition)
    work = open_work.item()["work"]
    assert (work["status"], work["reason_code"]) == (status, reason)


def test_a_completion_with_every_receipt_resolves_the_work(work):
    """The job succeeded and its recorded outcome is named: the observation is resolved at its
    original age and the receipt says so."""
    receipt = work.send(disposition="completed_with_evidence", effect_receipt_refs=[work.receipt()])
    assert receipt["state"] == "succeeded"
    assert receipt["progress"]["completed"] == receipt["progress"]["total"] == 1
    assert work.receipt() in receipt["result_refs"]
    found = work.item()["work"]
    assert (found["status"], found["reason_code"]) == ("resolved", "EFFECTS_EVIDENCED")
    assert found["first_detected_at"] == FIRST_DETECTED


def test_an_unresolved_effect_keeps_the_work_waiting(open_work):
    """The operator says it is done, the job has not run: the work waits with its original age,
    the receipt is partial and names the job still owed."""
    receipt = open_work.send(disposition="completed_with_evidence")
    assert receipt["state"] == "partial"
    assert open_work.job in {r["id"] for r in receipt["result_refs"]}
    found = open_work.item()["work"]
    assert (found["status"], found["reason_code"]) == ("waiting", "EFFECT_UNRESOLVED")
    assert found["first_detected_at"] == FIRST_DETECTED
    assert open_work.http.job(open_work.job)["document"]["spec"]["state"] == "ready"


def _receipts(work, case):
    good = work.receipt()
    if case == "none":
        return []
    if case == "claim":
        return [{**good, "id": good["id"].replace("#outcome", "#claim")}]
    if case == "unknown":
        return [good, {**good, "id": "attempt:none#outcome"}]
    if case == "versioned":
        return [{**good, "version": "1", "digest": "0" * 64}]
    if case == "kind":
        return [{**good, "kind": "G4.JobSpec"}]
    other = f"job-other-{work.world.uid}"
    work.world.admit(other)
    work.world.adopt(f"ledger-{other}")
    if case == "other-failed":
        work.world.handler.script[other] = ["transient"]
    work.world.worker.run_once()
    refs = work.http.job(other)["document"]["effects"][0]["receipt_refs"]
    return [good, next(ref for ref in refs if ref["id"].endswith("#outcome"))]


@pytest.mark.parametrize("case", ["none", "claim", "unknown", "versioned", "kind", "other-job",
                                  "other-failed"])  # fmt: skip
def test_a_completion_without_its_exact_receipts_keeps_the_work_waiting(work, case):
    """No receipt, a claim, an unknown or re-versioned one, another kind, or another job's
    outcome (a success or a failure, beside the good one): the settled effect alone does not resolve
    the work."""
    receipt = work.send(
        disposition="completed_with_evidence", effect_receipt_refs=_receipts(work, case)
    )
    assert receipt["state"] == "partial"
    found = work.item()["work"]
    assert (found["status"], found["reason_code"]) == ("waiting", "RECEIPT_UNRESOLVED")


def _outcomes(work):
    """The recorded outcomes of the item's job, in attempt order, as its effects read shows them."""
    return work.http.job(work.job)["document"]["effects"][0]["receipt_refs"]


def _complete(work, *receipts):
    """The state and reason the work has after a completion naming exactly ``receipts``."""
    work.send(disposition="completed_with_evidence", effect_receipt_refs=list(receipts))
    found = work.item()["work"]
    return found["status"], found["reason_code"]


def test_only_the_attempt_that_succeeded_evidences_the_effect(open_work):
    """The first attempt failed with no effect and the second committed it: the failed outcome
    evidences nothing, alone or beside the good one; the committed one resolves the work."""
    work = open_work
    work.world.adopt(work.root)
    work.world.handler.script[work.job] = ["transient", "complete"]
    work.world.worker.run_once()
    with work.world.admin() as conn:
        conn.execute("UPDATE g2_contract.worker_lease SET next_attempt_at=NULL WHERE job_id=%s",
                     (work.job,))  # fmt: skip
    work.world.worker.run_once()
    failed, committed = _outcomes(work)
    assert _complete(work, failed) == ("waiting", "RECEIPT_UNRESOLVED")
    assert _complete(work, failed, committed) == ("waiting", "RECEIPT_UNRESOLVED")
    assert _complete(work, committed) == ("resolved", "EFFECTS_EVIDENCED")


@pytest.mark.parametrize("ended", ["unknown", "reclaimed"])
def test_a_reconciled_success_is_evidenced_by_the_attempt_it_settled(open_work, ended):
    """The attempt's effect was unknown (reported so, or its lease ran out) until the effect
    owner's lookup found it: that attempt's document is the success evidence, and an earlier
    attempt the lookup found absent is not."""
    work = open_work
    work.world.adopt(work.root)
    work.world.handler.script[work.job] = ["unknown"]
    for finding in ("absent", "completed"):
        if finding == "completed" and ended == "reclaimed":
            with work.world.admin() as conn:
                claim(conn, work.job, "lost", Usage.of(attempts=1, requests=1),
                      work.world.context(conn))  # fmt: skip
                conn.execute("UPDATE j1_contract.lease_scope SET lease_until = clock_timestamp()"
                             " WHERE current_job_id=%s", (work.job,))  # fmt: skip
        work.world.worker.run_once()
        work.world.reconciler.findings[work.job] = finding
        response, _, _ = work.http.command(
            "arch_c11_8", work.http.target(work.job), work.job, budget_root=work.root
        )
        assert response.status_code == 202, response.content
        with work.world.admin() as conn:
            conn.execute("UPDATE g2_contract.worker_lease SET next_attempt_at=NULL"
                         " WHERE job_id=%s", (work.job,))  # fmt: skip
    absent, completed = _outcomes(work)
    assert completed["id"].endswith("#reclaimed" if ended == "reclaimed" else "#outcome")
    assert _complete(work, absent) == ("waiting", "RECEIPT_UNRESOLVED")
    assert _complete(work, completed) == ("resolved", "EFFECTS_EVIDENCED")


@pytest.mark.parametrize("state", ["retry_wait", "succeeded"])
def test_optional_work_completes_only_with_its_effect_settled(open_work, state):
    """Work nobody requires is still not completed by an effect that did not happen: while its
    job waits to retry, naming its failed outcome keeps the work waiting, the receipt partial and
    the job named as owed; the succeeded job's outcome resolves it."""
    work, optional = open_work, f"optional-{open_work.world.uid}"
    work.world.adopt(work.root)
    work.world.handler.script[work.job] = ["transient" if state == "retry_wait" else "complete"]
    work.world.worker.run_once()
    work.rows.item(optional, work.job, manual_duty_id="M07", required=False)
    assert work.http.job(work.job)["document"]["spec"]["state"] == state
    body = work.body(obligation_ref=work.ref(optional), disposition="completed_with_evidence",
                     effect_receipt_refs=_outcomes(work))  # fmt: skip
    response, _, _ = work.http.command(ASSIGN, body, budget_root=work.root)
    receipt = json.loads(response.content)
    (item,) = work.http.json(READ, query=f"filter_ref={optional}")["items"]
    found = (receipt["state"], item["work"]["status"], item["work"]["reason_code"])
    if state == "succeeded":
        assert found == ("succeeded", "resolved", "EFFECTS_EVIDENCED")
        return
    assert found == ("partial", "waiting", "EFFECT_UNRESOLVED")
    assert work.job in {ref["id"] for ref in receipt["result_refs"]}
    assert receipt["progress"]["completed"] == 0


def test_an_inconsistent_item_is_refused_not_absent(work):
    """A row that disagrees with its observation cannot be assigned: unknown (503), not missing."""
    broken = f"broken-{work.world.uid}"
    work.rows.item(broken, work.job, manual_duty_id="M08", row={"action": "another action"})
    ref = {**work.ref(), "id": broken, "version": "0"}
    assert work.refused(obligation_ref=ref) == (503, "work_row_mismatch")


@pytest.mark.parametrize("case", ["unknown", "claim"])
def test_an_unresolvable_receipt_outside_a_completion_is_refused(work, case):
    """A disposition that completes nothing may not carry an unresolved receipt: an unknown
    document, or a claim (it records that an attempt began, not an outcome)."""
    assert work.refused(effect_receipt_refs=_receipts(work, case)) == (
        422,
        "effect_receipt_unresolved",
    )
    assert work.documents() == 1


def test_an_effect_of_another_kind_never_completes_here(work):
    """A settled outbox effect has no contracted receipt: the work keeps waiting."""
    work.rows.effect(work.id, work.rows.outbox(f"outbox-{work.world.uid}", state="done"))
    work.send(disposition="completed_with_evidence", effect_receipt_refs=[work.receipt()])
    assert work.item()["work"]["reason_code"] == "RECEIPT_UNRESOLVED"


def test_an_open_or_named_child_blocks_completion(work):
    """An unresolved child, or a child the operator names as remaining, keeps the parent open;
    with the child resolved the same evidence completes it."""
    child = f"child-{work.world.uid}"
    work.rows.item(child, work.job, manual_duty_id="M02", parent_ref=work.id)
    evidence = {"disposition": "completed_with_evidence", "effect_receipt_refs": [work.receipt()]}
    work.send(**evidence)
    assert work.item()["work"]["reason_code"] == "CHILD_UNRESOLVED"
    response, _, _ = work.http.command(
        ASSIGN, work.body(**evidence, obligation_ref=work.ref(child)), budget_root=work.root
    )
    assert response.status_code == 202, response.content
    work.send(**evidence, remaining_children=[work.ref(child)])
    assert work.item()["work"]["reason_code"] == "CHILD_UNRESOLVED"
    work.send(**evidence)
    assert work.item()["work"]["status"] == "resolved"


def test_a_named_child_is_this_works_child_at_its_current_head(work):
    """A child that does not exist or is another work's is 422; a stale child head is 409."""
    child = f"child-{work.world.uid}"
    work.rows.item(child, work.job, manual_duty_id="M02", parent_ref=work.id)
    work.rows.item(f"stranger-{work.world.uid}", work.job, manual_duty_id="M04")
    ref = work.ref(child)
    unresolved = (422, "remaining_child_unresolved")
    assert work.refused(remaining_children=[{**ref, "id": "none"}]) == unresolved
    stranger = work.ref(f"stranger-{work.world.uid}")
    assert work.refused(remaining_children=[stranger]) == unresolved
    assert work.refused(remaining_children=[{**ref, "version": "9"}]) == (
        409,
        "child_head_differs",
    )


def test_resolved_work_reopens_at_its_original_age(work):
    """After resolution a new disposition reopens the same item; a completion over a newly owed
    effect reopens it too; the first detection never changes."""
    evidence = {"disposition": "completed_with_evidence", "effect_receipt_refs": [work.receipt()]}
    work.send(**evidence)
    work.send(disposition="assigned")
    assert work.item()["work"]["status"] == "reopened"
    work.send(**evidence)
    assert work.item()["work"]["status"] == "resolved"
    work.rows.effect(work.id, work.rows.outbox(f"outbox-{work.world.uid}", state="pending"))
    assert work.send(**evidence)["state"] == "partial"
    found = work.item()["work"]
    assert (found["status"], found["reason_code"]) == ("reopened", "EFFECT_UNRESOLVED")
    assert found["first_detected_at"] == FIRST_DETECTED


def test_only_the_exact_current_head_is_assigned(work):
    """A stale revision, another digest or a reused head is 409; a missing item is 404."""
    ref = work.ref()
    for change in ({"version": "7"}, {"digest": "0" * 64}, {"kind": "J1.Other"}):
        assert work.refused(obligation_ref={**ref, **change}) == (409, "work_head_differs")
    assert work.refused(obligation_ref={**ref, "id": "work-none"}) == (404, "work_absent")
    work.send()
    assert work.refused(obligation_ref=ref) == (409, "work_head_differs")
    assert work.documents() == 2


def test_hidden_or_withheld_work_is_absent_and_an_unmapped_origin_is_unavailable(
    work, pg_cluster, jobs_db
):
    """Another tenant's item, and one naming another tenant's effect, are 404 like a missing one;
    an origin kind with no contracted handler is a typed 503."""
    other = build_world(pg_cluster, jobs_db, tenant_id=f"t-o-{work.world.uid}")
    other.admit("job-foreign" + work.world.uid)
    foreign = job_ref(other, "job-foreign" + work.world.uid)
    theirs = WorkRows(other).item("work-foreign" + work.world.uid, "", trigger=foreign)
    mixed = work.rows.item("work-mixed" + work.world.uid, work.job, effects=[foreign],
                           manual_duty_id="M02")  # fmt: skip
    outbox = work.rows.outbox(f"outbox-{work.world.uid}", state="done")
    record = work.rows.item("work-record" + work.world.uid, "", trigger=outbox)
    visible = frozenset({work.world.scope_id, other.scope_id})
    work.world.owner.store._visible = lambda grant: visible
    for body, answer in (
        (theirs, (404, "work_absent")),
        (mixed, (404, "work_absent")),
        (record, (503, "work_handler_unmapped")),
    ):
        ref = {**work.ref(), "id": body["work_id"], "version": "0"}
        assert work.refused(obligation_ref=ref) == answer


def _during_act(monkeypatch, step, change):
    """Run ``change`` once, just after ``work_assignment.<step>`` (declared fault-injection
    seam: another transaction between the act's holds)."""
    original = getattr(work_assignment, step)
    pending = [change]

    def stepped(*args, **kwargs):
        done = original(*args, **kwargs)
        if pending:
            pending.pop()()
        return done

    monkeypatch.setattr(work_assignment, step, stepped)


def test_two_assignments_of_one_head_append_one_observation(work, monkeypatch):
    """Another transaction moves the head after this one resolved it: the late assignment is
    refused 409 and appends nothing."""

    def rival():
        with work.world.admin() as conn:
            body = {**work.rows.body(work.id, job_ref(work.world, work.job)),
                    "observation_revision": 1}  # fmt: skip
            document = work.rows._document(conn, f"rival-{work.id}", "J1.WorkItem", body)
            conn.execute(
                "UPDATE j1_contract.work_item SET current_document_id=%s,"
                " observation_revision=1 WHERE work_item_id=%s",
                (document, work.id),
            )

    _during_act(monkeypatch, "_hold", rival)
    assert work.refused() == (409, "work_head_differs")
    assert work.documents() == 2  # the first observation and the rival's


def test_an_effect_registered_during_the_act_is_not_assumed_settled(work, monkeypatch):
    """An effect the act does not hold appears before the item is locked: refused 409."""
    outbox = work.rows.outbox(f"outbox-{work.world.uid}", state="done")
    _during_act(monkeypatch, "_hold", lambda: work.rows.effect(work.id, outbox))
    assert work.refused() == (409, "work_head_differs")


def test_the_effect_owners_and_the_owner_membership_are_held_until_the_commit(work, monkeypatch):
    """While the act decides, no other transaction can move the job, the outbox effect, the item
    or the named owner."""
    work.rows.effect(work.id, work.rows.outbox(f"outbox-{work.world.uid}", state="pending"))
    free = []

    def probe():
        for table, column, key in (
            ("j1_contract.job", "job_id", work.job),
            ("g2_contract.outbox", "outbox_id", f"outbox-{work.world.uid}"),
            ("j1_contract.work_item", "work_item_id", work.id),
            ("j1_contract.principal", "principal_id", work.owner),
        ):
            found = work.world.value(
                f"SELECT 1 FROM {table} WHERE {column}=%s FOR UPDATE SKIP LOCKED", key
            )
            if found is not None:
                free.append(table)

    _during_act(monkeypatch, "_observe", probe)
    work.send()
    assert free == []


@pytest.mark.parametrize("case", ["unknown", "pending", "not-a-member", "revoked"])
def test_the_owner_must_be_an_active_member_of_the_tenant(work, case):
    """An unknown principal, one not active, one without a membership here and one whose
    membership is revoked all get the one answer."""
    name = f"p-{case}-{work.world.uid}"
    if case == "pending":
        work.rows.principal(name, state="pending_verification")
    elif case == "not-a-member":
        work.rows.principal(name, member=False)
    elif case == "revoked":
        work.rows.principal(name)
        with work.world.admin() as conn:
            conn.execute(
                "UPDATE j1_contract.membership SET state='revoked' WHERE principal_id=%s", (name,)
            )
    assert work.refused(owner_id=name) == (422, "work_owner_ineligible")
    assert work.documents() == 1


def test_another_tenants_member_is_never_an_owner_here(work, pg_cluster, jobs_db):
    """An active member of another tenant gets the one answer; read by a superuser, so the
    statement's own tenant condition decides and not row security."""
    other = build_world(pg_cluster, jobs_db, tenant_id=f"t-m-{work.world.uid}")
    theirs = WorkRows(other).principal(f"theirs-{work.world.uid}")
    assert work.refused(owner_id=theirs) == (422, "work_owner_ineligible")
    conn = pg_cluster.connect(jobs_db.name)
    try:
        work_assignment._require_owner(conn, theirs, other.tenant_id)
        with pytest.raises(CommandRefusal, match="work_owner_ineligible"):
            work_assignment._require_owner(conn, theirs, work.world.tenant_id)
    finally:
        conn.close()


def test_a_past_due_time_another_root_and_lost_control_change_nothing(work):
    """The next due time is in the future by the database clock; the command runs under the
    trigger job's own original root; without current control it is refused 503."""
    assert work.refused(next_due_at="2026-06-01T00:00:00Z") == (422, "next_due_at_past")
    work.world.admit("job-root2" + work.world.uid)
    assert work.refused(root="ledger-job-root2" + work.world.uid) == (409, "budget_root_differs")
    assert work.documents() == 1


def test_control_lost_after_admission_changes_nothing(work, monkeypatch):
    """The witness stops answering between admission and the act: the kernel's check inside the
    act refuses 503."""
    resolve = work_assignment._resolve

    def lost(*args):
        work.world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE
        return resolve(*args)

    monkeypatch.setattr(work_assignment, "_resolve", lost)
    assert work.refused() == (503, "control_unavailable")
    assert work.documents() == 1


def test_superseded_use_policy_or_retention_is_not_reused(work):
    """The observation's own retention record has a later revision: the next observation may not
    cite the old one (409)."""
    with work.world.admin() as conn:
        conn.execute(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " SELECT storage_id || '-next', record_type, object_id, version_key, 1, tenant_id,"
            " scope_id, knowledge_sequence, body, body_sha256, validator_contract_sha256,"
            " validated_at, retention_disposition_ref FROM g2_contract.validated_record"
            " WHERE storage_id=%s",
            (work.world.authority.retention_disposition_id,),
        )
    assert work.refused() == (409, "work_policy_superseded")


@pytest.mark.parametrize("means", ["supersedes", "corrects", "closure", "head"])
def test_a_policy_superseded_by_another_record_is_not_reused(work, means):
    """The cited use evaluation or retention record is superseded without a revision of its own:
    by an edge from another record, a knowledge closure or another head of its object (409)."""
    authority = work.world.authority
    cited = authority.policy_binding_id
    if means == "head":  # a use evaluation's object has one version only
        cited = authority.retention_disposition_id
    successor = _another_record(work, cited)
    with work.world.admin() as conn:
        _supersede(conn, work.world.scope_id, cited, successor, means)
    assert work.refused() == (409, "work_policy_superseded")
    assert work.documents() == 1


def _another_record(work, cited):
    """A later record like ``cited`` under its own identity; its storage identifier."""
    successor = f"{cited}-successor"
    with work.world.admin() as conn:
        conn.execute(
            "INSERT INTO g2_contract.validated_record (storage_id, record_type, object_id,"
            " version_key, storage_revision, tenant_id, scope_id, knowledge_sequence, body,"
            " body_sha256, validator_contract_sha256, validated_at, retention_disposition_ref)"
            " SELECT %s, record_type, %s, version_key, 0, tenant_id, scope_id,"
            " knowledge_sequence, jsonb_build_object('id', %s::text), body_sha256,"
            " validator_contract_sha256, validated_at, retention_disposition_ref"
            " FROM g2_contract.validated_record WHERE storage_id=%s",
            (successor, successor, successor, cited),
        )
    return successor


def _supersede(conn, scope_id, cited, successor, means):
    if means in ("supersedes", "corrects"):
        conn.execute(
            "INSERT INTO g2_contract.record_edge VALUES (%s, %s, %s)", (successor, cited, means)
        )
    elif means == "closure":
        CoreContractRows(conn, integrated=True, seed=False).commit_point(scope_id, 2)
        conn.execute(
            "INSERT INTO g2_contract.knowledge_closure VALUES (%s, %s, 1, 2, %s)",
            (cited, scope_id, successor),
        )
    else:
        # A head of the cited record's own object that is another stored row of it.
        conn.execute(
            "INSERT INTO g2_contract.validated_record SELECT %s, record_type, object_id, 'later',"
            " 0, tenant_id, scope_id, knowledge_sequence, body, body_sha256,"
            " validator_contract_sha256, validated_at, retention_disposition_ref"
            " FROM g2_contract.validated_record WHERE storage_id=%s",
            (f"{cited}-head", cited),
        )
        conn.execute(
            "INSERT INTO g2_contract.semantic_head SELECT scope_id, record_type, object_id,"
            " version_key, storage_id FROM g2_contract.validated_record WHERE storage_id=%s",
            (f"{cited}-head",),
        )


def test_the_cited_records_cannot_be_superseded_before_the_commit(work, monkeypatch):
    """While the act decides, an edge superseding the record it cites waits for the commit."""
    cited = work.world.authority.policy_binding_id
    successor = _another_record(work, cited)
    held = []

    def supersede():
        conn = work.world.connect()
        try:
            conn.execute("SET lock_timeout = '300ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                _supersede(conn, work.world.scope_id, cited, successor, "supersedes")
            held.append(cited)
        finally:
            conn.rollback()
            conn.close()

    _during_act(monkeypatch, "_observe", supersede)
    work.send()
    assert held == [cited]


@pytest.mark.parametrize(
    ("effect_state", "later", "proved"),
    [
        pytest.param("committed", False, True, id="committed"),
        pytest.param("observed_complete", False, True, id="observed"),
        pytest.param("handoff_unknown", False, True, id="reconciled"),
        pytest.param("known_no_effect", False, False, id="no-effect"),
        pytest.param("committed", True, False, id="an-earlier-attempt"),
    ],
)
def test_the_evidence_of_a_succeeded_job_is_its_latest_successful_attempt(
    work, effect_state, later, proved
):
    """Stated over the recorded documents alone: the effect state decides, and any later attempt
    of the job (even one only claimed) takes the evidence away."""
    job = f"job-ev-{work.world.uid}"
    with work.world.admin() as conn:
        for ordinal, state in enumerate([effect_state, "not_started"][: 1 + later], start=1):
            body = {"job_id": job, "ordinal": ordinal, "effect_state": state}
            work.rows._document(conn, f"{job}:{ordinal}", "G4.Attempt", body)
    receipt = Ref("urn:enargeia:schema:G4:1.0.0", "G4.Attempt", f"{job}:1")
    with work.world.admin() as conn:
        found = work_assignment._evidenced(conn, work.world.tenant_id, (receipt,))
    assert found == ({job} if proved else set())


def test_a_malformed_disposition_is_refused_with_its_field_errors(work):
    """The closed decoder reports every field error (400), a zoneless due time among them."""
    body = work.body(next_due_at="2999-01-01T00:00:00", disposition="closed", extra=1)
    del body["owner_id"]
    response, _, _ = work.http.command(ASSIGN, body, budget_root=work.root)
    assert problem(response) == (400, "invalid_request")
    pointers = {e["pointer"] for e in json.loads(response.content)["field_errors"]}
    assert {"/input/next_due_at", "/input/disposition", "/input/extra", "/input/owner_id"} <= (
        pointers
    )


def test_a_replayed_key_returns_the_one_receipt_and_a_revoked_permission_is_refused(work):
    """The same key and body answer the original receipt without a second observation; without
    the assign permission the command is 403."""
    body = work.body()
    first, if_match, key = work.http.command(ASSIGN, body, budget_root=work.root)
    assert first.status_code == 202, first.content
    again, _, _ = work.http.command(ASSIGN, body, budget_root=work.root, key=key, if_match=if_match)
    assert json.loads(again.content)["operation_id"] == json.loads(first.content)["operation_id"]
    assert work.documents() == 2
    work.http.regrant(permissions=frozenset({"engine.commands.inspect", "engine.operations.read"}))
    assert problem(work.http.precondition(ASSIGN))[0] == 403


def test_a_changed_owner_drops_the_earlier_delegation(jobs_http):
    """A delegation belongs to the owner it was made under: assigning another owner drops it,
    the same owner keeps it."""
    work = Work(jobs_http, done=False)
    second = work.rows.principal(f"second-{work.world.uid}")
    delegated = f"work-del-{work.world.uid}"
    work.rows.item(delegated, work.job, manual_duty_id="M05", owner_id=work.owner,
                   owner_missing_reason=None, delegation_ref="delegation-1")  # fmt: skip
    for owner, kept in ((work.owner, "delegation-1"), (second, None)):
        response, _, _ = jobs_http.command(
            ASSIGN, work.body(obligation_ref=work.ref(delegated), owner_id=owner),
            budget_root=work.root,
        )  # fmt: skip
        assert response.status_code == 202, response.content
        page = jobs_http.json(READ, query=f"filter_ref={delegated}")
        assert page["items"][0]["work"]["delegation_ref"] == kept
