"""The JSON problem response of the workbench's registration read and its transport refusals."""

from __future__ import annotations

from django.http import JsonResponse

from engine.security import new_identifier

from ..messages import READ_UNAVAILABLE


def problem(code: str, status: int) -> JsonResponse:
    """An ``application/problem+json`` refusal with a fresh request ID and no retry guidance."""
    return JsonResponse(
        {
            "type": "urn:enargeia:engine:error",
            "status": status,
            "code": code,
            "detail": READ_UNAVAILABLE,
            "request_id": new_identifier("req"),
            "operation_id": "arch_c01_4",
            "retryable": False,
            "next_operation_ids": [],
            "field_errors": [],
        },
        status=status,
        content_type="application/problem+json",
    )
