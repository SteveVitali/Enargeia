"""The three lists of service functions agree: catalog roles, capability envelopes, database roles.

``engine.security.SERVICE_ROLES`` (the G3 role catalog's service functions),
``engine.security.CAPABILITIES`` (one declared envelope per function) and
``engine.database.isolation.RUNTIME_FUNCTIONS`` (one runtime database role per function) are
written separately. Every service function has exactly one envelope, and every one except the
short privileged sessions (``PRIVILEGED_FUNCTIONS``: deployer, database owner) has exactly one
runtime role. See FOUNDATION-SRC-28.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

import pytest

from engine.database.isolation import RUNTIME_FUNCTIONS
from engine.security import CAPABILITIES, PRIVILEGED_FUNCTIONS, SERVICE_ROLES


def function_list_problems(
    service_roles: Collection[str],
    capabilities: Iterable[str],
    privileged: Collection[str],
    runtime: Collection[str],
) -> list[str]:
    """Where the three lists disagree (empty when they agree)."""
    problems: list[str] = []
    roles, envelopes, special = set(service_roles), set(capabilities), set(privileged)
    if envelopes != roles:
        problems.append(f"capability envelopes differ from service roles: {envelopes ^ roles}")
    if not special <= roles:
        problems.append(f"privileged functions outside the service roles: {special - roles}")
    expected = roles - special
    if set(runtime) != expected:
        problems.append(
            f"runtime roles differ from unprivileged service roles: {set(runtime) ^ expected}"
        )
    if len(set(runtime)) != len(runtime):
        problems.append("a runtime role is listed twice")
    return problems


def test_service_roles_envelopes_and_runtime_roles_agree() -> None:
    """Each service function has one envelope and, unless privileged, one runtime role."""
    assert SERVICE_ROLES and RUNTIME_FUNCTIONS
    assert (
        function_list_problems(SERVICE_ROLES, CAPABILITIES, PRIVILEGED_FUNCTIONS, RUNTIME_FUNCTIONS)
        == []
    )


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        pytest.param(
            {"capabilities": set(CAPABILITIES) - {"parser"}},
            "capability envelopes",
            id="missing-envelope",
        ),
        pytest.param(
            {"service_roles": SERVICE_ROLES | {"indexer"}},
            "capability envelopes",
            id="new-role-without-envelope",
        ),
        pytest.param(
            {"runtime": (*RUNTIME_FUNCTIONS, "deployer")},
            "runtime roles differ",
            id="privileged-runtime-role",
        ),
        pytest.param(
            {"runtime": RUNTIME_FUNCTIONS[1:]}, "runtime roles differ", id="missing-runtime-role"
        ),
        pytest.param(
            {"runtime": (*RUNTIME_FUNCTIONS, RUNTIME_FUNCTIONS[0])},
            "listed twice",
            id="duplicate-runtime-role",
        ),
        pytest.param(
            {"privileged": PRIVILEGED_FUNCTIONS | {"operator"}},
            "privileged functions outside",
            id="unknown-privileged",
        ),
    ],
)
def test_a_seeded_drift_between_the_lists_is_reported(
    change: dict[str, object], expected: str
) -> None:
    """Seeded controls: each kind of drift between the three lists is reported."""
    lists: dict[str, object] = {
        "service_roles": SERVICE_ROLES,
        "capabilities": CAPABILITIES,
        "privileged": PRIVILEGED_FUNCTIONS,
        "runtime": RUNTIME_FUNCTIONS,
    }
    lists.update(change)
    problems = function_list_problems(**lists)  # type: ignore[arg-type]
    assert any(expected in p for p in problems), problems
