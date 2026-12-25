"""The kernel's sealing and store of logical artifacts refuse a record that is no JSON tree with
a typed refusal (re-review NIT-3, ADR-197 §8), before the connection is touched."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal, seal_artifact, store_artifact
from tests.support.deadlines import time_limit

PRODUCER_REF = {"kind": "SubtypeValidator", "id": "v", "version": "1", "digest": "a" * 64}


def test_a_cyclic_body_is_not_sealed() -> None:
    body: dict[str, Any] = {"note": []}
    body["note"].append(body)
    with time_limit(10), pytest.raises(CommitRefusal) as caught:
        seal_artifact(body, "FixtureRecord", "fixture:cyclic")
    assert (caught.value.code, caught.value.disposition) == ("artifact_shape", "invalid")


def test_a_cyclic_record_is_not_stored() -> None:
    record = seal_artifact({"note": "x"}, "FixtureRecord", "fixture:cyclic")
    record["loop"] = [record]
    with time_limit(10), pytest.raises(CommitRefusal) as caught:
        store_artifact(
            object(), "A", record, producer="fixture subtype",  # type: ignore[arg-type]
            producer_ref=PRODUCER_REF, retention_ref="r",
            recorded_at=datetime(2026, 1, 1, tzinfo=UTC),
        )  # fmt: skip
    assert (caught.value.code, caught.value.disposition) == ("artifact_shape", "invalid")
