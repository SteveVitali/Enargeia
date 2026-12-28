"""The compatibility matrix: historical pins are candidates, the actual lock, runtime,
installation, database and roles are what is verified, at an exact evidence class (OPS04 AC1)."""

from __future__ import annotations

import pytest

from engine.release import (
    CANDIDATES,
    FIXTURE,
    STAGING,
    CompatibilityRefused,
    RoleObservation,
    build_matrix,
    observe_installed,
    observe_runtime,
    require_canonical_authority,
    require_verified,
)
from engine.release.compatibility import locked_packages
from tests.support.paths import REPO_ROOT

LOCK = b"""version = 1
[[package]]
name = "django"
version = "5.2.19"
[[package]]
name = "psycopg"
version = "3.3.8"
[[package]]
name = "gunicorn"
version = "26.0.0"
"""
INSTALLED = {"django": "5.2.19", "psycopg": "3.3.8", "gunicorn": "26.0.0"}
DATABASE = {"postgresql": "18", "postgis": "3.6.1"}


def matrix(**changes):
    arguments = {
        "lock": LOCK,
        "python_version_file": "3.13.18\n",
        "runtime": "3.13.18",
        "installed": INSTALLED,
        "database": DATABASE,
        "roles": (RoleObservation("enargeia_writer", True, False, False),),
        "configuration": {"origin": "https://example.invalid"},
    }
    return build_matrix(**(arguments | changes))


def state(m, component):
    entry = m.entry(component)
    return (entry.state, entry.reason)


def test_the_historical_pins_are_candidates_only():
    assert {c.component: c.pin for c in CANDIDATES} == {
        "python": "3.13.18", "django": "5.2.19", "gunicorn": "27.0.0", "psycopg": "3.3.8",
        "mfa": "1.18.1", "postgresql": "18", "postgis": "3.6",
    }  # fmt: skip


def test_each_component_is_judged_by_what_was_observed():
    m = matrix()
    assert state(m, "python") == ("verified", None)
    assert state(m, "django") == ("verified", None)
    assert state(m, "psycopg") == ("verified", None)
    assert state(m, "gunicorn") == ("mismatch", "lock_differs_from_candidate")
    assert state(m, "mfa") == ("candidate_only", "distribution_unselected")
    assert state(m, "postgresql") == ("verified", None)
    assert state(m, "postgis") == ("verified", None)
    assert state(m, "role:enargeia_writer") == ("verified", None)
    assert m.evidence_class == FIXTURE and len(m.lock_digest) == 64


def test_an_unlocked_or_uninstalled_package_is_never_verified():
    m = matrix(lock=b"version = 1\n", installed={})
    assert state(m, "django") == ("candidate_only", "not_locked")
    m = matrix(installed={"django": None, "psycopg": "3.3.9"})
    assert state(m, "django") == ("unknown", "not_installed")
    assert state(m, "psycopg") == ("mismatch", "installed_differs_from_lock")


def test_the_runtime_must_be_the_candidate_and_the_declared_version():
    assert state(matrix(runtime="3.13.17"), "python") == (
        "mismatch", "observed_differs_from_candidate",
    )  # fmt: skip
    assert state(matrix(python_version_file="3.13.17"), "python") == (
        "mismatch", "declared_differs_from_observed",
    )  # fmt: skip
    assert state(matrix(runtime=None), "python") == ("unknown", "unobserved")


def test_the_database_major_and_the_extension_series_are_exact():
    assert state(matrix(database={"postgresql": "17", "postgis": "3.6"}), "postgresql")[0] == (
        "mismatch"
    )
    assert state(matrix(database={"postgresql": "18", "postgis": "3.60"}), "postgis")[0] == (
        "mismatch"
    )
    assert state(matrix(database=None), "postgresql") == ("unknown", "unobserved")


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (RoleObservation("r", True, True, False), ("mismatch", "role_superuser")),
        (RoleObservation("r", True, False, True), ("mismatch", "role_bypasses_rls")),
        (RoleObservation("r", False, False, False), ("unknown", "role_absent")),
    ],
)
def test_a_role_that_could_bypass_row_security_is_not_verified(role, expected):
    assert state(matrix(roles=(role,)), "role:r") == expected


def test_a_secret_value_in_configuration_is_a_mismatch_and_is_never_recorded():
    m = matrix(configuration={"database_password": "hunter2", "api_token": None})
    assert state(m, "config:database_password") == (
        "mismatch", "secret_value_in_configuration:name",
    )  # fmt: skip
    assert "hunter2" not in repr(m.wire())
    assert state(m, "config:api_token") == ("verified", None)


def test_reliance_needs_every_component_verified_at_the_exact_class():
    m = matrix()
    require_verified(m, ("python", "django", "postgresql"), evidence_class=FIXTURE)
    with pytest.raises(CompatibilityRefused, match="component_mismatch: gunicorn"):
        require_verified(m, ("django", "gunicorn"), evidence_class=FIXTURE)
    with pytest.raises(CompatibilityRefused, match="component_candidate_only: mfa"):
        require_verified(m, ("mfa",), evidence_class=FIXTURE)
    with pytest.raises(CompatibilityRefused, match="component_absent"):
        require_verified(m, ("duckdb",), evidence_class=FIXTURE)
    with pytest.raises(CompatibilityRefused, match="evidence_class_mismatch"):
        require_verified(m, ("python",), evidence_class=STAGING)


def test_only_postgresql_holds_canonical_authority():
    assert require_canonical_authority("postgresql").canonical_authority is True
    for plane in ("duckdb", "growth"):
        with pytest.raises(CompatibilityRefused, match="plane_not_canonical"):
            require_canonical_authority(plane)
    with pytest.raises(CompatibilityRefused, match="plane_unknown"):
        require_canonical_authority("sqlite")


def test_the_matrix_digest_changes_with_any_observation():
    assert matrix().digest == matrix().digest
    assert matrix().digest != matrix(runtime="3.13.17").digest


def test_this_checkout_verifies_its_locked_runtime_and_packages_at_the_fixture_layer():
    """The actual lock and interpreter of this checkout (an offline fixture observation)."""
    lock = (REPO_ROOT / "uv.lock").read_bytes()
    names = [c.distribution for c in CANDIDATES if c.distribution]
    m = build_matrix(
        lock=lock,
        python_version_file=(REPO_ROOT / ".python-version").read_text(),
        runtime=observe_runtime(),
        installed=observe_installed(names),
    )
    require_verified(m, ("python", "django", "psycopg"), evidence_class=FIXTURE)
    assert state(m, "gunicorn") == ("candidate_only", "not_locked")
    assert "duckdb" not in locked_packages(lock)
