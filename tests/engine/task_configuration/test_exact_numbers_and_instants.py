"""A non-integer number is stored and hashed as the exact decimal it was written as (a codec
``JsonNumber`` or ``Decimal`` as given; a binary float as its own exact value, never
``repr(float)``), contract-valid integers have no invented maximum, and every instant is an RFC
3339 ``date-time`` (ADR-183 §§9-10)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from engine.codec import owner_digest, parse
from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, RecordState
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import (
    REALM,
    TENANT,
    TaskWorld,
    policy_body,
    program_body,
)

BINARY = "0.1000000000000000055511151231257827021181583404541015625"  # exactly float 0.1


def program(tasks: TaskWorld, temperature: Any, **generation: Any) -> RecordState:
    prompt = tasks.prompt().head.ref
    settings = {"temperature": temperature, "max_output_tokens": 8, "seed": None} | generation
    # Straight to the library: ``TaskWorld.create`` copies through ``json`` (no exact decimal).
    return tasks.configurations.create(
        REALM, PROGRAM_KIND, program_body(prompt, generation=settings), tenant_id=TENANT,
        actor="author", command_id=tasks.command(), operation_id="fixture", now=tasks.tick(),
    )  # fmt: skip


def digest_of(state: RecordState) -> str:
    document = state.head.document()
    subject = document | {"artifact": {k: v for k, v in document["artifact"].items()
                                       if k != "digest"}}  # fmt: skip
    return owner_digest("logical-artifact/1", subject).hex


def test_a_binary_float_is_its_own_exact_decimal(tasks: TaskWorld) -> None:
    state = program(tasks, 0.1)
    stored = state.head.document()["generation"]["temperature"]
    assert stored == Decimal(BINARY) and str(stored) == BINARY
    assert digest_of(state) == state.head.ref["digest"]
    written = program(tasks, Decimal(BINARY))
    assert written.head.ref["digest"] != state.head.ref["digest"]  # other ID, same number
    assert written.head.document()["generation"] == state.head.document()["generation"]
    short = program(tasks, Decimal("0.1"))
    assert short.head.document()["generation"]["temperature"] != stored


@pytest.mark.parametrize("seven", [Decimal("0.7"), parse(b"0.7")])
def test_an_exact_decimal_is_stored_and_hashed_as_written(tasks: TaskWorld, seven: Any) -> None:
    state = program(tasks, seven)
    stored = state.head.document()["generation"]["temperature"]
    assert type(stored) is Decimal and stored == Decimal("0.7")
    assert digest_of(state) == state.head.ref["digest"]
    rounded = program(tasks, 0.7).head.document()["generation"]["temperature"]
    nearest = 0.7  # the binary float nearest 0.7, as its own exact value
    assert rounded == Decimal(nearest) != Decimal("0.7")


@pytest.mark.parametrize("bad", [float("inf"), float("nan"), Decimal("Infinity"), -0.5, "0.5"])
def test_a_non_finite_or_negative_temperature_is_refused(tasks: TaskWorld, bad: Any) -> None:
    found = refusal(lambda: program(tasks, bad))
    assert (found.code, found.pointer) == ("program_schema_invalid", "/generation/temperature")


def test_contract_valid_large_integers_are_accepted(tasks: TaskWorld) -> None:
    large = 2**63 - 1
    state = program(tasks, 0, seed=large)
    assert state.head.document()["generation"]["seed"] == large
    assert digest_of(state) == state.head.ref["digest"]


@pytest.mark.parametrize(
    "instant",
    [
        "20300101T000000Z",
        "2030-W01-1T00:00:00Z",
        "2030-01-01T00Z",
        "2030-01-01T00:00:00,5Z",
        "2030-01-01T00:00:00+0100",
        "2030-01-01 00:00:00Z",
        "2030-01-01T00:00:00",
    ],
)
def test_an_instant_that_is_not_rfc_3339_is_refused(tasks: TaskWorld, instant: str) -> None:
    budget = tasks.budget(model_calls=0, input_tokens=0, output_tokens=0)
    found = refusal(lambda: tasks.create(POLICY_KIND, policy_body(budget, expiry=instant)))
    assert found.code == "policy_expiry_invalid"


@pytest.mark.parametrize(
    "instant", ["2030-01-01T00:00:00Z", "2030-01-01t00:00:00.25z", "2030-01-01T01:00:00+01:00"]
)
def test_an_rfc_3339_instant_is_accepted(tasks: TaskWorld, instant: str) -> None:
    budget = tasks.budget(model_calls=0, input_tokens=0, output_tokens=0)
    assert tasks.create(POLICY_KIND, policy_body(budget, expiry=instant)).head.version == "1"
