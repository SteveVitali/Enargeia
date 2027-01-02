"""One reported disagreement of the native starting state with its exact original."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StartingStateProblem:
    """``check`` names the rule (``inventory``, ``schema:<definition>``, ``owner:<owner>``,
    ``digest:<subject>``, ``join:<relation>``, ``clock:<rule>``, ``policy:<rule>``,
    ``reference:<kind>``, ``file:<binding>``), ``pointer`` the RFC 6901 location in the journey
    and ``detail`` what differs."""

    check: str
    pointer: str
    detail: str
