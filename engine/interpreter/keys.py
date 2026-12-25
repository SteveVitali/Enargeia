"""Ordered native keys (C202 ``compose_key``, encoding ``length_delimited_utf8_v1``).

A key is its ordered components, each an exact text (no trimming, case change, numeric coercion
or normalization), encoded as the component count and then, per component, its UTF-8 length,
both unsigned big-endian 64-bit, followed by its exact UTF-8 bytes. So ``["ab", "c"]`` and
``["a", "bc"]`` never collide, and ``"0012"`` stays distinct from ``"12"``. The namespace and epoch
are explicit structured fields of the key, never a guessed prefix of its bytes. A convenience
search key never replaces this native key.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .values import frozen

_U64 = 8


def encode_key(components: Sequence[str]) -> bytes:
    """The ``length_delimited_utf8_v1`` bytes of ordered exact text components."""
    out = bytearray(len(components).to_bytes(_U64, "big"))
    for component in components:
        data = component.encode("utf-8")
        out += len(data).to_bytes(_U64, "big") + data
    return bytes(out)


def key_payload(
    components: Sequence[str], namespace_ref: Mapping[str, Any], epoch_ref: Mapping[str, Any]
) -> Mapping[str, Any]:
    """A D201 identifier literal of the key: its exact encoded bytes (lowercase hex) under its
    namespace and epoch identities (each ``id@version``); no issuer or program is invented."""
    return frozen(
        {
            "kind": "literal",
            "literal": {
                "kind": "identifier",
                "literal": encode_key(components).hex(),
                "issuer": None,
                "namespace": f"{namespace_ref['id']}@{namespace_ref['version']}",
                "program": None,
                "epoch": f"{epoch_ref['id']}@{epoch_ref['version']}",
            },
        }
    )
