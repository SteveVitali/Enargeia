"""Removal-sensitive controls for check_review.py, run on an isolated copy of the checker and data.

Run from the repository root: ``uv run pytest docs/engineering/review/test_check_review.py``.
Each control mutates one fact in a private copy of the review data and shows that the check
names it; the intact copy passes. The copy's module identity is asserted, so the controls never
exercise the committed module by accident.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
REPO = Path(
    subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=HERE,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
)
DATA = ("inventory.json", "module-map.json")


@pytest.fixture
def copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[ModuleType, Path]]:
    for name in ("check_review.py", *DATA):
        shutil.copyfile(HERE / name, tmp_path / name)
    spec = importlib.util.spec_from_file_location("check_review_copy", tmp_path / "check_review.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # dataclasses resolve their module here
    spec.loader.exec_module(module)
    assert Path(module.__file__).resolve().parent == tmp_path.resolve()
    assert tmp_path.resolve() == module.HERE
    monkeypatch.chdir(REPO)
    yield module, tmp_path


def edit(data: Path, name: str, change: Callable[[Any], None]) -> None:
    document = json.loads((data / name).read_text(encoding="utf-8"))
    change(document)
    (data / name).write_text(json.dumps(document), encoding="utf-8")


def without(path: str) -> Callable[[Any], None]:
    def change(document: Any) -> None:
        before = len(document["entries"])
        document["entries"] = [e for e in document["entries"] if e["path"] != path]
        assert len(document["entries"]) == before - 1

    return change


def entry(document: Any, path: str) -> Any:
    return next(e for e in document["entries"] if e["path"] == path)


def row(document: Any, kind: str, old: str) -> Any:
    return next(r for r in document["rows"] if r["kind"] == kind and r["old"] == old)


def test_the_intact_copy_passes(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    assert module.check_inventory(data) == []
    assert module.check_map(data) == []


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        pytest.param(
            "tools/generate_workbench_wire.py",
            "engineering path omitted from the inventory: tools/generate_workbench_wire.py",
            id="engineering-tool",
        ),
        pytest.param(
            "docs/design/engine-phase2/C202-contracts.json",
            "outside-root dependency has no explicit entry: "
            "docs/design/engine-phase2/C202-contracts.json",
            id="outside-root-runtime-resource",
        ),
        pytest.param(
            "docs/build/planning/v09/admin01a-split/registry_inputs.py",
            "referenced_by differs for docs/build/planning/v09:",
            id="outside-root-live-tool",
        ),
        pytest.param(
            "docs/build/README.md",
            "outside-root dependency has no explicit entry: docs/build/README.md",
            id="outside-root-guide",
        ),
    ],
)
def test_an_omitted_entry_is_named(copy: tuple[ModuleType, Path], path: str, expected: str) -> None:
    module, data = copy
    edit(data, "inventory.json", without(path))
    problems = module.check_inventory(data)
    assert any(p.startswith(expected) for p in problems), problems


def test_a_dropped_consumer_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    target = "docs/design/engine-phase2/C202-contracts.json"
    edit(data, "inventory.json", lambda d: entry(d, target)["referenced_by"].pop())
    assert any(
        p.startswith(f"referenced_by differs for {target}") for p in module.check_inventory(data)
    )


def test_an_invented_path_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    fake = {"path": "engine/invented.py", "class": "production", "reader": "app-src"}
    edit(data, "inventory.json", lambda d: d["entries"].append(fake))
    assert any(
        "not a tracked path" in p and "engine/invented.py" in p
        for p in module.check_inventory(data)
    )


def test_a_removed_group_leaves_paths_uncovered(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "inventory.json", lambda d: d["groups"].pop(0))
    assert any(
        p.startswith("tracked path covered by no entry or group: docs/research/")
        for p in module.check_inventory(data)
    )


def test_an_unmapped_module_and_its_consumers_are_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    old = "engine.foundation.fund02.cjson"
    edit(data, "module-map.json", lambda d: d["rows"].remove(row(d, "module", old)))
    problems = module.check_map(data)
    assert f"current module has no map row: {old}" in problems
    assert any(
        p.startswith("orphan consumer: ") and p.endswith(f"-> {old}.parse") for p in problems
    )


def test_two_sources_for_one_target_need_a_merge_note(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy

    def collide(document: Any) -> None:
        moved = row(document, "module", "engine.foundation.fund02.values")
        moved["new"] = "engine.codec.refs"

    edit(data, "module-map.json", collide)
    assert (
        "target engine.codec.refs has several sources without one shared merge note"
        in module.check_map(data)
    )


def test_a_forbidden_dependency_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["allowed"]["database"].remove("security"))
    assert any(
        p.startswith("forbidden dependency database -> security") for p in module.check_map(data)
    )


def test_an_unremoved_edge_to_test_support_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["removed_edges"].pop(0))
    problems = module.check_map(data)
    assert any(p.startswith("forbidden dependency database -> test_support") for p in problems)
    assert "layer cycle: database -> test_support -> database" in problems


def test_rules_that_allow_a_cycle_are_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["allowed"]["codec"].append("schemas"))
    assert "rules allow a two-way dependency: codec <-> schemas" in module.check_map(data)


def test_landed_refuses_the_reviewed_tree(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    problems = module.check_landed(data, "CODEORG03", rev)
    assert "old module still present: engine/foundation/fund02/cjson.py" in problems
    assert "target module missing: engine/codec/canonical_json.py" in problems
