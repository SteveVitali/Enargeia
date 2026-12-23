"""The parser and renderer sandbox: format admission, strict parsing, archive bounds, isolation.

The one library through which extraction parses, renders and inspects untrusted source content
(G3 section 6 "Parser" and "Archive extension", threat cases G3-SEC-08 and G3-SEC-09):

* ``formats``: ``admit_format``, the per-plan format allowlist (strict JSON only) against the
  declared media type and the magic bytes;
* ``strict_json``: ``bounded_json``, the structural pre-scan (depth, string, body) before the
  engine codec's strict parse;
* ``xml_parsing``: ``hardened_xml``, expat with every DOCTYPE, entity and external reference
  refused (for a future admitted format; no plan reaches it today);
* ``archives``: ``inspect_archive`` and ``ArchivePolicy`` (archives disabled; the future ZIP path
  is inspected while streaming under an explicit test-only policy);
* ``runner``: ``run_sandboxed``, the child-process runner with its own rlimits, an empty
  environment, read-only input, scratch-only writes and the honest ``SandboxReport``;
* ``bootstrap``: the stdlib-only child script the runner executes;
* ``entrypoints``: the parser entry points the runner may name (``STRICT_JSON``);
* ``refusals``: the error base ``ContentRefusal`` and one subclass per step.

The runner names (``run_sandboxed``, ``SandboxLimits``, ``SandboxReport`` and the outcomes) are
resolved on first use (PEP 562), so a sandbox child importing an entry point from this package
never imports ``subprocess``. Library and test entry points only: no format beyond strict JSON
is admitted and no archive is opened in production. Audit-hook controls are engineered fixture
controls, not an isolation boundary: they judge only what raises an audit event or goes through
a wrapper, and ``FIXTURE_BYPASSES`` names what code in the child can do past them; the OS
sandbox is qualified at OPS04 (DEFERRALS D-SEC01-1). See ADR-147, ADR-148 and ADR-149.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from .archives import (
    EXECUTABLE_SUFFIXES,
    MACRO_NAMES,
    ArchiveInspected,
    ArchiveMember,
    ArchiveOutcome,
    ArchivePolicy,
    ArchiveRefused,
    NotArchive,
    contained_path,
    inspect_archive,
)
from .entrypoints import STRICT_JSON, strict_json
from .formats import (
    ACTIVE_KINDS,
    ARCHIVE_KINDS,
    JSON_MEDIA_TYPE,
    SUPPORTED_FORMATS,
    AdmittedFormat,
    admit_format,
    sniff,
)
from .refusals import ContentRefusal, FormatRefused, JsonRefused, SandboxRefused, XmlRefused
from .strict_json import ParseLimits, bounded_json
from .xml_parsing import XmlElement, hardened_xml

if TYPE_CHECKING:
    from .runner import (
        ENFORCING_PLATFORMS,
        ENGINE_IMPORTS,
        FIXTURE_BYPASSES,
        FIXTURE_CONTROLS,
        OUTPUT_CEILING,
        Completed,
        Crashed,
        Killed,
        LimitExceeded,
        Rejected,
        SandboxCounters,
        SandboxLimits,
        SandboxOutcome,
        SandboxReport,
        run_sandboxed,
    )

_RUNNER_NAMES: Final = frozenset(
    {
        "ENGINE_IMPORTS",
        "FIXTURE_BYPASSES",
        "FIXTURE_CONTROLS",
        "OUTPUT_CEILING",
        "ENFORCING_PLATFORMS",
        "Completed",
        "Crashed",
        "Killed",
        "LimitExceeded",
        "Rejected",
        "SandboxCounters",
        "SandboxLimits",
        "SandboxOutcome",
        "SandboxReport",
        "run_sandboxed",
    }
)


def __getattr__(name: str) -> Any:
    if name in _RUNNER_NAMES:
        from . import runner

        return getattr(runner, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ACTIVE_KINDS",
    "ARCHIVE_KINDS",
    "ENFORCING_PLATFORMS",
    "ENGINE_IMPORTS",
    "EXECUTABLE_SUFFIXES",
    "FIXTURE_BYPASSES",
    "FIXTURE_CONTROLS",
    "JSON_MEDIA_TYPE",
    "MACRO_NAMES",
    "OUTPUT_CEILING",
    "STRICT_JSON",
    "SUPPORTED_FORMATS",
    "AdmittedFormat",
    "ArchiveInspected",
    "ArchiveMember",
    "ArchiveOutcome",
    "ArchivePolicy",
    "ArchiveRefused",
    "Completed",
    "ContentRefusal",
    "Crashed",
    "FormatRefused",
    "JsonRefused",
    "Killed",
    "LimitExceeded",
    "NotArchive",
    "ParseLimits",
    "Rejected",
    "SandboxCounters",
    "SandboxLimits",
    "SandboxOutcome",
    "SandboxRefused",
    "SandboxReport",
    "XmlElement",
    "XmlRefused",
    "admit_format",
    "bounded_json",
    "contained_path",
    "hardened_xml",
    "inspect_archive",
    "run_sandboxed",
    "sniff",
    "strict_json",
]
