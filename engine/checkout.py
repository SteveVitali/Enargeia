"""The repository checkout this engine package was loaded from, found by a marker.

Some capabilities read files that exist only in the repository checkout, never in the installed
wheel: the pinned design documents under ``docs/`` and the built workbench assets under
``frontend/dist``. ``repository_root()`` locates them without counting parent directories from
the calling module, so moving a module does not change what it reads. ``engine.schemas`` and
``engine.synthetic`` read through it; the fixture corpus (``engine/data/data00f1``, CODEORG10B)
and the workbench (``engine/admin/admin01a1``, CODEORG12A) still count parents until their moves
adopt it, after which it is the only locator.

The checkout root is the directory that holds this ``engine`` package and a ``pyproject.toml``
whose ``[project]`` table declares ``name = "enargeia-engine"`` (``CHECKOUT_PROJECT``). An
installed wheel has no such file next to its ``engine`` package, so a checkout-only capability
fails there with ``CheckoutNotFoundError`` rather than reading another tree's files. Nothing is
searched further up: an ``engine`` package installed inside some checkout (for example in its
``.venv``) is not that checkout's code, so it is not given that checkout's files.

The error subclasses ``FileNotFoundError`` (an ``OSError``), so a reader that already reports an
unreadable file reports a missing checkout the same way.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Final

CHECKOUT_PROJECT: Final = "enargeia-engine"
_MARKER: Final = "pyproject.toml"


class CheckoutNotFoundError(FileNotFoundError):
    """This engine package was not loaded from an ``enargeia-engine`` repository checkout."""


def _declares_project(pyproject: Path) -> bool:
    try:
        table = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    project = table.get("project")
    return isinstance(project, dict) and project.get("name") == CHECKOUT_PROJECT


def repository_root() -> Path:
    """The checkout root: the directory holding this ``engine`` package, when its
    ``pyproject.toml`` declares the ``enargeia-engine`` project; else ``CheckoutNotFoundError``."""
    package = Path(__file__).resolve().parent
    root = package.parent
    if not _declares_project(root / _MARKER):
        raise CheckoutNotFoundError(
            f"{package} is not inside an {CHECKOUT_PROJECT} checkout (no {_MARKER} declaring "
            f"project {CHECKOUT_PROJECT!r} next to it); this capability reads checkout-only files"
        )
    return root
