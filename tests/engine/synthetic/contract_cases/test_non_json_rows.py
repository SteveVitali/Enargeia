"""A row that is not plain JSON is reported through the adapter, never raised and never hashed
first: lone surrogates, cycles, shared containers and integers beyond the interpreter's
integer-string limit. Each slow case is bounded (a child process or
``tests.support.deadlines.time_limit``). ADR-026, ADR-028."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import textwrap
from typing import Any

from engine import schemas, synthetic
from engine.synthetic import contract_cases, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS, check_contract_cases
from tests.engine.synthetic.support import FakeFixture, leaves, set_leaf
from tests.support.contract_cases import case_row
from tests.support.deadlines import output_after_ready, time_limit
from tests.support.paths import REPO_ROOT

HEX64 = re.compile(r"^[a-f0-9]{64}$")


def _replace_first_digest(node: Any) -> bool:
    """Replace the first 64-hex digest string under ``node`` by 64 lone surrogates."""
    items = node.items() if isinstance(node, dict) else enumerate(node)
    for key, value in list(items):
        if isinstance(value, str) and HEX64.match(value):
            node[key] = "\ud800" * 64
            return True
        if isinstance(value, dict | list) and _replace_first_digest(value):
            return True
    return False


# The child's imports are built from the module objects, so a move cannot leave it importing a
# path that no longer exists.
SHARED_ROW = (
    "import json\n"
    "import time\n"
    f"from {schemas.__name__} import schema_validator\n"
    f"from {contract_cases.__name__} import check_contract_cases\n"
    f"from {review_journey.__name__} import load_journey\n"
    f"from {synthetic.__name__} import REALM\n"
    f"from {FakeFixture.__module__} import FakeFixture\n"
) + textwrap.dedent(
    """
    schema_validator()
    fixture = load_journey(realm=REALM)
    shared = []
    for _ in range(40):
        shared = [shared, shared]

    def mutate(selector, value):
        if selector == "/schema_instance_checks":
            value[0]["instance"]["shared"] = shared

    print("ready", flush=True)
    start = time.monotonic()
    report = check_contract_cases(FakeFixture(fixture, mutate=mutate))
    body = [p.detail for p in report.problems if p.code == "body"]
    print(json.dumps([report.passed, body, round(time.monotonic() - start, 3)]), flush=True)
    """
)


def test_the_adapter_reports_a_surrogate_forged_body(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A body whose digest string is replaced by lone surrogates is reported as non-JSON, never
    raised as ``UnicodeEncodeError`` (the digest of ``view-permit-0007`` is on a ``pattern`` path).
    ADR-026."""
    case = next(a for a in CASE_ASSIGNMENTS if a.case_id == "view-permit-0007")

    def forge(selector: str, value: Any) -> None:
        if selector == "/x_review_journey":
            assert _replace_first_digest(value["artifacts"][case.index]["instance"])

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=forge))
    assert not report.passed
    problems = [(p.code, p.case) for p in report.problems]
    assert set(problems) == {("body", case.case_selector)}
    outcome = report.outcome("view-permit-0007")
    assert outcome.result is None
    assert any("lone surrogate" in p.detail for p in outcome.problems)


def test_the_adapter_reports_a_cyclic_forged_body(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A cyclic body is reported and the adapter terminates. ADR-026."""

    def forge(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            value[0]["instance"]["self"] = value[0]["instance"]

    with time_limit(20):
        report = check_contract_cases(FakeFixture(journey_fixture, mutate=forge))
    assert not report.passed
    assert {(p.code, p.case) for p in report.problems} == {("body", "/schema_instance_checks/0")}
    assert any("cyclic" in p.detail for p in report.problems)


def test_a_shared_container_row_is_refused_quickly_through_the_adapter() -> None:
    """A row of 40 levels of shared containers is refused as non-plain JSON before it is hashed, in
    a child process (hashing first took 9.9 s for 24 levels and never finished for 40). ADR-028,
    second-audit finding 3."""
    with subprocess.Popen(
        [sys.executable, "-c", SHARED_ROW], stdout=subprocess.PIPE, text=True, cwd=REPO_ROOT
    ) as process:
        output = output_after_ready(process, "a 40-level shared row through the adapter")
    passed, body, _seconds = json.loads(output)
    assert passed is False and len(body) == 1
    prefix = "row is not a plain JSON value: "
    assert body[0].startswith(prefix) and body[0].endswith("(shared)")
    assert body[0].removeprefix(prefix).startswith(f"/instance/shared{'/0' * 39}/1: ")


def test_shared_row_writer_can_finish_before_parent_reads(monkeypatch):
    """The shared-row case holds when the child has already finished writing before the parent reads
    its output (forced read-ahead), with the same JSON and path assertions."""
    popen = subprocess.Popen

    def already_complete(*args, **kwargs):
        process = popen(*args, **kwargs)
        try:
            process.wait(timeout=60)
        except BaseException:
            process.kill()
            process.wait()
            raise
        return process

    monkeypatch.setattr(subprocess, "Popen", already_complete)
    test_a_shared_container_row_is_refused_quickly_through_the_adapter()


def test_an_over_long_integer_body_is_reported_by_the_adapter(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    """A 5000-digit integer in a body is reported as exceeding the interpreter's integer-string
    limit, never raised as ``ValueError``. ADR-028, second-audit finding 4."""
    case = "/schema_instance_checks/0"
    pointer, _ = next(leaves(case_row(journey_fixture, case)["instance"]))

    def mutate(selector: str, value: Any) -> None:
        if selector == "/schema_instance_checks":
            set_leaf(value[0]["instance"], pointer, 10**5000)

    report = check_contract_cases(FakeFixture(journey_fixture, mutate=mutate))
    assert [(p.code, p.case, p.detail) for p in report.problems] == [
        ("body", case, f"row is not a plain JSON value: /instance{pointer}: "
         "integer exceeds the interpreter's integer-string limit (ADR-028)")
    ]  # fmt: skip
