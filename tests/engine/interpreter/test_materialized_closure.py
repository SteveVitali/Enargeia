"""AC-AUTH: every body the runtime interprets, renders, compares or hashes is in the complete
materialized closure of its pinned packet, and is exactly the current design bytes.

The packet (``docs/build/planning/v09/packets/RES01A/companion.json``) is decoded by its own stated
rule (``readable-json-object-overrides/1``); from every selection, each ``$ref`` is followed through
the actual design documents (by the packet's own schema aliases). Each definition reached must be
a selection of the packet with exactly its current body, and each source file must still have its
registered original SHA-256 (``effective-index.json``: unchanged files, so the packet's effective
digest is the registered effective file digest). A missing body would stop the ticket: no summary
replaces it. Every other cited artifact (operator contracts and implementations, pipelines,
codebooks, zones) is compared by exact identity, never read.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.codec import resolve_pointer
from tests.support.paths import REPO_ROOT

PLANNING = REPO_ROOT / "docs/build/planning/v09"
PACKET = PLANNING / "packets/RES01A/companion.json"


def _expand(value: Any, dictionary: dict[str, Any]) -> Any:
    """The packet's decode rule: ``$packet_value`` expands recursively; ``$packet_object``
    expands the whole entry and replaces exactly each key of ``set`` (no implicit deletion)."""
    if isinstance(value, dict):
        if set(value) == {"$packet_value"}:
            return _expand(dictionary[value["$packet_value"]], dictionary)
        if "$packet_object" in value:
            base = dict(_expand(dictionary[value["$packet_object"]], dictionary))
            replaced = {k: _expand(v, dictionary) for k, v in value.get("set", {}).items()}
            assert set(replaced) <= set(base)  # identical key sets
            return base | replaced
        return {k: _expand(v, dictionary) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v, dictionary) for v in value]
    return value


def _decoded() -> dict[str, Any]:
    raw = json.loads(PACKET.read_text(encoding="utf-8"))
    assert raw["encoding"] == "readable-json-object-overrides/1"
    decoded: dict[str, Any] = _expand(raw["roots"], raw["dictionary"])
    return decoded


def _refs(value: Any) -> list[str]:
    if isinstance(value, dict):
        found = [value["$ref"]] if isinstance(value.get("$ref"), str) else []
        return found + [r for v in value.values() for r in _refs(v)]
    if isinstance(value, list):
        return [r for v in value for r in _refs(v)]
    return []


def test_every_interpreted_body_is_in_the_materialized_closure() -> None:
    packet = _decoded()
    sources = packet["sources"]
    documents = {
        s["path"]: json.loads((REPO_ROOT / s["path"]).read_text(encoding="utf-8")) for s in sources
    }
    aliases = {
        alias["uri"]: (s["path"], alias["base_selector"])
        for s in sources
        for alias in s["schema_aliases"]
    }
    selected = {
        (sources[s["source"]]["path"], s["selector"]): s["body"] for s in packet["selections"]
    }
    seen: set[tuple[str, str]] = set()
    pending = list(selected)
    missing: list[tuple[str, str]] = []
    unresolved: list[str] = []
    while pending:
        path, selector = pending.pop()
        if (path, selector) in seen:
            continue
        seen.add((path, selector))
        body = resolve_pointer(documents[path], selector)
        if selected.get((path, selector)) != body:
            missing.append((path, selector))
        for ref in _refs(body):
            base, _, fragment = ref.partition("#")
            if base == "":
                pending.append((path, fragment))
            elif base in aliases:
                target, prefix = aliases[base]
                pending.append((target, prefix + fragment))
            else:
                unresolved.append(ref)
    assert missing == []
    assert unresolved == []
    assert len(selected) == len(seen) == 93  # the closure is the 93 selections, all reached


def test_the_packet_sources_are_the_registered_design_bytes() -> None:
    packet = _decoded()
    index = json.loads((PLANNING / "effective-index.json").read_text(encoding="utf-8"))
    registered = {f["path"]: f for f in index["files"]}
    for source in packet["sources"]:
        entry = registered[source["path"]]
        data = (REPO_ROOT / source["path"]).read_bytes()
        assert entry["changed"] is False, source["path"]
        assert hashlib.sha256(data).hexdigest() == entry["original_sha256"], source["path"]
        assert source["effective_sha256"] == entry["effective_file_sha256"], source["path"]
