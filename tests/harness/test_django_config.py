"""Django is configured once per test process, by ``tests.support.django`` in the root
``pytest_configure``, whichever directories are collected; packages only layer overrides."""

from __future__ import annotations

import pytest
from django.conf import settings

from tests.support import django as test_django


def test_the_process_runs_the_support_configuration() -> None:
    assert settings.configured
    expected = test_django.base_settings()
    for name in ("INSTALLED_APPS", "MIDDLEWARE", "SESSION_ENGINE", "PASSWORD_HASHERS", "USE_TZ"):
        assert getattr(settings, name) == expected[name], name


def test_a_second_configuration_is_refused() -> None:
    """Removal-sensitive control for the single owner: configuring again raises."""
    with pytest.raises(RuntimeError, match="configured before"):
        test_django.configure()
