"""The IR registry: immutable compiled programs and their compile records, and the
``CompiledPrograms`` seam of the interpreted runtime (D-RES01A-1).

``SemanticPrograms.compile`` (``sem_c05_6``) records, after the compiler's full judgment, one
immutable ``SemanticProgram`` and the ``CompileRecord`` that binds it (``passed``, all seven
checks, the exact proposal, program, manifest and compiler; the manifest names neither, so no
digest covers itself). It never activates, evaluates or reviews anything: activation stays with
its owner. A refused compile records nothing (the refusal is the typed answer; a failed
``CompileRecord`` with diagnostics is D-SEM02B-4).

``program`` is the runtime's seam: it answers the exact program a ref names (kind, ID, version,
digest and schema version) only while the compile it came from still holds. Each answer prepares
the same compile again now and requires the same program body: any changed, superseded,
substituted or no longer pinned dependency, any changed join or determinism makes the program
``stale`` (a new exact compile is required); a use a dependency's owner now withholds is
``stale`` at the seam and ``withheld`` for the reads (their content is never served, ADR-204
§1); unknown authority and a server-side misconfiguration are ``unavailable``. ``state``
answers the same judgment for the reads.
A tenant holds at most ``PROGRAMS_PER_TENANT`` compiled programs per realm (``conflict``
``program_limit_reached``; ADR-204 §5). In process (D-SEM02B-1).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from engine.interpreter import RuntimeRefusal
from engine.semantic_rules import RuleRefusal, decode_c202, freeze, plain, same, scoped_id, seal

from .compiler import Compiler, Prepared
from .records import Compiled, Event, ProgramRefusal, Recorded
from .vocabulary import CHECKS, COMPILE_KIND, PROGRAM_KIND, PROGRAMS_PER_TENANT

COMPILE_OPERATION = "sem_c05_6"
RuntimeKind = Literal["stale", "unavailable"]


def _wire_time(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def compile_record_body(
    request: Mapping[str, Mapping[str, Any]], program_ref: Mapping[str, Any], now: datetime
) -> dict[str, Any]:
    """The ``CompileRecord`` of a passed compile (its ``artifact`` is sealed by the registry):
    the exact proposal, program, manifest and compiler, all seven checks, compiled ``now``."""
    body: dict[str, Any] = plain(
        {
            "proposal_ref": request["proposal_ref"],
            "program_ref": program_ref,
            "dependency_manifest_ref": request["dependency_manifest_ref"],
            "compiler_ref": request["compiler_ref"],
            "checks": list(CHECKS),
            "status": "passed",
            "diagnostic_refs": [],
            "compiled_at": _wire_time(now),
        }
    )
    return body


@dataclass(frozen=True, slots=True)
class ProgramState:
    """A compiled program as a read sees it now: ``stale`` names why the compile no longer
    holds (``None``: it holds), ``unknown`` whether an authority answer was unknown and
    ``withheld`` why a dependency's owner no longer serves a use the program rests on (its
    content is then never served). ``misconfigured`` names a server-side configuration the
    judgment cannot rest on (then ``unknown`` too: it cannot be judged now); the reads answer it
    with the compile's own code (ADR-207 §3)."""

    compiled: Compiled
    stale: str | None
    unknown: bool
    withheld: str | None = None
    misconfigured: str | None = None


class SemanticPrograms:
    """The in-process IR registry and compile act (module docstring)."""

    def __init__(self, compiler: Compiler, *, clock: Callable[[], datetime] | None = None) -> None:
        self.compiler = compiler
        self.clock = clock or (lambda: datetime.now(UTC))
        self._lock = threading.Lock()
        self._programs: dict[tuple[str, str, str], Compiled] = {}
        self._order: dict[tuple[str, str], list[str]] = {}

    def compile(
        self,
        realm: str,
        raw: Any,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
    ) -> Compiled:
        """Compile and record (module docstring)."""
        self._room(realm, tenant_id)
        prepared = self.compiler.prepare(realm, tenant_id, raw, now)
        program_id = scoped_id("program", realm, tenant_id, command_id)
        program = seal(self._decoded(prepared.program, PROGRAM_KIND), program_id, "1", PROGRAM_KIND)
        record = compile_record_body(prepared.request, program["artifact"], now)
        compile_id = scoped_id("compile", realm, tenant_id, command_id)
        sealed = seal(self._decoded(record, COMPILE_KIND), compile_id, "1", COMPILE_KIND)
        evidence = (freeze(sealed["artifact"]), freeze(plain(prepared.manifest.ref)))
        after = freeze(program["artifact"])
        event = Event(1, now, actor, "compile", COMPILE_OPERATION, None, after, evidence)
        compiled = Compiled(
            Recorded(PROGRAM_KIND, program_id, tenant_id, freeze(program["artifact"]), actor,
                     command_id, now, freeze(program), (event,)),
            Recorded(COMPILE_KIND, compile_id, tenant_id, freeze(sealed["artifact"]), actor,
                     command_id, now, freeze(sealed), (event,)),
            freeze(plain(prepared.manifest.ref)),
        )  # fmt: skip
        with self._lock:
            key = (realm, tenant_id, program_id)
            if key in self._programs:
                raise ProgramRefusal("conflict", "identifier_exhausted")
            self._room(realm, tenant_id, locked=True)
            self._programs[key] = compiled
            self._order.setdefault((realm, tenant_id), []).append(program_id)
        return compiled

    def _room(self, realm: str, tenant_id: str, *, locked: bool = False) -> None:
        """Refuse a compile past the tenant's bound (checked before the judgment and again
        inside the lock at the record)."""
        if locked:
            held = len(self._order.get((realm, tenant_id), ()))
        else:
            with self._lock:
                held = len(self._order.get((realm, tenant_id), ()))
        if held >= PROGRAMS_PER_TENANT:
            raise ProgramRefusal("conflict", "program_limit_reached")

    @staticmethod
    def _decoded(body: Mapping[str, Any], kind: str) -> dict[str, Any]:
        """``body`` (with a placeholder identity) through the one schema validator: a compile
        records only a closed instance of its C202 definition."""
        placeholder = {"id": "unsealed", "version": "1", "kind": kind, "schema_version": "1",
                       "digest": "0" * 64}  # fmt: skip
        try:
            return decode_c202(plain(body) | {"artifact": placeholder}, kind, f"{kind}_invalid")
        except RuleRefusal as refusal:
            raise ProgramRefusal("invalid", refusal.code, refusal.pointer) from None

    # --- reads ----------------------------------------------------------------------------

    def compiled(self, realm: str, program_id: str, *, tenant_id: str) -> Compiled | None:
        with self._lock:
            return self._programs.get((realm, tenant_id, program_id))

    def programs(self, realm: str, *, tenant_id: str) -> tuple[Compiled, ...]:
        with self._lock:
            ids = list(self._order.get((realm, tenant_id), ()))
            return tuple(self._programs[(realm, tenant_id, i)] for i in ids)

    def resolve(self, realm: str, ref: Mapping[str, Any], *, tenant_id: str) -> Compiled | None:
        """The tenant's compiled program ``ref`` names exactly (never another version)."""
        if ref.get("kind") != PROGRAM_KIND:
            return None
        found = self.compiled(realm, str(ref.get("id")), tenant_id=tenant_id)
        return found if found is not None and same(found.program.ref, ref) else None

    def rejudge(self, realm: str, compiled: Compiled, now: datetime) -> None:
        """Prepare the program's compile again now and require the same program body
        (``ProgramRefusal`` ``stale program_not_current`` otherwise; module docstring)."""
        record = compiled.compile_record.document()
        program = compiled.program.document()
        request = {
            "proposal_ref": record["proposal_ref"],
            "compiler_ref": record["compiler_ref"],
            "operator_registry_ref": program["operator_registry_ref"],
            "dependency_manifest_ref": record["dependency_manifest_ref"],
        }
        prepared: Prepared = self.compiler.prepare(realm, compiled.program.tenant_id, request, now)
        held = {k: v for k, v in program.items() if k != "artifact"}
        if plain(prepared.program) != held:
            raise ProgramRefusal("stale", "program_not_current")

    def state(self, realm: str, compiled: Compiled, now: datetime) -> ProgramState:
        """The read's judgment of ``compiled`` now (``ProgramState``)."""
        try:
            self.rejudge(realm, compiled, now)
        except ProgramRefusal as refusal:
            if refusal.kind == "misconfigured":  # the server's, cannot be judged now
                return ProgramState(compiled, None, True, misconfigured=refusal.code)
            if refusal.kind == "unavailable":  # cannot be judged now
                return ProgramState(compiled, None, True)
            if refusal.kind == "forbidden":
                return ProgramState(compiled, refusal.code, False, refusal.code)
            return ProgramState(compiled, refusal.code, False)
        return ProgramState(compiled, None, False)

    # --- the interpreted runtime's seam (engine.interpreter.CompiledPrograms) --------------

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        """The exact program ``ref`` names while its compile holds (module docstring)."""
        found = self.resolve(realm, plain(ref), tenant_id=tenant_id)
        if found is None:
            raise RuntimeRefusal("absent", "program_not_compiled")
        try:
            self.rejudge(realm, found, self.clock())
        except ProgramRefusal as refusal:
            unjudged = refusal.kind in ("unavailable", "misconfigured")
            kind: RuntimeKind = "unavailable" if unjudged else "stale"
            raise RuntimeRefusal(kind, refusal.code) from None
        return found.program.document()
