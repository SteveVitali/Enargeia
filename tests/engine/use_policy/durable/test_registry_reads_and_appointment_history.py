"""The registry's store calls never overlap, a removed appointment never makes its history
unloadable, and a registry that cannot serve says why (ADR-223 §1, §5).

Offline: a journal that detects two of its calls running at once stands in for the one shared
database connection (the PostgreSQL proof is ``test_concurrent_reads_pg.py``)."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest

from engine.use_policy import (
    AuthorityError,
    PolicyRegistry,
    PolicyWrite,
    ReplayRefused,
    StaleRegistry,
    StoreUnavailable,
)
from engine.use_policy.registry_facts import RegistryFact
from tests.support.policy_store import MemoryJournal, journaled_world, state_fingerprint
from tests.support.use_policy import APPOINTMENTS, T0

WITHOUT_AGENT = {k: v for k, v in APPOINTMENTS.items() if k != "agent"}


class OneCallAtATime(MemoryJournal):
    """A journal whose every call holds it for a moment and records any call that starts while
    another is running (two transactions on one connection)."""

    def __init__(self, facts: list[tuple[int, RegistryFact]] | None = None) -> None:
        super().__init__(facts or [])
        self._guard = threading.Lock()
        self._running = 0
        self.overlaps = 0

    @contextmanager
    def _call(self) -> Iterator[None]:
        with self._guard:
            self._running += 1
            if self._running > 1:
                self.overlaps += 1
        try:
            time.sleep(0.0005)
            yield
        finally:
            with self._guard:
                self._running -= 1

    def persist(self, write: PolicyWrite) -> None:
        with self._call():
            super().persist(write)

    def writes_after(self, epoch: int) -> tuple[tuple[int, RegistryFact], ...]:
        with self._call():
            return super().writes_after(epoch)

    def journal_head(self) -> int:
        with self._call():
            return super().journal_head()


@pytest.mark.parametrize("jitter", [False, True], ids=["tight", "jittered"])
def test_a_reader_beside_writes_never_shares_the_store_with_a_write(jitter: bool) -> None:
    """Re-review MAJOR-1: ``snapshot`` reads the head under the registry lock, so a reader
    thread never runs a store call while a write's is open; every write is stored."""
    journal = OneCallAtATime()
    registry = PolicyRegistry(APPOINTMENTS, store=journal)
    stop = threading.Event()
    unavailable = [0]

    def reader() -> None:
        while not stop.is_set():
            if registry.snapshot() is None:
                unavailable[0] += 1
            if jitter:
                time.sleep(0.0003)

    thread = threading.Thread(target=reader)
    thread.start()
    try:
        for i in range(60):
            registry.record_source_identity(f"RX{i}", f"src-{i}", actor="agent", now=T0)
    finally:
        stop.set()
        thread.join()
    assert journal.overlaps == 0
    assert unavailable[0] == 0 and not registry._failed
    assert registry.epoch == len(journal.facts) == 60


def test_require_fresh_reads_the_head_under_the_lock() -> None:
    journal = OneCallAtATime()
    registry = PolicyRegistry(APPOINTMENTS, store=journal)
    stop = threading.Event()

    def reader() -> None:
        while not stop.is_set():
            registry.require_fresh()

    thread = threading.Thread(target=reader)
    thread.start()
    try:
        for i in range(30):
            registry.record_source_identity(f"RY{i}", f"src-{i}", actor="agent", now=T0)
    finally:
        stop.set()
        thread.join()
    assert journal.overlaps == 0 and registry.epoch == 30


# --- the appointments in force at each epoch ------------------------------------------------


def test_removing_an_appointment_keeps_the_history_it_authorized_loadable() -> None:
    """Re-review MINOR-5: the rows the agent wrote are judged by the appointments in force at
    their epochs; the agent writes nothing new."""
    world, journal = journaled_world()
    last = journal.facts[-1][0]
    loaded = PolicyRegistry.load(
        WITHOUT_AGENT,
        store=MemoryJournal(journal.facts),
        appointment_history=((last, APPOINTMENTS),),
    )
    assert state_fingerprint(loaded) == state_fingerprint(world.registry)
    with pytest.raises(AuthorityError):
        loaded.record_source_identity("R9", "source-9", actor="agent", now=T0)


def test_a_row_after_the_history_is_judged_by_the_current_appointments() -> None:
    _world, journal = journaled_world()
    last_agent_row = [e for e, f in journal.facts if f.actor == "agent"][-1]
    assert last_agent_row > 1
    with pytest.raises(ReplayRefused) as refused:
        PolicyRegistry.load(
            WITHOUT_AGENT,
            store=MemoryJournal(journal.facts),
            appointment_history=((last_agent_row - 1, APPOINTMENTS),),
        )
    assert refused.value.epoch == last_agent_row


def test_without_the_history_the_refusal_carries_its_epoch_fact_and_reason() -> None:
    _world, journal = journaled_world()
    epoch, fact = next((e, f) for e, f in journal.facts if f.actor == "agent")
    with pytest.raises(ReplayRefused) as refused:
        PolicyRegistry.load(WITHOUT_AGENT, store=MemoryJournal(journal.facts))
    assert refused.value.epoch == epoch
    assert refused.value.fact == fact and refused.value.kind == fact.kind
    assert "agent" in refused.value.reason


@pytest.mark.parametrize(
    "history",
    [((0, APPOINTMENTS),), ((3, APPOINTMENTS), (3, APPOINTMENTS)), (("1", APPOINTMENTS),),
     ((2, {"x": frozenset({"no-such-role"})}),)],
    ids=["zero", "not-increasing", "not-an-int", "unknown-role"],
)  # fmt: skip
def test_an_appointment_history_out_of_shape_is_refused(history: object) -> None:
    with pytest.raises(ValueError):
        PolicyRegistry.load(APPOINTMENTS, store=MemoryJournal(), appointment_history=history)  # type: ignore[arg-type]


def test_a_registry_that_cannot_serve_says_why() -> None:
    """Re-review MINOR-5: the refusal is kept and chained, never swallowed."""
    _world, journal = journaled_world()
    other = PolicyRegistry(WITHOUT_AGENT, store=MemoryJournal(journal.facts))
    assert other.snapshot() is None
    cause = other.unavailable_cause
    assert isinstance(cause, ReplayRefused) and cause.fact is not None
    with pytest.raises(StaleRegistry) as stale:
        other.require_fresh()
    assert isinstance(stale.value.__cause__, ReplayRefused)


def test_the_cause_clears_once_the_registry_serves_again() -> None:
    _world, journal = journaled_world()

    class Flaky(MemoryJournal):
        down = True

        def journal_head(self) -> int:
            if self.down:
                raise TimeoutError("head unreadable")
            return super().journal_head()

    store = Flaky(journal.facts)
    registry = PolicyRegistry.load(APPOINTMENTS, store=store)
    assert registry.snapshot() is None
    assert isinstance(registry.unavailable_cause, TimeoutError)
    store.down = False
    assert registry.snapshot() is not None and registry.unavailable_cause is None


def test_a_journal_that_moves_during_the_refresh_serves_nothing() -> None:
    """Re-review RR2: another process writes while the registry refreshes, so the registry is
    still behind its head afterwards: unavailable, never the refreshed-but-stale state."""
    _world, journal = journaled_world()
    facts = list(journal.facts)

    class Moving(MemoryJournal):
        def writes_after(self, epoch: int) -> tuple[tuple[int, RegistryFact], ...]:
            found = super().writes_after(epoch)
            if len(self.facts) < len(facts):
                self.facts.append(facts[len(self.facts)])  # the other process's next write
            return found

    store = Moving(facts[:-2])
    registry = PolicyRegistry.load(APPOINTMENTS, store=store)  # the journal moved meanwhile
    assert registry.epoch == len(facts) - 2 and store.journal_head() == len(facts) - 1
    assert registry.snapshot() is None  # refreshed to n-1 while the journal moved to n
    assert isinstance(registry.unavailable_cause, StaleRegistry)
    assert registry.snapshot() is not None and registry.epoch == len(facts)


def test_replay_refuses_a_delegation_revocation_that_supersedes_nothing() -> None:
    """Re-review RR12: a revoked delegation row without ``supersedes`` never replays."""
    _world, journal = journaled_world()
    i, (epoch, fact) = next(
        (i, x) for i, x in enumerate(journal.facts)
        if x[1].kind == "registry.Delegation" and x[1].body["revoked"]
    )  # fmt: skip
    forged = replace(fact, body={**fact.body, "supersedes": None})
    with pytest.raises(ReplayRefused, match="supersedes a delegation version") as refused:
        PolicyRegistry.load(
            APPOINTMENTS, store=MemoryJournal([*journal.facts[:i], (epoch, forged)])
        )
    assert refused.value.epoch == epoch


# --- the history is bounded by the head it is given at (ADR-224 §3) ---------------------------


@pytest.mark.parametrize("beyond", [1, 10**9])
def test_a_history_covering_an_epoch_beyond_the_head_is_refused_at_load(beyond: int) -> None:
    """Re-review 2 MINOR-3: an entry whose last epoch lies past the journal head."""
    _world, journal = journaled_world()
    head = len(journal.facts)
    with pytest.raises(ValueError, match="beyond the journal head"):
        PolicyRegistry.load(
            WITHOUT_AGENT,
            store=MemoryJournal(journal.facts),
            appointment_history=((head + beyond, APPOINTMENTS),),
        )
    loaded = PolicyRegistry.load(
        WITHOUT_AGENT, store=MemoryJournal(journal.facts),
        appointment_history=((head, APPOINTMENTS),),
    )  # fmt: skip
    assert loaded.epoch == head


def test_a_removed_actors_later_row_never_rides_the_history() -> None:
    """Re-review 2 MINOR-3, the probe: loaded before the agent's last row, with a history to
    that head; another process then writes the agent's row. The history is never applied past
    the head it was given at: the row fails closed until a history covering it is given."""
    _world, journal = journaled_world()
    facts = list(journal.facts)
    agent_rows = [e for e, f in facts if f.actor == "agent"]
    cut = agent_rows[-1] - 1
    store = MemoryJournal(facts[:cut])
    loaded = PolicyRegistry.load(
        WITHOUT_AGENT, store=store, appointment_history=((cut, APPOINTMENTS),)
    )
    assert loaded.epoch == cut
    store.facts.extend(facts[cut:])  # another process writes on
    assert loaded.snapshot() is None and loaded.epoch == cut
    cause = loaded.unavailable_cause
    assert isinstance(cause, ReplayRefused)
    assert (cause.epoch, cause.reason) == (cut + 1, "appointment_history_not_covering")
    with pytest.raises(StaleRegistry) as stale:
        loaded.require_fresh()
    assert stale.value.__cause__ is loaded.unavailable_cause
    # A row the current appointments allow fails closed too: past the head, the history says
    # nothing, so the registry never guesses.
    other = MemoryJournal(facts[:2])
    early = PolicyRegistry.load(APPOINTMENTS, store=other, appointment_history=((2, APPOINTMENTS),))
    other.facts.extend(facts[2:3])
    assert early.snapshot() is None
    # A new load with a history covering the rows serves them.
    fresh = PolicyRegistry.load(
        WITHOUT_AGENT, store=store, appointment_history=((agent_rows[-1], APPOINTMENTS),)
    )
    assert fresh.snapshot() is not None and fresh.epoch == len(facts)


def test_the_first_history_entry_covering_a_row_judges_it() -> None:
    """Re-review 2 S2: the agent was appointed through epoch 3, removed through epoch 29, and is
    appointed again. Its rows 1-3 are judged by the first entry, not by a later one."""
    _world, journal = journaled_world()
    agent_rows = [e for e, f in journal.facts if f.actor == "agent"]
    assert agent_rows[:3] == [1, 2, 3] and all(e > 29 for e in agent_rows[3:])
    loaded = PolicyRegistry.load(
        APPOINTMENTS,
        store=MemoryJournal(journal.facts),
        appointment_history=((3, APPOINTMENTS), (29, WITHOUT_AGENT)),
    )
    assert loaded.epoch == len(journal.facts)
    with pytest.raises(ReplayRefused) as refused:
        PolicyRegistry.load(
            APPOINTMENTS,
            store=MemoryJournal(journal.facts),
            appointment_history=((2, APPOINTMENTS), (29, WITHOUT_AGENT)),
        )
    assert refused.value.epoch == 3


def test_a_lost_commit_outcome_is_kept_as_the_cause() -> None:
    """Re-review 2 S10 (ADR-223 §5): the registry fails closed on the store's own error, and
    that error, not a generic one, is the cause it reports and chains."""
    lost = StoreUnavailable("the commit outcome is unknown", unknown=True)

    class Losing(MemoryJournal):
        def persist(self, write: PolicyWrite) -> None:
            raise lost

    registry = PolicyRegistry(APPOINTMENTS, store=Losing())
    with pytest.raises(StoreUnavailable):
        registry.record_source_identity("RZ", "src-z", actor="agent", now=T0)
    assert registry.snapshot() is None
    assert registry.unavailable_cause is lost
    with pytest.raises(StaleRegistry) as stale:
        registry.require_fresh()
    assert stale.value.__cause__ is lost
