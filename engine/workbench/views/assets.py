"""The built frontend bundle (``frontend/dist`` in the repository checkout), served as files."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from django.http import FileResponse, HttpResponse

from engine.checkout import CheckoutNotFoundError, repository_root

from ..messages import ASSETS_NOT_BUILT

# Repository-relative location of the bundle ``make workbench-build`` writes.
BUNDLE = "frontend/dist"
_TYPES = {".css": "text/css", ".txt": "text/plain; charset=utf-8"}


@cache
def _bundle() -> Path | None:
    """The bundle directory, or ``None`` outside a repository checkout (no bundle exists)."""
    try:
        return repository_root() / BUNDLE
    except CheckoutNotFoundError:
        return None


def asset(route: str) -> HttpResponse:
    """The named bundle file of ``route`` (``/workbench/assets/<name>``), or a plain-text 503 when
    the bundle has not been built."""
    bundle = _bundle()
    file = None if bundle is None else bundle / route.rsplit("/", 1)[1]
    if file is None or not file.is_file():
        return HttpResponse(ASSETS_NOT_BUILT, status=503, content_type="text/plain")
    mime = _TYPES.get(file.suffix, "text/javascript")
    return FileResponse(file.open("rb"), content_type=mime)
