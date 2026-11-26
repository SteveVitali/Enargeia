"""The repository root and the one table of pinned packet and design document locations.

``REPO_ROOT`` is found the way pytest finds its ``rootpath``: the nearest ancestor directory whose
``pyproject.toml`` carries ``[tool.pytest.ini_options]``. Nothing here depends on how deep a test
file sits, so moving a test never changes which files it reads. Packet and design paths are
pinned evidence: they stay where they are, and tests reach them only through this table.
"""

from __future__ import annotations

from pathlib import Path

_PYTEST_TABLE = "[tool.pytest.ini_options]"


def find_repo_root(start: Path) -> Path:
    """The nearest ancestor of ``start`` holding a pytest-configured ``pyproject.toml``."""
    for candidate in start.resolve().parents:
        pyproject = candidate / "pyproject.toml"
        if pyproject.is_file() and _PYTEST_TABLE in pyproject.read_text(encoding="utf-8"):
            return candidate
    raise FileNotFoundError(f"no pytest-configured pyproject.toml above {start}")


REPO_ROOT = find_repo_root(Path(__file__))

# Pinned planning packets (one directory per ticket packet) and design contracts.
PACKETS = REPO_ROOT / "docs/build/planning/v09/packets"
DESIGN = REPO_ROOT / "docs/design"
ENGINE_PHASE2_DESIGN = DESIGN / "engine-phase2"


def packet(name: str) -> Path:
    """The directory of the pinned planning packet ``name`` (for example ``"FUND03"``)."""
    directory = PACKETS / name
    if not directory.is_dir():
        raise FileNotFoundError(f"no planning packet {name!r} under {PACKETS}")
    return directory
