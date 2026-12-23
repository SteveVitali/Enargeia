"""The parser sandbox's refusals: one error base, one subclass per guarded step.

Every refusal carries a stable ``code`` and a ``detail``; neither ever carries content bytes,
so a refusal is safe to record beside a quarantined batch.
"""

from __future__ import annotations


class ContentRefusal(Exception):
    """Untrusted content refused, fail-closed. ``code`` names the rule that refused it."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


class FormatRefused(ContentRefusal):
    """The media type, magic bytes or plan formats do not admit this content."""


class JsonRefused(ContentRefusal):
    """Strict bounded JSON parsing refused the body (structure bound or strict codec rule)."""


class XmlRefused(ContentRefusal):
    """The hardened XML parser refused a declaration, an entity, a reference or a bound."""


class SandboxRefused(ContentRefusal, ValueError):
    """``run_sandboxed`` was called with an entry point or limits it cannot run."""


__all__ = ["ContentRefusal", "FormatRefused", "JsonRefused", "SandboxRefused", "XmlRefused"]
