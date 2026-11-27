"""The namespace ledger records identity before effect, refuses a reused key with another
fingerprint, never forgets an unresolved command and changes nothing on lookup."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from engine.workbench.commands import CommandLedger, CommandRefusal, Namespace, Tombstone

NOW = datetime(2026, 1, 1, tzinfo=UTC)  # future-ok: synthetic: fixed test clock
KEY = Namespace("p", "t", "synthetic", "op", (), "key")


def test_a_reused_key_with_another_fingerprint_conflicts():
    """Same key, same fingerprint: the existing entry; another fingerprint: 409."""
    ledger = CommandLedger(NOW)
    first = ledger.reserve(KEY, "a" * 64, "purpose", "cmd_1", NOW)
    assert first.created
    again = ledger.reserve(KEY, "a" * 64, "purpose", "cmd_2", NOW)
    assert not again.created and again.entry.command_id == "cmd_1"
    with pytest.raises(CommandRefusal) as conflict:
        ledger.reserve(KEY, "b" * 64, "purpose", "cmd_3", NOW)
    assert conflict.value.status == 409


def test_a_full_ledger_refuses_new_commands_and_keeps_unresolved_ones():
    """Capacity is never made by dropping an entry: 429, and the unresolved entry stays."""
    ledger = CommandLedger(NOW, capacity=1)
    ledger.reserve(KEY, "a" * 64, "purpose", "cmd_1", NOW)
    other = Namespace("p", "t", "synthetic", "op", (), "key-2")
    with pytest.raises(CommandRefusal) as full:
        ledger.reserve(other, "a" * 64, "purpose", "cmd_2", NOW + timedelta(days=30))
    assert full.value.status == 429
    assert ledger.outcome(KEY, NOW + timedelta(days=30)).state == "reserved"


def test_lookup_changes_nothing():
    """``outcome`` neither ages, reserves nor advances the revision."""
    ledger = CommandLedger(NOW, retention=timedelta(0))
    ledger.reserve(KEY, "a" * 64, "purpose", "cmd_1", NOW)
    revision = ledger.revision
    assert ledger.outcome(KEY, NOW).state == "reserved"
    assert ledger.outcome(Namespace("p", "t", "synthetic", "op", (), "x"), NOW) is None
    assert ledger.revision == revision
    assert not isinstance(ledger.outcome(KEY, NOW + timedelta(days=1)), Tombstone)


def test_tombstones_are_bounded_and_dropping_one_is_a_retention_gap():
    """A tombstone is kept for its retention; dropping it moves ``retained_since`` forward."""
    from engine.workbench.commands import Operation, Progress, Ref
    from engine.workbench.commands.ledger import TOMBSTONE_RETENTION

    ledger = CommandLedger(NOW, retention=timedelta(0))
    ledger.reserve(KEY, "a" * 64, "purpose", "cmd_1", NOW)
    ref = Ref("u", "k", "i", "1", "b" * 64)
    ledger.settle(
        KEY,
        Operation(
            "op", "cmd_1", None, None, "succeeded", Progress(1, 1, "u", None), "root", (), ref
        ),
        NOW,
    )
    other = Namespace("p", "t", "synthetic", "op", (), "key-2")
    ledger.reserve(other, "a" * 64, "purpose", "cmd_2", NOW)  # ages KEY into a tombstone
    assert isinstance(ledger.outcome(KEY, NOW), Tombstone)
    later = NOW + TOMBSTONE_RETENTION
    ledger.reserve(Namespace("p", "t", "synthetic", "op", (), "key-3"), "a" * 64, "p", "c", later)
    assert ledger.outcome(KEY, later) is None
    assert ledger.retained_since == later
