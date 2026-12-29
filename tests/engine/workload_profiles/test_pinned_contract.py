"""The owner reads exactly the pinned D203 members, decodes every one closed and finds no
disagreement between the plans, the registry rows and the templates (REQ-P2-NYC-0002/0005)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from engine.codec import PinnedSourceError
from engine.workload_profiles import (
    D203_CONTRACTS_PATH,
    WorkloadSourceError,
    load_workload,
    workload_members,
)
from engine.workload_profiles.source import SELECTORS, read_members
from tests.support.paths import REPO_ROOT, packet


def _packet_roots() -> list[tuple[int, str, object]]:
    """The PROOF01A packet's D203-contracts roots, decoded by the packet's own rule."""
    doc = json.loads((packet("PROOF01A") / "normative.json").read_text())
    table = doc["dictionary"]

    def dec(x: object) -> object:
        if isinstance(x, dict):
            if set(x) == {"$packet_value"}:
                return dec(table[x["$packet_value"]])
            if "$packet_object" in x:
                base = dec(table[x["$packet_object"]])
                assert isinstance(base, dict)
                for k, v in x["set"].items():
                    base[k] = dec(v)
                return base
            return {k: dec(v) for k, v in x.items()}
        if isinstance(x, list):
            return [dec(v) for v in x]
        return x

    roots = [dec(r) for r in doc["roots"]]
    return [(s, sel, root) for (s, sel, _), root in zip(doc["root_selectors"], roots, strict=True)]


def test_the_owned_members_are_the_packets_interpreted_roots():
    members = workload_members()
    packet_members = {sel: root for source, sel, root in _packet_roots() if source == 0}
    for selector in SELECTORS:
        assert members[selector] == packet_members[selector], selector


def test_the_pinned_contract_has_no_problem(workload):
    assert workload.problems() == []
    assert [p.profile_id for p in workload.profiles] == [
        "NYC-DOB-NOW-PERMIT",
        "NYC-DOB-BIS-PERMIT",
        "NYC-OTI-FOOTPRINT",
        "NYC-PLUTO-CONTEXT",
        "NYC-PLUTO-CORRECTION",
    ]
    assert [t.module_id for t in workload.templates] == ["nyc-first-h2", "nyc-first-h3"]


def test_every_read_is_a_fresh_copy():
    first = workload_members()
    first["/x_types"].clear()
    assert workload_members()["/x_types"]


def test_changed_bytes_are_refused_before_parsing():
    data = (REPO_ROOT / D203_CONTRACTS_PATH).read_bytes()
    with pytest.raises(PinnedSourceError):
        read_members(data.replace(b"NYCPLUTOContext", b"NYCPLUTOContexx", 1))


def test_another_checkout_is_read_from_its_own_bytes(tmp_path: Path):
    target = tmp_path / Path(D203_CONTRACTS_PATH).parent
    target.mkdir(parents=True)
    shutil.copy(REPO_ROOT / D203_CONTRACTS_PATH, target)
    assert load_workload(tmp_path).problems() == []
    (tmp_path / D203_CONTRACTS_PATH).write_bytes(b"{}")
    with pytest.raises(PinnedSourceError):
        load_workload(tmp_path)


def test_a_number_in_an_owned_member_is_refused(monkeypatch):
    import engine.workload_profiles.source as source

    monkeypatch.setattr(source, "resolve_pointer", lambda doc, pointer: {"n": 1})
    data = (REPO_ROOT / D203_CONTRACTS_PATH).read_bytes()
    with pytest.raises(WorkloadSourceError, match="JSON number"):
        read_members(data)
