"""The bounded rate window (D-CODEORG01-3, ADR-215): many distinct identifiers never grow the
table without bound, and no key is held beyond one window."""

from __future__ import annotations

from datetime import timedelta

from engine.security import RateWindow
from engine.security.identity.store import RATE_KEYS_MAX

from .support import T0


def test_many_distinct_keys_keep_the_table_bounded() -> None:
    window = RateWindow(3, 60, max_keys=8)
    for index in range(1000):
        key = f"client-{index}"
        if not window.exceeded(key, T0):
            window.record(key, T0)
    assert window.tracked() == 8


def test_a_full_table_refuses_a_new_key_only_until_a_window_passes() -> None:
    window = RateWindow(3, 60, max_keys=2)
    window.record("a", T0)
    window.record("b", T0)
    assert window.exceeded("c", T0)
    window.record("c", T0)
    assert window.tracked() == 2
    later = T0 + timedelta(seconds=60)
    assert not window.exceeded("c", later)
    window.record("c", later)
    assert window.tracked() == 1


def test_a_key_is_forgotten_once_its_hits_expire_or_are_released() -> None:
    window = RateWindow(3, 60)
    assert window.max_keys == RATE_KEYS_MAX
    window.record("a", T0)
    window.record("b", T0)
    window.release("b", T0)
    assert window.tracked() == 1
    assert not window.exceeded("a", T0 + timedelta(seconds=60))
    assert window.tracked() == 0


def test_a_tracked_key_still_counts_to_its_limit() -> None:
    window = RateWindow(2, 60, max_keys=4)
    window.record("a", T0)
    assert not window.exceeded("a", T0)
    window.record("a", T0)
    assert window.exceeded("a", T0)
