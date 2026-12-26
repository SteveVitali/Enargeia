"""The inherited duty register (``e201_access_6``): all 28 H5 duties, always (ADR-212 §5)."""

from __future__ import annotations

import hashlib
import json
import re

from engine.workbench.access import DUTIES, DUTY_IDS
from engine.workbench.access.duties import (
    CAPABILITIES_PATH,
    CAPABILITIES_SHA256,
    H5_PATH,
    H5_SHA256,
)
from tests.engine.workbench.operator_surfaces.support import shape_problems
from tests.support.paths import REPO_ROOT

DUTIES_PATH = "/v1/engine/inherited-duties"
GATED = {"M07", "M13", "M14", "M15", "M16", "M20", "M26"}


def test_the_table_is_exactly_the_pinned_h5_rows_and_e201_titles():
    h5 = (REPO_ROOT / H5_PATH).read_bytes()
    capabilities = (REPO_ROOT / CAPABILITIES_PATH).read_bytes()
    assert hashlib.sha256(h5).hexdigest() == H5_SHA256
    assert hashlib.sha256(capabilities).hexdigest() == CAPABILITIES_SHA256
    rows = re.findall(r"^\| \*\*(M\d\d) ([^*]+?)\.\*\* (.+?) \| ", h5.decode(), re.M)
    listed = json.loads(capabilities)["inherited_manual_duties"]
    assert [d.duty_id for d in DUTIES] == [r[0] for r in rows] == [d["id"] for d in listed]
    assert len(DUTY_IDS) == 28
    for duty, (_, title, cell), source in zip(DUTIES, rows, listed, strict=True):
        trigger, _, owner = cell.rpartition("; ")
        assert (duty.title, duty.trigger, duty.owner_role) == (title, trigger, owner.rstrip("."))
        assert source["title"] == duty.title
        later = source["landing"] == "Access & obligations / Later customer service"
        assert duty.later_customer_service is later
    assert {d.duty_id for d in DUTIES if d.later_customer_service} == GATED


def test_every_duty_is_listed_unknown_without_a_work_source(surfaces):
    page = surfaces.json(DUTIES_PATH)
    assert shape_problems(page, "Wire_e201_access_6") == []
    assert [item["manual_duty_id"] for item in page["items"]] == list(DUTY_IDS)
    assert {item["availability"] for item in page["items"]} == {"unknown"}
    assert all(item["work_items"] == [] for item in page["items"])
    assert page["completeness"] == "unknown"
    assert "work_register_unavailable" in page["omission_codes"]
    gated = {c.rsplit(":", 1)[1] for c in page["omission_codes"] if c.startswith("later_")}
    assert gated == GATED


class FixtureDutyWork:
    """The caller's work inspections by duty, as the work projection shows them."""

    def __init__(self, rows):
        self.rows, self.asked = rows, []

    def duty_work(self, grant, duty_ids, per_duty):
        self.asked.append((grant.tenant_id, tuple(duty_ids), per_duty))
        return {
            duty: (
                self.rows.get(duty, []),
                frozenset({"work_items_truncated"}) if duty == "M27" else frozenset(),
            )
            for duty in duty_ids
        }


def work_row(handler, readout):
    return {"handler_operation_id": handler, "work": {"next_readout_at": readout}}


def test_work_appears_under_its_duty_and_an_empty_duty_never_leaves(surfaces):
    rows = {
        "M04": [work_row("arch_c11_10", "2030-01-02T00:00:00Z"), work_row("arch_c11_10", None)],
        "M13": [work_row("arch_c11_10", None)],
    }
    surfaces.access.work = FixtureDutyWork(rows)
    page = surfaces.json(DUTIES_PATH)
    items = {item["manual_duty_id"]: item for item in page["items"]}
    assert list(items) == list(DUTY_IDS)
    assert items["M04"]["availability"] == "available"
    assert items["M04"]["required_handler_operation_ids"] == ["arch_c11_10"]
    assert items["M04"]["next_readout_at"] == "2030-01-02T00:00:00Z"
    assert len(items["M04"]["work_items"]) == 2
    assert items["M13"]["availability"] == "restricted"  # gated, its work still shown
    assert (
        items["M27"]["availability"] == "available"
        and "work_items_truncated:M27" in page["omission_codes"]
    )
    assert items["M01"]["work_items"] == [] and items["M01"]["availability"] == "available"
    assert surfaces.access.work.asked == [(surfaces.tenant, DUTY_IDS, 1000)]


def test_the_register_pages_by_duty(surfaces):
    first = surfaces.json(f"{DUTIES_PATH}?limit=10")
    assert [i["manual_duty_id"] for i in first["items"]] == list(DUTY_IDS[:10])
    assert first["next_cursor"] == "M10"
    rest = surfaces.json(f"{DUTIES_PATH}?limit=200&cursor=M10")
    assert [i["manual_duty_id"] for i in rest["items"]] == list(DUTY_IDS[10:])
    only = surfaces.json(f"{DUTIES_PATH}?filter_ref=M09")
    assert [i["manual_duty_id"] for i in only["items"]] == ["M09"]
