"""The registry and the validator read their documents from the checkout through
``engine.checkout.repository_root()``, which finds the checkout by its marker (a checkout-only
capability: no standalone-wheel support)."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from types import ModuleType

import pytest

import engine.checkout
from engine.schemas import SchemaRegistrationError, SchemaRegistry, SchemaValidator
from engine.schemas import documents as documents_module
from engine.schemas import registry as registry_module
from engine.schemas import validator as validator_module
from tests.support.paths import REPO_ROOT

PYPROJECT = '[project]\nname = "{name}"\nversion = "0"\n'


def _checkout_copy(root: Path, project: str | None) -> ModuleType:
    """A copy of ``engine/checkout.py`` under ``root/engine``, with a ``pyproject.toml`` naming
    ``project`` next to it (none when ``project`` is None), loaded from that copy."""
    (root / "engine").mkdir(parents=True)
    shutil.copyfile(Path(engine.checkout.__file__), root / "engine" / "checkout.py")
    if project is not None:
        (root / "pyproject.toml").write_text(PYPROJECT.format(name=project), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("seeded_checkout", root / "engine/checkout.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_checkout_root_is_this_repository() -> None:
    assert engine.checkout.repository_root() == REPO_ROOT


def test_a_copy_next_to_the_declared_marker_finds_its_own_root(tmp_path: Path) -> None:
    copy = _checkout_copy(tmp_path / "checkout", "enargeia-engine")
    assert copy.repository_root() == (tmp_path / "checkout").resolve()


@pytest.mark.parametrize(
    "project",
    [
        pytest.param("another-project", id="wrong-project-name"),
        pytest.param(None, id="no-pyproject"),
    ],
)
def test_a_wrong_or_missing_marker_is_not_a_checkout(tmp_path: Path, project: str | None) -> None:
    """Removal-sensitive control: a seeded wrong marker (or none) fails with the locator's error,
    an ``OSError`` that readers report as an unreadable path."""
    copy = _checkout_copy(tmp_path / "installed", project)
    with pytest.raises(copy.CheckoutNotFoundError, match="checkout-only files"):
        copy.repository_root()
    assert issubclass(copy.CheckoutNotFoundError, FileNotFoundError)


def test_a_marker_above_the_package_directory_is_not_searched(tmp_path: Path) -> None:
    """An ``engine`` package installed inside a checkout (e.g. its ``.venv``) is not that
    checkout's code: only the directory holding the package is considered."""
    (tmp_path / "pyproject.toml").write_text(PYPROJECT.format(name="enargeia-engine"))
    copy = _checkout_copy(tmp_path / "venv" / "site-packages", None)
    with pytest.raises(copy.CheckoutNotFoundError):
        copy.repository_root()


def test_the_registry_and_validator_load_their_documents_through_the_locator(
    composed_registry: SchemaRegistry,
    composed_validator: SchemaValidator,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the locator pointing at an empty directory, building the registry (and so the
    validator) is refused as a source-path problem naming that directory; nothing is read from
    the real checkout. The session objects are put back afterwards."""
    seen: list[Path] = []

    def elsewhere() -> Path:
        seen.append(tmp_path)
        return tmp_path

    monkeypatch.setattr(documents_module, "repository_root", elsewhere)
    try:
        validator_module._VALIDATOR.reset_for_tests()
        registry_module._REGISTRY.reset_for_tests()
        for build in (registry_module.schema_registry, validator_module.schema_validator):
            with pytest.raises(SchemaRegistrationError) as caught:
                build()
            assert caught.value.code == "source"
            assert all("source-path" in p and str(tmp_path) in p for p in caught.value.problems)
        assert seen
    finally:
        registry_module._REGISTRY.reset_for_tests(composed_registry)
        validator_module._VALIDATOR.reset_for_tests(composed_validator)
    assert validator_module.schema_validator() is composed_validator
    assert composed_validator.registry is registry_module.schema_registry() is composed_registry


def test_no_schemas_module_counts_parent_directories() -> None:
    """The documents are located through ``engine.checkout`` only (conventions rule 19): no
    module walks up a fixed number of parent directories (``.parents[N]``, ``.parent.parent``)."""
    package = Path(documents_module.__file__).parent
    modules = sorted(package.glob("*.py"))
    assert modules
    for path in modules:
        text = path.read_text(encoding="utf-8")
        assert ".parents[" not in text and ".parent.parent" not in text, path.name
