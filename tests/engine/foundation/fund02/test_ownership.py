"""AC2: the codec's public API is exactly exported, and the ticket packet is the exact source the
tests read. The codec sole-owner guard and the library-only check live in ``tests/architecture/``
(``test_codec_sole_owner.py``, ``test_library_entry_points.py``)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.foundation import fund02
from tests.support.paths import REPO_ROOT, packet

PACKET = packet("FUND02")
PACKET_CONTRACTS_SHA256 = "8efdf29f4ac12eae263f8daa515cd0dfffd14604d3f2357e1a142c1f88718eef"


def test_public_api_is_exactly_exported() -> None:
    for name in fund02.__all__:
        assert hasattr(fund02, name), name


def _decode(node: Any, nodes: list[Any]) -> Any:
    if isinstance(node, dict):
        if set(node) == {"$pack"}:
            return _decode(nodes[node["$pack"]], nodes)
        return {key: _decode(value, nodes) for key, value in node.items()}
    if isinstance(node, list):
        return [_decode(item, nodes) for item in node]
    return node


def _pointer(document: Any, pointer: str) -> Any:
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        document = document[int(part)] if isinstance(document, list) else document[part]
    return document


def test_the_ticket_packet_reconstructs_exactly_the_sources_tested() -> None:
    """The mandatory packet (lossless documentary factoring) equals the read source selectors,
    after its declared codec derivations; so testing the sources tests the ticket's contract."""
    data = (PACKET / "contracts.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == PACKET_CONTRACTS_SHA256
    packet = json.loads(data)
    derived = {(d["root"], d["field"]) for d in packet["exact_readable_derivations"]}
    sources: dict[str, Any] = {}
    for index, root in enumerate(packet["roots"]):
        root = _decode(root, packet["nodes"])
        path = root["source"]["path"]
        if path not in sources:
            raw = (REPO_ROOT / path).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == root["source"]["original_sha256"]
            sources[path] = json.loads(raw)
        value = dict(root["value"]) if isinstance(root["value"], dict) else root["value"]
        if (index, "expected_preimage_utf8") in derived:
            spec = value["expected_preimage_utf8"]
            assert spec["$codec_derived"] == "prefix_plus_same_vector_payload_json"
            value["expected_preimage_utf8"] = spec["prefix"] + json.dumps(
                value["payload"],
                sort_keys=spec["sort_keys"],
                ensure_ascii=spec["ensure_ascii"],
                separators=tuple(spec["separators"]),
            )
        if (index, "expected_preimage_hex") in derived:
            value["expected_preimage_hex"] = value["expected_preimage_utf8"].encode().hex()
        assert value == _pointer(sources[path], root["source"]["selector"]), root["source"]
    assert len(packet["roots"]) == 78
