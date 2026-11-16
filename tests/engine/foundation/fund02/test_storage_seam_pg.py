"""The codec at the landed storage seam (FUND02.1): digests fit the ``engine_p2.digest`` domain,
and a JSONB rendering is not the preimage, so hashes are verified over the original bytes
before any JSONB storage (D201 section 4.2). Read-only; everything rolls back."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from engine.foundation import fund02_1
from engine.foundation.fund02 import cjson
from engine.foundation.fund02.cjson import CodecError
from engine.foundation.fund02.profiles import digest

pytestmark = pytest.mark.pg


@pytest.fixture
def conn(pg_cluster: Any, storage_db: Any) -> Iterator[psycopg.Connection[Any]]:
    connection = pg_cluster.connect(storage_db.name, role=storage_db.migrator)
    try:
        fund02_1.require_complete_installation(connection)
        yield connection
    finally:
        connection.rollback()
        connection.close()


def test_registered_digests_fit_the_storage_digest_domain(
    conn: psycopg.Connection[Any], vectors: dict[str, Any]
) -> None:
    for case in vectors.values():
        hex_digest = digest(case["profile"], case["payload"]).hex
        stored = conn.execute("SELECT %s::engine_p2.digest::text", (hex_digest,)).fetchone()
        assert stored == (hex_digest,)
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("SELECT %s::engine_p2.digest", (hex_digest.upper(),))


def test_jsonb_is_not_the_preimage(conn: psycopg.Connection[Any]) -> None:
    original = b'{"a":1,"\\u0061":2,"bb":1.20}'
    with pytest.raises(CodecError) as info:
        cjson.parse(original)
    assert info.value.code == "reject_duplicate_decoded_key"
    # PostgreSQL silently keeps the last duplicate and reorders keys: verifying after JSONB
    # storage would hash a different subject than the producer sent.
    (rendered,) = conn.execute("SELECT %s::jsonb::text", (original.decode(),)).fetchone()  # type: ignore[misc]
    assert rendered == '{"a": 2, "bb": 1.20}'
    assert cjson.canonicalize(rendered.encode()) == b'{"a":2e0,"bb":1.2e0}'
    accepted = b'{"zz":1,"b":2}'
    (reordered,) = conn.execute("SELECT %s::jsonb::text", (accepted.decode(),)).fetchone()  # type: ignore[misc]
    assert reordered.encode() != cjson.canonicalize(accepted)
