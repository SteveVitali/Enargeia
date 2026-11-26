"""The G3 proposed limits (G3 ``P01_contract.json`` ``/proposed_limits``).

Design defaults for sessions, reauthentication, tokens, API keys, release chunks, fetch and
parser bounds, archives and authentication/recovery rate limits. They are not production safety
evidence or an adopted service level. ``tests/engine/security/test_catalog.py`` checks every value
against the SHA-256-pinned security packet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Limits:
    """G3 /proposed_limits: design defaults, not production safety evidence or an adopted SLO.

    Effective allowances are the minimum of these and the actual admitted plan; zero/unset
    actual admission disables the affected operation.
    """

    session_idle_seconds: int = 1800
    session_absolute_seconds: int = 43200
    reauthentication_seconds: int = 300
    verification_token_seconds: int = 86400
    reset_token_seconds: int = 900
    api_key_default_seconds: int = 7776000
    api_key_overlap_max_seconds: int = 86400
    release_chunk_bytes: int = 65536
    fetch_wire_bytes: int = 16777216
    fetch_decoded_bytes: int = 33554432
    expansion_ratio: int = 20
    connect_seconds: int = 10
    request_seconds: int = 30
    json_page_rows: int = 1000
    json_depth: int = 32
    json_string_bytes: int = 65536
    parser_memory_bytes: int = 536870912
    parser_cpu_seconds: int = 30
    parser_wall_seconds: int = 60
    parser_scratch_bytes: int = 67108864
    redirects_initial: int = 0
    redirects_future_max: int = 3
    archives_initial: bool = False
    archive_future_depth: int = 1
    archive_future_members: int = 100
    archive_future_expanded_bytes: int = 33554432
    archive_future_member_bytes: int = 8388608
    auth_failures_per_account_15m: int = 5
    auth_failures_per_ip_15m: int = 30
    recovery_sends_per_account_hour: int = 3
    recovery_sends_per_ip_hour: int = 10


LIMITS: Final = Limits()

__all__ = ["LIMITS", "Limits"]
