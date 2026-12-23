"""A positive control: an XML entry point that imports everything it needs up front (ADR-149)
and runs under the allowlist."""

from __future__ import annotations

from engine.parser_sandbox import hardened_xml


def run(data: bytes) -> bytes:
    element = hardened_xml(data, max_bytes=len(data))
    return f"{element.tag}:{len(element.children)}".encode()
