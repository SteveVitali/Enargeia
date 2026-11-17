"""The one schema document DATA00F0 adds to the registry: D202, pinned by its committed bytes.

DATA00F0's 66 own selections come from five documents. Four (C201, C202, D201, F2) are
already registered by DATA00J0 with the identities in ``engine.data.data00j0.sources``; they
are reused as the same objects, so the composed registry has one identity per document. D202
is new here:

* ``uri``: the document ``$id`` ``urn:enargeia:engine-phase2:D202:contracts:1``;
* ``version``: ``1``, the version token that identity carries (as for C201/C202/D201);
* ``sha256``: SHA-256 of the committed bytes (``artifact_sha256`` convention). It equals the
  planning ``effective-index.json`` ``original_sha256`` (``changed: false``) and the DATA00F0
  ``closure.json`` provenance; a test checks both.

The registry reads and checks the bytes through the sole FUND02 codec; nothing is copied here.
"""

from __future__ import annotations

from typing import Final

from engine.data.data00j0 import C201, C202, D201, F2, SchemaDocument

D202: Final = SchemaDocument(
    path="docs/design/engine-phase2/D202-contracts.json",
    uri="urn:enargeia:engine-phase2:D202:contracts:1",
    version="1",
    sha256="7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae",
)

# Every document of the composed registry: J0's four, then D202.
F0_DOCUMENTS: Final = (C201, C202, D201, F2, D202)
