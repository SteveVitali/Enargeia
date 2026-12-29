"""Incident evidence and transitions run on the operational book's injected clock, never the
caller's timestamps (ADR-223 §7): future-dated evidence is refused, evidence counts only when it
was recorded after the detection, and transition times strictly increase."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime, timedelta

import pytest

from engine.release import FIXTURE, OperationalBook, OperationalRefused
from tests.engine.release.support import T0, BookClock


def record(book, kind, subject, at, outcome="passed"):
    return book.record(kind, subject, FIXTURE, observed=True, outcome=outcome, observer_id="op",
                       at=at, evidence_refs=("e",))  # fmt: skip


def to_canary(book):
    book.detect("inc-1", "release-A", "P0", "op")
    for state in ("contained", "assessed", "recovering", "scoped_canary"):
        book.advance("inc-1", state, "op", evidence_class=FIXTURE)


def test_future_dated_evidence_is_refused():
    """Re-review MINOR-2: the probe's canary and review dated 30 days ahead."""
    clock = BookClock()
    book = OperationalBook(clock)
    future = clock.now + timedelta(days=30)
    for kind, subject in (("canary", "release-A"), ("incident_review", "inc-1")):
        with pytest.raises(OperationalRefused, match="time_in_future"):
            record(book, kind, subject, future)
    assert book.records() == ()


def test_evidence_recorded_before_the_detection_never_resolves_it():
    """Re-review MINOR-2: whatever its ``at``, a canary recorded before the incident."""
    clock = BookClock()
    book = OperationalBook(clock)
    record(book, "canary", "release-A", clock.now)
    record(book, "incident_review", "inc-1", clock.now)
    to_canary(book)
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)


def test_a_review_counts_only_when_recorded_after_the_canary():
    clock = BookClock()
    book = OperationalBook(clock)
    to_canary(book)
    review = record(book, "incident_review", "inc-1", T0 + timedelta(hours=3))
    canary = record(book, "canary", "release-A", T0)
    with pytest.raises(OperationalRefused, match="review_unobserved"):
        book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)
    again = record(book, "incident_review", "inc-1", T0)
    done = book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)
    assert (
        done.resolved_on == (canary.sequence, again.sequence) and review.sequence < canary.sequence
    )


def test_a_later_failure_withdraws_a_pass_by_recording_order_not_by_its_time():
    """Re-review RR5: a failure of another class, recorded after the pass but dated before it,
    still withdraws it (the latest record at the class stays the pass)."""
    book = OperationalBook(BookClock())
    record(book, "canary", "r", T0 + timedelta(hours=2))
    assert book.passes("canary", "r", FIXTURE)
    book.record("canary", "r", "design", observed=False, outcome="failed", observer_id="p",
                at=T0 + timedelta(hours=1))  # fmt: skip
    assert not book.passes("canary", "r", FIXTURE)


def test_the_last_record_before_the_detection_never_counts():
    """The canary recorded just before the detection is not after it (``>``, not ``>=``)."""
    clock = BookClock()
    book = OperationalBook(clock)
    record(book, "canary", "release-A", T0)
    to_canary(book)
    record(book, "incident_review", "inc-1", T0)
    with pytest.raises(OperationalRefused, match="canary_unobserved"):
        book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)


def test_transitions_are_stamped_by_the_books_clock_and_strictly_increase():
    clock = BookClock()
    book = OperationalBook(clock)
    book.detect("inc-1", "release-A", "P0", "op")
    moved = book.advance("inc-1", "contained", "op", evidence_class=FIXTURE)
    assert [t for _, t, _ in moved.history] == sorted({t for _, t, _ in moved.history})
    assert moved.history[-1][1] == clock.now
    clock.set(clock.now - timedelta(days=1))  # the clock is set back
    with pytest.raises(OperationalRefused, match="transition_time_not_after"):
        book.advance("inc-1", "assessed", "op", evidence_class=FIXTURE)
    still = OperationalBook(BookClock(step=timedelta(0)))
    still.detect("inc-2", "release-A", "P0", "op")
    with pytest.raises(OperationalRefused, match="transition_time_not_after"):
        still.advance("inc-2", "contained", "op", evidence_class=FIXTURE)


@pytest.mark.parametrize("answer", [datetime(2026, 12, 28, 12, 0), "now", None])
def test_a_clock_that_answers_no_aware_instant_is_refused(answer):
    book = OperationalBook(lambda: answer)  # type: ignore[arg-type,return-value]
    with pytest.raises(OperationalRefused, match="clock_invalid"):
        book.detect("inc-1", "release-A", "P0", "op")


def test_the_default_clock_is_utc_now():
    book = OperationalBook()
    before = datetime.now().astimezone()
    incident = book.detect("inc-1", "release-A", "P0", "op")
    assert incident.history[0][1] >= before and incident.history[0][1].utcoffset() is not None


class _ReleaseHook:
    """The book's lock, wrapped: once ``armed`` is set and the lock is next released, it runs
    ``then`` (outside the lock), as another thread would between two critical sections."""

    def __init__(self) -> None:
        self._inner = threading.Lock()
        self.armed = False
        self.then: Callable[[], None] = lambda: None

    def __enter__(self) -> None:
        self._inner.acquire()

    def __exit__(self, *exc: object) -> None:
        self._inner.release()
        if self.armed:
            self.armed = False
            self.then()


def test_a_resolution_is_never_stamped_before_the_evidence_it_relies_on():
    """Re-review 2 MINOR-5: a canary and review recorded right after the resolution's clock
    reading never resolve it, since the lookup and the stamp are one critical section."""
    clock = BookClock()
    book = OperationalBook(clock)
    to_canary(book)
    hook = _ReleaseHook()
    book._lock = hook  # type: ignore[assignment]
    hook.then = lambda: (record(book, "canary", "release-A", T0),
                         record(book, "incident_review", "inc-1", T0))  # fmt: skip
    hook.armed = True
    try:
        moved = book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)
    except OperationalRefused as refused:
        assert refused.code == "canary_unobserved"
        moved = book.advance("inc-1", "resolved", "op", evidence_class=FIXTURE)
    stamped = moved.history[-1][1]
    relied = [r for r in book.records() if r.sequence in moved.resolved_on]
    assert len(relied) == 2 and all(r.recorded_at < stamped for r in relied)
