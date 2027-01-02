"""The order of TX-P, and that each of its questions stops it alone (ADR-325, ADR-330), with the
database and the other owners scripted. What is written is in ``test_publication_pg.py``."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Bounds
from engine.generation_releases import Published, behind, publication, publish
from tests.support.canonical_commits import EPOCH, TENANT
from tests.support.generation_releases import HOME, PUBLISHER, example, release_gates

AT = datetime(2026, 11, 12, 13, tzinfo=UTC)
CUT, RELEASE = (("A", 2), ("B", 2)), "fixture-release-1"
EPOCHS = {"A": EPOCH, "B": EPOCH, HOME: EPOCH}
ORDER = ["rows", "locks", "scope", "head", "clock", "uses", "repairs", "key", "covered", "vector",
         "job", "clock"]  # fmt: skip


class Script:
    """Everybody that ``publish`` asks: what each says, and the order in which they were asked."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.asked: list[str] = []
        self.refusing = ""
        self.coherent = True
        self.before: Published | None = None
        self.head = SimpleNamespace(release_id=None, revision=0, cuts=())
        self.written: list[Any] = []
        self.judged_at: Any = None
        names = {
            "_require_whole": ("rows", ()), "scope_epochs": ("locks", EPOCHS),
            "_require_own_scope": ("scope", None), "held_cuts": ("repairs", ()),
            "require_covered": ("covered", None),
        }  # fmt: skip
        for name, (word, said) in names.items():
            monkeypatch.setattr(publication, name, lambda *_, w=word, s=said, **__: self.say(w, s))
        monkeypatch.setattr(publication, "read_head", lambda *_, lock: self.say("head", self.head))
        monkeypatch.setattr(publication, "database_now", lambda conn: self.now())
        monkeypatch.setattr(publication, "require_served", self.served)
        monkeypatch.setattr(publication, "_published", lambda *_: self.say("key", self.before))
        monkeypatch.setattr(publication, "validate_vector", lambda *_: self.say(
            "vector", SimpleNamespace(coherent=self.coherent)))  # fmt: skip
        monkeypatch.setattr(publication, "_write", self.write)

    def say(self, word: str, said: Any) -> Any:
        self.asked.append(word)
        if word == self.refusing:
            raise CommitRefusal(f"{word}_refused", "forbidden")
        return said

    def now(self) -> datetime:
        self.asked.append("clock")
        return AT + timedelta(minutes=self.asked.count("clock"))

    def served(self, gates: Any, tenant: str, bindings: Any, epochs: Any, now: datetime) -> None:
        self.judged_at = now
        self.say("uses", None)

    def write(self, conn: Any, tenant: str, publisher: Any, manifest: Any, *rest: Any) -> Any:
        self.written.append((manifest, rest))
        return Published(manifest["release_id"], 1, False)

    def authorize(self, epoch: int) -> Any:
        assert epoch == EPOCH
        return self.say("job", {
            "attempt_id": "attempt-2", "scope_id": HOME, "job_id": "job-2", "fence": 4,
            "cancellation_scope_id": "c", "cancellation_generation": 0,
        })  # fmt: skip

    def publish(self) -> Published:
        nobody: Any = None
        held: Any = SimpleNamespace(vector=CUT)
        candidate: Any = SimpleNamespace(candidate=example() | {"expected_prior_release": None})
        return publish(
            nobody, TENANT, held, candidate, PUBLISHER, release_gates(),
            authorize=self.authorize, deadline=AT, bounds=Bounds(),
        )  # fmt: skip


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Script:
    return Script(monkeypatch)


def refused(script: Script) -> str:
    with pytest.raises(CommitRefusal) as caught:
        script.publish()
    assert script.written == []
    return caught.value.code


def test_everybody_is_asked_after_the_locks_and_the_job_last(
    script: Script, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The uses are judged at a moment after every wait; the release begins after the job's word."""
    monkeypatch.setattr(publication, "manifest_problem", lambda manifest: None)
    done = script.publish()
    assert script.asked == ORDER and done == Published(RELEASE, 1, False)
    ((manifest, rest),) = script.written
    assert script.judged_at == AT + timedelta(minutes=1)
    assert rest[1] == 0 and rest[3] == AT + timedelta(minutes=2)
    (own,) = manifest["publish_attempt"]["participants"]
    assert (own["job_id"], own["fence"]) == ("job-2", 4)


@pytest.mark.parametrize("word", sorted({*ORDER} - {"clock", "head", "key", "vector"}))
def test_each_refusal_stops_it_before_anything_is_written(script: Script, word: str) -> None:
    script.refusing = word
    assert refused(script) == f"{word}_refused"
    assert script.asked == ORDER[: ORDER.index(word) + 1]


def test_the_head_and_the_vector_stop_it_too(script: Script) -> None:
    script.coherent = False
    assert refused(script) == "vector_not_coherent"
    script.coherent = True
    script.head = SimpleNamespace(release_id="release-0", revision=3, cuts=(("A", 1),))
    assert refused(script) == "stale_head"
    script.head = SimpleNamespace(release_id=None, revision=0, cuts=(("A", 3),))
    assert refused(script) == "generation_superseded"


@pytest.mark.parametrize(
    ("vector", "head", "expected"),
    [(CUT, (), False), (CUT, CUT, False), ((("A", 3), ("B", 2)), CUT, False),
     ((*CUT, ("C", 1)), CUT, False), ((("A", 1), ("B", 9)), CUT, True),
     (CUT[:1], CUT, True), (CUT, (*CUT, ("C", 0)), True)],
)  # fmt: skip
def test_a_vector_is_behind_with_one_earlier_or_missing_scope(
    vector: Any, head: Any, expected: bool
) -> None:
    assert behind(vector, head) is expected


def test_what_was_published_before_is_answered_whatever_is_served_since(script: Script) -> None:
    script.before = Published(RELEASE, 1, True)
    script.head = SimpleNamespace(release_id="release-9", revision=9, cuts=(("A", 9),))
    assert script.publish() == script.before and script.written == []
