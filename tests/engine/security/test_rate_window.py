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


def test_a_full_table_never_throttles_a_key_it_does_not_track() -> None:
    """ADR-216 §R4 (replacing ADR-215's conservative refusal, audit M3): at the cap a new key
    evicts the key whose latest hit is oldest, so it is never treated as exceeded."""
    window = RateWindow(3, 60, max_keys=2)
    window.record("a", T0)
    window.record("b", T0 + timedelta(seconds=1))
    assert not window.exceeded("c", T0 + timedelta(seconds=2))
    window.record("c", T0 + timedelta(seconds=2))
    assert window.tracked() == 2
    for _ in range(2):
        window.record("c", T0 + timedelta(seconds=2))
    assert window.exceeded("c", T0 + timedelta(seconds=2))  # a tracked key still counts
    assert not window.exceeded("a", T0 + timedelta(seconds=2))  # "a" was the oldest: evicted
    window.record("d", T0 + timedelta(seconds=3))
    assert window.exceeded("c", T0 + timedelta(seconds=3))  # "b" went, not the newer "c"


def test_a_key_keeps_only_the_hits_its_limit_needs() -> None:
    """ADR-216 §R4 (audit M4): hits are bounded per key; the answer is unchanged."""
    window = RateWindow(5, 60)
    for second in range(20_000):
        window.record("account", T0 + timedelta(milliseconds=second))
    assert len(window._hits["account"]) == 5
    assert window.exceeded("account", T0 + timedelta(seconds=20))
    assert not window.exceeded("account", T0 + timedelta(seconds=80))


def test_4096_bogus_keys_never_lock_out_a_real_user() -> None:
    """The audit's attack: 4096 invented client keys, then a real user, in the same minute."""
    window = RateWindow(30, 900)
    for index in range(RATE_KEYS_MAX):
        window.record(f"bogus-{index}", T0)
    assert window.tracked() == RATE_KEYS_MAX
    assert not window.exceeded("real-user", T0 + timedelta(seconds=1))
    window.record("real-user", T0 + timedelta(seconds=1))
    assert window.tracked() == RATE_KEYS_MAX
    assert not window.exceeded("real-user", T0 + timedelta(seconds=1))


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
