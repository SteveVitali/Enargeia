"""Removal-sensitive controls for check_review.py, run on an isolated copy of the checker and data.

Run from the repository root: ``uv run pytest docs/engineering/review/test_check_review.py``.
Each control mutates one fact in a private copy of the review data and shows that the check
names it; the intact copy passes. The copy's module identity is asserted, so the controls never
exercise the committed module by accident.
"""

from __future__ import annotations

import importlib.machinery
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
    spec, module = load_copy("check_review_copy", tmp_path / "check_review.py")
    monkeypatch.setitem(sys.modules, spec.name, module)  # dataclasses resolve their module here
    assert spec.loader is not None
    spec.loader.exec_module(module)
    assert module.__file__ is not None
    assert Path(module.__file__).resolve().parent == tmp_path.resolve()
    assert tmp_path.resolve() == module.HERE
    monkeypatch.chdir(REPO)
    yield module, tmp_path


def load_copy(name: str, path: Path) -> tuple[importlib.machinery.ModuleSpec, ModuleType]:
    """A module object for the private copy at ``path`` (executed by the caller)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    return spec, importlib.util.module_from_spec(spec)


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
            "outside-root dependency has no explicit entry: "
            "docs/build/planning/v09/admin01a-split/registry_inputs.py",
            id="outside-root-live-tool-imported-after-sys-path-insert",
        ),
        pytest.param(
            "docs/build/planning/v09/effective-index.json",
            "outside-root dependency has no explicit entry: "
            "docs/build/planning/v09/effective-index.json",
            id="outside-root-file-under-a-folded-constant",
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
    problems = module.check_map(data, simulate=False)
    assert f"current module has no map row: {old}" in problems
    assert any(
        p.startswith("orphan consumer: ") and p.endswith(f"-> {old}.parse") for p in problems
    )


def test_the_working_tree_passes_live(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    paths = module.live_paths(REPO)
    assert any(p.startswith("engine/") and p.endswith(".py") for p in paths)
    assert module.check_live(data, paths) == []


@pytest.mark.parametrize(
    ("added", "named"),
    [
        pytest.param("engine/foundation/fund04/unmapped_new.py", True, id="moving-package"),
        pytest.param("engine/data/data00f0/helpers/__init__.py", True, id="moving-subpackage"),
        pytest.param("engine/newpackage.py", True, id="new-top-level-module"),
        pytest.param("engine/codec/new_helper.py", False, id="target-package"),
        pytest.param("engine/database/migration.py", False, id="planned-file"),
        pytest.param("engine/foundation/fund04/notes.txt", False, id="not-a-module"),
    ],
)
def test_live_names_a_working_tree_module_the_map_does_not_know(
    copy: tuple[ModuleType, Path], added: str, named: bool
) -> None:
    """``map`` reads the reviewed commit, so only ``live`` sees a module added since (ADR-074)."""
    module, data = copy
    problems = module.check_live(data, [*module.live_paths(REPO), added])
    assert any(added in p for p in problems) == named, problems


def test_live_refuses_an_empty_tree(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    assert module.check_live(data, ["README.md"]) == [
        "no Python module under engine/ in the working tree: the check would be vacuous"
    ]


def test_the_live_command_reads_the_given_working_tree(
    copy: tuple[ModuleType, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command line scans the files on disk under ``--root``, tracked or not."""
    module, data = copy
    root = tmp_path / "tree"
    for relative in ("engine/__init__.py", "engine/foundation/fund04/unmapped_new.py"):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text("", encoding="utf-8")
    (root / "engine/__pycache__").mkdir()
    (root / "engine/__pycache__/stale.py").write_text("", encoding="utf-8")
    assert module.main(["live", "--data", str(data), "--root", str(root)]) == 1
    output = capsys.readouterr().out
    assert "engine.foundation.fund04.unmapped_new" in output and "stale" not in output
    (root / "engine/foundation/fund04/unmapped_new.py").unlink()
    assert module.main(["live", "--data", str(data), "--root", str(root)]) == 0


def test_two_sources_for_one_target_need_a_merge_note(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy

    def collide(document: Any) -> None:
        moved = row(document, "module", "engine.foundation.fund02.values")
        moved["new"] = "engine.codec.refs"

    edit(data, "module-map.json", collide)
    assert (
        "target engine.codec.refs has several sources without one shared merge note"
        in module.check_map(data, simulate=False)
    )


def test_a_forbidden_dependency_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["allowed"]["database"].remove("security"))
    assert any(
        p.startswith("forbidden dependency database -> security")
        for p in module.check_map(data, simulate=False)
    )


def test_an_unremoved_edge_to_test_support_is_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["removed_edges"].pop(0))
    problems = module.check_map(data, simulate=False)
    assert any(p.startswith("forbidden dependency database -> test_support") for p in problems)
    assert "layer cycle: database -> test_support -> database" in problems


def test_rules_that_allow_a_cycle_are_named(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["allowed"]["codec"].append("schemas"))
    assert "rules allow a two-way dependency: codec <-> schemas" in module.check_map(
        data, simulate=False
    )


def test_landed_refuses_the_reviewed_tree(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    problems = module.check_landed(data, "CODEORG03A", rev)
    assert "old module still present: engine/foundation/fund02/cjson.py" in problems
    assert "target module missing: engine/codec/canonical_json.py" in problems


def test_a_folded_consumer_is_required(copy: tuple[ModuleType, Path]) -> None:
    """catalog.py reads PLAN / "effective-index.json": dropping it from referenced_by is named."""
    module, data = copy
    target = "docs/build/planning/v09/effective-index.json"
    edit(
        data,
        "inventory.json",
        lambda d: entry(d, target)["referenced_by"].remove("engine/admin/admin01a1/catalog.py"),
    )
    assert any(
        p.startswith(f"referenced_by differs for {target}: missing ['engine/admin/admin01a1/")
        for p in module.check_inventory(data)
    )


def test_a_computed_reference_needs_its_exact_files(copy: tuple[ModuleType, Path]) -> None:
    """DESIGN / (name + ".json") in catalog.py resolves only through the explicit table."""
    module, data = copy

    def drop(document: Any) -> None:
        document["computed_references"] = [
            r
            for r in document["computed_references"]
            if r["source"] != "engine/admin/admin01a1/catalog.py"
        ]

    edit(data, "inventory.json", drop)
    problems = module.check_inventory(data)
    assert (
        "computed reference has no exact files: engine/admin/admin01a1/catalog.py builds names "
        "under docs/design/engine-phase2; add a computed_references row"
    ) in problems


def test_a_directory_entry_is_not_an_exact_dependency(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy

    def widen(document: Any) -> None:
        document["computed_references"].append(
            {
                "source": "engine/admin/admin01a1/account_contract.py",
                "base": "docs/design/platform_v0_5",
                "whole_directory": "seeded",
                "how": "seeded violation",
            }
        )
        document["entries"].append(
            {
                "path": "docs/design/platform_v0_5",
                "class": "design-contract",
                "reason": "seeded",
                "referenced_by": [
                    "engine/admin/admin01a1/account_contract.py",
                    "tests/engine/admin/admin01a1/test_mount.py",
                ],
            }
        )

    edit(data, "inventory.json", widen)
    problems = module.check_inventory(data)
    assert "outside-root entry is a directory, not an exact file: docs/design/platform_v0_5" in (
        problems
    )


def test_landed_observes_a_moved_file_under_its_reviewed_name(
    copy: tuple[ModuleType, Path],
) -> None:
    """CODEORG03B deletes tests/engine/codec/* files that exist only after CODEORG03A moves them:
    on the reviewed tree `landed` still fails, naming them under their reviewed paths."""
    module, data = copy
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    problems = module.check_landed(data, "CODEORG03B", rev)
    assert (
        "old file still present (delete): tests/engine/foundation/fund02/test_e1_repairs.py"
        in problems
    )
    assert "target file missing (create): tests/engine/codec/test_canonical_json_bounds.py" in (
        problems
    )


def test_a_ticket_passing_on_the_reviewed_tree_is_named(copy: tuple[ModuleType, Path]) -> None:
    """A ticket whose only row deletes a file an earlier ticket creates passes `landed` on the
    reviewed tree; the simulation names it."""
    module, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    plan["tickets"] = {"CODEORG02": plan["tickets"]["CODEORG02"], "SEEDED": "seeded"}
    plan["rows"] = [r for r in plan["rows"] if r["ticket"] == "CODEORG02"]
    plan["rows"].append(
        {
            "kind": "file",
            "old": "tests/support/paths.py",
            "new": "",
            "ticket": "SEEDED",
            "action": "delete",
        }
    )
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    assert "plan: SEEDED landed passes on the reviewed tree (vacuous)" in module.simulate_plan(
        plan, rev
    )


def test_an_absent_row_needs_an_ideal_text_it_does_not_match(
    copy: tuple[ModuleType, Path],
) -> None:
    module, data = copy

    def blank(document: Any) -> None:
        absent = next(r for r in document["rows"] if r["kind"] == "absent")
        absent["ideal"] = "class SeededSeed"
        absent["old"] = r"^class \w*Seed\b"

    edit(data, "module-map.json", blank)
    assert any(
        p.startswith("absent row needs a scope and an ideal text it does not match")
        for p in module.check_map(data, simulate=False)
    )


def test_the_import_exception_names_exactly_five_public_names(
    copy: tuple[ModuleType, Path],
) -> None:
    """ADR-070 §1 as amended by ADR-071 §1: one importer, these names, nothing else."""
    _, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    (exception,) = plan["import_exceptions"]
    assert exception["target"] == "engine.synthetic.corpus"
    assert exception["names"] == [
        "prepare_generation_inputs",
        "GenerationInputs",
        "GenerationInputsError",
        "resolve_historical_scope_vector",
        "HistoricalScopeUnavailable",
    ]


def test_a_ticket_without_change_rows_is_vacuous(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    plan["rows"] = [r for r in plan["rows"] if r["ticket"] != "CODEORG14"]
    assert module.landed_problems(plan, "CODEORG14", module.memory_tree({})) == [
        "CODEORG14 has no change row: the check would pass vacuously"
    ]


def test_a_row_already_true_before_its_ticket_is_named(copy: tuple[ModuleType, Path]) -> None:
    """The simulation refuses a change row that the unchanged tree already satisfies."""
    module, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    plan["tickets"] = {"CODEORG02": plan["tickets"]["CODEORG02"]}
    plan["rows"] = [r for r in plan["rows"] if r["ticket"] == "CODEORG02"]
    plan["rows"].append(
        {
            "kind": "file",
            "old": "",
            "new": "engine/__init__.py",
            "ticket": "CODEORG02",
            "action": "create",
        }
    )
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    problems = module.simulate_plan(plan, rev)
    assert (
        "plan: CODEORG02 row is satisfied before the ticket lands (vacuous): file "
        "engine/__init__.py"
    ) in problems


def test_an_import_exception_needs_exact_names(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    edit(data, "module-map.json", lambda d: d["import_exceptions"][0].update(names=[]))
    assert any(
        p.startswith("import exception needs importer, exact names and an ADR")
        for p in module.check_map(data, simulate=False)
    )


# --- Positive and negative landing controls ---------------------------------------------------


@pytest.fixture(scope="module")
def landings(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[tuple[ModuleType, Any, dict[str, Any]]]:
    """An isolated checker copy, the map, and the simulated tree before each ticket lands."""
    directory = tmp_path_factory.mktemp("landing")
    for name in ("check_review.py", *DATA):
        shutil.copyfile(HERE / name, directory / name)
    spec, module = load_copy("check_review_landing", directory / "check_review.py")
    assert spec.loader is not None
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
        assert directory.resolve() == module.HERE
        plan = json.loads((directory / "module-map.json").read_text(encoding="utf-8"))
        rev = json.loads((directory / "inventory.json").read_text(encoding="utf-8"))
        files = module.base_files(module.git_tree(rev["reviewed_commit"]))
        before: dict[str, Any] = {}
        for ticket in plan["tickets"]:
            before[ticket] = files
            files, problems = module.apply_ticket(plan, ticket, files)
            assert problems == []
        yield module, plan, before
    finally:
        del sys.modules[spec.name]


TICKETS = list(json.loads((HERE / "module-map.json").read_text(encoding="utf-8"))["tickets"])


@pytest.mark.parametrize("ticket", TICKETS)
def test_an_ideal_landing_passes(
    landings: tuple[ModuleType, Any, dict[str, Any]], ticket: str
) -> None:
    """Moving exactly this ticket's rows (and renaming their consumers) satisfies `landed`."""
    module, plan, before = landings
    after, problems = module.apply_ticket(plan, ticket, before[ticket])
    assert problems == []
    assert module.landed_problems(plan, ticket, module.memory_tree(after)) == []
    assert module.landed_problems(plan, ticket, module.memory_tree(before[ticket])) != []


MAP_ROWS = json.loads((HERE / "module-map.json").read_text(encoding="utf-8"))["rows"]


def _changes(row: dict[str, Any]) -> bool:
    """Collection-time mirror of ``is_change`` (checked against it below)."""
    if row["kind"] == "module":
        return bool(row["old_path"] != row["new_path"])
    return bool(row["kind"] == "file" or row["old"] != row["new"])


CHANGE_ROWS = [
    pytest.param(i, id=f"{r['ticket']}-{r['kind']}-{i}")
    for i, r in enumerate(MAP_ROWS)
    if _changes(r)
]


def test_every_change_row_is_parametrized(copy: tuple[ModuleType, Path]) -> None:
    module, data = copy
    rows = json.loads((data / "module-map.json").read_text(encoding="utf-8"))["rows"]
    assert [i for i, r in enumerate(rows) if module.is_change(r)] == [
        p.values[0] for p in CHANGE_ROWS
    ]


@pytest.mark.parametrize("index", CHANGE_ROWS)
def test_one_unlanded_row_fails(
    landings: tuple[ModuleType, Any, dict[str, Any]], index: int
) -> None:
    """Leaving any one change row unlanded makes `landed` (or, for a merge row, `map`) name it.

    Every change row of every ticket is skipped in turn (ADR-072 §2); an unlanded symbol row
    leaves its target name unbound even where a module move carries the name along.
    """
    module, plan, before = landings
    skipped = plan["rows"][index]
    ticket = skipped["ticket"]
    assert module.is_change(skipped)
    after, applied = module.apply_ticket(plan, ticket, before[ticket], skip=skipped)
    # a merge declaration left out shows as the collision it declared (reported by `map`)
    problems = applied + module.landed_problems(plan, ticket, module.memory_tree(after))
    named = {skipped.get("old_path"), skipped.get("new_path"), skipped["old"], skipped["new"]}
    named = {n for n in named if n} | {n.rstrip("/") for n in named if n}
    assert problems, skipped
    assert any(any(n in p for n in named) for p in problems), (skipped, problems)


ABSENT = [
    pytest.param(r, id=f"{r['ticket']}-{i}")
    for i, r in enumerate(MAP_ROWS)
    if r["kind"] == "absent"
]


@pytest.mark.parametrize("absent", ABSENT)
def test_an_unlanded_absent_row_is_named(
    landings: tuple[ModuleType, Any, dict[str, Any]], absent: dict[str, Any]
) -> None:
    """Leaving an `absent` pattern in place makes `landed` name the pattern and where it is."""
    module, plan, before = landings
    skipped = next(r for r in plan["rows"] if r == absent)
    after, _ = module.apply_ticket(plan, absent["ticket"], before[absent["ticket"]], skip=skipped)
    problems = module.landed_problems(plan, absent["ticket"], module.memory_tree(after))
    assert any(p.startswith(f"pattern still present ({absent['old']}): ") for p in problems)


def test_retained_references_are_exact_and_per_ticket(
    landings: tuple[ModuleType, Any, dict[str, Any]],
) -> None:
    """A retained literal is kept only in its named file and only for its own ticket."""
    module, plan, before = landings
    after, _ = module.apply_ticket(plan, "CODEORG04", before["CODEORG04"])
    literal = "engine/foundation/fund02_1/sql/platform_overlay.sql"
    kept_in = "tests/engine/database/storage/test_install_pg.py"
    other = "tests/engine/database/storage/test_artifacts.py"
    seeded = dict(after)
    seeded[kept_in] += f'\nPRE_AM01 = "{literal}"\n'
    assert module.landed_problems(plan, "CODEORG04", module.memory_tree(seeded)) == []
    elsewhere = dict(after)
    elsewhere[other] += f'\nPATH = "{literal}"\n'
    assert f"still names a moved path: {other} -> {literal}" in module.landed_problems(
        plan, "CODEORG04", module.memory_tree(elsewhere)
    )
    moved = json.loads(json.dumps(plan))
    for kept in moved["retained_references"]:
        kept["ticket"] = "CODEORG05A"
    assert f"still names a moved path: {kept_in} -> {literal}" in module.landed_problems(
        moved, "CODEORG04", module.memory_tree(seeded)
    )


# --- Controls for the landing-simulation checks (ADR-071 §2, ADR-072) ---------------------------


def test_a_retained_reference_to_a_file_the_landing_removes_is_named(
    copy: tuple[ModuleType, Path],
) -> None:
    """simulate_plan: a retained reference must name a file its ticket's ideal landing leaves."""
    module, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    plan["tickets"] = {"CODEORG02": plan["tickets"]["CODEORG02"]}
    plan["rows"] = [r for r in plan["rows"] if r["ticket"] == "CODEORG02"]
    gone = next(
        r["old"]
        for r in plan["rows"]
        if r["kind"] == "file" and r["action"] in ("move", "delete") and r["old"].endswith(".py")
    )
    plan["retained_references"] = [
        {"ticket": "CODEORG02", "source": gone, "target": "engine/x.py", "reason": "seeded"}
    ]
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    assert (
        f"plan: retained reference names a file CODEORG02 does not leave: {gone}"
        in module.simulate_plan(plan, rev)
    )


def test_a_symbol_under_only_an_ancestor_package_is_named(
    landings: tuple[ModuleType, Any, dict[str, Any]],
) -> None:
    """apply_ticket: a symbol whose defining module no row creates is a plan problem, even when an
    ancestor package (engine/synthetic/__init__.py, created by CODEORG10A) exists."""
    module, plan, before = landings
    seeded = json.loads(json.dumps(plan))
    target = "engine.synthetic.unmade.name"
    seeded["rows"].append(
        {
            "kind": "symbol",
            "old": "engine.semantics.sem00f.REALM",
            "new": target,
            "ticket": "CODEORG10A",
            "note": "seeded",
        }
    )
    _, problems = module.apply_ticket(seeded, "CODEORG10A", before["CODEORG10A"])
    assert f"plan: CODEORG10A target {target} has no module created by a row" in problems


def test_an_absent_pattern_under_the_scope_s_earlier_name_is_named(
    copy: tuple[ModuleType, Path],
) -> None:
    """absent_matches: on the reviewed tree CODEORG07's scope (tests/engine/security/, created by
    CODEORG06) does not exist yet; the pattern is found under its earlier name."""
    module, data = copy
    rev = json.loads((data / "inventory.json").read_text(encoding="utf-8"))["reviewed_commit"]
    problems = module.check_landed(data, "CODEORG07", rev)
    assert any(
        p.startswith("pattern still present (") and ": tests/engine/foundation/fund03/" in p
        for p in problems
    ), problems


def test_a_vacuously_retargeted_guard_is_named(
    landings: tuple[ModuleType, Any, dict[str, Any]],
) -> None:
    """A `present` row: CODEORG10A's ideal landing passes; the same landing with the corpus
    ownership guard retargeted to a name that matches nothing fails `landed`."""
    module, plan, before = landings
    after, _ = module.apply_ticket(plan, "CODEORG10A", before["CODEORG10A"])
    guard = "tests/engine/data/data00f1/test_ownership.py"
    assert "review_journey.__name__" in after[guard]
    vacuous = dict(after)
    vacuous[guard] = after[guard].replace("review_journey.__name__", '"engine.REMOVED"')
    problems = module.landed_problems(plan, "CODEORG10A", module.memory_tree(vacuous))
    assert any(p.startswith("required pattern missing (") and p.endswith(guard) for p in problems)


def test_a_present_row_needs_an_ideal_text_its_old_pattern_does_not_match(
    copy: tuple[ModuleType, Path],
) -> None:
    module, data = copy

    def stale(document: Any) -> None:
        present = next(r for r in document["rows"] if r["kind"] == "present")
        present["ideal"] = '"engine.semantics"'

    edit(data, "module-map.json", stale)
    assert any(
        p.startswith("present row needs a scope and an ideal text its old pattern does not match")
        for p in module.check_map(data, simulate=False)
    )


def test_every_exception_name_has_a_symbol_row(copy: tuple[ModuleType, Path]) -> None:
    """Each name ADR-071 §1 lets DATA03B import is a symbol row of the ticket that creates it."""
    _, data = copy
    plan = json.loads((data / "module-map.json").read_text(encoding="utf-8"))
    (exception,) = plan["import_exceptions"]
    symbols = {r["new"]: r["ticket"] for r in plan["rows"] if r["kind"] == "symbol"}
    for name in exception["names"]:
        assert symbols.get(f"{exception['target']}.{name}") == "CODEORG10B", name
