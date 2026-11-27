"""Ticket-ID tokens (conventions rules 1 and 31): the one pattern the module-name rule and the
user-visible copy checks share.

A ticket prefix of docs/tickets/00_MANIFEST.md directly followed by its number, in any case, with
an optional separator. Design-contract IDs (C201, D201, E201, F1, J1, A3, ...) are not ticket
prefixes; ``tests/architecture/test_dependency_rules.py`` proves the token matches every manifest
ticket and no design-contract ID.
"""

from __future__ import annotations

import re

TICKET_PREFIXES = (
    "admin", "amend", "cap", "codeorg", "data", "disc", "doc", "eval", "fund", "gate", "human",
    "live", "market", "native", "o207f", "ops", "proof", "pub", "read", "rec", "repair", "res",
    "runtime", "sec", "sem", "transfer",
)  # fmt: skip
TICKET_TOKEN = re.compile(
    r"(?<![a-z0-9])(?:(?:" + "|".join(TICKET_PREFIXES) + r")[-_.]?[a-z]?\d|gate[-_.]?accept)",
    re.IGNORECASE,
)

__all__ = ["TICKET_PREFIXES", "TICKET_TOKEN"]
