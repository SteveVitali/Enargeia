"""The companion's adverse seam cases (``producer_interface.failure_tests``), at the J0 layer,
and proof that each decisive check is decisive: with it removed, the adverse input is accepted.

Case → J0-layer reading (the runtime join/clock oracle and current-control refusals of the D203
journey are DATA00J3/PROOF04's through the original handlers, never this static registry):

1. "changed body with unchanged digest must reject" — original bytes are hash-checked; an
   expected body that differs from the original is refused; the inventory oracle reports it.
2. "changed ref/schema/version must reject" — a changed ``$ref``, URI or version is refused.
3. "unavailable imported body must block complete conformance" — an unregistered ``$ref``
   target or a missing source file refuses the whole registration.
4. "current head/control/policy change must refuse through original owner" — the registry (the
   original owner of these entries) refuses a changed document head, a re-registration and a
   repeated registrar, and a refused extension leaves it unchanged.
5. "wrong native join/grain or clock must disagree with exact oracle" — a changed join-grain or
   clock-precision schema disagrees with the exact original.
6. "missing/reordered assertion/link/correction or changed forbidden effect must fail complete
   oracle" — a missing, extra, repeated or reordered selection, or a reordered/changed value
   inside a body, fails the complete inventory oracle.
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from engine.codec import pinned as pinned_module
from engine.schemas import (
    C201,
    C202,
    SchemaDocument,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    register,
    selection_problems,
)
from engine.schemas import documents as sources_module
from engine.schemas import registry as registry_module
from tests.support.schemas import CLOSURE, CLOSURE_SELECTIONS

ARTIFACT_REF = "/$defs/ArtifactRef"


def _rehashed(document: SchemaDocument, data: bytes) -> SchemaDocument:
    return replace(document, sha256=hashlib.sha256(data).hexdigest())


def _mutated(
    originals: dict[str, bytes], document: SchemaDocument, old: bytes, new: bytes
) -> bytes:
    data = originals[document.path]
    assert data.count(old) >= 1, old
    return data.replace(old, new, 1)


def _j0_with(document: SchemaDocument, replacement: SchemaDocument) -> list[Selection]:
    return [Selection(replacement if d is document else d, s) for d, s in CLOSURE_SELECTIONS]


def _expect(companion: dict[str, Any], selector: str) -> dict[str, Any]:
    return copy.deepcopy(next(s for s in companion["selections"] if s["selector"] == selector))


# 1 — changed body with unchanged digest


def test_1_changed_bytes_under_the_pinned_digest_refuse_the_registration(
    originals: dict[str, bytes],
) -> None:
    data = _mutated(originals, C202, b'"minLength": 1', b'"minLength": 2')
    with pytest.raises(SchemaRegistrationError) as caught:
        register(
            "MUTANT", [Selection(d, s) for d, s in CLOSURE_SELECTIONS], sources={C202.path: data}
        )
    assert caught.value.code == "source" and "sha256" in caught.value.problems[0]


def test_1_an_expected_body_that_differs_from_the_original_is_refused(
    companion: dict[str, Any],
) -> None:
    changed = _expect(companion, ARTIFACT_REF)["body"]
    changed["properties"]["digest"] = {"type": "string"}
    with pytest.raises(SchemaRegistrationError) as caught:
        register("MUTANT", [Selection.expecting(C202, ARTIFACT_REF, changed)])
    assert caught.value.code == "selection"
    exact = _expect(companion, ARTIFACT_REF)["body"]
    assert register("EXACT", [Selection.expecting(C202, ARTIFACT_REF, exact)]).inventory()


def test_1_the_inventory_oracle_reports_a_changed_body(
    companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = copy.deepcopy(companion["selections"])
    expected[0]["body"]["required"] = expected[0]["body"]["required"][:-1]
    assert any(
        "array shape differs" in p
        for p in selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    )


# 2 — changed ref / schema / version


def test_2_a_changed_ref_in_the_source_breaks_the_closure(originals: dict[str, bytes]) -> None:
    data = _mutated(originals, C202, b'"$ref": "#/$defs/ArtifactRef"', b'"$ref": "#/$defs/Gone"')
    mutant = _rehashed(C202, data)
    with pytest.raises(SchemaRegistrationError) as caught:
        register("MUTANT", _j0_with(C202, mutant), sources={C202.path: data})
    assert caught.value.code == "closure"
    assert any("#/$defs/Gone" in p for p in caught.value.problems)


def test_2_a_changed_ref_in_an_expected_body_disagrees(
    companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = copy.deepcopy(companion["selections"])
    expected[0]["body"]["properties"]["artifact"]["$ref"] = "#/$defs/EvidenceRef"
    problems = selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    assert problems and "/properties/artifact/$ref" in problems[0]


def test_2_a_changed_schema_uri_or_version_is_refused(
    originals: dict[str, bytes], closure_only_registry: SchemaRegistry
) -> None:
    data = _mutated(
        originals,
        C201,
        b'"$id": "urn:enargeia:phase2:c201:candidate:1"',
        b'"$id": "urn:enargeia:phase2:c201:candidate:2"',
    )
    relabelled = replace(
        _rehashed(C201, data), uri="urn:enargeia:phase2:c201:candidate:2", version="2"
    )
    with pytest.raises(SchemaRegistrationError) as caught:  # the original registration is pinned
        closure_only_registry.extend(
            "LATER", [Selection(relabelled, "/$defs/EvidenceNeed")], sources={C201.path: data}
        )
    assert caught.value.code == "document-identity"
    with pytest.raises(SchemaLookupError):
        closure_only_registry.require(C201.uri, "/$defs/Digest", version="2", digest=C201.sha256)


# 3 — unavailable imported body


def test_3_an_unregistered_imported_body_blocks_complete_registration() -> None:
    without = [Selection(d, s) for d, s in CLOSURE_SELECTIONS if (d, s) != (C201, "/$defs/Digest")]
    with pytest.raises(SchemaRegistrationError) as caught:
        register("PARTIAL", without)
    assert caught.value.code == "closure"
    assert caught.value.problems
    assert all("/$defs/Digest'" in p for p in caught.value.problems)


def test_3_an_extension_whose_import_is_unregistered_is_refused(
    closure_only_registry: SchemaRegistry,
) -> None:
    # C202 EvidenceNeed imports C201 EvidenceNeed, which no producer registered yet.
    with pytest.raises(SchemaRegistrationError) as caught:
        closure_only_registry.extend("LATER", [Selection(C202, "/$defs/EvidenceNeed")])
    assert caught.value.code == "closure"


def test_3_a_missing_source_file_blocks_registration(tmp_path: Path) -> None:
    with pytest.raises(SchemaRegistrationError) as caught:
        register("MISSING", [Selection(C201, "/$defs/Digest")], root=tmp_path)
    assert caught.value.code == "source"


# 4 — a changed head or control refuses through the original owner


def test_4_a_changed_document_head_is_refused_and_the_registry_is_unchanged(
    originals: dict[str, bytes], closure_only_registry: SchemaRegistry
) -> None:
    before = closure_only_registry.entries()
    data = _mutated(originals, C202, b'"minLength": 1', b'"minLength": 2')
    head = _rehashed(C202, data)
    for selections, code, sources in (
        ([Selection(head, "/$defs/BudgetProfile")], "document-identity", {C202.path: data}),
        ([Selection(C202, ARTIFACT_REF)], "selection", None),
        ([Selection(C202, "/$defs/BudgetProfile")] * 2, "selection", None),
    ):
        with pytest.raises(SchemaRegistrationError) as caught:
            closure_only_registry.extend("LATER", selections, sources=sources)
        assert caught.value.code == code
    assert all(a is b for a, b in zip(closure_only_registry.entries(), before, strict=True))
    assert closure_only_registry.provenances == ("DATA00J0",)


# 5 — wrong join grain or clock disagrees with the exact oracle


@pytest.mark.parametrize(
    ("selector", "mutate"),
    [
        ("/$defs/ApprovedJoinContract", lambda b: b["required"].remove("left_grain")),
        ("/$defs/ApprovedJoinContract", lambda b: b["properties"].pop("right_grain")),
        ("/$defs/F2_Clock", lambda b: b["properties"]["precision"]["enum"].reverse()),
        (
            "/$defs/F2_Clock",
            lambda b: b["properties"]["timezone"].update(anyOf=[{"type": "string"}]),
        ),
    ],
)
def test_5_a_changed_grain_or_clock_schema_disagrees(
    companion: dict[str, Any],
    closure_only_registry: SchemaRegistry,
    selector: str,
    mutate: Callable[[dict[str, Any]], object],
) -> None:
    expected = copy.deepcopy(companion["selections"])
    item = next(s for s in expected if s["selector"] == selector)
    mutate(item["body"])
    assert selection_problems(closure_only_registry, expected, provenance=CLOSURE)


# 6 — missing / reordered / extra / changed in the complete oracle


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda e: e.pop(40), "unexpected"),
        (lambda e: e.insert(5, e.pop(9)), "order differs"),
        (lambda e: e.append(copy.deepcopy(e[0])), "repeats"),
        (lambda e: e.append({**e[0], "selector": "/$defs/BudgetProfile"}), "missing"),
        (lambda e: e[3]["body"]["required"].reverse(), "/required/0"),
        (lambda e: e[0]["body"].update(additionalProperties=True), "additionalProperties"),
    ],
)
def test_6_missing_reordered_or_changed_selections_fail_the_complete_oracle(
    companion: dict[str, Any],
    closure_only_registry: SchemaRegistry,
    change: Callable[[list[dict[str, Any]]], object],
    message: str,
) -> None:
    expected = copy.deepcopy(companion["selections"])
    change(expected)
    problems = selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    assert any(message in p for p in problems), problems


def test_6_reversed_key_order_is_a_difference_even_with_equal_values(
    companion: dict[str, Any], closure_only_registry: SchemaRegistry
) -> None:
    expected = copy.deepcopy(companion["selections"])
    body = expected[1]["body"]
    expected[1]["body"] = dict(reversed(list(body.items())))
    assert expected[1]["body"] == body  # equal as JSON objects
    assert any(
        "key order" in p
        for p in selection_problems(closure_only_registry, expected, provenance=CLOSURE)
    )


# Removing a decisive check makes the adverse case pass (so its negative test above would fail).


def _unknown_keyword_source(originals: dict[str, bytes]) -> tuple[SchemaDocument, bytes]:
    data = _mutated(originals, C201, b'"Digest": {', b'"Digest": {"x-unchecked": true, ')
    return _rehashed(C201, data), data


DECISIVE: list[tuple[str, Any, str, Callable[[dict[str, bytes], dict[str, Any]], Any]]] = [
    (
        "digest",
        pinned_module,
        "sha256_problems",
        lambda o, c: register(
            "X",
            [Selection(C201, "/$defs/Digest")],
            sources={C201.path: _mutated(o, C201, b'"title": "C201', b'"title": "C2O1')},
        ),
    ),
    (
        "identity",
        sources_module,
        "identity_problems",
        lambda o, c: register(
            "X", [Selection(replace(C201, uri="urn:enargeia:phase2:c201:other:1"), "/$defs/Digest")]
        ),
    ),
    (
        "shape",
        registry_module,
        "shape_problems",
        lambda o, c: register(
            "X",
            [Selection(_unknown_keyword_source(o)[0], "/$defs/Digest")],
            sources={C201.path: _unknown_keyword_source(o)[1]},
        ),
    ),
    (
        "expected-body",
        registry_module,
        "value_problems",
        lambda o, c: register("X", [Selection.expecting(C202, ARTIFACT_REF, {"type": "string"})]),
    ),
    (
        "closure",
        registry_module.SchemaRegistry,
        "closure_problems",
        lambda o, c: register(
            "X",
            [Selection(d, s) for d, s in CLOSURE_SELECTIONS if (d, s) != (C201, "/$defs/Digest")],
        ),
    ),
]


@pytest.mark.parametrize(
    ("name", "owner", "attribute", "case"), DECISIVE, ids=[d[0] for d in DECISIVE]
)
def test_each_check_is_decisive(
    monkeypatch: pytest.MonkeyPatch,
    originals: dict[str, bytes],
    companion: dict[str, Any],
    name: str,
    owner: Any,
    attribute: str,
    case: Callable[[dict[str, bytes], dict[str, Any]], Any],
) -> None:
    with pytest.raises(SchemaRegistrationError):
        case(originals, companion)
    monkeypatch.setattr(owner, attribute, lambda *args, **kwargs: [])
    case(originals, companion)  # accepted once the check is gone
