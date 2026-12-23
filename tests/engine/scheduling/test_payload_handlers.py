"""One ``acquire`` handler composed of several owners by payload prefix (D-DISC02-3 (a)): each
job reaches exactly its own owner; a payload no owner claims is a known no-effect attempt, never
a guessed owner; overlapping prefixes are refused at construction (ADR-152)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import pytest

from engine.execution import AttemptOutcome, Claim, Usage
from engine.scheduling import PayloadHandlers


@dataclass
class Owner:
    name: str
    ran: list[str] = field(default_factory=list)

    def reservation(self, job: Any) -> Usage:
        return Usage.of(attempts=1, requests=3 if self.name == "a" else 5)

    def run(self, job: Any, claim: Claim, heartbeat: Any) -> AttemptOutcome:
        self.ran.append(job.job_id)
        return AttemptOutcome(claim.attempt_id, "committed", None, Usage.of(attempts=1))


@dataclass
class Job:
    job_id: str
    spec: dict[str, Any]


def _claim() -> Claim:
    return Claim("job", "attempt-1", 1, datetime(2030, 1, 1, tzinfo=UTC), 1)


def test_each_job_reaches_its_own_owner() -> None:
    a, b = Owner("a"), Owner("b")
    handlers = PayloadHandlers({"discovery-iteration:": a, "acquisition-run:": b})
    job = Job("j1", {"payload_ref": "acquisition-run:synthetic/run-1"})
    assert handlers.reservation(job) == Usage.of(attempts=1, requests=5)  # type: ignore[arg-type]
    handlers.run(job, _claim(), lambda: datetime.now(UTC))  # type: ignore[arg-type]
    assert (a.ran, b.ran) == ([], ["j1"])


def test_an_unclaimed_payload_is_a_known_no_effect() -> None:
    owner = Owner("a")
    handlers = PayloadHandlers({"discovery-iteration:": owner})
    job = Job("j2", {"payload_ref": "publication:x"})
    outcome = handlers.run(job, _claim(), lambda: datetime.now(UTC))  # type: ignore[arg-type]
    assert (outcome.effect_state, outcome.failure_class) == ("known_no_effect", "payload")
    assert owner.ran == []


@pytest.mark.parametrize(
    "prefixes",
    [pytest.param(("a:", "a:b"), id="overlap"), pytest.param(("",), id="empty")],
)
def test_ambiguous_prefixes_are_refused(prefixes: tuple[str, ...]) -> None:
    with pytest.raises(ValueError):
        PayloadHandlers({p: Owner(p) for p in prefixes})
