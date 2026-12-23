"""The work-items read: each J1 work item with its actual origin, effects, entries and outcome.

The rows carry no row security of their own, so the tenant and scope filter is the read's; an
origin is resolved at its owner on every read; what is unknown, unrecorded or unmapped is said so
and never filled in; a row that disagrees with its documents is withheld and never shown.
"""

from __future__ import annotations

import pytest

from engine.codec import load_pinned_views
from engine.execution import canonical_digest
from engine.workbench.jobs import work_items
from tests.engine.workbench.jobs.support import problem
from tests.support.jobs import build_world
from tests.support.paths import REPO_ROOT
from tests.support.work_items import FIRST_DETECTED, WorkRows, job_ref

pytestmark = pytest.mark.pg
READ = "c201_ui16_5"
J1_CONTRACT = "docs/research/J1_artifacts/P01_contract.json"
# The original file SHA-256 the packet's J1 selections pin.
J1_CONTRACT_SHA256 = "993c4d2320c1e159b8bff56ff52fcb05cfad5f7af06f0d11da0780702e44a0c5"


def _j1(name):
    data = (REPO_ROOT / J1_CONTRACT).read_bytes()
    plain = load_pinned_views(data, J1_CONTRACT_SHA256, J1_CONTRACT).plain
    return plain["design_schema"]["$defs"][name]


def test_the_closed_body_shapes_are_the_pinned_contracts():
    """The members and enums the decoder accepts are exactly the J1 definitions'."""
    for name, members in (
        ("WorkItem", work_items._WORK_ITEM),
        ("WorkEntry", work_items._WORK_ENTRY),
        ("WaitOutcome", work_items._WAIT_OUTCOME),
    ):
        assert sorted(members) == sorted(_j1(name)["required"]) == sorted(_j1(name)["properties"])
    assert list(work_items.STATUSES) == _j1("WorkItem")["properties"]["status"]["enum"]
    assert list(work_items.PHASES) == _j1("WorkEntry")["properties"]["phase"]["enum"]
    wait = _j1("WaitOutcome")["properties"]
    assert list(work_items.OUTCOMES) == wait["outcome"]["enum"]
    assert list(work_items.USEFULNESS) == wait["usefulness"]["enum"]


def test_no_work_item_is_an_empty_frame(jobs_http):
    """No row in the caller's tenant and scopes: an empty page, complete only in its frame."""
    page = jobs_http.json(READ)
    assert page["items"] == [] and page["completeness"] == "complete_in_frame"
    assert page["omission_codes"] == [] and page["next_cursor"] is None


def test_a_work_item_shows_its_observation_origin_effects_entries_and_wait(jobs_http):
    """The contract's journey example (E11) over an unfinished job: the exact observation, the
    origin available, the effect unresolved, the active entry separate from the wait, no cash
    claimed, and closing not allowed."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-A")
    ref = job_ref(world, "job-A")
    work = rows.item("owed-native-check", "job-A", status="waiting")
    entry = rows.entry("owed-native-check", ref, allocation=[
        {"view": "product", "target": "engine", "weight": 0.5}])  # fmt: skip
    document_id = entry.pop("document_id")
    wait = rows.wait("owed-native-check")
    page = jobs_http.json(READ)
    (item,) = page["items"]
    checked = item.pop("origin_checked_at")
    assert checked.endswith("Z")
    assert item == {
        "work": work,
        "origin_current_state": "available",
        "current_effect_refs": [ref],
        "handler_operation_id": "arch_c11_10",
        "work_entries": [entry],
        "wait_outcome": wait,
        "cash_entries": [],
        "evidence_refs": [
            {
                "schema_uri": "urn:enargeia:schema:J1:1.0.0",
                "kind": "J1.WorkItem",
                "id": "owed-native-check",
                "version": "0",
                "digest": canonical_digest(work),
            },
            {"schema_uri": "urn:enargeia:schema:J1:1.0.0", "kind": "J1.WorkEntry",
             "id": document_id},
            {"schema_uri": "urn:enargeia:schema:J1:1.0.0", "kind": "J1.WaitOutcome",
             "id": "wait:owed-native-check:1"},
        ],
        "close_allowed": False,
        "unresolved_required_effects": [ref],
    }  # fmt: skip
    assert page["completeness"] == "partial"
    assert page["omission_codes"] == ["cash_entries_unlinked"]


def test_an_unrecorded_wait_and_unknown_active_time_stay_unknown(jobs_http):
    """No wait outcome is recorded: the outcome is unknown at the first detection and the page
    says so; unknown active time stays null and the waiting time is never shown as active."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-u")
    rows.item("work-u", "job-u")
    rows.entry("work-u", job_ref(world, "job-u"), row_active=None, active_seconds=None,
               missing_reason="not recorded")  # fmt: skip
    page = jobs_http.json(READ)
    (item,) = page["items"]
    assert item["work_entries"][0]["active_seconds"] is None
    outcome = item["wait_outcome"]
    assert (outcome["outcome"], outcome["usefulness"]) == ("unknown", "unknown")
    assert outcome["first_detection"] == FIRST_DETECTED and outcome["wait_intervals"] == []
    assert outcome["acknowledged_at"] is None and outcome["closed_at"] is None
    assert page["omission_codes"] == ["cash_entries_unlinked", "wait_outcome_unrecorded"]


def test_the_latest_written_wait_outcome_is_shown(jobs_http):
    """Wait outcomes are immutable observations: the latest written one is current."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-w2")
    rows.item("work-w2", "job-w2")
    rows.wait("work-w2", 2, outcome="open")
    rows.wait("work-w2", 1, outcome="failed")
    (item,) = jobs_http.json(READ)["items"]
    assert item["wait_outcome"]["outcome"] == "failed"


def test_the_origin_and_effects_are_resolved_again_on_every_read(jobs_http):
    """The same item, unchanged: while its job runs its effect is unresolved; once the job's own
    owner settles it, closing is allowed. A cancelled job waives nothing."""
    world = jobs_http.world
    rows = WorkRows(world)
    for job in ("job-s", "job-x"):
        world.admit(job)
        world.adopt(f"ledger-{job}")
        rows.item(f"work-{job}", job)
    world.handler.script["job-x"] = ["throttled"]
    before = {i["work"]["work_id"]: i for i in jobs_http.json(READ)["items"]}
    assert not any(i["close_allowed"] for i in before.values())
    world.worker.run_once()
    response, _, _ = jobs_http.command(
        "arch_c11_6", jobs_http.target("job-x"), "job-x", budget_root="ledger-job-x"
    )
    assert response.status_code == 202, response.content
    after = {i["work"]["work_id"]: i for i in jobs_http.json(READ)["items"]}
    assert after["work-job-s"]["close_allowed"] is True
    assert after["work-job-s"]["unresolved_required_effects"] == []
    assert after["work-job-s"]["work"] == before["work-job-s"]["work"]
    assert after["work-job-x"]["close_allowed"] is False
    assert after["work-job-x"]["unresolved_required_effects"] == [job_ref(world, "job-x")]


def test_an_unavailable_control_scope_makes_the_origin_unknown(jobs_http):
    """Under an installed barrier the origin's state is unknown and nothing is settled."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-b")
    world.adopt("ledger-job-b")
    world.worker.run_once()
    rows.item("work-b", "job-b")
    with world.admin() as conn:
        conn.execute(
            "UPDATE g2_contract.control_scope SET barrier_installed=true WHERE scope_id=%s",
            (world.scope_id,),
        )
    (item,) = jobs_http.json(READ)["items"]
    assert item["origin_current_state"] == "unknown" and item["close_allowed"] is False
    assert item["unresolved_required_effects"] == [job_ref(world, "job-b")]


@pytest.mark.parametrize(
    ("state", "settled"),
    [
        pytest.param("done", True, id="done"),
        pytest.param("cancelled", False, id="cancelled"),
        pytest.param("dead_letter", False, id="dead-letter"),
        pytest.param("unknown", False, id="unknown"),
    ],
)
def test_an_outbox_effect_settles_only_when_its_own_row_is_done(jobs_http, state, settled):
    """A current effect beyond the observation's own is resolved at its outbox row."""
    world = jobs_http.world
    rows = WorkRows(world)
    job = f"job-o{world.uid}"
    world.admit(job)
    world.adopt(f"ledger-{job}")
    world.worker.run_once()
    rows.item(f"work-o{world.uid}", job)
    outbox = rows.outbox(f"outbox-{world.uid}", state=state)
    rows.effect(f"work-o{world.uid}", outbox)
    (item,) = jobs_http.json(READ)["items"]
    assert len(item["current_effect_refs"]) == 2 and outbox in item["current_effect_refs"]
    assert item["close_allowed"] is settled
    assert item["unresolved_required_effects"] == ([] if settled else [outbox])


def test_required_work_without_an_effect_and_work_with_an_open_child_stay_open(jobs_http):
    """Nothing evidences required work with no recorded effect; an unresolved child keeps its
    parent open though the parent's own effects are settled."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-p")
    world.adopt("ledger-job-p")
    world.worker.run_once()
    rows.item("work-none", "job-p", effects=[], manual_duty_id="M02")
    rows.item("work-parent", "job-p")
    rows.item("work-child", "job-p", manual_duty_id="M03", parent_ref="work-parent")
    found = {i["work"]["work_id"]: i["close_allowed"] for i in jobs_http.json(READ)["items"]}
    assert found == {"work-none": False, "work-parent": False, "work-child": True}


def test_another_tenants_or_a_hidden_scopes_work_is_never_shown(jobs_http, pg_cluster, jobs_db):
    """Work of another tenant is outside the frame even when its scope is visible; the caller's
    work in a hidden scope is outside it too."""
    world = jobs_http.world
    other = build_world(pg_cluster, jobs_db, tenant_id=f"t-other-{world.uid}")
    other.admit("job-theirs")
    WorkRows(other).item("work-theirs", "job-theirs")
    world.admit("job-mine")
    WorkRows(world).item("work-mine", "job-mine")
    world.owner.store._visible = lambda grant: frozenset({world.scope_id, other.scope_id})
    page = jobs_http.json(READ)
    assert [i["work"]["work_id"] for i in page["items"]] == ["work-mine"]
    assert "theirs" not in str(page) and "work_items_restricted" not in page["omission_codes"]
    both = frozenset({world.scope_id, other.scope_id})
    conn = world.cluster.connect(world.db.name)  # a superuser: row security decides nothing
    try:
        heads = work_items.list_heads(conn, world.tenant_id, both, limit=9)
        assert [head.work_id for head in heads] == ["work-mine"]
        assert work_items.list_ids(conn, world.tenant_id, both) == ["work-mine"]
    finally:
        conn.close()
    world.owner.store._visible = lambda grant: frozenset({other.scope_id})
    hidden = jobs_http.json(READ)
    assert (hidden["items"], hidden["omission_codes"]) == ([], [])


@pytest.mark.parametrize("place", ["trigger", "effect", "activity"])
def test_work_naming_another_tenants_origin_is_withheld_and_said_so(
    jobs_http, pg_cluster, jobs_db, place
):
    """An item of the caller whose trigger, effect or activity origin is another tenant's job is
    withheld whole; the page says only that work was restricted."""
    world = jobs_http.world
    other = build_world(pg_cluster, jobs_db, tenant_id=f"t-o-{world.uid}")
    theirs = f"job-theirs-{world.uid}"
    other.admit(theirs)
    world.admit(f"job-m-{world.uid}")
    rows = WorkRows(world)
    foreign, mine = job_ref(other, theirs), job_ref(world, f"job-m-{world.uid}")
    work = f"work-{world.uid}"
    if place == "trigger":
        rows.item(work, "", trigger=foreign, effects=[mine])
    elif place == "effect":
        rows.item(work, "", trigger=mine, effects=[foreign])
    else:
        rows.item(work, "", trigger=mine)
        rows.entry(work, foreign)
    world.owner.store._visible = lambda grant: frozenset({world.scope_id, other.scope_id})
    page = jobs_http.json(READ)
    assert page["items"] == [] and page["omission_codes"] == ["work_items_restricted"]
    assert page["completeness"] == "partial" and theirs not in str(page)


def test_work_triggered_by_a_hidden_scope_is_withheld(jobs_http, pg_cluster, jobs_db):
    """The observation's scope is visible but an effect's scope is not: the item is withheld."""
    world = jobs_http.world
    hidden = build_world(pg_cluster, jobs_db, tenant_id=world.tenant_id)
    hidden.admit(f"job-hid-{world.uid}")
    world.admit(f"job-vis-{world.uid}")
    WorkRows(world).item("work-hid", "", trigger=job_ref(world, f"job-vis-{world.uid}"),
                         effects=[job_ref(hidden, f"job-hid-{world.uid}")])  # fmt: skip
    page = jobs_http.json(READ)
    assert page["items"] == [] and page["omission_codes"] == ["work_items_restricted"]


def test_work_of_an_origin_kind_without_a_contracted_handler_is_withheld(jobs_http):
    """Only a job origin has a contracted handler operation: none is guessed for another kind."""
    world = jobs_http.world
    rows = WorkRows(world)
    rows.item("work-record", "", trigger=rows.outbox(f"ob-{world.uid}", state="done"))
    page = jobs_http.json(READ)
    assert page["items"] == [] and page["omission_codes"] == ["work_handler_unmapped"]


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"row": {"manual_duty_id": "M99"}}, id="duty"),
        pytest.param({"row": {"action": "another action"}}, id="action"),
        pytest.param({"row": {"owner_missing_reason": "other"}}, id="owner"),
        pytest.param({"trigger_ref": "other-job"}, id="trigger"),
        pytest.param({"effect_refs": "unregistered"}, id="effects"),
        pytest.param({"surprise": True}, id="extra-member"),
        pytest.param({"status": "done"}, id="unknown-status"),
        pytest.param({"digest": "0" * 64}, id="digest"),
    ],
)
def test_a_row_that_disagrees_with_its_documents_is_never_shown(jobs_http, changes):
    """Each disagreement between the row, its registered origins and its observation withholds
    that item whole: the page says only that one was inconsistent and still shows the others."""
    world = jobs_http.world
    rows = WorkRows(world)
    job, spare = f"job-d{world.uid}", f"job-e{world.uid}"
    world.admit(job)
    world.admit(spare)
    changes = dict(changes)
    if "trigger_ref" in changes:
        changes["trigger_ref"] = job_ref(world, spare)
    if changes.pop("effect_refs", None):
        changes |= {"effects": [], "effect_refs": [job_ref(world, spare)]}
    rows.item("w" + world.uid, job, **changes)
    _only_the_other_item_is_shown(jobs_http, rows, "w" + world.uid)


def _only_the_other_item_is_shown(http, rows, broken):
    """``broken`` is withheld with its own omission; a sound item of the page is still shown."""
    sound = f"sound-{http.world.uid}"
    http.world.admit(f"job-{sound}")
    rows.item(sound, f"job-{sound}", manual_duty_id="M09")
    page = http.json(READ)
    assert [i["work"]["work_id"] for i in page["items"]] == [sound]
    assert "work_items_inconsistent" in page["omission_codes"]
    assert page["completeness"] == "partial" and broken not in str(page)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"row_active": 999}, id="active-time"),
        pytest.param({"work_id": "another"}, id="work-identity"),
        pytest.param({"phase": "holiday"}, id="unknown-phase"),
    ],
)
def test_an_entry_that_disagrees_with_its_activity_row_is_never_shown(jobs_http, changes):
    """A work entry whose recorded time, work or shape differs from its row withholds its item."""
    world = jobs_http.world
    rows = WorkRows(world)
    job = f"job-n{world.uid}"
    world.admit(job)
    rows.item(f"work-n{world.uid}", job)
    rows.entry(f"work-n{world.uid}", job_ref(world, job), **changes)
    _only_the_other_item_is_shown(jobs_http, rows, f"work-n{world.uid}")


def test_a_wait_at_another_first_detection_is_never_shown(jobs_http):
    """The wait's first detection is the item's original one, else the item is withheld."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-fd")
    rows.item("work-fd", "job-fd")
    rows.wait("work-fd", first_detection="2026-11-13T00:00:00Z")
    _only_the_other_item_is_shown(jobs_http, rows, "work-fd")


def test_an_entry_of_another_tenant_restricts_its_item(jobs_http, monkeypatch):
    """An activity citing a document the tenant cannot read withholds its item as restricted, and
    every other item of the page is still shown."""
    world = jobs_http.world
    rows = WorkRows(world)
    for name in ("theirs", "mine"):
        world.admit(f"job-{name}-{world.uid}")
        rows.item(f"work-{name}-{world.uid}", f"job-{name}-{world.uid}")
    with monkeypatch.context() as written:  # a superuser: another tenant's document is written
        written.setattr(world, "connect", lambda: world.cluster.connect(world.db.name))
        written.setattr(world, "tenant_id", "entry-tenant")
        with world.admin() as conn:
            conn.execute("INSERT INTO g2_contract.tenant VALUES ('entry-tenant', 0, 0, 'active')")
        rows.entry(f"work-theirs-{world.uid}", job_ref(world, f"job-theirs-{world.uid}"))
    page = jobs_http.json(READ)
    assert [i["work"]["work_id"] for i in page["items"]] == [f"work-mine-{world.uid}"]
    assert "work_items_restricted" in page["omission_codes"]


@pytest.mark.parametrize("effects", ["unsettled", "none"])
def test_optional_work_is_not_closable_without_a_settled_effect(jobs_http, effects):
    """Closing needs every effect settled, required or not: an optional item whose job has not
    succeeded, or with no effect at all, is not offered as closable."""
    world = jobs_http.world
    job = f"job-opt-{world.uid}"
    world.admit(job)
    chosen = {"effects": []} if effects == "none" else {}
    WorkRows(world).item(f"work-opt-{world.uid}", job, required=False, **chosen)
    (item,) = jobs_http.json(READ)["items"]
    assert item["close_allowed"] is False and item["unresolved_required_effects"] == []


def test_pages_filter_and_omissions_follow_the_shown_window(jobs_http):
    """Pages of one follow the item order and never refill a withheld row; ``filter_ref`` is the
    exact item."""
    world = jobs_http.world
    rows = WorkRows(world)
    world.admit("job-pg")
    for index, work in enumerate(("work-B", "work-a", "work-c")):
        rows.item(work, "job-pg", manual_duty_id=f"M1{index}")
    seen, cursor, query = [], None, "limit=1"
    while True:
        page = jobs_http.json(READ, query=query)
        seen += [i["work"]["work_id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
        query = f"limit=1&cursor={cursor}"
    assert seen == ["work-B", "work-a", "work-c"]
    only = jobs_http.json(READ, query="filter_ref=work-a")
    assert [i["work"]["work_id"] for i in only["items"]] == ["work-a"]
    only = jobs_http.json(READ, query="filter_ref=work-a&limit=1")
    assert [i["work"]["work_id"] for i in only["items"]] == ["work-a"]
    assert only["next_cursor"] is None  # the filtered list is that one item, not a longer frame
    assert jobs_http.json(READ, query="filter_ref=work-none")["items"] == []


def test_a_revoked_read_permission_or_lost_database_answers_no_work(jobs_http):
    """A revoked read is 403; a database that cannot be reached is a typed 503."""
    import psycopg

    jobs_http.regrant(permissions=frozenset({"engine.commands.inspect"}))
    assert problem(jobs_http.get(READ))[0] == 403
    jobs_http.regrant()

    def lost():
        raise psycopg.OperationalError("lost")

    jobs_http.world.owner.store._connect = lost
    assert problem(jobs_http.get(READ)) == (503, "current_authority_unknown")
