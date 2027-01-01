"""The closed request shapes of the shared HTTP command protocol (E201 HTTP/OpenAPI contract).

A command request body is read from its original bytes by the sole codec (``engine.codec.parse``:
duplicate keys, non-JSON numbers and malformed text are refused), so the exact value the
fingerprint hashes is the value the server decodes. ``decode_target``, ``decode_lookup`` and
``decode_context`` then accept exactly the E201 ``CommandTarget``, ``LookupInput`` and
``CommandContext`` definitions (every member required, no other member, the declared string
bounds, enums and patterns) and return frozen values. A refusal is a ``CommandRefusal`` with
status 400 and one ``field_errors`` entry per offending RFC 6901 pointer.

``CommandRefusal`` is the one error of the command protocol; the view turns it into the closed
E201 ``Problem``. Only the pinned definitions decide what these shapes are: a test derives every
member set, bound and enum here from them, so the two cannot drift silently.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.codec import CodecError, Json, escape, parse
from engine.schemas import InstanceError, json_instance

REALMS: Final = ("synthetic", "evaluation", "production")
ID_MAX: Final = 256
REASON_MAX: Final = 4096
PATH_PARAMETERS_MAX: Final = 1000
_DIGEST = re.compile(r"[a-f0-9]{64}")


@dataclass(frozen=True, slots=True)
class FieldError:
    pointer: str
    code: str


class CommandRefusal(Exception):
    """A typed refusal of the command protocol: the closed E201 ``Problem`` fields it carries.

    ``guard`` names the check that refused (internal diagnostics; never sent to the client).
    ``detail`` replaces the code's shared detail text (fixed safe copy only, no caller data)."""

    def __init__(
        self,
        code: str,
        status: int,
        guard: str,
        *,
        operation_id: str | None = None,
        field_errors: Sequence[FieldError] = (),
        retryable: bool = False,
        next_operation_ids: Sequence[str] = (),
        detail: str | None = None,
    ) -> None:
        super().__init__(f"{status} {code}: {guard}")
        self.code, self.status, self.guard = code, status, guard
        self.operation_id = operation_id
        self.field_errors = tuple(field_errors)
        self.retryable = retryable
        self.next_operation_ids = tuple(next_operation_ids)
        self.detail = detail


@dataclass(frozen=True, slots=True)
class Ref:
    """An E201 ``Ref``: a versioned or unversioned transport locator of one registered artifact."""

    schema_uri: str
    kind: str
    id: str
    version: str | None = None
    digest: str | None = None

    def wire(self) -> dict[str, str]:
        out = {"schema_uri": self.schema_uri, "kind": self.kind, "id": self.id}
        if self.version is not None and self.digest is not None:
            out |= {"version": self.version, "digest": self.digest}
        return out


@dataclass(frozen=True, slots=True)
class PathParameter:
    name: str
    value: str


@dataclass(frozen=True, slots=True)
class CommandTarget:
    """The exact operation, path bindings and subject scope a precondition or lookup names."""

    operation_id: str
    path_parameters: tuple[PathParameter, ...]
    realm: str
    tenant_id: str | None
    purpose: str

    def sorted_parameters(self) -> tuple[PathParameter, ...]:
        return tuple(sorted(self.path_parameters, key=lambda p: p.name))

    def wire(self) -> dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "path_parameters": [{"name": p.name, "value": p.value} for p in self.path_parameters],
            "realm": self.realm,
            "tenant_id": self.tenant_id,
            "purpose": self.purpose,
        }


@dataclass(frozen=True, slots=True)
class LookupInput:
    target: CommandTarget
    idempotency_key: str
    request_fingerprint: str


@dataclass(frozen=True, slots=True)
class Scope:
    tenant_id: str | None
    realm: str
    purpose: str
    source_refs: tuple[Ref, ...]
    module_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class Guard:
    expected_policy_epoch: str
    expected_control_generation: int
    scope: Scope
    budget_root_id: str
    authority_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class CommandContext:
    reason: str
    guard: Guard
    evidence_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class Body:
    """A request body as received: its exact codec value and its plain JSON instance."""

    exact: Json = field(repr=False)
    plain: Any = field(repr=False)


def read_body(data: bytes) -> Body:
    """Parse a request body's original bytes with the sole codec; refuse non-JSON (400)."""
    try:
        exact = parse(data)
        plain = json_instance(exact)
    except (CodecError, InstanceError):
        raise CommandRefusal("invalid_request", 400, "malformed_body") from None
    return Body(exact, plain)


class _Reader:
    """Collects every field error of one body before refusing it."""

    def __init__(self) -> None:
        self.errors: list[FieldError] = []

    def fail(self, pointer: str, code: str) -> None:
        self.errors.append(FieldError(pointer or "/", code))

    def done(self, guard: str) -> None:
        if self.errors:
            raise CommandRefusal("invalid_request", 400, guard, field_errors=self.errors)

    def members(self, value: object, pointer: str, names: Sequence[str]) -> Mapping[str, Any]:
        if type(value) is not dict:
            self.fail(pointer, "type")
            return {}
        for name in value:
            if name not in names:
                self.fail(f"{pointer}/{escape(name)}", "unexpected")
        for name in names:
            if name not in value:
                self.fail(f"{pointer}/{escape(name)}", "required")
        return {name: value[name] for name in names if name in value}

    def text(self, value: object, pointer: str, maximum: int = ID_MAX) -> str:
        if type(value) is not str:
            self.fail(pointer, "type")
            return ""
        if not 1 <= len(value) <= maximum:
            self.fail(pointer, "length")
        return value

    def items(self, value: object, pointer: str, maximum: int | None = None) -> list[Any]:
        if type(value) is not list:
            self.fail(pointer, "type")
            return []
        if maximum is not None and len(value) > maximum:
            self.fail(pointer, "max_items")
        return value

    def ref(self, value: object, pointer: str) -> Ref:
        names = ("schema_uri", "kind", "id", "version", "digest")
        versioned = type(value) is dict and ("version" in value or "digest" in value)
        got = self.members(value, pointer, names if versioned else names[:3])
        texts = [self.text(got.get(n), f"{pointer}/{n}") for n in names[:3] if n in got]
        if not versioned:
            return Ref(texts[0], texts[1], texts[2]) if len(texts) == 3 else Ref("", "", "")
        version = self.text(got.get("version"), f"{pointer}/version") if "version" in got else ""
        digest = got.get("digest")
        if "digest" in got and (type(digest) is not str or not _DIGEST.fullmatch(digest)):
            self.fail(f"{pointer}/digest", "pattern")
        if len(texts) != 3 or type(digest) is not str:
            return Ref("", "", "")
        return Ref(texts[0], texts[1], texts[2], version, digest)

    def refs(self, value: object, pointer: str) -> tuple[Ref, ...]:
        return tuple(
            self.ref(item, f"{pointer}/{index}")
            for index, item in enumerate(self.items(value, pointer))
        )

    def tenant(self, value: object, pointer: str) -> str | None:
        return None if value is None else self.text(value, pointer)

    def realm(self, value: object, pointer: str) -> str:
        if value not in REALMS or type(value) is not str:
            self.fail(pointer, "enum")
            return ""
        return value

    def target(self, value: object, pointer: str) -> CommandTarget:
        names = ("operation_id", "path_parameters", "realm", "tenant_id", "purpose")
        got = self.members(value, pointer, names)
        parameters = []
        listed = self.items(got.get("path_parameters", []), f"{pointer}/path_parameters")
        if len(listed) > PATH_PARAMETERS_MAX:
            self.fail(f"{pointer}/path_parameters", "max_items")
        for index, item in enumerate(listed):
            at = f"{pointer}/path_parameters/{index}"
            entry = self.members(item, at, ("name", "value"))
            parameters.append(
                PathParameter(
                    self.text(entry.get("name"), f"{at}/name"),
                    self.text(entry.get("value"), f"{at}/value"),
                )
            )
        return CommandTarget(
            self.text(got.get("operation_id"), f"{pointer}/operation_id"),
            tuple(parameters),
            self.realm(got.get("realm"), f"{pointer}/realm"),
            self.tenant(got.get("tenant_id"), f"{pointer}/tenant_id"),
            self.text(got.get("purpose"), f"{pointer}/purpose"),
        )

    def scope(self, value: object, pointer: str) -> Scope:
        got = self.members(
            value, pointer, ("tenant_id", "realm", "purpose", "source_refs", "module_refs")
        )
        return Scope(
            self.tenant(got.get("tenant_id"), f"{pointer}/tenant_id"),
            self.realm(got.get("realm"), f"{pointer}/realm"),
            self.text(got.get("purpose"), f"{pointer}/purpose"),
            self.refs(got.get("source_refs", []), f"{pointer}/source_refs"),
            self.refs(got.get("module_refs", []), f"{pointer}/module_refs"),
        )

    def guard(self, value: object, pointer: str) -> Guard:
        names = (
            "expected_policy_epoch",
            "expected_control_generation",
            "scope",
            "budget_root_id",
            "authority_refs",
        )
        got = self.members(value, pointer, names)
        generation = got.get("expected_control_generation")
        if type(generation) is not int or generation < 0:
            self.fail(f"{pointer}/expected_control_generation", "minimum")
            generation = -1
        return Guard(
            self.text(got.get("expected_policy_epoch"), f"{pointer}/expected_policy_epoch"),
            generation,
            self.scope(got.get("scope"), f"{pointer}/scope"),
            self.text(got.get("budget_root_id"), f"{pointer}/budget_root_id"),
            self.refs(got.get("authority_refs", []), f"{pointer}/authority_refs"),
        )

    def context(self, value: object, pointer: str) -> CommandContext:
        got = self.members(value, pointer, ("reason", "guard", "evidence_refs"))
        return CommandContext(
            self.text(got.get("reason"), f"{pointer}/reason", REASON_MAX),
            self.guard(got.get("guard"), f"{pointer}/guard"),
            self.refs(got.get("evidence_refs", []), f"{pointer}/evidence_refs"),
        )


def decode_target(plain: object) -> CommandTarget:
    """The E201 ``CommandTarget`` of a precondition read body (400 on any other shape)."""
    reader = _Reader()
    target = reader.target(plain, "")
    reader.done("command_target_shape")
    return target


def decode_lookup(plain: object) -> LookupInput:
    """The E201 ``LookupInput`` of an outcome lookup body (400 on any other shape)."""
    reader = _Reader()
    got = reader.members(plain, "", ("target", "idempotency_key", "request_fingerprint"))
    target = reader.target(got.get("target"), "/target")
    key = reader.text(got.get("idempotency_key"), "/idempotency_key")
    fingerprint = got.get("request_fingerprint")
    if "request_fingerprint" in got and (
        type(fingerprint) is not str or not _DIGEST.fullmatch(fingerprint)
    ):
        reader.fail("/request_fingerprint", "pattern")
    reader.done("lookup_input_shape")
    return LookupInput(target, key, str(fingerprint))


def decode_context(plain: object, pointer: str = "/context") -> CommandContext:
    """The E201 ``CommandContext`` at ``pointer`` of a command body (400 on any other shape)."""
    reader = _Reader()
    context = reader.context(plain, pointer)
    reader.done("command_context_shape")
    return context


def decode_envelope(plain: object, input_names: Sequence[str]) -> tuple[CommandContext, Any]:
    """A command body ``{context, input}``: its exact ``CommandContext`` and its raw input, which
    the operation's owner decodes. Refuses (400) any other top-level member."""
    reader = _Reader()
    got = reader.members(plain, "", ("context", "input"))
    context = reader.context(got.get("context"), "/context")
    raw = got.get("input")
    if "input" in got and input_names:
        reader.members(raw, "/input", input_names)
    reader.done("command_body_shape")
    return context, raw


@dataclass(frozen=True, slots=True)
class ControlInput:
    """An E201 ``ControlInput``: the exact target, its checkpoint and the basis references."""

    target_ref: Ref
    checkpoint_ref: Ref | None
    basis_refs: tuple[Ref, ...]


@dataclass(frozen=True, slots=True)
class ReviewInput:
    """An E201 ``ReviewInput``: one reviewer decision over an exact candidate."""

    candidate_ref: Ref
    decision: str
    rubric_ref: Ref
    readout_refs: tuple[Ref, ...]
    impact_ref: Ref
    remaining_obligation_refs: tuple[Ref, ...]


REVIEW_DECISIONS: Final = ("approve", "reject", "abstain", "request_changes")

# The shared field reader an operation owner decodes its own closed input with.
FieldReader = _Reader


def decode_control_input(plain: object, pointer: str = "/input") -> ControlInput:
    """The E201 ``ControlInput`` at ``pointer`` (400 with every field error otherwise)."""
    reader = _Reader()
    got = reader.members(plain, pointer, ("target_ref", "checkpoint_ref", "basis_refs"))
    target = reader.ref(got.get("target_ref"), f"{pointer}/target_ref")
    checkpoint = got.get("checkpoint_ref")
    checked = None if checkpoint is None else reader.ref(checkpoint, f"{pointer}/checkpoint_ref")
    basis = reader.refs(got.get("basis_refs"), f"{pointer}/basis_refs")
    reader.done("control_input_shape")
    return ControlInput(target, checked, basis)


DIRECTIONS: Final = ("inbound", "outbound", "both")
_GRAPH: Final = ("root_refs", "direction", "edge_kinds", "max_depth", "max_nodes", "max_edges",
                 "cut_ref")  # fmt: skip


def _bounded(reader: FieldReader, value: object, pointer: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        reader.fail(pointer, "range")
        return low
    return value


def decode_graph_input(plain: object, pointer: str = "/input") -> dict[str, Any]:
    """The E201 ``GraphInput`` at ``pointer`` (400 with every field error otherwise)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, _GRAPH)
    roots = reader.refs(got.get("root_refs"), f"{pointer}/root_refs")
    if not 1 <= len(roots) <= 20:
        reader.fail(f"{pointer}/root_refs", "items")
    direction = got.get("direction")
    if direction not in DIRECTIONS:
        reader.fail(f"{pointer}/direction", "enum")
    kinds = reader.items(got.get("edge_kinds"), f"{pointer}/edge_kinds")
    for index, kind in enumerate(kinds):
        reader.text(kind, f"{pointer}/edge_kinds/{index}")
    graph = {
        "roots": roots,
        "direction": direction,
        "edge_kinds": tuple(k for k in kinds if type(k) is str),
        "max_depth": _bounded(reader, got.get("max_depth"), f"{pointer}/max_depth", 0, 3),
        "max_nodes": _bounded(reader, got.get("max_nodes"), f"{pointer}/max_nodes", 1, 200),
        "max_edges": _bounded(reader, got.get("max_edges"), f"{pointer}/max_edges", 0, 500),
        "cut": reader.ref(got.get("cut_ref"), f"{pointer}/cut_ref"),
    }
    reader.done("graph_input_shape")
    return graph


@dataclass(frozen=True, slots=True)
class ApplyInput:
    """An E201 ``ApplyPlanRequest``. ``expected_heads``: each a D201 ``ExpectedHead``."""

    plan_ref: Ref
    validation_ref: Ref
    review_refs: tuple[Ref, ...]
    evaluation_refs: tuple[Ref, ...]
    impact_ref: Ref
    expected_heads: tuple[dict[str, Any], ...]
    activation_binding_ref: Ref


_HEAD: Final = ("scope_id", "kind", "object_id", "version", "revision")


def decode_apply_input(plain: object, pointer: str = "/input") -> ApplyInput:
    """The E201 ``ApplyPlanRequest`` at ``pointer`` (400 with every field error otherwise)."""
    reader = _Reader()
    names = ("plan_ref", "validation_ref", "review_refs", "evaluation_refs", "impact_ref",
             "expected_heads", "activation_binding_ref")  # fmt: skip
    got = reader.members(plain, pointer, names)

    def one(name: str) -> Ref:
        return reader.ref(got.get(name), f"{pointer}/{name}")

    heads = []
    for index, held in enumerate(reader.items(got.get("expected_heads"),
                                              f"{pointer}/expected_heads")):  # fmt: skip
        here = f"{pointer}/expected_heads/{index}"
        head = reader.members(held, here, _HEAD)
        for name in _HEAD[:3]:
            reader.text(head.get(name), f"{here}/{name}")
        if head.get("version") is not None:
            reader.text(head.get("version"), f"{here}/version")
        revision = head.get("revision")
        if type(revision) is not int or revision < 0:
            reader.fail(f"{here}/revision", "minimum")
        heads.append({name: head.get(name) for name in _HEAD})
    if not heads:
        reader.fail(f"{pointer}/expected_heads", "min_items")
    found = ApplyInput(
        one("plan_ref"), one("validation_ref"),
        reader.refs(got.get("review_refs"), f"{pointer}/review_refs"),
        reader.refs(got.get("evaluation_refs"), f"{pointer}/evaluation_refs"),
        one("impact_ref"), tuple(heads), one("activation_binding_ref"),
    )  # fmt: skip
    reader.done("apply_input_shape")
    return found


def decode_review_input(plain: object, pointer: str = "/input") -> ReviewInput:
    """The E201 ``ReviewInput`` at ``pointer`` (400 with every field error otherwise)."""
    reader = _Reader()
    names = ("candidate_ref", "decision", "rubric_ref", "readout_refs", "impact_ref",
             "remaining_obligation_refs")  # fmt: skip
    got = reader.members(plain, pointer, names)
    candidate = reader.ref(got.get("candidate_ref"), f"{pointer}/candidate_ref")
    decision = got.get("decision")
    if "decision" in got and decision not in REVIEW_DECISIONS:
        reader.fail(f"{pointer}/decision", "enum")
    rubric = reader.ref(got.get("rubric_ref"), f"{pointer}/rubric_ref")
    readouts = reader.refs(got.get("readout_refs"), f"{pointer}/readout_refs")
    impact = reader.ref(got.get("impact_ref"), f"{pointer}/impact_ref")
    remaining = reader.refs(
        got.get("remaining_obligation_refs"), f"{pointer}/remaining_obligation_refs"
    )
    reader.done("review_input_shape")
    return ReviewInput(candidate, str(decision), rubric, readouts, impact, remaining)


def header_text(value: str | None) -> str | None:
    """A single request header value within the E201 header bounds, else ``None``.

    A control character (C0 or DEL, HTAB included) is never a valid HTTP field value (RFC 9110
    §5.5), so a key or ``If-Match`` holding one is refused rather than stored (ADR-105 §9)."""
    if value is None or not 1 <= len(value) <= ID_MAX or "," in value:
        return None
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in value):
        return None
    return value
