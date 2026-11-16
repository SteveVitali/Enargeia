"""AC2 / AC-DISABLED: one codec owner, library-only entry points, and the ticket packet is the
exact source the tests read."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import Any

from engine.foundation import fund02
from engine.foundation.fund02.profiles import PROFILES

from .conftest import ROOT

PACKAGE = Path(fund02.__file__).parent
ENGINE = ROOT / "engine"
PACKET = ROOT / "docs/build/planning/v09/packets/FUND02"
PACKET_CONTRACTS_SHA256 = "8efdf29f4ac12eae263f8daa515cd0dfffd14604d3f2357e1a142c1f88718eef"


def _python_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)


def codec_violations(text: str) -> list[str]:
    """What a module outside fund02 may not carry: a second serializer's markers (the codec
    name, the profile registry, a domain-prefix literal), or a registered profile id used
    without importing the sole owner."""
    markers = ["engine-cjson", "x-digest-profiles", *(f"enargeia/{p}" for p in PROFILES)]
    hits = [marker for marker in markers if marker in text]
    if any(profile_id in text for profile_id in PROFILES) and "fund02 import" not in text:
        hits.append("profile id without importing engine.foundation.fund02")
    return hits


def test_the_ownership_check_flags_second_codecs_and_allows_consumers() -> None:
    offenders = [
        'PREFIX = b"enargeia/canonical-change/2\\n"',
        'CODEC = "engine-cjson/1"',
        'h = sha256(dumps(x)); kind = "release-manifest/2"',
    ]
    for source in offenders:
        assert codec_violations(source), source
    consumer = (
        'from engine.foundation.fund02 import owner_digest\nowner_digest("repair-effect/1", r)'
    )
    assert codec_violations(consumer) == []
    assert codec_violations("import hashlib\nhashlib.sha256(original_bytes)") == []


def test_no_other_engine_module_implements_the_codec_or_a_digest_domain() -> None:
    for path in _python_files(ENGINE):
        if PACKAGE in path.parents:
            continue
        hits = codec_violations(path.read_text(encoding="utf-8"))
        assert not hits, f"{path.relative_to(ROOT)} carries codec/domain markers {hits}"


def test_the_package_is_library_only() -> None:
    forbidden = {"psycopg", "socket", "http", "urllib", "subprocess", "asyncio", "os", "sys"}
    for path in _python_files(PACKAGE):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            assert not set(names) & forbidden, f"{path.name} imports {names}"
        assert "open(" not in path.read_text(encoding="utf-8"), f"{path.name} opens files"
    assert not (PACKAGE / "__main__.py").exists()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "[project.scripts]" not in pyproject and "entry-points" not in pyproject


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
            raw = (ROOT / path).read_bytes()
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
