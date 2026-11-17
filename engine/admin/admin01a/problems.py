"""The E201 ``Problem`` emitter (115a deliverable 3): the closed 14-code error taxonomy
(``type: urn:enargeia:engine:error``, status 400-599), exactly as the ADMIN01A packet's
normative root 1 declares it. Every error the mounted shell emits goes through
``problem``/``problem_response``; ``problem_violations`` is the conformance oracle the
tests run against every emitted instance (a mutated instance must fail).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any, Final

PROBLEM_TYPE: Final = "urn:enargeia:engine:error"

PROBLEM_CODES: Final = frozenset(
    {
        "invalid_request",
        "unauthenticated",
        "forbidden",
        "absent",
        "method_not_allowed",
        "conflict",
        "stale_version",
        "expired",
        "invalid_semantics",
        "budget_exhausted",
        "capacity",
        "precondition_required",
        "current_authority_unknown",
        "dependency_unavailable",
        "outcome_unknown",
    }
)

# The shell's default status for each code (all inside the schema's 400-599 bound).
DEFAULT_STATUS: Final = {
    "invalid_request": 400,
    "unauthenticated": 401,
    "forbidden": 403,
    "absent": 404,
    "method_not_allowed": 405,
    "conflict": 409,
    "stale_version": 409,
    "expired": 410,
    "invalid_semantics": 422,
    "budget_exhausted": 402,
    "capacity": 503,
    "precondition_required": 428,
    "current_authority_unknown": 503,
    "dependency_unavailable": 503,
    "outcome_unknown": 500,
}
# Codes a client may reasonably retry (transient/unknown current state), per E201 section 3.
RETRYABLE_CODES: Final = frozenset(
    {"capacity", "current_authority_unknown", "dependency_unavailable", "outcome_unknown"}
)


class ProblemError(ValueError):
    """A Problem that would violate the packet schema was refused at construction."""


@dataclass(frozen=True, slots=True)
class FieldError:
    pointer: str
    code: str

    def to_json(self) -> dict[str, Any]:
        return {"pointer": self.pointer, "code": self.code}


@dataclass(frozen=True, slots=True)
class Problem:
    status: int
    code: str
    detail: str
    request_id: str
    operation_id: str | None
    retryable: bool
    next_operation_ids: tuple[str, ...] = ()
    field_errors: tuple[FieldError, ...] = ()
    type: str = field(default=PROBLEM_TYPE)

    def __post_init__(self) -> None:
        violations = problem_violations(self.to_json())
        if violations:
            raise ProblemError("; ".join(violations))

    def to_json(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "status": self.status,
            "code": self.code,
            "detail": self.detail,
            "request_id": self.request_id,
            "operation_id": self.operation_id,
            "retryable": self.retryable,
            "next_operation_ids": list(self.next_operation_ids),
            "field_errors": [e.to_json() for e in self.field_errors],
        }


def _s(value: Any, minimum: int, maximum: int) -> bool:
    return isinstance(value, str) and minimum <= len(value) <= maximum


def problem_violations(value: Any) -> list[str]:
    """Every way ``value`` differs from the packet's closed ``Problem`` schema."""
    out: list[str] = []
    required = {
        "type",
        "status",
        "code",
        "detail",
        "request_id",
        "operation_id",
        "retryable",
        "next_operation_ids",
        "field_errors",
    }
    if not isinstance(value, dict):
        return ["not an object"]
    if set(value) != required:
        out.append(f"members must be exactly {sorted(required)}")
        return out
    if value["type"] != PROBLEM_TYPE:
        out.append("type must be urn:enargeia:engine:error")
    if type(value["status"]) is not int or not 400 <= value["status"] <= 599:
        out.append("status must be an integer in 400..599")
    if value["code"] not in PROBLEM_CODES:
        out.append(f"code must be one of {sorted(PROBLEM_CODES)}")
    if not _s(value["detail"], 1, 4096):
        out.append("detail must be a 1-4096 character string")
    if not _s(value["request_id"], 1, 256):
        out.append("request_id must be a 1-256 character string")
    op = value["operation_id"]
    if op is not None and not _s(op, 1, 256):
        out.append("operation_id must be a 1-256 character string or null")
    if type(value["retryable"]) is not bool:
        out.append("retryable must be a boolean")
    if not isinstance(value["next_operation_ids"], list) or not all(
        _s(i, 1, 256) for i in value["next_operation_ids"]
    ):
        out.append("next_operation_ids must be an array of 1-256 character strings")
    errors = value["field_errors"]
    if not isinstance(errors, list):
        out.append("field_errors must be an array")
    else:
        for e in errors:
            if (
                not isinstance(e, dict)
                or set(e) != {"pointer", "code"}
                or not _s(e["pointer"], 1, 4096)
                or not _s(e["code"], 1, 256)
            ):
                out.append("field_errors members must be {pointer, code} strings")
                break
    return out


def problem_from_json(value: Any) -> Problem:
    """Decode a Problem, enforcing the full packet schema."""
    violations = problem_violations(value)
    if violations:
        raise ProblemError("; ".join(violations))
    assert isinstance(value, dict)
    return Problem(
        status=value["status"],
        code=value["code"],
        detail=value["detail"],
        request_id=value["request_id"],
        operation_id=value["operation_id"],
        retryable=value["retryable"],
        next_operation_ids=tuple(value["next_operation_ids"]),
        field_errors=tuple(FieldError(e["pointer"], e["code"]) for e in value["field_errors"]),
    )


def problem(
    code: str,
    detail: str,
    *,
    operation_id: str | None = None,
    status: int | None = None,
    request_id: str | None = None,
    retryable: bool | None = None,
    next_operation_ids: tuple[str, ...] = (),
    field_errors: tuple[FieldError, ...] = (),
) -> Problem:
    """Emit one schema-validated Problem; bad codes/statuses are refused, never clamped."""
    if code not in PROBLEM_CODES:
        raise ProblemError(f"unknown problem code {code!r}")
    return Problem(
        status=DEFAULT_STATUS[code] if status is None else status,
        code=code,
        detail=detail,
        request_id=request_id or ("req_" + secrets.token_urlsafe(18)),
        operation_id=operation_id,
        retryable=(code in RETRYABLE_CODES) if retryable is None else retryable,
        next_operation_ids=next_operation_ids,
        field_errors=field_errors,
    )


def problem_response(p: Problem) -> Any:
    """The Problem as a JSON HTTP response (Django imported lazily; library stays pure)."""
    from django.http import JsonResponse

    return JsonResponse(p.to_json(), status=p.status)


__all__ = [
    "DEFAULT_STATUS",
    "PROBLEM_CODES",
    "PROBLEM_TYPE",
    "RETRYABLE_CODES",
    "FieldError",
    "Problem",
    "ProblemError",
    "problem",
    "problem_from_json",
    "problem_response",
    "problem_violations",
]
