"""Every revision of a task policy or model program carries an exact typed expected head that the
library compares with the head inside its lock (packet ``b97``: the admission token never
substitutes for it), and the revalidation of every program a policy cites is judged again inside
the lock at the append (ADR-183 §§3-4). Two threads interleave at the processor judgement, which
runs between the checks and the append."""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from engine.task_configuration import POLICY_KIND, PROGRAM_KIND, ConfigurationRefusal
from tests.engine.task_configuration.support import refusal
from tests.support.task_configuration import REALM, TENANT, TaskWorld, policy_body, unshared

WAIT = 10.0


class PausingProcessor:
    """The fixture processor; once armed, its next judgement pauses until released."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.armed = False
        self.entered = threading.Event()
        self.release = threading.Event()

    def judge(self, realm: str, tenant_id: str, program: Mapping[str, Any], now: datetime) -> str:
        if self.armed:
            self.armed = False
            self.entered.set()
            assert self.release.wait(WAIT)
        judged: str = self.inner.judge(realm, tenant_id, program, now)
        return judged


def interleaved(tasks: TaskWorld, paused: Callable[[], Any], meanwhile: Callable[[], Any]) -> Any:
    """Run ``paused`` in a thread until its processor judgement, run ``meanwhile``, then let
    ``paused`` finish; return its result or its refusal."""
    gate = PausingProcessor(tasks.configurations.processor)
    tasks.configurations.processor = gate
    outcome: list[Any] = []

    def run() -> None:
        try:
            outcome.append(paused())
        except ConfigurationRefusal as refused:
            outcome.append(refused)

    gate.armed = True
    thread = threading.Thread(target=run, name="paused-revision")
    thread.start()
    assert gate.entered.wait(WAIT)
    meanwhile()
    gate.release.set()
    thread.join(WAIT)
    assert not thread.is_alive() and len(outcome) == 1
    return outcome[0]


def revise(tasks: TaskWorld, kind: str, record_id: str, body: Any, expected: Any) -> Any:
    return tasks.configurations.revise(
        REALM, kind, record_id, unshared(body), expected=unshared(expected), tenant_id=TENANT,
        actor="author", command_id=tasks.command(), operation_id="fixture", now=tasks.tick(),
    )  # fmt: skip


def test_a_program_revision_over_a_moved_head_is_refused(tasks: TaskWorld) -> None:
    program = tasks.program()
    v1 = program.head
    a = v1.document() | {"model_id": "a-model"}
    b = v1.document() | {"model_id": "b-model"}
    result = interleaved(
        tasks,
        lambda: revise(tasks, PROGRAM_KIND, program.record_id, a, v1.ref),
        lambda: revise(tasks, PROGRAM_KIND, program.record_id, b, v1.ref),
    )
    assert isinstance(result, ConfigurationRefusal)
    assert (result.kind, result.code) == ("conflict", "program_head_changed")
    state = tasks.configurations.record(REALM, PROGRAM_KIND, program.record_id, tenant_id=TENANT)
    assert state is not None and [v.version for v in state.versions] == ["1", "2"]
    assert state.head.document()["model_id"] == "b-model"


def test_a_policy_revision_over_a_moved_head_is_refused(tasks: TaskWorld) -> None:
    program = tasks.program()
    policy = tasks.create(POLICY_KIND, policy_body(tasks.budget(), [program.head.ref]))
    v1 = policy.head
    a = v1.document() | {"required_review_role": "a-reviewer"}
    b = v1.document() | {"required_review_role": "b-reviewer"}
    result = interleaved(
        tasks,
        lambda: revise(tasks, POLICY_KIND, policy.record_id, a, v1.ref),
        lambda: revise(tasks, POLICY_KIND, policy.record_id, b, v1.ref),
    )
    assert isinstance(result, ConfigurationRefusal) and result.code == "policy_head_changed"
    state = tasks.configurations.record(REALM, POLICY_KIND, policy.record_id, tenant_id=TENANT)
    assert state is not None and state.head.document()["required_review_role"] == "b-reviewer"


def test_a_revision_names_exactly_the_current_head(tasks: TaskWorld) -> None:
    program = tasks.program()
    head = program.head
    for wrong in (None, dict(head.ref) | {"digest": "f" * 64}, dict(head.ref) | {"version": "0"}):
        found = refusal(
            lambda w=wrong: tasks.configurations.revise(
                REALM,
                PROGRAM_KIND,
                program.record_id,
                head.document(),
                expected=w,
                tenant_id=TENANT,
                actor="a",
                command_id=tasks.command(),
                operation_id="f",
                now=tasks.tick(),
            )
        )
        assert found.kind == "conflict"
        assert found.code in ("expected_head_missing", "program_head_changed")


def test_a_receipt_recorded_during_a_policy_check_is_never_missed(tasks: TaskWorld) -> None:
    program = tasks.program()
    body = policy_body(tasks.budget(), [program.head.ref])
    result = interleaved(
        tasks,
        lambda: tasks.create(POLICY_KIND, body),
        lambda: tasks.receipt(program, returned_model_id="synthetic-model-next"),
    )
    assert isinstance(result, ConfigurationRefusal)
    assert (result.kind, result.code, result.pointer) == (
        "conflict",
        "model_program_revalidation_required",
        "/allowed_model_program_refs/0",
    )
    assert tasks.configurations.records(REALM, POLICY_KIND, tenant_id=TENANT) == ()


def test_a_receipt_recorded_during_a_policy_revision_check_is_never_missed(
    tasks: TaskWorld,
) -> None:
    program = tasks.program()
    policy = tasks.create(POLICY_KIND, policy_body(tasks.budget(), [program.head.ref]))
    v1 = policy.head
    body = v1.document() | {"required_review_role": "another-reviewer"}
    result = interleaved(
        tasks,
        lambda: revise(tasks, POLICY_KIND, policy.record_id, body, v1.ref),
        lambda: tasks.receipt(program, returned_model_id="synthetic-model-next"),
    )
    assert isinstance(result, ConfigurationRefusal)
    assert (result.kind, result.code, result.pointer) == (
        "conflict",
        "model_program_revalidation_required",
        "/allowed_model_program_refs/0",
    )
    state = tasks.configurations.record(REALM, POLICY_KIND, policy.record_id, tenant_id=TENANT)
    assert state is not None and [v.version for v in state.versions] == ["1"]
