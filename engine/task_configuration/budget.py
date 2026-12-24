"""A task policy's budget as the kernel's dimensions (AC1; 07 §6.3).

``kernel_ceiling`` reads one decoded C202 ``BudgetProfile`` as a ``KernelCeiling``: the
``engine.execution`` ``Usage`` it allows (every kernel dimension; a dimension the profile does not
name is an explicit zero, so nothing the profile leaves unstated is unbounded), its wall seconds,
expiry and cash, and by name the profile ceilings the kernel does not count (``PROFILE_ONLY``).
It never adopts, opens or widens a root ledger: adoption is the budget owner's
(``engine.execution.budget_adoption``, D-FUND06-5), and a ceiling only says what a run under the
policy may at most reserve. ``exceeds`` names the dimensions of an adopted root's ``Limits`` the
ceiling would exceed (the job owner checks it before a task's root is used).

Cash: a profile authorizing cash (``cash_minor_units`` above zero) needs a non-null
``charge_bound_ref`` ("paid dispatch requires a nonnull authorized maximum charge basis") and a
kernel currency (``DECISION_CURRENCIES``). Without both the ceiling's cash is ``None`` (no paid
use) and ``paid_blocked`` names why; a profile of zero cash allows no paid use either.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.execution import BUDGET_DIMENSIONS, DECISION_CURRENCIES, Limits, Usage

from .documents import parse_time
from .records import ConfigurationRefusal
from .vocabulary import KERNEL_OF, PROFILE_ONLY


@dataclass(frozen=True, slots=True)
class KernelCeiling:
    """What a run under one budget profile may at most reserve, in the kernel's terms."""

    usage: Usage
    wall_seconds: int
    expires_at: datetime
    cash_currency: str | None
    paid_blocked: str | None
    # The kernel dimensions the profile does not name (each an explicit zero in ``usage``).
    zeroed: tuple[str, ...]
    profile_only: Mapping[str, int] = field(repr=False)

    def exceeds(self, limits: Limits) -> tuple[str, ...]:
        """The dimensions of ``limits`` this ceiling exceeds (empty: it fits)."""
        over = [n for n in BUDGET_DIMENSIONS if self.usage.counts[n] > limits.counts[n]]
        if self.wall_seconds > limits.wall_seconds:
            over.append("wall_seconds")
        cash = self.usage.cash_minor_units
        if cash:
            if limits.cash_minor_units is None or cash > limits.cash_minor_units:
                over.append("cash_minor_units")
            elif limits.cash_currency != self.cash_currency:
                over.append("cash_currency")
        if self.expires_at > limits.expires_at:
            over.append("expires_at")
        return tuple(over)


def kernel_ceiling(profile: Mapping[str, Any]) -> KernelCeiling:
    """The ``KernelCeiling`` of a decoded ``BudgetProfile`` (module docstring)."""
    counts = {kernel: int(profile[member]) for member, kernel in KERNEL_OF.items()}
    zeroed = tuple(n for n in BUDGET_DIMENSIONS if n not in counts)
    counts |= dict.fromkeys(zeroed, 0)
    cash = int(profile["cash_minor_units"])
    blocked = None
    if cash > 0 and profile["charge_bound_ref"] is None:
        blocked = "charge_bound_missing"
    elif cash > 0 and profile["currency"] not in DECISION_CURRENCIES:
        blocked = "currency_not_kernel"
    paid = cash > 0 and blocked is None
    expires = parse_time(profile["expires_at"])
    if expires is None:  # decode_budget refuses any other value
        raise ConfigurationRefusal("invalid", "budget_expiry_invalid", "/expires_at")
    return KernelCeiling(
        Usage(counts, cash if paid else 0),
        int(profile["wall_seconds"]),
        expires,
        str(profile["currency"]) if paid else None,
        blocked,
        zeroed,
        {name: int(profile[name]) for name in PROFILE_ONLY},
    )
