"""Another tenant's jobs, roots, work and origins through every route family: reads and commands.

Both tenants' control scopes are made visible to the caller's grant and the owner reads as a
superuser, so neither the scope filter nor the documents' row security separates them: only each
statement's own tenant condition does. Every read and command
answers another tenant's identifier exactly as a missing one, and no list, page, filter or
omission says it exists. The second tenant's rows are unchanged afterwards.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from engine.workbench.commands import PathParameter, Ref
from tests.engine.workbench.jobs.support import problem, refusal_of
from tests.support.jobs import (
    FixtureEvidence,
    FixtureOrigins,
    build_world,
    install,
    origin_record,
)
from tests.support.work_items import WorkRows, job_ref

pytestmark = pytest.mark.pg
OTHER_TENANT = "t-second"
POLICY = Ref("urn:test", "AllocationPolicy", "policy", "1", "a" * 64)


class Tenants:
    """The caller's own rows and the same kinds of rows of a second tenant."""

    def __init__(self, http, cluster, db) -> None:
        self.http, self.own = http, http.world
        self.other = build_world(cluster, db, tenant_id=OTHER_TENANT)
        uid = self.own.uid
        for world, name in ((self.own, f"own-{uid}"), (self.other, f"foreign-{uid}")):
            world.admit(name)
            world.adopt(f"ledger-{name}")
            world.worker.run_once()
            world.admit(f"{name}-held")
            world.adopt(f"ledger-{name}-held")
            world.handler.script[f"{name}-held"] = ["unknown"]
            world.worker.run_once()
            rows = WorkRows(world)
            rows.item(f"work-{name}", name)
            rows.entry(
                f"work-{name}",
                job_ref(world, name),
                root=f"ledger-{name}",
                budget_ref=f"ledger-{name}",
            )
        owner = self.own.owner
        both = frozenset({self.own.scope_id, self.other.scope_id})
        owner.store._visible = lambda grant: both
        owner.store._connect = lambda: cluster.connect(db.name)
        owner.allocation_policy = POLICY
        owner.budget_owners = self.own.appointed(http.context.principal_id)
        owner.decision_evidence = FixtureEvidence()
        owner.origin_source = FixtureOrigins(
            (
                origin_record(self.own.scope_id, self.own.tenant_id, f"own-{uid}"),
                origin_record(self.other.scope_id, OTHER_TENANT, f"foreign-{uid}"),
            )
        )
        http.mount.command_registry = install(owner)
        self.name, self.missing = f"foreign-{uid}", f"missing-{uid}"
        self.before = self.rows()

    def rows(self):
        """Every stored row of the second tenant's jobs, roots and work."""
        return self.other.value(
            "SELECT (SELECT string_agg(row_to_json(j)::text, ',' ORDER BY job_id)"
            "  FROM j1_contract.job j WHERE tenant_id=%s),"
            " (SELECT string_agg(row_to_json(b)::text, ',' ORDER BY ledger_id)"
            "  FROM j1_contract.root_budget b WHERE ledger_id LIKE 'ledger-foreign%%'),"
            " (SELECT string_agg(row_to_json(w)::text, ',' ORDER BY work_item_id)"
            "  FROM j1_contract.work_item w WHERE work_item_id LIKE 'work-foreign%%'),"
            " (SELECT count(*) FROM j1_contract.document WHERE tenant_id=%s)",
            OTHER_TENANT,
            OTHER_TENANT,
        )


@pytest.fixture
def tenants(jobs_http, pg_cluster, jobs_db):
    return Tenants(jobs_http, pg_cluster, jobs_db)


def same_answer(first, second, names):
    """The two responses differ in nothing but their request identity (and the requested
    identifier itself is never repeated)."""
    bodies = [json.loads(r.content) for r in (first, second)]
    assert first.status_code == second.status_code
    for body in bodies:
        body.pop("request_id", None)
        assert not any(name in json.dumps(body) for name in names)
    assert bodies[0] == bodies[1]


ITEM_READS = {
    "arch_c11_2": "",
    "arch_c11_3": "",
    "arch_c11_9": "",
    "arch_c11_10": "",
    "arch_c12_2": "ledger-",
    "arch_c12_3": "ledger-",
    "arch_c12_4": "ledger-",
    "c201_ui16_2": "ledger-",
    "c201_ui16_3": "ledger-",
    "c201_ui10_1": "",
}
LIST_READS = {
    "arch_c11_1": "ledger-",
    "arch_c12_1": "ledger-",
    "c201_ui16_1": "ledger-",
    "c201_ui16_4": "ledger-",
    "c201_ui16_5": "work-",
    "c201_ui10_2": "",
}


def test_every_item_read_answers_another_tenants_identifier_as_a_missing_one(tenants):
    """Each item read serves the caller's own resource and answers 404 for the other two."""
    names = (tenants.name, tenants.missing)
    for op, prefix in ITEM_READS.items():
        own = f"{prefix}own-{tenants.own.uid}"
        assert tenants.http.get(op, own).status_code == 200, op
        foreign, missing = (tenants.http.get(op, prefix + name) for name in names)
        assert problem(foreign) == (404, "absent"), op
        same_answer(foreign, missing, names)


def test_no_list_shows_filters_or_counts_another_tenants_rows(tenants):
    """The caller's own rows only, on whole and filtered pages: naming another tenant's
    identifier selects nothing, as naming a missing one does, and adds no omission."""
    for op, prefix in LIST_READS.items():
        page = tenants.http.json(op)
        assert page["items"], op
        assert "foreign" not in json.dumps(page) and "restricted" not in json.dumps(page), op
        assert page["next_cursor"] is None
        found, none = (
            tenants.http.get(op, "", f"filter_ref={prefix}{name}")
            for name in (tenants.name, tenants.missing)
        )
        assert json.loads(found.content)["items"] == [], op
        same_answer(found, none, (tenants.name, tenants.missing))


def test_every_command_answers_another_tenants_target_as_a_missing_one(tenants):
    """Job commands stop at their precondition, budget, work and origin commands at their
    resolution: 404 both times, and the second tenant's rows are untouched."""
    http, names = tenants.http, (tenants.name, tenants.missing)
    for op in ("arch_c11_4", "arch_c11_5", "arch_c11_6", "arch_c11_7", "arch_c11_8"):
        foreign, missing = (http.precondition(op, name) for name in (f"{n}-held" for n in names))
        assert problem(foreign) == (404, "absent"), op
        same_answer(foreign, missing, names)
        bound = (PathParameter("id", f"{tenants.name}-held"),)
        assert tenants.own.owner.target_head(op, bound, http.grant) is None
    root = f"ledger-own-{tenants.own.uid}"
    state = http.json("arch_c12_2", root)["state"]["ref"]
    for name in names:
        decision = {
            "root_ref": {**state, "id": f"ledger-{name}"},
            "expected_revision": "0",
            "limits": [
                {"dimension": "attempts", "new_limit": 5, "unit": "attempt", "currency": None}
            ],
            "expires_at": "2027-01-01T00:00:00Z",
            "review_refs": [],
            "preserve_spent_and_reserved": True,
        }
        for op in ("arch_c12_5", "c201_ui16_6"):
            refused = refusal_of(http, op, decision, budget_root=root)
            assert refused == (404, "budget_root_absent"), (op, name)
        assignment = {
            "obligation_ref": {**tenants_work_ref(tenants), "id": f"work-{name}"},
            "owner_id": http.context.principal_id,
            "next_due_at": "2999-01-01T00:00:00Z",
            "disposition": "assigned",
            "effect_receipt_refs": [],
            "remaining_children": [],
        }
        assert refusal_of(http, "c201_ui16_7", assignment, budget_root=root) == (
            404,
            "work_absent",
        )
        origin = replace(tenants.own.owner.origin_source.records[1].origin_ref, id=name)
        circuit = {"target_ref": origin.wire(), "checkpoint_ref": None, "basis_refs": []}
        assert refusal_of(http, "c201_ui10_4", circuit, budget_root=root) == (
            404,
            "origin_absent",
        )
    assert tenants.rows() == tenants.before


def tenants_work_ref(tenants):
    """The exact head of the second tenant's work item (known to the test only)."""
    revision, digest = tenants.other.value(
        "SELECT w.observation_revision, d.body_sha256 FROM j1_contract.work_item w"
        " JOIN j1_contract.document d ON d.document_id=w.current_document_id"
        " WHERE w.work_item_id=%s",
        f"work-{tenants.name}",
    )
    return Ref("urn:enargeia:schema:J1:1.0.0", "J1.WorkItem", f"work-{tenants.name}",
               str(revision), digest).wire()  # fmt: skip


def test_another_tenants_root_never_admits_a_command(tenants):
    """A command naming another tenant's root as its budget root is refused exactly as with a
    missing one, before its owner runs; the owner's own answer is ``absent``."""
    own = f"own-{tenants.own.uid}"
    target = tenants.http.target(own)
    answers = [
        refusal_of(tenants.http, "arch_c11_6", target, own, budget_root=f"ledger-{name}")
        for name in (tenants.name, tenants.missing)
    ]
    assert answers[0] == answers[1] and answers[0][0] == 422
    assert tenants.own.owner.budget_root(tenants.http.grant, f"ledger-{tenants.name}") == "absent"
    assert tenants.rows() == tenants.before
