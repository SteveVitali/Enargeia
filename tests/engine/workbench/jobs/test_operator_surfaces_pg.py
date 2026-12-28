"""The bulk owner and the inherited-duty register over the real job owner (ADR-212 §3, §5).

Integration: the mounted routes and the shared command protocol, the real ``JobsOwner`` over a
committed core-contract database with its current-control witness, and the jobs' original
budget roots. A bulk member is dispatched to the job owner's one installed handler (never a
second path) and its effect is the kernel's; the duty register shows each duty's work exactly as
the job owner resolves it now, so an origin's first detection survives a retry, a reassignment
and a repair, an unresolved effect never closes, active time stays apart from waiting, no cash is
claimed and a denied origin is withheld, never guessed.
"""

from __future__ import annotations

import json
from datetime import timedelta
from typing import Any

import pytest

from engine.control import CONTROL_UNAVAILABLE
from engine.security import AuthorityGrants
from engine.workbench.access import AccessOwner
from engine.workbench.bulk import BULK_PURPOSE, BulkOwner, membership_digest, selection_ref
from engine.workbench.bulk.owner import Member
from engine.workbench.capability_catalog import catalog
from engine.workbench.commands import Ref
from engine.workbench.routes import BULK_ROUTES
from tests.engine.workbench.jobs.support import JobsHttp, problem
from tests.engine.workbench.support import T0
from tests.support.jobs import REALM, build_world, install
from tests.support.operator_surfaces import PERMISSION_OF, PURPOSE_OF, RealOwnersProvider
from tests.support.work_items import FIRST_DETECTED, WorkRows, job_ref

pytestmark = pytest.mark.pg
CANCEL, RETRY, ASSIGN = "arch_c11_6", "arch_c11_7", "c201_ui16_7"
POSTS = {op: path for path, method, op in BULK_ROUTES if method == "POST"}
REGISTER = "/v1/engine/inherited-duties"
DUE = "2999-01-01T00:00:00Z"


class Surfaces:
    """The bulk and access owners mounted beside the real job owner of ``http``."""

    def __init__(self, http: JobsHttp) -> None:
        self.http, self.world, self.mount = http, http.world, http.mount
        self.bulk = BulkOwner(catalog(), self.mount.commands)
        self.access = AccessOwner(
            AuthorityGrants(
                PERMISSION_OF,
                purpose_of=PURPOSE_OF,
                membership_generation=self.mount.identity.membership_generation,
            ),
            self.mount.identity,
            catalog(),
            service=self.mount.commands,
            work=self.world.owner,
        )
        self.provider = RealOwnersProvider(http.grant, self.world.owner, [self.bulk])
        registry = self.access.install(self.bulk.install(install(self.world.owner)))
        self.mount.command_provider = self.provider
        self.mount.command_registry = registry
        self.mount.bulk, self.mount.access = self.bulk, self.access

    def send(self, operation_id: str, body: Any, identifier: str | None, root: str) -> Any:
        """One bulk command as a client sends it (precondition, key, If-Match)."""
        http = self.http
        http.keys += 1
        moment = T0 + timedelta(seconds=http.keys)
        self.mount.now = lambda: moment
        target = {
            "operation_id": operation_id,
            "path_parameters": [] if identifier is None else [{"name": "id", "value": identifier}],
            "realm": REALM,
            "tenant_id": http.tenant,
            "purpose": BULK_PURPOSE,
        }
        pre = http.session.precondition(target)
        assert pre.status_code == 200, pre.content
        context = {
            "reason": "Isolated bulk fixture over the real job owner; no live authority",
            "guard": {
                "expected_policy_epoch": "7",
                "expected_control_generation": 0,
                "scope": {
                    "tenant_id": http.tenant,
                    "realm": REALM,
                    "purpose": BULK_PURPOSE,
                    "source_refs": [],
                    "module_refs": [],
                },
                "budget_root_id": root,
                "authority_refs": [],
            },
            "evidence_refs": [],
        }
        path = POSTS[operation_id].replace("{id}", identifier or "")
        return http.session.post(
            path,
            {"context": context, "input": body},
            HTTP_IDEMPOTENCY_KEY=f"bulk-key-{http.keys}",
            HTTP_IF_MATCH=json.loads(pre.content)["admission_etag"],
        )

    def plan(self, job_ids: list[str], root: str) -> dict[str, Any]:
        """A frozen plan cancelling ``job_ids`` at their current job heads."""
        members = []
        for job_id in job_ids:
            state = self.http.job(job_id)["state"]
            ref = Ref(**state["ref"])
            control = {"target_ref": ref.wire(), "checkpoint_ref": None, "basis_refs": []}
            members.append(Member(CANCEL, ref, state["etag"], control))
        digest = membership_digest(tuple(members))
        body = {
            "items": [
                {
                    "operation_id": m.operation_id,
                    "target_ref": m.target_ref.wire(),
                    "expected_etag": m.expected_etag,
                    "input": dict(m.input),
                }
                for m in members
            ],
            "budget_root_id": root,
            "maximum_new_work": len(members),
            "selection_manifest_ref": selection_ref(digest).wire(),
            "membership_digest": digest,
        }
        response = self.send("e201_bulk_1", body, None, root)
        assert response.status_code == 202, response.content
        plan: dict[str, Any] = json.loads(response.content)["target_ref"]
        return plan

    def read(self, plan_id: str) -> dict[str, Any]:
        response = self.http.session.get(f"/v1/engine/bulk-plans/{plan_id}")
        assert response.status_code == 200, response.content
        body: dict[str, Any] = json.loads(response.content)
        return body

    def execute(self, plan_id: str, root: str) -> Any:
        head = self.read(plan_id)["state"]["ref"]
        control = {"target_ref": head, "checkpoint_ref": None, "basis_refs": []}
        return self.send("e201_bulk_2", control, plan_id, root)

    def duty(self, duty_id: str) -> tuple[dict[str, Any], list[str]]:
        response = self.http.session.get(f"{REGISTER}?filter_ref={duty_id}")
        assert response.status_code == 200, response.content
        page = json.loads(response.content)
        (row,) = page["items"]
        return row, page["omission_codes"]


@pytest.fixture
def surfaces(jobs_http: JobsHttp) -> Surfaces:
    return Surfaces(jobs_http)


def job_state(http: JobsHttp, job_id: str) -> str:
    state: str = http.job(job_id)["document"]["spec"]["state"]
    return state


# --- bulk over the real job owner ---------------------------------------------------------------


def test_a_bulk_cancel_runs_the_real_job_owner_on_the_original_root(surfaces):
    """Three cancels on one plan of root ``ledger-job-r``: the first cancels the whole
    cancellation scope through the kernel, the second finds its job's head moved by that effect
    (blocked, nothing repeated) and the third, a job of another root, is refused by its owner
    before any effect. A second execution repeats nothing."""
    http, world = surfaces.http, surfaces.world
    world.admit("job-r")
    world.admit("job-c", parent="job-r")
    world.admit("job-x")
    plan = surfaces.plan(["job-c", "job-r", "job-x"], "ledger-job-r")
    assert [job_state(http, j) for j in ("job-c", "job-r", "job-x")] == ["ready"] * 3
    response = surfaces.execute(plan["id"], "ledger-job-r")
    assert response.status_code == 202, response.content
    read = surfaces.read(plan["id"])
    results = read["document"]["results"]
    # The cancel's owner answers ``cancelled`` (the job's terminal state): for a cancel that is
    # its success, never "still running" (ADR-216 §R6, D-ADMIN02-9).
    assert [r["state"] for r in results] == ["succeeded", "blocked", "blocked"]
    assert results[0]["operation_id"] == f"{plan['id']}:0" and results[0]["problem"] is None
    assert (results[1]["problem"]["status"], results[1]["problem"]["code"]) == (
        412, "stale_version"
    )  # fmt: skip
    assert results[2]["problem"]["status"] in (409, 422)
    assert [job_state(http, j) for j in ("job-c", "job-r", "job-x")] == [
        "cancelled", "cancelled", "ready"
    ]  # fmt: skip
    history = http.json("arch_c11_3", "job-c")["items"]
    cancelled = [h for h in history if h["action"].startswith("cancellation scope cancelled")]
    assert len(cancelled) == 1
    assert read["state"]["lifecycle"] == "partial"
    remaining = [r["id"] for r in read["document"]["remaining_obligation_refs"]]
    assert remaining == ["job-r", "job-x"]
    again = surfaces.execute(plan["id"], "ledger-job-r")
    assert again.status_code == 202, again.content
    history = http.json("arch_c11_3", "job-c")["items"]
    assert len([h for h in history if h["action"].startswith("cancellation scope cancelled")]) == 1
    assert job_state(http, "job-x") == "ready"


def test_without_current_control_no_bulk_member_runs(surfaces):
    """The witness becomes unavailable after the plan froze: the plan's original root is
    unknown, so the execution is refused 503 before any member runs and no job changes."""
    http, world = surfaces.http, surfaces.world
    world.admit("job-w")
    plan = surfaces.plan(["job-w"], "ledger-job-w")
    available = world.owner.store._witness
    world.owner.store._witness = lambda conn, scope: CONTROL_UNAVAILABLE
    response = surfaces.execute(plan["id"], "ledger-job-w")
    assert problem(response) == (503, "dependency_unavailable")
    assert job_state(http, "job-w") == "ready"  # the kernel read answers without the witness
    world.owner.store._witness = available
    # Still the frozen preview: eligible and not run (``skipped`` with no problem, ADR-216 §R6).
    shown = surfaces.read(plan["id"])["document"]["results"]
    assert [(r["state"], r["problem"]) for r in shown] == [("skipped", None)]


def test_a_member_permission_withdrawn_before_execution_blocks_every_member(surfaces):
    """The plan froze under the cancel permission; it is withdrawn before execution: the first
    member is blocked (forbidden), the rest are skipped and the kernel changes nothing."""
    http, world = surfaces.http, surfaces.world
    world.admit("job-p")
    world.admit("job-q", parent="job-p")
    plan = surfaces.plan(["job-q", "job-p"], "ledger-job-p")
    surfaces.provider.removed = frozenset({catalog().operation(CANCEL).permission})
    assert surfaces.execute(plan["id"], "ledger-job-p").status_code == 202
    results = surfaces.read(plan["id"])["document"]["results"]
    assert [r["state"] for r in results] == ["blocked", "skipped"]
    assert results[0]["problem"]["code"] == "forbidden"
    assert [job_state(http, j) for j in ("job-p", "job-q")] == ["ready", "ready"]


# --- the inherited-duty register over the real work owner -------------------------------------


def assign(http: JobsHttp, work_id: str, root: str, owner: str, **changes: Any) -> Any:
    page = http.json("c201_ui16_5", query=f"filter_ref={work_id}")
    body = {
        "obligation_ref": page["items"][0]["evidence_refs"][0],
        "owner_id": owner,
        "next_due_at": DUE,
        "disposition": "assigned",
        "effect_receipt_refs": [],
        "remaining_children": [],
        **changes,
    }
    response, _, _ = http.command(ASSIGN, body, budget_root=root)
    assert response.status_code == 202, response.content
    return json.loads(response.content)


def test_the_register_keeps_the_first_detection_through_retry_reassignment_and_repair(surfaces):
    """One M04 item over a queued job: open, with its effect unresolved, its active interval
    apart from its wait and no cash claimed. After a retry of the job, two reassignments, a
    completion with the job's receipt and a reopening, its first detection is unchanged, and
    only the settled effect (never a dismissal) lets it close."""
    http, world = surfaces.http, surfaces.world
    rows = WorkRows(world)
    job, work_id, root = f"job-{world.uid}", f"work-{world.uid}", f"ledger-job-{world.uid}"
    world.admit(job)
    world.adopt(root)
    ref = job_ref(world, job)
    rows.item(work_id, job, manual_duty_id="M04")
    rows.entry(work_id, ref)
    wait = rows.wait(work_id)
    row, omissions = surfaces.duty("M04")
    (item,) = row["work_items"]
    assert item["work"]["first_detected_at"] == FIRST_DETECTED
    assert item["close_allowed"] is False and item["unresolved_required_effects"] == [ref]
    assert [e["active_seconds"] for e in item["work_entries"]] == [20]
    assert item["wait_outcome"]["wait_intervals"] == wait["wait_intervals"]
    assert item["cash_entries"] == [] and "cash_entries_unlinked:M04" in omissions
    assert row["required_handler_operation_ids"] == ["arch_c11_10"]
    retried, _, _ = http.command(RETRY, http.target(job), job, budget_root=root)
    assert retried.status_code == 202, retried.content
    (item,) = surfaces.duty("M04")[0]["work_items"]
    assert item["work"]["first_detected_at"] == FIRST_DETECTED and item["close_allowed"] is False
    world.worker.run_once()
    first, second = rows.principal(f"a-{world.uid}"), rows.principal(f"b-{world.uid}")
    assign(http, work_id, root, first)
    assign(http, work_id, root, second)
    (item,) = surfaces.duty("M04")[0]["work_items"]
    assert item["work"]["first_detected_at"] == FIRST_DETECTED
    assert item["close_allowed"] is True  # the job's effect settled at its owner
    refs = http.job(job)["document"]["effects"][0]["receipt_refs"]
    receipt = next(r for r in refs if r["id"].endswith("#outcome"))
    assign(http, work_id, root, second, disposition="completed_with_evidence",
           effect_receipt_refs=[receipt])  # fmt: skip
    assign(http, work_id, root, first)  # reopened for repair
    (item,) = surfaces.duty("M04")[0]["work_items"]
    assert item["work"]["status"] == "reopened"
    assert item["work"]["first_detected_at"] == FIRST_DETECTED


@pytest.mark.parametrize("unresolved", ["job_unknown", "notice_pending"])
def test_an_unresolved_effect_never_closes_its_duty_work(surfaces, unresolved):
    """A job whose attempt lost its outcome (held for reconciliation), or a pending notice
    effect (an outbox row), keeps the item open in the register: closing is the owner's."""
    world = surfaces.world
    rows = WorkRows(world)
    job, work_id = f"job-{world.uid}", f"work-{world.uid}"
    world.admit(job)
    world.adopt(f"ledger-{job}")
    if unresolved == "job_unknown":
        world.handler.script[job] = ["unknown"]
    world.worker.run_once()
    rows.item(work_id, job, manual_duty_id="M22")
    if unresolved == "notice_pending":
        rows.effect(work_id, rows.outbox(f"outbox-{world.uid}", state="pending"))
    (item,) = surfaces.duty("M22")[0]["work_items"]
    assert item["close_allowed"] is False and item["unresolved_required_effects"] != []


def test_a_denied_origin_is_withheld_and_said_so_never_guessed(surfaces, pg_cluster, jobs_db):
    """An M04 item whose trigger is another tenant's job is withheld whole: the duty stays,
    restricted, naming only that work was restricted; the other tenant's job never appears."""
    world = surfaces.world
    other = build_world(pg_cluster, jobs_db, tenant_id=f"t-o-{world.uid}")
    theirs = f"job-theirs-{world.uid}"
    other.admit(theirs)
    world.admit(f"job-m-{world.uid}")
    mine = job_ref(world, f"job-m-{world.uid}")
    trigger = job_ref(other, theirs)
    WorkRows(world).item(
        f"work-{world.uid}", "", trigger=trigger, effects=[mine], manual_duty_id="M04"
    )
    world.owner.store._visible = lambda grant: frozenset({world.scope_id, other.scope_id})
    row, omissions = surfaces.duty("M04")
    assert row["work_items"] == [] and row["availability"] == "restricted"
    assert "work_items_restricted:M04" in omissions and theirs not in json.dumps(row)


def test_every_duty_stays_listed_over_the_real_work_owner(surfaces):
    """With the real work owner connected and no work at all, all 28 duties are listed."""
    response = surfaces.http.session.get(f"{REGISTER}?limit=200")
    assert response.status_code == 200, response.content
    page = json.loads(response.content)
    assert [r["manual_duty_id"] for r in page["items"]] == [f"M{n:02d}" for n in range(1, 29)]
    assert all(r["work_items"] == [] for r in page["items"])
    assert {r["availability"] for r in page["items"]} <= {"available", "restricted"}
