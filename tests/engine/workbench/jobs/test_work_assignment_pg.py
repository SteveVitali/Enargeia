"""Work assignment through the shared command protocol: one more observation, nothing settled.

An assignment appends the next immutable ``J1.WorkItem`` document and moves the row's head from
exactly the head the caller named, while the item's actual owners are held. Completion is granted
only from their fresh state and recorded receipts; otherwise the work waits at its original age.
"""

from __future__ import annotations

import json

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.workbench.commands import CommandRefusal
from engine.workbench.jobs import work_assignment
from tests.engine.workbench.jobs.support import problem, refusal_of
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
    work.world.worker.run_once()
    refs = work.http.job(other)["document"]["effects"][0]["receipt_refs"]
    return [good, next(ref for ref in refs if ref["id"].endswith("#outcome"))]


@pytest.mark.parametrize("case", ["none", "claim", "unknown", "versioned", "kind", "other-job"])
def test_a_completion_without_its_exact_receipts_keeps_the_work_waiting(work, case):
    """No receipt, a claim, an unknown or re-versioned one, another kind, or another job's
    outcome: the settled effect alone does not resolve the work."""
    receipt = work.send(
        disposition="completed_with_evidence", effect_receipt_refs=_receipts(work, case)
    )
    assert receipt["state"] == "partial"
    found = work.item()["work"]
    assert (found["status"], found["reason_code"]) == ("waiting", "RECEIPT_UNRESOLVED")


def test_an_unresolvable_receipt_outside_a_completion_is_refused(work):
    """A disposition that completes nothing may not carry an unresolved receipt."""
    assert work.refused(effect_receipt_refs=_receipts(work, "unknown")) == (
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
