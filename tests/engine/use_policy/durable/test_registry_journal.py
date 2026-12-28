"""The registry journal without a database (ADR-219): every write is one fact in epoch order, a
registry loaded from the facts equals the one that wrote them, and a journal the history cannot
take is refused whole."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta, timezone

import pytest

from engine.use_policy import (
    IN_PROCESS,
    UNSTORED_WRITES,
    CustomerEntitlement,
    Delegation,
    HistoryError,
    PolicyRegistry,
    PolicyWrite,
    RecordError,
    SourceHold,
)
from engine.use_policy.registry_facts import FACT_KINDS, RegistryFact, SourceIdentity
from tests.support.policy_store import MemoryJournal, record_every_kind, state_fingerprint
from tests.support.use_policy import APPOINTMENTS, T0, World, durable_registries


def journal_world() -> tuple[World, MemoryJournal]:
    journal = MemoryJournal()
    with durable_registries(lambda: journal):
        world = World()
    record_every_kind(world)
    return world, journal


def test_every_write_is_one_fact_in_epoch_order_and_every_kind_is_kept() -> None:
    world, journal = journal_world()
    assert [epoch for epoch, _ in journal.facts] == list(range(1, world.registry.epoch + 1))
    assert {fact.kind for _, fact in journal.facts} == set(FACT_KINDS)
    assert UNSTORED_WRITES == ()


def test_a_loaded_registry_equals_the_one_that_wrote_the_journal() -> None:
    world, journal = journal_world()
    loaded = PolicyRegistry.load(APPOINTMENTS, store=MemoryJournal(journal.facts))
    assert state_fingerprint(loaded) == state_fingerprint(world.registry)
    assert loaded.snapshot() is not None


def test_refresh_applies_only_the_writes_after_the_registrys_epoch() -> None:
    world, journal = journal_world()
    half = world.registry.epoch // 2
    behind = PolicyRegistry.load(APPOINTMENTS, store=MemoryJournal(journal.facts[:half]))
    assert behind.epoch == half
    behind._store.facts[:] = journal.facts  # the other registry's later writes arrive
    assert behind.refresh() == world.registry.epoch
    assert state_fingerprint(behind) == state_fingerprint(world.registry)


def test_a_registry_behind_the_journal_cannot_write() -> None:
    _, journal = journal_world()
    stale = PolicyRegistry.load(APPOINTMENTS, store=MemoryJournal(journal.facts[:1]))
    stale._store.facts[:] = journal.facts
    with pytest.raises(Exception, match="refresh"):
        stale.record_source_identity("R2", "source-2", actor="agent", now=T0)
    assert stale.epoch == 1


def test_a_journal_that_skips_an_epoch_is_refused_whole() -> None:
    _, journal = journal_world()
    gapped = MemoryJournal([journal.facts[0], *((e + 1, f) for e, f in journal.facts[1:])])
    registry = PolicyRegistry(APPOINTMENTS, store=gapped)
    with pytest.raises(HistoryError, match="skips"):
        registry.refresh()
    assert registry.epoch == 0 and registry.history("resource", "R1") == ()


def _swap(journal: MemoryJournal, index: int, fact: RegistryFact) -> MemoryJournal:
    facts = list(journal.facts)
    facts[index] = (facts[index][0], fact)
    return MemoryJournal(facts)


def _index(journal: MemoryJournal, kind: str) -> int:
    return next(i for i, (_, f) in enumerate(journal.facts) if f.kind == kind)


@pytest.mark.parametrize(
    "forge",
    [
        pytest.param(lambda f: replace(f, version_key=f.version_key + "x"), id="identity"),
        pytest.param(lambda f: replace(f, object_id="R9"), id="object"),
    ],
)
@pytest.mark.parametrize(
    "kind", ["F1.LifecycleTransition", "registry.SourceHold", "F1.ExceptionCase", "F1.FieldPolicy"]
)
def test_a_fact_out_of_place_is_refused_and_nothing_is_applied(kind: str, forge: object) -> None:
    _, journal = journal_world()
    index = _index(journal, kind)
    forged = forge(journal.facts[index][1])  # type: ignore[operator]
    registry = PolicyRegistry(APPOINTMENTS, store=_swap(journal, index, forged))
    with pytest.raises((HistoryError, RecordError)):
        registry.refresh()
    assert registry.epoch == 0


def test_a_replayed_fact_is_refused() -> None:
    """The same decision fact twice (a duplicated journal row) is refused: versions are
    immutable and a new version supersedes the current one."""
    _, journal = journal_world()
    index = _index(journal, "F1.AdmissionDecision")
    facts = [*journal.facts[: index + 1], (index + 2, journal.facts[index][1])]
    registry = PolicyRegistry(APPOINTMENTS, store=MemoryJournal(facts))
    with pytest.raises(HistoryError):
        registry.refresh()


def test_a_transition_from_another_state_is_refused() -> None:
    _, journal = journal_world()
    index = _index(journal, "F1.LifecycleTransition")
    fact = journal.facts[index][1]
    body = {**fact.body, "from_state": "qualified"}
    registry = PolicyRegistry(APPOINTMENTS, store=_swap(journal, index, replace(fact, body=body)))
    with pytest.raises(HistoryError, match="transition from"):
        registry.refresh()


def test_a_store_without_a_journal_cannot_load() -> None:
    with pytest.raises(TypeError, match="no registry journal"):
        PolicyRegistry.load(APPOINTMENTS, store=IN_PROCESS)


# -- the facts and the registry's own closed forms ---------------------------------------


def test_the_registry_types_round_trip_through_their_closed_form() -> None:
    _, journal = journal_world()
    for _, fact in journal.facts:
        value = fact.decode()
        if isinstance(value, Delegation | SourceHold | CustomerEntitlement | SourceIdentity):
            assert type(value).from_json(value.to_json()) == value


@pytest.mark.parametrize(
    "change",
    [
        pytest.param(lambda b: {**b, "extra": 1}, id="extra-member"),
        pytest.param(lambda b: {k: v for k, v in b.items() if k != "reason"}, id="missing"),
        pytest.param(lambda b: {**b, "protected": "no"}, id="wrong-type"),
        pytest.param(lambda b: {**b, "acts": ["serve", "derive"]}, id="unsorted-set"),
        pytest.param(lambda b: {**b, "installed_at": "2030-01-01T00:00:00"}, id="naive-time"),
    ],
)
def test_a_registry_type_refuses_any_other_shape(change: object) -> None:
    hold = SourceHold("H1", frozenset(), frozenset({"serve"}), "synthetic", False, "agent", T0)
    with pytest.raises(RecordError):
        SourceHold.from_json(change(hold.to_json()))  # type: ignore[operator]


@pytest.mark.parametrize(
    ("kw", "match"),
    [
        ({"kind": "registry.Other"}, "unknown registry fact kind"),
        ({"actor": ""}, "actor"),
        ({"purpose_class": None, "kind": "F1.AdmissionDecision"}, "purpose class"),
        ({"purpose_class": "general"}, "purpose class"),
        ({"reviewer": "reviewer"}, "reviewer"),
    ],
)
def test_a_fact_states_exactly_its_kinds_facts(kw: dict[str, object], match: str) -> None:
    base: dict[str, object] = {
        "kind": "registry.SourceIdentity", "object_id": "R1", "version_key": "s1",
        "body": {"resource_id": "R1", "source_id": "s1"}, "actor": "agent", "recorded_at": T0,
    }  # fmt: skip
    with pytest.raises(RecordError, match=match):
        RegistryFact(**{**base, **kw})  # type: ignore[arg-type]


def test_a_fact_records_its_time_in_utc() -> None:
    local = T0.astimezone(timezone(timedelta(hours=5)))
    fact = RegistryFact("registry.SourceIdentity", "R1", "s1",
                        {"resource_id": "R1", "source_id": "s1"}, "agent", local)  # fmt: skip
    assert fact.recorded_at == T0 and fact.recorded_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize(("fact", "epoch"), [(True, None), (False, 1), (True, 0)])
def test_a_registry_write_carries_its_fact_and_a_positive_epoch(
    fact: bool, epoch: int | None
) -> None:
    value = RegistryFact(
        "registry.SourceIdentity", "R1", "s1", {"resource_id": "R1", "source_id": "s1"}, "agent",
        T0,
    )  # fmt: skip
    with pytest.raises(ValueError, match="epoch"):
        PolicyWrite((), T0, fact=value if fact else None, epoch=epoch)
