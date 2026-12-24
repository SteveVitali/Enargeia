"""Helpers of the typed rule library tests (not collected)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from engine.semantic_rules import RuleRefusal


def refused(act: Callable[[], Any]) -> tuple[str, str, str | None]:
    """``(kind, code, pointer)`` of the refusal ``act`` raises."""
    with pytest.raises(RuleRefusal) as caught:
        act()
    return caught.value.kind, caught.value.code, caught.value.pointer
