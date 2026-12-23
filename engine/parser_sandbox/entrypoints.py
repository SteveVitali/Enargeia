"""Parser entry points ``run_sandboxed`` may run in its child (``"module:function"`` names).

Each takes the input bytes and returns output bytes. They import only what the child's import
allowlist admits (the codec, this package's parsing modules and the security limits).
"""

from __future__ import annotations

from engine.codec import encode

from .strict_json import ParseLimits, bounded_json

STRICT_JSON: str = f"{__name__}:strict_json"


def strict_json(data: bytes) -> bytes:
    """The engine codec canonical bytes of ``data`` parsed as strict bounded JSON."""
    return encode(bounded_json(data, ParseLimits.effective(len(data))))


__all__ = ["STRICT_JSON", "strict_json"]
