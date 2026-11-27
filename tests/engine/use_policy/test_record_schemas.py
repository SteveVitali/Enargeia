"""The vendored schemas are exact extractions of the J1-catalog-pinned design contracts, and the
closed validator enforces every keyword they use."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import pytest

from engine.codec.canonical_json import JsonNumber
from engine.database.core_contract import assemble
from engine.use_policy import thaw, vocabulary
from engine.use_policy.record_schemas import (
    F1_URI,
    F3_URI,
    SCHEMAS,
    SOURCE_SHA256,
    SchemaError,
    _check_keywords,
    definition_uri,
    sources,
    validate,
)
from tests.support.paths import REPO_ROOT
from tests.support.use_policy import HISTORICAL_TORONTO_USE_DECISIONS, T1, World


def _pointer(document: Any, selector: str) -> Any:
    for part in selector.strip("/").split("/"):
        document = document[part.replace("~1", "/").replace("~0", "~")]
    return document


def test_every_vendored_selector_equals_its_pinned_source() -> None:
    for source in sources():
        data = (REPO_ROOT / source["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == source["sha256"] == SOURCE_SHA256[source["uri"]]
        document = json.loads(data)
        vendored = thaw(SCHEMAS[source["uri"]])  # the frozen view as plain JSON (ADR-087)
        selectors = source["selectors"]
        if len(selectors) == 1 and selectors[0].split("/")[-2] != "$defs":
            assert vendored == _pointer(document, selectors[0])
        else:
            assert vendored == {
                "$defs": {s.rsplit("/", 1)[1]: _pointer(document, s) for s in selectors}
            }


def test_pins_equal_the_j1_schema_catalogs() -> None:
    sql = assemble().sql.decode("utf-8")  # the J1 base + tail, read by the core-contract installer
    for uri, digest in SOURCE_SHA256.items():
        rows = re.findall(rf"'{re.escape(uri)}#/\$defs/\w+', '?([a-f0-9]{{64}})'", sql)
        rows += re.findall(rf"'{re.escape(uri)}#/\$defs/\w+','([a-f0-9]{{64}})'", sql)
        assert rows and set(rows) == {digest}, uri


def test_f1_packet_vocabularies_are_exact() -> None:
    packet = json.loads((REPO_ROOT / "docs/design/F1_artifacts/P01_contract.json").read_text())
    assert [u["id"] for u in packet["unresolved_uses"]] == list(vocabulary.UNRESOLVED_USES)
    for u in packet["unresolved_uses"]:
        mine = vocabulary.UNRESOLVED_USES[u["id"]]
        assert (mine.owner, mine.before, mine.landing) == (u["owner"], u["before"], u["landing"])
    assert [
        (d["id"], d["status"], tuple(d["unresolved"])) for d in packet["use_decisions"]
    ] == list(HISTORICAL_TORONTO_USE_DECISIONS)
    assert set(vocabulary.ACT_DIMENSIONS) == set(vocabulary.ACTS)
    assert all(d <= set(vocabulary.DIMENSIONS) for d in vocabulary.ACT_DIMENSIONS.values())
    assert len(vocabulary.DIMENSIONS) == 13 and len(vocabulary.ACTS) == 15


def test_unsupported_keyword_is_refused() -> None:
    with pytest.raises(ValueError, match="unsupported keywords"):
        _check_keywords({"type": "string", "pattern": "x"}, "")
    with pytest.raises(ValueError):
        _check_keywords({"additionalProperties": True}, "")


VERSION_REF = definition_uri(F1_URI, "VersionRef")


@pytest.mark.parametrize(
    "value",
    [{"id": "a"}, {"id": "a", "version": ""}, {"id": "a", "version": "1", "x": 1}, ["a"], None],
)
def test_closed_object_rules(value: Any) -> None:
    with pytest.raises(SchemaError):
        validate(VERSION_REF, value)


def test_integer_bool_and_number_exactness(policy_world: World) -> None:
    from engine.use_policy import evaluate_use

    evaluation = definition_uri(F1_URI, "UseEvaluation")
    record = evaluate_use(
        policy_world.request(), policy_world.registry, policy_world.control, T1
    ).to_json()  # type: ignore[union-attr]
    validate(evaluation, record)
    validate(evaluation, {**record, "policy_epoch": JsonNumber.from_token("2e0")})
    bad_epochs: list[Any] = [True, -1, JsonNumber.from_token("1.5"), "1", None]
    for epoch in bad_epochs:
        with pytest.raises(SchemaError):
            validate(evaluation, {**record, "policy_epoch": epoch})
    with pytest.raises(SchemaError):
        validate(evaluation, {**record, "recheck_at_publish": False})
    with pytest.raises(SchemaError):
        validate(evaluation, {**record, "input_lineage_refs": []})
    from engine.use_policy.record_schemas import _is_integer

    assert _is_integer(JsonNumber.from_token("1e3")) and _is_integer(3)
    assert not _is_integer(False)


def test_date_time_format_and_oneof() -> None:
    failure = definition_uri(F3_URI, "PolicyGateFailure")
    base = {
        "kind": "PolicyGateFailure", "correlation_id": "c", "status": "unavailable",
        "gate_state": "unavailable", "reason_code": "evaluation_unavailable", "stage": "serve",
        "current_policy_binding": None, "payload": None, "uncertainty_counts": None,
        "snapshot_commit": None, "execution_eligible": False,
    }  # fmt: skip
    validate(failure, base)
    for name, bad in (("payload", {}), ("execution_eligible", True), ("stage", "cache")):
        with pytest.raises(SchemaError):
            validate(failure, {**base, name: bad})
    scope = definition_uri(F1_URI, "SourceResource")
    with pytest.raises(SchemaError):
        validate(scope, {"id": "x"})
    from engine.use_policy.record_schemas import _date_time

    assert _date_time("2030-01-01T00:00:00Z") and _date_time("2030-01-01T00:00:00.5+02:00")
    assert not _date_time("2030-13-01T00:00:00Z") and not _date_time("2030-01-01")
    assert not _date_time("2030-01-01T00:00:00-00:00")  # unknown local offset
