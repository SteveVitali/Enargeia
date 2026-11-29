"""The one refusal type of the current-control controller."""

from __future__ import annotations


class ControlRefusal(Exception):
    """The controller refused; ``code`` names why. Nothing it did not commit has happened."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


__all__ = ["ControlRefusal"]
