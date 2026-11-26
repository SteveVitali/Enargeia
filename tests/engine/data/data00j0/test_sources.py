"""Original document identity: pinned bytes, URI, version and digest, and their refusals."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace

import pytest

from engine.data.data00j0 import (
    C201,
    C202,
    D201,
    F2,
    J0_DOCUMENTS,
    SchemaDocument,
    SchemaSourceError,
    load_document,
    read_document,
)
from engine.foundation.fund02.refs import C201_SCHEMA_ID, C202_SCHEMA_ID, D201_SCHEMA_ID
from engine.foundation.fund02_1 import artifacts as fund02_1
from engine.foundation.fund04 import schemas as fund04
from tests.support.paths import REPO_ROOT


@pytest.mark.parametrize("document", J0_DOCUMENTS, ids=lambda d: d.path.rsplit("/", 1)[1])
def test_pins_are_the_committed_bytes_and_identity(document: SchemaDocument) -> None:
    data = read_document(document)
    assert hashlib.sha256(data).hexdigest() == document.sha256
    loaded = load_document(document, data)
    assert loaded.document is document


def test_uris_are_the_original_ids_and_the_imported_f2_binding() -> None:
    assert (C201.uri, C202.uri, D201.uri) == (C201_SCHEMA_ID, C202_SCHEMA_ID, D201_SCHEMA_ID)
    for document in (C201, C202, D201):
        assert json.loads((REPO_ROOT / document.path).read_bytes())["$id"] == document.uri
    d201 = json.loads((REPO_ROOT / D201.path).read_bytes())
    f2_import = next(i for i in d201["x-imports"] if i["uri"] == F2.uri)
    assert (f2_import["path"], f2_import["selector"]) == (F2.path, F2.root)
    assert json.loads((REPO_ROOT / F2.path).read_bytes())["contract_version"] == "F2/1.0.0"
    assert fund04.SOURCE_SHA256[fund04.F2_URI] == F2.sha256 and F2.uri == fund04.F2_URI
    assert D201.sha256 == fund02_1.D201_CONTRACTS_SHA256
    assert D201.uri == fund02_1.D201_CONTRACTS_SCHEMA_ID


def test_digests_agree_with_every_j1_catalog_row_of_the_same_document() -> None:
    sql = "".join(
        (REPO_ROOT / p).read_text()
        for p in (
            "engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql",
            "engine/foundation/fund01_2/sql/j1_tail_lines_1214_1853.sql",
        )
    )
    rows = re.findall(r"'(urn:enargeia:[^'#]+)#[^']*', '?([a-f0-9]{64})'", sql)
    by_uri = {d.uri: d.sha256 for d in J0_DOCUMENTS}
    matched = [(uri, digest) for uri, digest in rows if uri in by_uri]
    assert any(uri == F2.uri for uri, _ in matched)
    assert all(digest == by_uri[uri] for uri, digest in matched)


def test_changed_bytes_under_the_pinned_digest_are_refused() -> None:
    data = read_document(C202).replace(b'"ArtifactRef"', b'"ArtifactRefX"', 1)
    with pytest.raises(SchemaSourceError) as caught:
        load_document(C202, data)
    assert caught.value.code == "source-hash"


def test_strict_codec_refuses_a_rehashed_duplicate_key_file() -> None:
    data = read_document(C201).replace(b"{", b'{"title": "x", "title": "y",', 1)
    rehashed = replace(C201, sha256=hashlib.sha256(data).hexdigest())
    with pytest.raises(SchemaSourceError) as caught:
        load_document(rehashed, data)
    assert caught.value.code == "source-parse"


@pytest.mark.parametrize(
    ("document", "field", "value"),
    [
        (C202, "uri", "urn:enargeia:design:phase2:C202:contracts:2"),
        (C201, "uri", "urn:enargeia:phase2:c201:other:1"),
        (F2, "uri", "urn:enargeia:schema:F2:2.0.0"),
        (F2, "root", "/type_system"),
    ],
)
def test_a_changed_uri_version_or_root_is_refused_against_the_bytes(
    document: SchemaDocument, field: str, value: str
) -> None:
    changed = replace(
        document,
        **{field: value, **({"version": value.rpartition(":")[2]} if field == "uri" else {})},
    )
    with pytest.raises(SchemaSourceError) as caught:
        load_document(changed, read_document(document))
    assert caught.value.code == "source-identity"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"version": "2"},  # the URI does not carry it
        {"uri": C202.uri + "#/$defs"},
        {"sha256": "0" * 63},
        {"path": "/etc/passwd"},
        {"path": "docs/../x.json"},
        {"root": "design_schema"},
    ],
)
def test_malformed_document_identities_are_refused(kwargs: dict[str, str]) -> None:
    with pytest.raises(SchemaSourceError):
        replace(C202, **kwargs)


def test_a_missing_file_is_refused(tmp_path: object) -> None:
    with pytest.raises(SchemaSourceError) as caught:
        read_document(C201, root=REPO_ROOT / "no-such-directory")
    assert caught.value.code == "source-path"
