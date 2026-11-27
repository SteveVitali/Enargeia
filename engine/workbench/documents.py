"""The workbench's pinned documents: checked against their pin and parsed once.

The capability catalog and the account forms read design and planning documents that exist only
in the repository checkout, under ``docs/`` (the caller locates them with
``engine.checkout.repository_root()``). Each document's bytes are checked against their SHA-256 pin
and parsed once, strictly, by the codec (``load_pinned_json``); the exact value is then converted
to plain JSON (``json_instance``: integral numbers become ``int``, member order is kept), the form
both consumers read.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from engine.codec import load_pinned_json
from engine.schemas import json_instance


def pinned_document(path: Path, sha256: str) -> Any:
    """The plain JSON value of the document at ``path`` after its pin check (``PinnedSourceError``
    on a wrong digest, the codec's ``CodecError`` on a strict-parse failure)."""
    return json_instance(load_pinned_json(path.read_bytes(), sha256, path.name))
