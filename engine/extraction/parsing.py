"""The one way extraction parses retained evidence bytes: through the parser sandbox only.

``parse_evidence_json`` admits the bytes' format (``admit_format``: strict JSON only, the declared
media type and the magic must agree), runs the strict bounded JSON parse in a sandboxed child
process (``run_sandboxed`` with the ``STRICT_JSON`` entry point, every limit the G3 parser
ceiling) and reads back only the child's bounded canonical output with ``bounded_json``. Nothing
else here opens, decodes or renders source content: no archive is inspected (archives stay
disabled), no format beyond strict JSON is admitted, and the sandbox's audit hook is a fixture
tripwire, not containment (ADR-149): no claim of isolation is made here (D-SEC01-1).

``render_evidence`` runs an admitted extractor's own renderer (a ``"module:function"`` entry
point, bytes to bytes) over the retained bytes in the same sandbox with the same G3 ceilings and
returns only its bounded output: that output, never the bytes, is what an extractor of an
unadmitted format (a scanned PDF) is given (ADR-159 §3).
"""

from __future__ import annotations

from typing import Final

from engine.codec import JsonValue
from engine.parser_sandbox import (
    OUTPUT_CEILING,
    STRICT_JSON,
    Completed,
    ContentRefusal,
    ParseLimits,
    SandboxLimits,
    SandboxRefused,
    admit_format,
    bounded_json,
    run_sandboxed,
)
from engine.security import LIMITS

from .records import ExtractionRefusal
from .vocabulary import ADMITTED_FORMATS

# How many leading bytes the format check reads (the magic and the first JSON byte).
HEAD_BYTES: Final = 512


def sandbox_limits() -> SandboxLimits:
    """The effective sandbox limits: every value its G3 parser ceiling (no plan admits less)."""
    return SandboxLimits.effective(
        cpu_seconds=LIMITS.parser_cpu_seconds,
        memory_bytes=LIMITS.parser_memory_bytes,
        wall_seconds=LIMITS.parser_wall_seconds,
        scratch_bytes=LIMITS.parser_scratch_bytes,
        output_bytes=OUTPUT_CEILING,
    )


def parse_evidence_json(body: bytes, media_type: str | None) -> JsonValue:
    """``body`` parsed as strict JSON in the sandbox (module docstring). ``ExtractionRefusal``
    ``invalid: format_not_admitted:<code>`` when the format is refused and
    ``invalid: parse_refused:<outcome>`` when the sandboxed parse does not complete."""
    try:
        admit_format(ADMITTED_FORMATS, media_type or "", body[:HEAD_BYTES])
    except ContentRefusal as refusal:
        raise ExtractionRefusal("invalid", f"format_not_admitted:{refusal.code}") from None
    outcome = run_sandboxed(STRICT_JSON, body, sandbox_limits())
    if not isinstance(outcome, Completed):
        raise ExtractionRefusal("invalid", f"parse_refused:{type(outcome).__name__.lower()}")
    try:
        return bounded_json(outcome.output, ParseLimits.effective(len(outcome.output)))
    except ContentRefusal as refusal:  # the child's canonical output is strict JSON
        raise ExtractionRefusal("invalid", f"parse_refused:{refusal.code}") from None


def render_evidence(renderer: str, body: bytes) -> bytes:
    """``renderer``'s bounded output over ``body``, run in the parser sandbox (module
    docstring). ``ExtractionRefusal`` ``invalid: render_refused:<code>`` when the entry point is
    refused or the run does not complete."""
    try:
        outcome = run_sandboxed(renderer, body, sandbox_limits())
    except SandboxRefused as refusal:
        raise ExtractionRefusal("invalid", f"render_refused:{refusal.code}") from None
    if not isinstance(outcome, Completed):
        raise ExtractionRefusal("invalid", f"render_refused:{type(outcome).__name__.lower()}")
    return outcome.output
