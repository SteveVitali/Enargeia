"""Typed failure records for DATA00F1.

Every integrity or conformance failure the factory or resolver finds is collected as a
``Problem`` (never silently dropped, never thrown away mid-collection). A ``Problem``
names its machine-readable ``code``, the selection it belongs to and a human detail.
``FixtureError`` is raised only where the contract requires refusal (wrong source bytes,
``require_clean()`` on a non-clean corpus); it always carries the full problem list.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Problem:
    """One collected failure: a code, the selection it came from and a detail."""

    code: str
    detail: str
    selector: str = ""


class FixtureError(ValueError):
    """Refusal: carries the collected problems verbatim."""

    def __init__(self, code: str, problems: Iterable[Problem]) -> None:
        self.code = code
        self.problems = tuple(problems)
        super().__init__(
            f"{code}: " + "; ".join(f"{p.code}[{p.selector}] {p.detail}" for p in self.problems)
        )
