"""Single-process workbench settings for isolated local development."""

import os
import secrets
from pathlib import Path

from engine.foundation.fund03.browser import DJANGO_SECURITY_SETTINGS

globals().update(DJANGO_SECURITY_SETTINGS)
SECRET_KEY = secrets.token_urlsafe(64)
DEBUG = False
USE_TZ = True
ALLOWED_HOSTS = ["localhost"]
ENARGEIA_TRUSTED_ORIGIN = "http://localhost:" + str(
    int(os.environ.get("ENARGEIA_WORKBENCH_PORT", "8000"))
)
ENARGEIA_ALLOW_LOCAL_HTTP = True
ROOT_URLCONF = "engine.admin.admin01a1.urls"
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "engine.foundation.fund03.browser.BrowserSecurityMiddleware",
]
INSTALLED_APPS = ["django.contrib.sessions"]
SESSION_ENGINE = "django.contrib.sessions.backends.cache"
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
DATABASES: dict[str, object] = {}
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [Path(__file__).with_name("templates")],
    }
]
DATA_UPLOAD_MAX_MEMORY_SIZE = 16384
DATA_UPLOAD_MAX_NUMBER_FIELDS = 16

from .routes import TABLE as ENARGEIA_ROUTE_TABLE  # noqa: E402, F401

# Django's default 4xx/5xx log records interpolate request.path and may carry the request
# object. This isolated mount does not archive request targets, headers or bodies.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"private_request": {"class": "logging.NullHandler"}},
    "loggers": {
        name: {"handlers": ["private_request"], "propagate": False}
        for name in ("django.request", "django.server", "django.security")
    },
}
