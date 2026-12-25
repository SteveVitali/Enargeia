"""The refusal, the immutable record shapes and the seams of the compiler and IR registry.

``ProgramRefusal`` is the one error (its ``kind`` maps to a transport status at the workbench
owner). A recorded artifact (``Recorded``) is one immutable version with its history
(``Event``). Seams (what this owner reads but never owns; none is connected in production,
D-SEM02B-2):

* ``CompilerTargets``: the pinned compile configuration a compiler identity names (the runtime,
  transform library, input and output schemas and budget profile every program it compiles
  binds). The E201 ``CompileRequest`` names only the proposal, compiler, registry and manifest,
  so these come from the compiler's own pinned configuration, never from the client (ADR-203 §3);
* every other cited artifact is judged by the one rule owner's ``PinnedArtifacts`` seam
  (``engine.semantic_rules``), never a second pinned-artifact seam.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from engine.semantic_rules import plain

# ``misconfigured``: a server-side configuration the compile cannot rest on (a compiler identity's
# pinned target its owner does not read; ADR-206 §7), never the client's error.
RefusalKind = Literal[
    "absent", "conflict", "forbidden", "invalid", "misconfigured", "stale", "unavailable"
]


class ProgramRefusal(Exception):
    """A refused act: nothing was recorded. ``pointer`` names the offending input member."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}" + ("" if pointer is None else f" at {pointer}"))
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


@dataclass(frozen=True, slots=True)
class CompilerTarget:
    """The pinned configuration of one compiler identity (C202 ``SemanticProgram`` members a
    ``CompileRequest`` does not carry): exact C202 ``ArtifactRef`` values."""

    runtime_ref: Mapping[str, Any] = field(repr=False)
    transform_library_ref: Mapping[str, Any] = field(repr=False)
    input_schema_ref: Mapping[str, Any] = field(repr=False)
    output_schema_ref: Mapping[str, Any] = field(repr=False)
    budget_profile_ref: Mapping[str, Any] = field(repr=False)

    def refs(self) -> tuple[tuple[str, Mapping[str, Any]], ...]:
        return (
            ("runtime_ref", self.runtime_ref),
            ("transform_library_ref", self.transform_library_ref),
            ("input_schema_ref", self.input_schema_ref),
            ("output_schema_ref", self.output_schema_ref),
            ("budget_profile_ref", self.budget_profile_ref),
        )


class CompilerTargets(Protocol):
    def target(
        self, realm: str, tenant_id: str, compiler_ref: Mapping[str, Any]
    ) -> CompilerTarget | None:
        """The pinned configuration ``compiler_ref`` names exactly (kind, ID, version, digest and
        schema version) for the tenant now, else ``None``. Unknown authority raises
        ``ProgramRefusal("unavailable", ...)``."""
        ...


@dataclass(frozen=True, slots=True)
class Event:
    """One immutable history entry of a record (refs are C202 ``ArtifactRef`` values)."""

    sequence: int
    at: datetime
    actor_id: str
    action: str
    operation_id: str
    before: Mapping[str, Any] | None = field(repr=False)
    after: Mapping[str, Any] | None = field(repr=False)
    evidence: tuple[Mapping[str, Any], ...] = field(repr=False, default=())


@dataclass(frozen=True, slots=True)
class Recorded:
    """One immutable record: its C202 ``ArtifactRef`` (``ref``), who recorded it under which
    command and when, its exact body (``document()`` is a private copy) and its history."""

    kind: str
    record_id: str
    tenant_id: str
    ref: Mapping[str, Any] = field(repr=False)
    author_id: str
    command_id: str
    recorded_at: datetime
    _document: Mapping[str, Any] = field(repr=False)
    events: tuple[Event, ...] = field(repr=False, default=())

    def document(self) -> dict[str, Any]:
        body: dict[str, Any] = plain(self._document)
        return body


@dataclass(frozen=True, slots=True)
class Compiled:
    """One passed compile: the immutable program, the compile record that binds it and the
    manifest both name."""

    program: Recorded
    compile_record: Recorded
    manifest_ref: Mapping[str, Any] = field(repr=False)
