"""Closed decoding and identity of task policies, budgets, model programs, prompts and receipts.

``TaskPolicyVersion`` and ``BudgetProfile`` are registered C202 selections: they are checked by
the one schema validator. ``ModelProgramVersion`` and ``ModelCallReceipt`` are not in the
production schema registry, and the E201 ``PromptVersion`` is not either (the E201 document is not
a registered schema document): they are decoded here by closed decoders of exactly their pinned
members (the tests check each decoder against the one validator over a registry extended with
that definition, as ADR-178 §2 did). A NUL or a lone surrogate in any text is refused (the
durable store cannot hold it, the codec cannot hash it). A ``date-time`` is an RFC 3339 instant
with an offset (the validator only annotates ``format``).

Identity is the server's. ``seal`` sets a C202 body's ``ArtifactRef`` (opaque ID, version, kind,
the C202 schema version) and its ``logical-artifact/1`` digest over the whole body; a prompt (an
E201 body without an ``artifact`` member) is identified by the ``logical-artifact/1`` digest of
its owner record ``{artifact: {kind, id, version}, schema_uri, document}`` (``prompt_digest``). A
JSON number that is not an integer (a model's ``temperature``) is stored and hashed as the exact
decimal it was written as (``exact_number``): an exact codec ``JsonNumber`` or ``Decimal`` as
given, and a binary float as its own exact value (the shared transport only passes a float that is
exactly the decimal written, ADR-029), never as ``repr(float)`` (ADR-183 §9).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Final, cast

from engine.codec import CodecError, JsonNumber, JsonValue, encode, escape, owner_digest
from engine.schemas import C202, InstanceError, schema_validator

from .records import ConfigurationRefusal
from .vocabulary import (
    ARTIFACT_REF_MEMBERS,
    BUDGET_KIND,
    C202_VERSION,
    CHANGE_STATUSES,
    E201_REF_MEMBERS,
    GENERATION_MEMBERS,
    POLICY_KIND,
    PROGRAM_MEMBERS,
    PROMPT_KIND,
    PROMPT_MEMBERS,
    PROMPT_SCHEMA_URI,
    PROMPT_TEXT_MAX,
    RECEIPT_MEMBERS,
    REVALIDATION_STATES,
    REVISION_STATES,
)

_DIGEST: Final = re.compile(r"^[a-f0-9]{64}$")
# RFC 3339 ``date-time`` (section 5.6): full-date "T" full-time with a numeric offset or "Z".
_DATE_TIME: Final = re.compile(
    r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?([Zz]|[+-][0-9]{2}:[0-9]{2})$"
)
_SHORT: Final = 256
SAFE_INTEGER: Final = 2**53 - 1


def plain(value: Any) -> Any:
    """A private deep copy of a plain JSON value (mappings and sequences become dict/list)."""
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def freeze(value: Any) -> Any:
    """An immutable view of a plain JSON value (mappings proxied, sequences as tuples)."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    return value


def exact_number(value: Any) -> Decimal | None:
    """The exact finite decimal of a non-integer JSON number: a codec ``JsonNumber`` or a
    ``Decimal`` as written, a binary float as its own exact value (never ``repr``), else
    ``None``."""
    try:
        if type(value) is JsonNumber:
            number = value.as_decimal()
        elif type(value) is Decimal:
            number = value
        elif type(value) is float:
            number = Decimal(value)
        else:
            return None
    except CodecError:
        return None
    return number if number.is_finite() else None


def exact(value: Any) -> Any:
    """``value`` with each non-integer number as its exact decimal (the codec hashes no float)."""
    if type(value) in (float, JsonNumber):
        return exact_number(value)
    if isinstance(value, Mapping):
        return {k: exact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact(v) for v in value]
    return value


def _bad_text(value: Any, pointer: str) -> tuple[str, str] | None:
    if isinstance(value, str):
        if "\x00" in value:
            return "nul_character", pointer
        if any("\ud800" <= c <= "\udfff" for c in value):
            return "lone_surrogate", pointer
        return None
    if isinstance(value, Mapping):
        for key, item in value.items():
            here = f"{pointer}/{escape(str(key))}"
            found = _bad_text(str(key), here) or _bad_text(item, here)
            if found is not None:
                return found
    if isinstance(value, list):
        for i, item in enumerate(value):
            found = _bad_text(item, f"{pointer}/{i}")
            if found is not None:
                return found
    return None


def refuse_text(value: Any) -> None:
    """Refuse a NUL or a lone surrogate in any text of ``value`` (``invalid``)."""
    found = _bad_text(value, "")
    if found is not None:
        raise ConfigurationRefusal("invalid", found[0], found[1] or "/")


def parse_time(value: Any) -> datetime | None:
    """The instant of an RFC 3339 ``date-time`` (``_DATE_TIME``), else ``None``."""
    if type(value) is not str or len(value) > 64 or not _DATE_TIME.match(value):
        return None
    try:
        moment = datetime.fromisoformat(value.replace("z", "Z").replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else None


def _validated(raw: Any, kind: str, code: str) -> dict[str, Any]:
    """A private copy of a registered C202 definition instance, or ``invalid`` ``code`` at the
    one validator's first issue location."""
    try:
        result = schema_validator().validate(
            raw, C202.uri, f"/$defs/{kind}", version=C202.version, digest=C202.sha256
        )
    except InstanceError:
        raise ConfigurationRefusal("invalid", code, "/") from None
    found = sorted({issue.instance_path or "/" for issue in result.issues})
    if found:
        raise ConfigurationRefusal("invalid", code, found[0])
    body: dict[str, Any] = plain(raw)
    refuse_text(body)
    return body


def decode_policy(raw: Any) -> dict[str, Any]:
    """A closed C202 ``TaskPolicyVersion`` (``policy_schema_invalid``) whose ``expiry`` is an
    instant (``policy_expiry_invalid``)."""
    body = _validated(raw, POLICY_KIND, "policy_schema_invalid")
    if parse_time(body["expiry"]) is None:
        raise ConfigurationRefusal("invalid", "policy_expiry_invalid", "/expiry")
    return body


def decode_budget(raw: Any) -> dict[str, Any]:
    """A closed C202 ``BudgetProfile`` (``budget_schema_invalid``) whose ``expires_at`` is an
    instant and whose every count is a safe integer (``budget_count_unsafe``)."""
    body = _validated(raw, BUDGET_KIND, "budget_schema_invalid")
    if parse_time(body["expires_at"]) is None:
        raise ConfigurationRefusal("invalid", "budget_expiry_invalid", "/expires_at")
    for name, value in body.items():
        if type(value) is int and value > SAFE_INTEGER:
            raise ConfigurationRefusal("invalid", "budget_count_unsafe", f"/{name}")
    return body


class _Shape:
    """A closed decoder's failure collector: the first failing pointer wins."""

    def __init__(self, code: str) -> None:
        self.code = code
        self.first: str | None = None

    def fail(self, pointer: str) -> None:
        if self.first is None:
            self.first = pointer or "/"

    def done(self) -> None:
        if self.first is not None:
            raise ConfigurationRefusal("invalid", self.code, self.first)

    def members(self, value: Any, pointer: str, names: Sequence[str]) -> Mapping[str, Any]:
        if type(value) is not dict or set(value) != set(names):
            self.fail(pointer)
            return value if type(value) is dict else {}
        return value

    def text(self, value: Any, pointer: str, maximum: int | None = None) -> None:
        if type(value) is not str or not value or (maximum is not None and len(value) > maximum):
            self.fail(pointer)

    def nullable_text(self, value: Any, pointer: str) -> None:
        if value is not None:
            self.text(value, pointer)

    def array(self, value: Any, pointer: str) -> list[Any]:
        if type(value) is not list:
            self.fail(pointer)
            return []
        return value

    def const(self, value: Any, pointer: str, expected: object) -> None:
        if type(value) is not type(expected) or value != expected:
            self.fail(pointer)

    def enum(self, value: Any, pointer: str, allowed: Sequence[str]) -> None:
        if type(value) is not str or value not in allowed:
            self.fail(pointer)

    def time(self, value: Any, pointer: str, *, nullable: bool = False) -> None:
        if (value is not None or not nullable) and parse_time(value) is None:
            self.fail(pointer)

    def digest(self, value: Any, pointer: str) -> None:
        if type(value) is not str or not _DIGEST.match(value):
            self.fail(pointer)

    def count(self, value: Any, pointer: str) -> None:
        """A non-negative JSON integer (C202 sets no maximum: any the codec holds)."""
        if type(value) is not int or value < 0:
            self.fail(pointer)

    def artifact_ref(self, value: Any, pointer: str) -> None:
        ref = self.members(value, pointer, ARTIFACT_REF_MEMBERS)
        for name in ARTIFACT_REF_MEMBERS[:-1]:
            self.text(ref.get(name), f"{pointer}/{name}")
        self.digest(ref.get("digest"), f"{pointer}/digest")

    def artifact_refs(self, value: Any, pointer: str) -> None:
        for i, item in enumerate(self.array(value, pointer)):
            self.artifact_ref(item, f"{pointer}/{i}")

    def e201_ref(self, value: Any, pointer: str) -> None:
        """An E201 ``Ref``: a ``VersionedRef`` or an ``UnversionedRef``."""
        names = E201_REF_MEMBERS
        if type(value) is not dict or set(value) not in (set(names), set(names[:3])):
            self.fail(pointer)
            return
        for name in value:
            if name == "digest":
                self.digest(value[name], f"{pointer}/digest")
            else:
                self.text(value[name], f"{pointer}/{name}", _SHORT)

    def e201_refs(self, value: Any, pointer: str) -> None:
        for i, item in enumerate(self.array(value, pointer)):
            self.e201_ref(item, f"{pointer}/{i}")


def decode_program(raw: Any) -> dict[str, Any]:
    """A closed C202 ``ModelProgramVersion`` (every pinned member and constraint:
    ``failure_behavior`` "abstain", ``config_artifact_immutable`` true and
    ``remote_behavior_immutable_claim`` false are constants) or ``invalid``
    ``program_schema_invalid`` at the first failing location."""
    shape = _Shape("program_schema_invalid")
    body = shape.members(raw, "", PROGRAM_MEMBERS)
    for name in (
        "artifact",
        "processor_authority_ref",
        "prompt_artifact_ref",
        "input_schema_ref",
        "output_schema_ref",
        "change_policy_ref",
    ):
        shape.artifact_ref(body.get(name), f"/{name}")
    for name in ("demonstration_refs", "retrieval_package_refs", "tool_schema_refs"):
        shape.artifact_refs(body.get(name), f"/{name}")
    shape.text(body.get("provider"), "/provider")
    shape.text(body.get("model_id"), "/model_id")
    shape.nullable_text(body.get("resolved_provider_version"), "/resolved_provider_version")
    shape.nullable_text(body.get("provider_fingerprint"), "/provider_fingerprint")
    generation = shape.members(body.get("generation"), "/generation", GENERATION_MEMBERS)
    temperature: Any = generation.get("temperature")
    number = temperature if type(temperature) is int else exact_number(temperature)
    if number is None or not number >= 0:
        shape.fail("/generation/temperature")
    shape.count(generation.get("max_output_tokens"), "/generation/max_output_tokens")
    if generation.get("seed") is not None:
        shape.count(generation.get("seed"), "/generation/seed")
    shape.const(body.get("failure_behavior"), "/failure_behavior", "abstain")
    shape.enum(body.get("provider_revision_state"), "/provider_revision_state", REVISION_STATES)
    shape.const(body.get("config_artifact_immutable"), "/config_artifact_immutable", True)
    shape.const(
        body.get("remote_behavior_immutable_claim"), "/remote_behavior_immutable_claim", False
    )
    shape.time(body.get("revision_observed_at"), "/revision_observed_at", nullable=True)
    shape.done()
    copy: dict[str, Any] = plain(body)
    if type(temperature) is not int:
        copy["generation"]["temperature"] = number  # stored as its exact decimal
    refuse_text(copy)
    return copy


def decode_receipt(raw: Any) -> dict[str, Any]:
    """A closed C202 ``ModelCallReceipt`` or ``invalid`` ``receipt_schema_invalid``."""
    shape = _Shape("receipt_schema_invalid")
    body = shape.members(raw, "", RECEIPT_MEMBERS)
    shape.artifact_ref(body.get("model_program_ref"), "/model_program_ref")
    for name in (
        "provider_response_id",
        "returned_model_id",
        "reported_revision",
        "reported_fingerprint",
    ):
        shape.nullable_text(body.get(name), f"/{name}")
    shape.time(body.get("observed_at"), "/observed_at")
    shape.enum(body.get("change_status"), "/change_status", CHANGE_STATUSES)
    shape.enum(body.get("revalidation_state"), "/revalidation_state", REVALIDATION_STATES)
    shape.digest(body.get("output_digest"), "/output_digest")
    shape.done()
    copy: dict[str, Any] = plain(body)
    refuse_text(copy)
    return copy


def decode_prompt(raw: Any) -> dict[str, Any]:
    """A closed E201 ``PromptVersion`` (``instruction_text`` at most 65,536 characters, every
    other text 1-256) or ``invalid`` ``prompt_schema_invalid``."""
    shape = _Shape("prompt_schema_invalid")
    body = shape.members(raw, "", PROMPT_MEMBERS)
    shape.text(body.get("name"), "/name", _SHORT)
    shape.text(body.get("version"), "/version", _SHORT)
    text = body.get("instruction_text")
    if type(text) is not str or len(text) > PROMPT_TEXT_MAX:
        shape.fail("/instruction_text")
    for i, name in enumerate(shape.array(body.get("variable_names"), "/variable_names")):
        shape.text(name, f"/variable_names/{i}", _SHORT)
    shape.e201_ref(body.get("input_schema_ref"), "/input_schema_ref")
    shape.e201_ref(body.get("output_schema_ref"), "/output_schema_ref")
    shape.e201_refs(body.get("prohibition_refs"), "/prohibition_refs")
    shape.e201_refs(body.get("demonstration_refs"), "/demonstration_refs")
    if body.get("expected_previous") is not None:
        shape.e201_ref(body.get("expected_previous"), "/expected_previous")
    shape.done()
    copy: dict[str, Any] = plain(body)
    refuse_text(copy)
    return copy


def scoped_id(prefix: str, *parts: str) -> str:
    """An opaque record ID derived from the command identity (never from a name or URL)."""
    digest = hashlib.sha256(encode(["task-configuration", prefix, *parts])).hexdigest()
    return f"{prefix}-{digest[:24]}"


def seal(body: Mapping[str, Any], identifier: str, version: str, kind: str) -> dict[str, Any]:
    """``body`` with its server-assigned C202 ``ArtifactRef`` and ``logical-artifact/1``
    digest (the whole body with only ``/artifact/digest`` removed)."""
    sealed: dict[str, Any] = plain(body)
    sealed["artifact"] = {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": C202_VERSION,
        "digest": "0" * 64,
    }
    sealed["artifact"]["digest"] = owner_digest(
        "logical-artifact/1", cast(JsonValue, exact(sealed))
    ).hex
    return sealed


def prompt_digest(identifier: str, version: str, body: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a recorded prompt version (module docstring)."""
    record = {
        "artifact": {"kind": PROMPT_KIND, "id": identifier, "version": version},
        "schema_uri": PROMPT_SCHEMA_URI,
        "document": plain(body),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


def body_digest(body: Mapping[str, Any]) -> str:
    """The SHA-256 of a body's canonical bytes under the sole codec (a receipt's identity)."""
    return hashlib.sha256(encode(exact(plain(body)))).hexdigest()


def same(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    """Two refs name the same exact artifact: kind, ID, version and digest (an E201 ``Ref``
    and a C202 ``ArtifactRef`` compare by these four)."""
    return all(
        left.get(name) is not None and left.get(name) == right.get(name)
        for name in ("kind", "id", "version", "digest")
    )
