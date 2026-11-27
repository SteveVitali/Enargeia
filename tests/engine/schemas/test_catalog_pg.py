"""The installed J1/D201 schema catalogs agree with the registered original identities."""

from __future__ import annotations

from typing import Any

import pytest

from engine.schemas import D201, SchemaRegistry
from tests.support.schemas import CLOSURE_DOCUMENTS

pytestmark = pytest.mark.pg


def test_installed_catalog_rows_agree_with_registered_uris_and_digests(
    pg_cluster: Any, storage_db: Any, closure_only_registry: SchemaRegistry
) -> None:
    with pg_cluster.role_conn(storage_db.name, storage_db.migrator) as conn:
        rows = conn.execute(
            "SELECT schema_uri, artifact_sha256 FROM g2_contract.schema_catalog "
            "UNION ALL SELECT schema_uri, schema_artifact_digest FROM j1_contract.schema_catalog"
        ).fetchall()
        conn.rollback()
    by_document = {d.uri: d.sha256 for d in CLOSURE_DOCUMENTS}
    registered = {e.uri: e for e in closure_only_registry}
    same_document = [(uri, digest) for uri, digest in rows if uri.split("#")[0] in by_document]
    assert same_document
    for uri, digest in same_document:
        assert digest == by_document[uri.split("#")[0]], uri
    in_both = [uri for uri, _ in same_document if uri in registered]
    assert f"{D201.uri}#/$defs/SourceRecordHandleV2" in in_both
    assert "urn:enargeia:schema:F2:1.0.0#/$defs/PolicyBinding" in in_both
