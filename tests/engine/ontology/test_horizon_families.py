"""The eight horizon families are explicit and the D1-D8 research applications stay separate.

REQ-P2-ONT-0001 (AC1): exactly H1-H8 as declared families, the D1-D8 dossiers as a separate
application map, D8 the cross-domain record/change service (never an eighth ontology), and no
held family activated by a registry entry. Charter §§3.2-3.3; ADR-122 §1.
"""

from __future__ import annotations

import pytest

from engine.ontology import (
    APPLICATIONS,
    HELD_HORIZONS,
    HORIZONS,
    OntologyRegistry,
    RegistryRefusal,
    ShapeError,
    decode_module_version,
)
from tests.engine.ontology.support import activate, approve, pinned, registered, state
from tests.support.ontology import filings, permits

# Charter §3.2 "Workload / research grounding" column: the dossiers each family cites (D8 is
# cited by H3 and H4 as the cross-domain service and is checked separately).
GROUNDING = {
    "H1": {"D1", "D3", "D7"},
    "H2": set(),
    "H3": {"D2"},
    "H4": {"D1", "D3", "D7"},
    "H5": {"D1"},
    "H6": {"D4"},
    "H7": {"D5"},
    "H8": {"D6"},
}


def test_the_families_are_exactly_the_pinned_eight_horizons():
    """The registry's families are exactly B201 /horizons, ids and names."""
    workloads = pinned("docs/design/engine-phase2/B201-workloads.json")
    assert dict(HORIZONS) == workloads["horizons"]
    assert list(HORIZONS) == [f"H{i}" for i in range(1, 9)]


def test_the_applications_are_a_separate_map_of_the_families():
    """D1-D8 are applications, never families; D1-D7 reproduce the charter's grounding column."""
    assert list(APPLICATIONS) == [f"D{i}" for i in range(1, 9)]
    assert not set(APPLICATIONS) & set(HORIZONS)
    cited = {
        h: {a.id for a in APPLICATIONS.values() if h in a.horizons and not a.cross_domain_service}
        for h in HORIZONS
    }
    assert cited == GROUNDING


def test_d8_is_the_only_cross_domain_service_and_serves_every_family():
    services = [a for a in APPLICATIONS.values() if a.cross_domain_service]
    assert [a.id for a in services] == ["D8"]
    assert set(services[0].horizons) == set(HORIZONS)


@pytest.mark.parametrize("family", ["D8", "D1", "H9", "h1"])
def test_a_module_cannot_declare_an_application_or_unknown_family(family):
    document = permits()
    document["horizon_ids"] = [family]
    with pytest.raises(ShapeError) as refused:
        decode_module_version(document)
    assert [(p.pointer, p.code) for p in refused.value.problems] == [("/horizon_ids/0", "enum")]


def test_a_held_family_registers_and_reviews_but_never_activates():
    """H7/H8 are horizon design now: registration and review are design work; activation of a
    held family is refused before any change (the H7/H8 hold remains)."""
    assert {"H7", "H8"} == HELD_HORIZONS
    registry = OntologyRegistry()
    registered(registry, filings())
    approve(registry, "filings")
    with pytest.raises(RegistryRefusal) as refused:
        activate(registry, "filings")
    assert (refused.value.kind, refused.value.code) == ("conflict", "horizon_held")
    assert state(registry, "filings").lifecycle == "reviewed"
    assert state(registry, "filings").active is None


def test_registering_a_module_activates_nothing():
    registry = OntologyRegistry()
    record = registered(registry, permits())
    current = state(registry, "permits")
    assert current.lifecycle == "draft" and current.active is None
    assert not registry.is_active("synthetic", record.ref)
