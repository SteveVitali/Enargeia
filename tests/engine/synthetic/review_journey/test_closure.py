"""AC-AUTH: every interpreted/hashed body is in the materialized packet closure, and every
omitted producer body is reached only through its landed owner interface (FUND02, FUND04)."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest

import engine
from engine import synthetic
from engine.codec.producer_codecs import FIXTURE_PYTHON_JSON_ASCII
from engine.synthetic import review_journey
from engine.synthetic.review_journey import source
from engine.use_policy import Binding
from tests.support.imports import reaching

PACKAGE = Path(review_journey.__file__).parent
JOURNEY = review_journey.__name__


def test_library_selections_are_exactly_the_packet_closure(
    journey_packet_root: Any, journey_document: Any
) -> None:
    s0 = journey_packet_root["sources"]["s0"]
    assert s0["path"] == review_journey.C202_SOURCE.path
    assert s0["original_sha256"] == review_journey.C202_SOURCE.sha256
    packet = [s for s in journey_packet_root["selections"] if s["source"] == "s0"]
    assert [s["selector"] for s in packet] == list(review_journey.C202_SOURCE.selectors)
    for selection in packet:  # the packet carries the complete bodies, value for value
        assert selection["body"] == source.resolve_pointer(journey_document, selection["selector"])


def test_interface_audit_has_no_unresolved_interpreted_root(
    journey_interface_audit: Any, journey_fixture: review_journey.PopulatedFixture
) -> None:
    assert journey_interface_audit["ticket"] == "SEM00F"
    assert journey_interface_audit["unresolved_interpreted_body_roots"] == []
    assert journey_interface_audit["no_summary_substitution"] is True
    whole = journey_interface_audit["fixture_schema_and_body_edges"][-1]
    assert whole["whole_journey_present"] is True
    assert whole["artifacts"] == journey_fixture.report.local_artifacts
    assert whole["scenario_registry"] == journey_fixture.report.external_registry_records


def test_the_fixture_codec_is_the_fund02_declared_one(journey_document: Any) -> None:
    assert FIXTURE_PYTHON_JSON_ASCII.qualification == "fixture-only"
    assert (
        FIXTURE_PYTHON_JSON_ASCII.definition
        == journey_document["x_digest_contract"]["fixture_codec"]
    )
    assert FIXTURE_PYTHON_JSON_ASCII.source.endswith("#/x_digest_contract/fixture_codec")


def test_no_second_serializer_digest_or_ref_parser_in_the_library() -> None:
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        assert "json.dumps" not in text and "canonical_hash" not in text, path.name
        if path.name != "source.py":  # source.py only pins the committed file's bytes
            assert "hashlib" not in text, path.name


def test_fixture_policy_bindings_never_become_an_executable_binding(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """The review journey hands out plain JSON bodies; FUND04 seals only bindings its own gate
    produced."""
    bindings = [r for r in journey_fixture.registry if r.identity.kind == "PolicyBinding"]
    assert bindings
    for record in bindings:
        body = record.body()
        assert type(body) is dict and body["f1_evaluation"]["result"] == "permit"
        forged = Binding(record=body, executable=True)
        assert forged.sealed is False


def test_the_e201_packet_selections_are_delegated_not_consumed(journey_packet_root: Any) -> None:
    s1 = journey_packet_root["sources"]["s1"]["path"]
    delegated = [s["selector"] for s in journey_packet_root["selections"] if s["source"] == "s1"]
    # shared-http / authoring-storage owners (ADMIN01, FUND01/02/05); not read by SEM00F
    assert delegated == [
        "/x-semantic-guards",
        "/x-http-command-identity",
        "/x-precondition-protocol",
        "/x-authoring-storage",
    ]
    for path in PACKAGE.glob("*.py"):
        text = path.read_text()
        assert s1 not in text and not any(sel in text for sel in delegated), path.name


def _modules_outside_the_journey() -> list[tuple[str, bool, str]]:
    """(dotted name, is a package, text) of every engine module outside the review journey."""
    root = Path(engine.__file__).parent
    found = []
    for path in sorted(root.rglob("*.py")):
        if PACKAGE in path.parents or "__pycache__" in path.parts:
            continue
        parts = path.relative_to(root.parent).with_suffix("").parts
        is_package = parts[-1] == "__init__"
        name = ".".join(parts[:-1] if is_package else parts)
        found.append((name, is_package, path.read_text(encoding="utf-8")))
    return found


def test_no_production_engine_module_imports_the_test_only_library() -> None:
    """Compensating control for the declared realm guard: only tests import the review journey.
    Every engine module outside it is scanned (recursively, a non-empty set) for any import that
    can load ``review_journey.__name__``. See ADR-016."""
    modules = _modules_outside_the_journey()
    assert len(modules) > 50 and any(name.count(".") >= 3 for name, _, _ in modules)
    for name, is_package, text in modules:
        assert reaching(text, JOURNEY, module=name, is_package=is_package) == [], name


@pytest.mark.parametrize(
    "seeded",
    [
        pytest.param(f"import {review_journey.__name__}\n", id="import"),
        pytest.param("from engine.synthetic import review_journey\n", id="from-package"),
        pytest.param("from ..synthetic import review_journey as j\n", id="relative"),
        pytest.param(f"from {review_journey.__name__}.source import REALM\n", id="submodule"),
        pytest.param(
            f'import importlib\nimportlib.import_module("{review_journey.__name__}")\n',
            id="import-module",
        ),
        pytest.param(
            "import importlib\n"
            f'importlib.import_module(".review_journey", "{synthetic.__name__}")\n',
            id="relative-import-module",
        ),
        pytest.param(
            f'__import__("{synthetic.__name__}", fromlist=["review_journey"])\n', id="fromlist"
        ),
        pytest.param(
            f'NAME = "{review_journey.__name__}"\nimportlib.import_module(NAME)\n',
            id="name-held-in-a-constant",
        ),
    ],
)
def test_a_seeded_production_import_of_the_journey_is_reported(seeded: str) -> None:
    """Removal-sensitive control: each import form, seeded into a production module, is found."""
    assert reaching(seeded, JOURNEY, module="engine.schemas.seeded")


def test_the_guard_target_is_the_review_journey_package() -> None:
    """The target is the loaded package's own name, so a vacuous retarget fails here."""
    assert importlib.import_module(JOURNEY) is review_journey
    assert JOURNEY.startswith(f"{synthetic.__name__}.")
