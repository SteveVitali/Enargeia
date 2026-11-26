"""The single Django configuration of the test process.

The root ``tests/conftest.py`` applies it once in ``pytest_configure``, before any test module is
collected, so every run (the full suite or any subset of directories) sees the same settings.
Packages that need more layer it per test with ``django.test.override_settings``: the security
tests add their route table and test URLconf, the workbench tests the workbench's own settings.

The settings are the package's exact browser security settings
(``browser.DJANGO_SECURITY_SETTINGS``), its security middleware, an in-memory session cache and
no database. The only test deviation is a fast MD5 hasher for the bulk identity tests (one test
exercises the production PBKDF2 path); it is fixture speed, not a production setting. The secret
key is generated at configuration time; nothing here is a real secret.
"""

from __future__ import annotations

import secrets
from typing import Any

# The application and middleware stack every test request runs through.
INSTALLED_APPS = (
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
)
MIDDLEWARE = (
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "engine.foundation.fund03.browser.BrowserSecurityMiddleware",
)


def base_settings() -> dict[str, Any]:
    """The settings ``configure`` applies (a fresh secret key on each call)."""
    from engine.foundation.fund03 import browser

    return {
        "DEBUG": False,
        "SECRET_KEY": secrets.token_urlsafe(50),
        "ALLOWED_HOSTS": [],
        "INSTALLED_APPS": list(INSTALLED_APPS),
        "MIDDLEWARE": list(MIDDLEWARE),
        "SESSION_ENGINE": "django.contrib.sessions.backends.cache",
        "CACHES": {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
        "DATABASES": {},
        "PASSWORD_HASHERS": ["django.contrib.auth.hashers.MD5PasswordHasher"],
        "USE_TZ": True,
        **browser.DJANGO_SECURITY_SETTINGS,
    }


def configure() -> None:
    """Configure Django for this process exactly once; a second configuration is an error."""
    import django
    from django.conf import settings

    if settings.configured:
        raise RuntimeError("Django settings were configured before the test configuration")
    settings.configure(**base_settings())
    django.setup()
