"""The mounted registration read discloses only the rows the current grant permits individually,
with each maturity flag as the current evidence states it, and refuses evidence of another version
or stage.
"""

from __future__ import annotations

from dataclasses import replace

from engine.workbench.capability_catalog import catalog


def test_reports_only_individually_permitted_rows_and_maturity(registration_reader):
    p, get = registration_reader
    for field in (
        "designed",
        "implemented",
        "bound",
        "fixture_tested",
        "runtime_verified",
        "quality_demonstrated",
    ):
        p.proof = replace(p.proof, **{field: True})
        body = get().json()
        assert len(body["items"]) == 1
        row = body["items"][0]
        assert row["capability_id"] == "ARCH-C01" and row["evidence"][field] is True
        assert row["operations"] == [
            {
                "operation_id": "arch_c01_4",
                "handler_owner": "FUND05",
                "state": "unsupported",
                "reason_code": "handler_unavailable",
            }
        ]
        p.proof = replace(p.proof, **{field: False})
        assert get().json()["items"][0]["evidence"][field] is False
    p.proof = replace(p.proof, version="previous-same-stage")
    assert get().status_code == 503
    p.proof = replace(p.proof, stage="original", version=catalog().version)
    assert get().status_code == 503
