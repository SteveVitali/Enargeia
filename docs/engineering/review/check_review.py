"""Mechanical checks for the 2026-11 code-organization review (CODEORG01).

The review data lives next to this file:

* ``inventory.json``: every Git-tracked path at the reviewed commit, either as an explicit entry
  (engineering files and every exact repository-relative file that code depends on) or under a
  prefix group with an exclusion reason, plus the small explicit table of computed references
  (``computed_references``) that static analysis cannot resolve;
* ``module-map.json``: the exact current-to-target map for every Python module, test directory,
  resource, entry point and planned file move, the patterns a ticket must leave absent, the guards
  it must retarget rather than drop (``present``), the target dependency rules and the corrective
  ticket that owns each row.

The oracles are independent of those files: the complete tracked tree comes from Git, and the
dependency edges are discovered here from the source text (Python ASTs, dotted module strings,
repository-relative path literals and Path ``/`` expressions folded from constants). Nothing in
this module imports engine code.

Commands (run from the repository root)::

    python docs/engineering/review/check_review.py inventory  # coverage, exact outside-root files
    python docs/engineering/review/check_review.py map        # map, rules, landing simulation
    python docs/engineering/review/check_review.py live       # working-tree modules vs the map
    python docs/engineering/review/check_review.py landed --ticket CODEORG03A --rev HEAD
    python docs/engineering/review/check_review.py discover   # print discovered edges (authoring)

``--rev`` selects the Git revision to read (default: the reviewed commit in inventory.json for
``inventory``/``map``, ``HEAD`` for ``landed``); ``--data`` points at another copy of the review
data (used by the removal-sensitive self-test).

``live`` reads the working tree instead (every Python file under ``engine/``, tracked or not): each
module must be a map row's current or target module, a file the plan creates, or sit inside a
target-layout package, so a new module added to a package that a move ticket will move fails
(``map`` cannot see it: it reads the reviewed commit; ADR-074).

``map`` also simulates an ideal landing of every corrective ticket, in chain order, on an in-memory
copy of the reviewed tree. It reports a plan row that cannot be applied (its old path is not there
when its ticket starts, or it overwrites another file), a change row that is already satisfied
before its ticket lands, a ticket whose ``landed`` check already passes on the reviewed tree (both
would let the check pass vacuously), a retained reference whose file the landing does not leave,
and any ``landed`` problem left after the ideal landing.

The limit of that evidence: the simulation is textual. It models an *ideal* landing (files moved,
created or deleted as the rows say, consumers renamed by text substitution, each match of an
``absent`` pattern replaced by the row's ``ideal`` text, each match of a ``present`` row's ``old``
pattern replaced by its ``ideal`` text where the guard stands when the ticket starts). ``map``
shows that each ticket's ``landed`` check can pass on such a landing and fails on the reviewed
tree and before the ticket. The self-test (``test_check_review.py``) also leaves every change row
of every ticket unlanded in turn (an unlanded symbol row leaves its target name unbound) and shows
that ``landed``, or ``map`` for a merge row, names it. It does not prove that a real landing is
complete or correct: a created file is checked only for existence, and behaviour, test intent and
code that the rows do not name are verified by the ticket's own acceptance criteria, its test
suites and its review.
"""

from __future__ import annotations

import argparse
import ast
import functools
import json
import re
import subprocess
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

HERE = Path(__file__).resolve().parent

# Engineering roots whose files must each have an explicit inventory entry. Everything outside
# them may be covered by a prefix group, unless discovery finds code that depends on it.
PRIMARY_ROOTS = ("engine/", "tests/", "tools/", "frontend/", ".github/")
ROOT_FILES = (
    ".gitignore",
    ".node-version",
    ".python-version",
    "AGENTS.md",
    "Makefile",
    "README.md",
    "pyproject.toml",
    "uv.lock",
)
# Files whose text is scanned for edges: code and configuration, not lockfiles or guides.
SCANNED_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".toml", ".yml", ".yaml", ".html", ".css", ".json")
SCANNED_NAMES = ("Makefile",)
NOT_SCANNED = ("uv.lock", "frontend/package-lock.json", "AGENTS.md", "README.md")

PATH_LITERAL = re.compile(r"(?<![\w./-])(?:\.\./)*((?:docs|engine|tests|tools|frontend)/[\w.@/-]+)")
DOTTED_ENGINE = re.compile(r"(?<![\w.])((?:engine|tests)(?:\.[A-Za-z_]\w*)+)")
REPO_PATH = re.compile(r"(?:docs|engine|tests|tools|frontend)(?:/[\w.@-]+)*/?")
# Names that tests import as the repository root (``from .conftest import ROOT``).
ROOT_NAMES = frozenset({"ROOT", "REPO_ROOT"})
PATH_CALLS = frozenset({"Path", "PurePath", "PurePosixPath"})
PLANNED = "PLANNED"  # file name the simulation uses for a planned directory with unnamed files


class ReviewError(Exception):
    """The review data disagrees with the independent oracles."""


# --- Trees: Git revisions and in-memory copies ---------------------------------------------------


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout


def tracked(rev: str) -> list[str]:
    return [p for p in git("ls-tree", "-r", "--name-only", rev).splitlines() if p]


def read_texts(rev: str, paths: list[str]) -> dict[str, str]:
    """The UTF-8 text of ``paths`` at ``rev``, read through one ``git cat-file --batch``."""
    if not paths:
        return {}
    request = "".join(f"{rev}:{path}\n" for path in paths).encode("utf-8")
    result = subprocess.run(
        ["git", "cat-file", "--batch"], input=request, capture_output=True, check=True
    )
    out, texts, offset = result.stdout, {}, 0
    for path in paths:
        header_end = out.index(b"\n", offset)
        size = int(out[offset:header_end].split()[2])
        start = header_end + 1
        texts[path] = out[start : start + size].decode("utf-8")
        offset = start + size + 1
    return texts


class Tree:
    """Tracked paths and a reader for their text: a Git revision or an in-memory copy."""

    def __init__(self, paths: Iterable[str], reader: Callable[[list[str]], dict[str, str]]):
        self.paths = sorted(paths)
        self._reader = reader

    def texts(self, paths: Iterable[str]) -> dict[str, str]:
        return self._reader(list(paths))


def git_tree(rev: str) -> Tree:
    return Tree(tracked(rev), lambda paths: read_texts(rev, paths))


def memory_tree(files: dict[str, str]) -> Tree:
    snapshot = dict(files)
    return Tree(snapshot, lambda paths: {p: snapshot[p] for p in paths})


def as_tree(source: str | Tree) -> Tree:
    return source if isinstance(source, Tree) else git_tree(source)


def load(data: Path, name: str) -> Any:
    return json.loads((data / name).read_text(encoding="utf-8"))


# --- Discovery -------------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class Edge:
    """``source`` depends on ``target`` (a tracked path, directory or dotted module).

    ``path-base`` marks a directory whose file name is computed at run time (``BASE / name``):
    the exact files come from the inventory's ``computed_references`` table.
    """

    source: str
    target: str
    kind: str  # import | local-import | dotted-string | path | path-base


def is_primary(path: str) -> bool:
    return path.startswith(PRIMARY_ROOTS) or path in ROOT_FILES


def scanned(path: str, extra: Iterable[str] = ()) -> bool:
    if path in NOT_SCANNED:
        return False
    if not (is_primary(path) or path in set(extra)):
        return False
    name = PurePosixPath(path).name
    return name in SCANNED_NAMES or name.endswith(SCANNED_SUFFIXES)


def module_name(path: str) -> str:
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def python_imports(path: str, tree: ast.Module) -> Iterator[Edge]:
    """Absolute and relative imports, marking those not at module level."""
    package = module_name(path)
    if not path.endswith("__init__.py"):
        package = package.rpartition(".")[0]
    top = {id(node) for node in tree.body}
    for node in ast.walk(tree):
        kind = "import" if id(node) in top else "local-import"
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield Edge(path, alias.name, kind)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")
                base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
                stem = ".".join([*base, node.module] if node.module else base)
            else:
                stem = node.module or ""
            for alias in node.names:
                yield Edge(path, f"{stem}.{alias.name}" if alias.name != "*" else stem, kind)


class PathFolder:
    """Fold ``Path`` expressions built from string constants into repository-relative paths.

    ``ROOT = Path(__file__).resolve().parents[N]`` and imported ``ROOT``/``REPO_ROOT`` stand for
    the repository root; ``PLAN = ROOT / "docs/x"``, ``V09 = Path("docs/x")`` and
    ``PLAN / "a.json"`` fold to ``docs/x`` and ``docs/x/a.json``. A ``/`` whose right operand is
    not a constant (``BASE / name``) is reported as an unresolved base directory.
    """

    def __init__(self, tree: ast.Module) -> None:
        self.env: dict[str, set[str]] = defaultdict(set)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if (alias.asname or alias.name) in ROOT_NAMES:
                        self.env[alias.asname or alias.name].add("")
        for _ in range(3):  # constants defined from other constants, in any order
            for node in ast.walk(tree):
                targets: list[ast.expr] = []
                if isinstance(node, ast.Assign):
                    targets, value = node.targets, node.value
                elif isinstance(node, ast.AnnAssign) and node.value is not None:
                    targets, value = [node.target], node.value
                else:
                    continue
                folded = self.value(value)
                for target in targets:
                    if isinstance(target, ast.Name) and folded:
                        self.env[target.id] |= folded

    def value(self, node: ast.expr) -> set[str] | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value.rstrip("/")
            return {text} if REPO_PATH.fullmatch(node.value) else None
        if isinstance(node, ast.Name):
            return set(self.env[node.id]) if node.id in self.env else None
        if isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name in PATH_CALLS and len(node.args) == 1:
                return self.value(node.args[0])
            if isinstance(func, ast.Attribute) and func.attr in ("resolve", "absolute"):
                return self.value(func.value)
            if name == "str" and len(node.args) == 1:
                return self.value(node.args[0])
            return None
        if isinstance(node, ast.Subscript):
            base = node.value
            if (
                isinstance(base, ast.Attribute)
                and base.attr == "parents"
                and "__file__" in ast.unparse(base)
            ):
                return {""}
            return None
        if isinstance(node, ast.Attribute) and node.attr == "rootpath":
            return {""}
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            left = self.value(node.left)
            right = self.value_or_name(node.right)
            if not left or not right:
                return None
            return {join(a, b) for a in left for b in right}
        return None

    def value_or_name(self, node: ast.expr) -> set[str] | None:
        """A right-hand ``/`` operand: any string constant (a file name) or a folded constant."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value.strip("/")}
        return self.value(node)

    def scan(self, tree: ast.Module) -> tuple[set[str], set[str]]:
        """(folded paths, unresolved base directories) of every ``/`` expression in ``tree``."""
        resolved: set[str] = set()
        bases: set[str] = set()
        for node in ast.walk(tree):
            if not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div)):
                continue
            left = self.value(node.left)
            if not left:
                continue
            right = self.value_or_name(node.right)
            if right:
                resolved |= {join(a, b) for a in left for b in right}
            else:
                bases |= {a for a in left if a}
        return {p for p in resolved if p}, bases


def join(left: str, right: str) -> str:
    return right if not left else f"{left}/{right}" if right else left


def existing_prefix(candidate: str, files: set[str], dirs: set[str]) -> str:
    """The longest prefix of ``candidate`` that is a tracked file or directory ("" if none)."""
    candidate = candidate.split("#", 1)[0].rstrip("/.,`'\")")
    while candidate and candidate not in files and candidate not in dirs:
        if "/" not in candidate:
            return ""
        candidate = candidate.rsplit("/", 1)[0]
    return candidate


@functools.lru_cache(maxsize=4096)
def parse(text: str) -> ast.Module:
    """Parse Python source once per distinct text (the simulation rescans unchanged files)."""
    return ast.parse(text)


@dataclass(frozen=True)
class FileFacts:
    """What one file's text says, before any check against the tree it is in."""

    edges: tuple[Edge, ...]  # imports and dotted strings: independent of the tree
    literals: tuple[str, ...]  # repository-relative path literals
    folded: tuple[str, ...]  # Path ``/`` expressions folded from constants
    bases: tuple[str, ...]  # directories under which a file name is computed at run time
    imported: tuple[str, ...]  # top-level names of ``import x`` statements


@functools.lru_cache(maxsize=8192)
def file_facts(path: str, text: str) -> FileFacts:
    edges: list[Edge] = []
    folded: set[str] = set()
    bases: set[str] = set()
    imported: list[str] = []
    if path.endswith(".py"):
        parsed = parse(text)
        edges.extend(python_imports(path, parsed))
        folded, bases = PathFolder(parsed).scan(parsed)
        imported = [
            alias.name
            for node in ast.walk(parsed)
            if isinstance(node, ast.Import)
            for alias in node.names
        ]
        strings = [
            node.value
            for node in ast.walk(parsed)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        ]
    elif path.endswith((".ts", ".tsx", ".js", ".toml", ".yml", ".yaml")) or (
        PurePosixPath(path).name in SCANNED_NAMES
    ):
        strings = [text]
    else:
        strings = []
    for string in strings:
        for match in DOTTED_ENGINE.finditer(string):
            edges.append(Edge(path, match.group(1), "dotted-string"))
    literals = tuple(m.group(1) for m in PATH_LITERAL.finditer(text))
    return FileFacts(
        tuple(edges), literals, tuple(sorted(folded)), tuple(sorted(bases)), tuple(imported)
    )


def path_edges(path: str, facts: FileFacts, files: set[str], dirs: set[str]) -> Iterator[Edge]:
    """Literal and folded path references resolved against the tree (longest existing prefix).

    ``sys.path.insert(0, str(ROOT / "dir"))`` then ``import name`` depends on ``dir/name.py``.
    """
    found: set[str] = set()
    for candidate in (*facts.literals, *facts.folded):
        target = existing_prefix(candidate, files, dirs)
        if target and target != path and target.count("/") >= 1:
            yield Edge(path, target, "path")
            if candidate in facts.folded:
                found.add(target)
    for base in facts.bases:
        target = existing_prefix(base, files, dirs)
        if target in dirs and target.count("/") >= 1:
            yield Edge(path, target, "path-base")
    for name in facts.imported:
        for directory in found & dirs:
            module = f"{directory}/{name}.py"
            if module in files:
                yield Edge(path, module, "path")


def discover(source: str | Tree, extra_scanned: Iterable[str] = ()) -> list[Edge]:
    tree = as_tree(source)
    files = set(tree.paths)
    dirs = directories(tree.paths)
    extra = list(extra_scanned)
    edges: set[Edge] = set()
    texts = tree.texts([p for p in tree.paths if scanned(p, extra)])
    for path, text in texts.items():
        facts = file_facts(path, text)
        edges.update(facts.edges)
        edges.update(path_edges(path, facts, files, dirs))
    return sorted(edges)


def directories(paths: Iterable[str]) -> set[str]:
    return {str(p) for f in paths for p in PurePosixPath(f).parents if str(p) != "."}


def outside_root_targets(
    edges: Iterable[Edge], table: list[dict[str, Any]], files: set[str], dirs: set[str]
) -> tuple[dict[str, set[str]], list[str]]:
    """Exact outside-root files code depends on, with the files that reference them.

    A literal or folded reference to a directory counts only through the exact files under it:
    a directory constant (``PLAN``) used to build exact file paths is not itself a dependency.
    A computed reference (``BASE / name``) and a directory named without any exact file need a
    ``computed_references`` row naming the exact files, the whole directory (for a tool that lists
    it) or no file (a mention only); anything else is a problem.
    """
    found: dict[str, set[str]] = defaultdict(set)
    named_dirs: dict[str, set[str]] = defaultdict(set)
    bases: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        if edge.kind not in ("path", "path-base") or is_primary(edge.target):
            continue
        if edge.kind == "path-base":
            bases[edge.source].add(edge.target)
        elif edge.target in files:
            found[edge.target].add(edge.source)
        else:
            named_dirs[edge.source].add(edge.target)
    problems: list[str] = []
    resolved: set[tuple[str, str]] = set()
    for row in table:
        source, base = row["source"], row["base"]
        if base not in bases[source] | named_dirs[source]:
            problems.append(f"computed reference is not discovered in its source: {source} {base}")
        modes = [k for k in ("files", "whole_directory", "mention_only") if k in row]
        if len(modes) != 1 or not row.get("how"):
            problems.append(
                f"computed reference needs one of files/whole_directory/mention_only "
                f"and how: {source} {base}"
            )
        for name in row.get("files", []):
            if name not in files or not name.startswith(base + "/"):
                problems.append(f"computed reference names no tracked file under {base}: {name}")
            else:
                found[name].add(source)
        if "whole_directory" in row:
            found[base].add(source)
        resolved.add((source, base))
    for source, names in sorted(bases.items()):
        for base in sorted(names):
            if (source, base) not in resolved:
                problems.append(
                    f"computed reference has no exact files: {source} builds names under {base}; "
                    "add a computed_references row"
                )
    for source, names in sorted(named_dirs.items()):
        for directory in sorted(names):
            exact = any(
                target.startswith(directory + "/") and source in sources
                for target, sources in found.items()
            )
            if not exact and (source, directory) not in resolved:
                problems.append(
                    f"directory-level outside-root reference: {source} names {directory} "
                    "without an exact file; add a computed_references row"
                )
    return found, problems


# --- Inventory -------------------------------------------------------------------------------


def check_inventory(data: Path, rev: str | Tree | None = None) -> list[str]:
    inventory = load(data, "inventory.json")
    tree = as_tree(rev or inventory["reviewed_commit"])
    label = rev[:8] if isinstance(rev, str) else inventory["reviewed_commit"][:8]
    paths = tree.paths
    files = set(paths)
    dirs = directories(paths)
    problems: list[str] = []

    entries: dict[str, dict[str, Any]] = {}
    for entry in inventory["entries"]:
        if entry["path"] in entries:
            problems.append(f"duplicate entry: {entry['path']}")
        entries[entry["path"]] = entry
        if entry["class"] not in inventory["classes"]:
            problems.append(f"unknown class {entry['class']!r}: {entry['path']}")
        if entry["class"] in inventory["read_classes"] and not entry.get("reader"):
            problems.append(f"no reader recorded: {entry['path']}")
        if entry["class"] not in inventory["read_classes"] and not entry.get("reason"):
            problems.append(f"no exclusion reason or integration path: {entry['path']}")
    for path in sorted(set(entries) - files - dirs):
        problems.append(f"entry is not a tracked path at {label}: {path}")

    groups = inventory["groups"]
    for path in paths:
        if path in entries:
            continue
        if is_primary(path):
            problems.append(f"engineering path omitted from the inventory: {path}")
            continue
        matches = [g for g in groups if path.startswith(g["prefix"])]
        if not matches:
            problems.append(f"tracked path covered by no entry or group: {path}")
        elif len({g["prefix"] for g in matches}) > 1 and not _nested(matches):
            problems.append(f"tracked path in overlapping groups: {path}")
    for group in groups:
        if not group.get("reason") or group["class"] not in inventory["classes"]:
            problems.append(f"group without class/reason: {group['prefix']}")
        if not any(p.startswith(group["prefix"]) for p in paths):
            problems.append(f"group matches no tracked path: {group['prefix']}")

    live_tools = [e["path"] for e in inventory["entries"] if e["class"] == "live-tool"]
    referenced, unresolved = outside_root_targets(
        discover(tree, live_tools), inventory.get("computed_references", []), files, dirs
    )
    problems.extend(unresolved)
    for target, sources in sorted(referenced.items()):
        entry = entries.get(target)
        if entry is None:
            problems.append(
                f"outside-root dependency has no explicit entry: {target} "
                f"(referenced by {', '.join(sorted(sources))})"
            )
            continue
        declared = set(entry.get("referenced_by", []))
        if declared != sources:
            problems.append(
                f"referenced_by differs for {target}: missing {sorted(sources - declared)}, "
                f"stale {sorted(declared - sources)}"
            )
    for path, entry in sorted(entries.items()):
        if entry.get("referenced_by") and path not in referenced:
            problems.append(f"declared dependency target is not referenced by code: {path}")
        if entry.get("referenced_by") and path in dirs and path not in files:
            whole = {
                r["source"]
                for r in inventory.get("computed_references", [])
                if r["base"] == path and "whole_directory" in r
            }
            if set(entry["referenced_by"]) - whole:
                problems.append(f"outside-root entry is a directory, not an exact file: {path}")
    return problems


def _nested(groups: list[dict[str, Any]]) -> bool:
    """Overlap is allowed only when the longest prefix is the one meant (it is listed first)."""
    prefixes = [g["prefix"] for g in groups]
    return all(a.startswith(b) or b.startswith(a) for a in prefixes for b in prefixes)


# --- Module map ------------------------------------------------------------------------------


def python_modules(paths: Iterable[str], root: str = "engine/") -> dict[str, str]:
    return {module_name(p): p for p in paths if p.startswith(root) and p.endswith(".py")}


def map_index(rows: list[dict[str, Any]], kind: str) -> dict[str, dict[str, Any]]:
    return {r["old"]: r for r in rows if r["kind"] == kind}


def target_of(module: str, modules: dict[str, dict[str, Any]]) -> str | None:
    """The target module for ``module`` or one of its attributes (longest mapped prefix)."""
    parts = module.split(".")
    for end in range(len(parts), 0, -1):
        row = modules.get(".".join(parts[:end]))
        if row is not None and (end > 1 or len(parts) == 1):
            return str(row["new"])
    return None


def defining_module(name: str, current: dict[str, str]) -> str | None:
    """The longest prefix of ``name`` that is a current module, if any."""
    parts = name.split(".")
    for end in range(len(parts), 0, -1):
        if ".".join(parts[:end]) in current:
            return ".".join(parts[:end])
    return None


def layer_of(module: str, layers: dict[str, str]) -> str | None:
    best = None
    for prefix, layer in layers.items():
        if (module == prefix or module.startswith(prefix + ".")) and (
            best is None or len(prefix) > len(best[0])
        ):
            best = (prefix, layer)
    return best[1] if best else None


def row_key(row: dict[str, Any]) -> tuple[str, str, str]:
    second = {"file": row["new"], "absent": row.get("scope", ""), "present": row.get("scope", "")}
    return (row["kind"], row["old"], second.get(row["kind"], ""))


FILE_ACTIONS = ("move", "merge", "create", "delete")


def check_map(data: Path, rev: str | Tree | None = None, *, simulate: bool = True) -> list[str]:
    """Map completeness, consumers and rules; ``simulate`` adds every ticket's ideal landing."""
    inventory = load(data, "inventory.json")
    plan = load(data, "module-map.json")
    tree = as_tree(rev or inventory["reviewed_commit"])
    paths = tree.paths
    problems: list[str] = []
    rows: list[dict[str, Any]] = plan["rows"]
    tickets = list(plan["tickets"])

    seen: set[tuple[str, str, str]] = set()
    for row in rows:
        key = row_key(row)
        if key in seen:
            problems.append(f"duplicate map row: {row['kind']} {row['old'] or row['new']}")
        seen.add(key)
        if row["ticket"] not in tickets:
            problems.append(f"row names an unknown ticket {row['ticket']!r}: {row['old']}")
        if row["kind"] not in plan["kinds"]:
            problems.append(f"unknown row kind {row['kind']!r}: {row['old']}")
        if row["kind"] == "file":
            action = row.get("action")
            if action not in FILE_ACTIONS:
                problems.append(f"file row has no valid action: {row['old'] or row['new']}")
            elif bool(row["old"]) == (action == "create") or bool(row["new"]) == (
                action == "delete"
            ):
                problems.append(f"file row paths do not fit its action {action}: {row}")
        if row["kind"] == "absent":
            try:
                pattern = re.compile(row["old"], re.MULTILINE)
            except re.error as exc:
                problems.append(f"absent row pattern does not compile: {row['old']} ({exc})")
                continue
            if not row.get("scope") or "ideal" not in row or pattern.search(str(row["ideal"])):
                problems.append(
                    f"absent row needs a scope and an ideal text it does not match: {row}"
                )
        if row["kind"] == "present":
            try:
                stale, _ = (re.compile(row[k], re.MULTILINE) for k in ("old", "new"))
            except re.error as exc:
                problems.append(f"present row pattern does not compile: {row['new']} ({exc})")
                continue
            # the simulation shows that ``new`` matches after the ideal landing and not before
            if not row.get("scope") or "ideal" not in row or stale.search(str(row["ideal"])):
                problems.append(
                    "present row needs a scope and an ideal text its old pattern does not "
                    f"match: {row}"
                )
    for ticket in tickets:
        if not any(is_change(r) for r in rows if r["ticket"] == ticket):
            problems.append(f"{ticket} has no change row: its landed check would be vacuous")

    modules = map_index(rows, "module")
    names = {**modules, **map_index(rows, "symbol")}
    current = python_modules(paths)
    for name in sorted(set(current) - set(modules)):
        problems.append(f"current module has no map row: {name}")
    for name in sorted(set(modules) - set(current)):
        problems.append(f"map row names no current module: {name}")

    targets: dict[str, list[str]] = defaultdict(list)
    for row in modules.values():
        targets[row["new"]].append(row["old"])
    for new, olds in sorted(targets.items()):
        if not new:
            continue
        merged = {modules[o].get("merge") for o in olds}
        if len(olds) > 1 and (None in merged or len(merged) != 1):
            problems.append(f"target {new} has several sources without one shared merge note")

    resources = map_index(rows, "resource")
    for path in paths:
        if path.startswith("engine/") and not path.endswith(".py") and path not in resources:
            problems.append(f"packaged resource has no map row: {path}")
    test_dirs = map_index(rows, "test-dir")
    for path in paths:
        if path.startswith("tests/engine/") and not any(
            path.startswith(d.rstrip("/") + "/") for d in test_dirs
        ):
            problems.append(f"test file is under no mapped test directory: {path}")

    edges = discover(tree)
    not_modules = set(plan["not_modules"])
    for edge in edges:
        if edge.target in not_modules or any(edge.target.startswith(n + ".") for n in not_modules):
            continue
        if edge.target.startswith("engine.") and edge.kind not in ("path", "path-base"):
            module = defining_module(edge.target, current)
            if module in (None, "engine") or (module not in modules and edge.target not in names):
                problems.append(f"orphan consumer: {edge.source} -> {edge.target}")
        if (
            edge.kind == "path"
            and edge.target.startswith("engine/")
            and edge.target not in resources
            and not any(
                edge.target == p or p.startswith(edge.target + "/")
                for p in (*current.values(), *resources)
            )
        ):
            problems.append(f"path consumer names nothing mapped: {edge.source} -> {edge.target}")
    for entry in plan["entry_points"]:
        if target_of(entry["old"], names) is None:
            problems.append(f"entry point not mapped: {entry['old']}")
        if not entry.get("support"):
            problems.append(f"entry point has no support mode: {entry['old']}")

    problems.extend(check_rules(plan, edges, names))
    if simulate:
        problems.extend(simulate_plan(plan, tree))
    return problems


def live_paths(root: Path) -> list[str]:
    """Every file under ``engine/`` in the working tree at ``root``, tracked or not."""
    return sorted(
        path.relative_to(root).as_posix()
        for path in (root / "engine").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    )


def check_live(data: Path, paths: Iterable[str]) -> list[str]:
    """Working-tree modules the map does not know: not a module row's ``old`` or ``new``, not a
    planned file and outside every target-layout package (ADR-074)."""
    plan = load(data, "module-map.json")
    rows: list[dict[str, Any]] = plan["rows"]
    modules = python_modules(paths)
    if not modules:
        return ["no Python module under engine/ in the working tree: the check would be vacuous"]
    planned = {r[k] for r in rows if r["kind"] == "module" for k in ("old", "new") if r[k]}
    planned |= {
        module_name(r["new"])
        for r in rows
        if r["kind"] == "file" and r["new"].startswith("engine/") and r["new"].endswith(".py")
    }
    targets = [prefix for prefix in plan["layers"] if prefix.startswith("engine.")]
    return [
        f"working-tree module has no map row and is outside every target package: {name} ({path})"
        for name, path in sorted(modules.items())
        if name not in planned and not any(name == t or name.startswith(t + ".") for t in targets)
    ]


def check_rules(
    plan: dict[str, Any], edges: list[Edge], modules: dict[str, dict[str, Any]]
) -> list[str]:
    """Project current module-level imports onto the target and check the dependency rules."""
    problems: list[str] = []
    layers: dict[str, str] = plan["layers"]
    allowed = {layer: set(deps) for layer, deps in plan["allowed"].items()}
    removed = {(r["source"], r["target"]) for r in plan["removed_edges"]}
    graph: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        if edge.kind in ("path", "path-base") or not edge.source.startswith("engine/"):
            continue
        source = target_of(module_name(edge.source), modules)
        target = target_of(edge.target, modules) if edge.target.startswith("engine.") else None
        if not source or not target or edge.kind == "dotted-string":
            continue
        a, b = layer_of(source, layers), layer_of(target, layers)
        if a is None or b is None:
            problems.append(f"target module outside every layer: {source if a is None else target}")
            continue
        if a == b or any(
            edge.source == src and (edge.target == tgt or edge.target.startswith(tgt + "."))
            for src, tgt in removed
        ):
            continue
        if b not in allowed.get(a, set()):
            problems.append(f"forbidden dependency {a} -> {b}: {edge.source} imports {edge.target}")
        graph[a].add(b)
    cycle = find_cycle(graph)
    if cycle:
        problems.append(f"layer cycle: {' -> '.join(cycle)}")
    for layer, deps in allowed.items():
        for dep in deps:
            if layer in allowed.get(dep, set()):
                problems.append(f"rules allow a two-way dependency: {layer} <-> {dep}")
    for exception in plan.get("import_exceptions", []):
        # A named exception may only open a forbidden layer to exact public names (ADR-070 §1).
        if layer_of(exception["target"], layers) is None:
            problems.append(f"import exception names no layer: {exception['target']}")
        if not exception.get("names") or not exception.get("adr") or not exception.get("importer"):
            problems.append(f"import exception needs importer, exact names and an ADR: {exception}")
    return problems


def find_cycle(graph: dict[str, set[str]]) -> list[str]:
    state: dict[str, int] = {}
    stack: list[str] = []

    def visit(node: str) -> list[str]:
        state[node] = 1
        stack.append(node)
        for nxt in sorted(graph.get(node, ())):
            if state.get(nxt) == 1:
                return [*stack[stack.index(nxt) :], nxt]
            if nxt not in state:
                found = visit(nxt)
                if found:
                    return found
        stack.pop()
        state[node] = 2
        return []

    for node in sorted(graph):
        if node not in state:
            found = visit(node)
            if found:
                return found
    return []


# --- Landed (after a corrective ticket) ------------------------------------------------------


def is_change(row: dict[str, Any]) -> bool:
    """A row whose landing is observable: something moves, appears or disappears."""
    if row["kind"] == "module":
        return bool(row["old_path"] != row["new_path"])
    if row["kind"] == "file":
        return True
    return bool(row["old"] != row["new"])


def present(path: str, paths: set[str]) -> bool:
    if path.endswith("/"):
        return any(p.startswith(path) for p in paths)
    return path in paths


def translate(path: str, rows: list[dict[str, Any]]) -> str:
    """``path`` after the directory moves among ``rows`` (a file inside a moved test dir)."""
    for row in rows:
        if row["kind"] == "test-dir" and path.startswith(row["old"]) and row["old"] != row["new"]:
            return str(row["new"]) + path[len(row["old"]) :]
    return path


def module_file(dotted: str, paths: set[str]) -> tuple[str, str] | None:
    """(file, remaining attribute path) of the longest prefix of ``dotted`` that is a module."""
    parts = dotted.split(".")
    for end in range(len(parts), 0, -1):
        stem = "/".join(parts[:end])
        for candidate in (f"{stem}.py", f"{stem}/__init__.py"):
            if candidate in paths:
                return candidate, ".".join(parts[end:])
    return None


def top_level_names(text: str) -> set[str]:
    names: set[str] = set()
    for node in parse(text).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names |= {t.id for t in node.targets if isinstance(t, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split(".")[0] for a in node.names}
    return names


def bound(dotted: str, tree: Tree, paths: set[str]) -> bool:
    """Whether ``dotted`` is a module, or a name bound at the top level of its module."""
    found = module_file(dotted, paths)
    if found is None:
        return False
    path, rest = found
    if not rest:
        return True
    return rest.split(".")[0] in top_level_names(tree.texts([path])[path])


ENTRY_DOTTED = re.compile(r"\bengine(?:\.\w+)+")


def entry_target(entry: dict[str, Any]) -> str | None:
    match = ENTRY_DOTTED.search(entry["new"])
    return match.group(0) if match else None


def origins(path: str, plan: dict[str, Any], ticket: str) -> set[str]:
    """The earlier names of ``path``: undo the moves of every ticket before ``ticket``.

    A delete row names a path as it is when its ticket starts (``tests/engine/codec/x.py``); on a
    tree where the earlier ticket has not landed the same file still has its reviewed name
    (``tests/engine/foundation/fund02/x.py``), so ``landed`` checks both.
    """
    order = list(plan["tickets"])
    if ticket not in order:
        return set()
    names = {path}
    for earlier in reversed(order[: order.index(ticket)]):
        found: set[str] = set()
        for row in (r for r in plan["rows"] if r["ticket"] == earlier):
            kind = row["kind"]
            for name in names:
                if kind == "test-dir" and row["old"] != row["new"] and name.startswith(row["new"]):
                    found.add(row["old"] + name[len(row["new"]) :])
                elif kind == "file" and row.get("action") in ("move", "merge"):
                    if name == row["new"]:
                        found.add(row["old"])
                elif kind == "module" and row["new_path"] and row["old_path"] != row["new_path"]:
                    if name == row["new_path"]:
                        found.add(row["old_path"])
                elif kind == "resource" and row["old"] != row["new"] and name == row["new"]:
                    found.add(row["old"])
        names |= found
    return names - {path}


def absent_matches(row: dict[str, Any], tree: Tree, scopes: Iterable[str] = ()) -> list[str]:
    """``path:line`` of every match of an ``absent`` row's pattern inside its scope.

    ``scopes`` adds the scope's earlier names (the directory before an earlier ticket moved it).
    """
    pattern = re.compile(row["old"], re.MULTILINE)
    prefixes = (row["scope"], *scopes)
    inside = [p for p in tree.paths if p.startswith(prefixes) and scanned(p)]
    found: list[str] = []
    for path, text in tree.texts(inside).items():
        for match in pattern.finditer(text):
            found.append(f"{path}:{text.count(chr(10), 0, match.start()) + 1}")
    return found


def present_matches(row: dict[str, Any], tree: Tree) -> list[str]:
    """``path:line`` of every match of a ``present`` row's ``new`` pattern inside its scope.

    A ``present`` row (ADR-072) names a guard that a ticket must retarget, not drop: its ``new``
    pattern must match in ``scope`` after the ticket, so a guard renamed to a vacuous target (the
    simulation's ``engine.REMOVED``, or the entry deleted) is named.
    """
    pattern = re.compile(row["new"], re.MULTILINE)
    inside = [p for p in tree.paths if p.startswith(row["scope"]) and scanned(p)]
    return [
        f"{path}:{text.count(chr(10), 0, match.start()) + 1}"
        for path, text in tree.texts(inside).items()
        for match in pattern.finditer(text)
    ]


def row_problems(
    row: dict[str, Any],
    rows: list[dict[str, Any]],
    paths: set[str],
    tree: Tree,
    earlier: Callable[[str], set[str]] = lambda _: set(),
) -> list[str]:
    """What is not yet true of ``row`` in ``paths`` (empty when the row has landed).

    ``earlier`` gives a path's names before the earlier tickets moved it, so a file that a row
    deletes or moves must be gone under those names too.
    """
    problems: list[str] = []
    kind = row["kind"]
    if kind == "module":
        old, new = row["old_path"], row["new_path"]
        if new and not present(new, paths):
            problems.append(f"target module missing: {new}")
        if old != new and present(old, paths):
            problems.append(f"old module still present: {old}")
    elif kind in ("resource", "test-dir"):
        if row["old"] != row["new"] and present(row["old"], paths):
            problems.append(f"old {kind} still present: {row['old']}")
        if not present(row["new"], paths):
            problems.append(f"target {kind} missing: {row['new']}")
    elif kind == "symbol":
        if not bound(row["new"], tree, paths):
            problems.append(f"target symbol not defined: {row['new']}")
    elif kind == "absent":
        for where in absent_matches(row, tree, earlier(row["scope"])):
            problems.append(f"pattern still present ({row['old']}): {where}")
    elif kind == "present":
        if not present_matches(row, tree):
            problems.append(f"required pattern missing ({row['new']}): {row['scope']}")
    elif kind == "file":
        action, old, new = row["action"], row["old"], row["new"]
        stale_names = {old, translate(old, rows), *(earlier(old) if old else set())}
        for stale in sorted(stale_names - {"", new}):
            if present(stale, paths):
                problems.append(f"old file still present ({action}): {stale}")
        if new and not present(new, paths):
            problems.append(f"target file missing ({action}): {new}")
    return problems


def landed_problems(plan: dict[str, Any], ticket: str, tree: Tree) -> list[str]:
    """Every row of ``ticket`` has landed in ``tree`` and nothing names an old module or path."""
    if ticket not in plan["tickets"]:
        return [f"unknown ticket {ticket}"]
    rows = [r for r in plan["rows"] if r["ticket"] == ticket]
    if not any(is_change(r) for r in rows):
        return [f"{ticket} has no change row: the check would pass vacuously"]
    paths = set(tree.paths)
    problems: list[str] = []

    def earlier(path: str) -> set[str]:
        return origins(path, plan, ticket)

    for row in rows:
        problems.extend(row_problems(row, rows, paths, tree, earlier))
    for entry in plan["entry_points"]:
        target = entry_target(entry)
        if entry["ticket"] == ticket and target and not bound(target, tree, paths):
            problems.append(f"entry point target missing: {target}")

    old_names: set[str] = set()
    old_paths: set[str] = set()
    # a module replaced by a package of the same name (identity.py -> identity/) keeps its name
    kept_names = {
        module_name(r["new"]) for r in rows if r["kind"] == "file" and r["new"].endswith(".py")
    }
    for row in rows:
        if row["kind"] == "module" and row["old_path"] != row["new_path"]:
            old_paths.add(row["old_path"])
            if row["old"] != row["new"]:
                old_names.add(row["old"])
        elif row["kind"] == "symbol" and row["old"] != row["new"]:
            old_names.add(row["old"])
        elif row["kind"] in ("resource", "test-dir") and row["old"] != row["new"]:
            old_paths.add(row["old"].rstrip("/"))
            if row["kind"] == "test-dir":
                old_names.add(module_name(row["old"].rstrip("/") + "/__init__.py"))
        elif row["kind"] == "file" and row["old"]:
            old_paths.add(row["old"].rstrip("/"))
            if row["old"].endswith(".py") and module_name(row["old"]) not in kept_names:
                old_names.add(module_name(row["old"]))
    # exact (file, literal) pairs this ticket keeps on purpose; another ticket's rows never apply
    retained = {
        (r["source"], r["target"])
        for r in plan.get("retained_references", [])
        if r["ticket"] == ticket
    }

    def kept(source: str, target: str) -> bool:
        return (source, target) in retained

    named: set[str] = set()
    for edge in discover(tree):
        if edge.kind in ("path", "path-base"):
            if any(edge.target == o or edge.target.startswith(o + "/") for o in old_paths):
                named.add(f"still names a moved path: {edge.source} -> {edge.target}")
        elif any(edge.target == o or edge.target.startswith(o + ".") for o in old_names):
            named.add(f"still names a moved module: {edge.source} -> {edge.target}")
    # A literal naming a path that no longer exists is not an edge, so scan the text itself.
    texts = tree.texts([p for p in tree.paths if scanned(p)])
    for source, text in texts.items():
        for raw in file_facts(source, text).literals:
            literal = raw.split("#", 1)[0].rstrip("/.,`'\")")
            stale = any(literal == o or literal.startswith(o + "/") for o in old_paths)
            if stale and not kept(source, literal):
                named.add(f"still names a moved path: {source} -> {literal}")
    for problem in sorted(named):
        source, _, target = problem.partition(": ")[2].partition(" -> ")
        if not kept(source, target):
            problems.append(problem)
    return problems


def check_landed(data: Path, ticket: str, rev: str | Tree) -> list[str]:
    """After ``ticket``: its rows have landed and nothing names an old module or path."""
    return landed_problems(load(data, "module-map.json"), ticket, as_tree(rev))


# --- Landing simulation ------------------------------------------------------------------------


RELATIVE_IMPORT = re.compile(r"^([ \t]*from )(\.+)([\w.]*)( import )", re.MULTILINE)
REMOVED = "engine.REMOVED"  # stands in for a consumer the ideal landing rewrites or drops


def absolute_imports(path: str, text: str) -> str:
    """``text`` with its relative imports spelled absolutely, so a move can rename them."""
    package = module_name(path)
    if not path.endswith("__init__.py"):
        package = package.rpartition(".")[0]

    def absolute(match: re.Match[str]) -> str:
        head, dots, rest, tail = match.groups()
        base = package.split(".")
        base = base[: len(base) - (len(dots) - 1)] if len(dots) > 1 else base
        return f"{head}{'.'.join([*base, rest] if rest else base)}{tail}"

    return RELATIVE_IMPORT.sub(absolute, text)


def base_files(tree: Tree) -> dict[str, str]:
    """Every tracked path with its text where discovery reads it (other contents are empty).

    Relative ``from .x import`` lines are made absolute, so the simulation renames them like
    any other consumer.
    """
    texts = tree.texts([p for p in tree.paths if scanned(p)])
    return {
        p: absolute_imports(p, texts[p]) if p.endswith(".py") and p in texts else texts.get(p, "")
        for p in tree.paths
    }


def _sub_path(old: str, new: str) -> tuple[re.Pattern[str], str]:
    if old.endswith("/"):
        return re.compile(r"(?<![\w./-])" + re.escape(old.rstrip("/")) + r"(?=/|\b)"), new.rstrip(
            "/"
        )
    return re.compile(r"(?<![\w./-])" + re.escape(old) + r"(?![\w.-])"), new


def _sub_name(old: str, new: str) -> tuple[re.Pattern[str], str]:
    return re.compile(r"(?<![\w.])" + re.escape(old) + r"(?!\w)"), new


FROM_IMPORT = re.compile(r"^([ \t]*)from ([\w.]+) import (?:\(([^)]*)\)|([\w ,]+)$)", re.MULTILINE)


def _split_from_import(match: re.Match[str], renamed: dict[str, str]) -> str:
    """``from a import b`` where ``a.b`` is a renamed module becomes ``from x import y as b``."""
    indent, package, grouped, plain = match.groups()
    names = (grouped if grouped is not None else plain).replace("\n", " ")
    kept: list[str] = []
    lines: list[str] = []
    for item in (n.strip() for n in names.split(",")):
        if not item or item.startswith("#"):
            continue
        name, _, alias = item.partition(" as ")
        new = renamed.get(f"{package}.{name.strip()}")
        if new and "." in new:
            parent, _, leaf = new.rpartition(".")
            lines.append(f"{indent}from {parent} import {leaf} as {(alias or name).strip()}")
        else:
            kept.append(item)
    if not lines:
        return match.group(0)
    if kept:
        lines.insert(0, f"{indent}from {package} import {', '.join(kept)}")
    return "\n".join(lines)


def apply_ticket(
    plan: dict[str, Any], ticket: str, files: dict[str, str], skip: dict[str, Any] | None = None
) -> tuple[dict[str, str], list[str]]:
    """The tree after an ideal landing of ``ticket`` (without ``skip``), and any plan problems."""
    state = dict(files)
    problems: list[str] = []
    rows = [r for r in plan["rows"] if r["ticket"] == ticket and r is not skip]
    merges = {
        r["new_path"] if r["kind"] == "module" else r["new"]
        for r in rows
        if r.get("merge") or r.get("action") == "merge"
    }
    path_moves: list[tuple[str, str]] = []
    name_moves: list[tuple[str, str]] = []

    def put(path: str, text: str, what: str) -> None:
        if path in state and path not in merges:
            problems.append(f"plan: {ticket} {what} overwrites {path}")
        state[path] = (state[path] + "\n" + text) if path in state else text

    def take(path: str, what: str) -> str | None:
        if path not in state:
            problems.append(f"plan: {ticket} {what} names a path absent when it starts: {path}")
            return None
        return state.pop(path)

    for row in rows:  # a guard is retargeted where it stands when the ticket starts
        if row["kind"] == "present":
            stale = re.compile(row["old"], re.MULTILINE)
            ideal = str(row["ideal"]).replace("\\", "\\\\")  # literal text, not a template
            inside = [p for p in state if p.startswith(row["scope"]) and scanned(p)]
            if not any(stale.search(state[p]) for p in inside):
                problems.append(
                    f"plan: {ticket} present row's old pattern is not in {row['scope']} "
                    f"when it starts: {row['old']}"
                )
            for path in inside:
                state[path] = stale.sub(ideal, state[path])
    for row in rows:  # single files first: they may leave a directory this ticket then moves
        if row["kind"] != "file":
            continue
        action, old, new = row["action"], row["old"], row["new"]
        if action == "create":
            if new.endswith("/"):
                put(new + PLANNED, "", "create")
            else:
                put(new, "", "create")
        elif action == "delete" and old.endswith("/"):
            doomed = [p for p in state if p.startswith(old)]
            if not doomed:
                problems.append(f"plan: {ticket} delete names a path absent when it starts: {old}")
            for path in doomed:
                del state[path]
        else:
            text = take(old, action)
            if text is not None and action != "delete":
                put(new, text, action)
                path_moves.append((old, new))
    for row in rows:
        if row["kind"] == "module" and row["old_path"] != row["new_path"]:
            text = take(row["old_path"], "module")
            if text is not None and row["new_path"]:
                put(row["new_path"], text, "module")
                path_moves.append((row["old_path"], row["new_path"]))
        elif row["kind"] == "resource" and row["old"] != row["new"]:
            text = take(row["old"], "resource")
            if text is not None:
                put(row["new"], text, "resource")
                path_moves.append((row["old"], row["new"]))
    for row in rows:
        if row["kind"] == "test-dir" and row["old"] != row["new"]:
            inside = sorted(p for p in state if p.startswith(row["old"]))
            if not inside:
                problems.append(f"plan: {ticket} test-dir is empty when it starts: {row['old']}")
            for path in inside:
                target = row["new"] + path[len(row["old"]) :]
                text = state.pop(path)
                if target in state and target not in merges:
                    problems.append(f"plan: {ticket} test-dir {row['old']} overwrites {target}")
                state[target] = (state[target] + "\n" + text) if target in state else text
            path_moves.append((row["old"], row["new"]))
    for old, new in path_moves:
        if old.endswith(".py") and new.endswith(".py"):
            name_moves.append((module_name(old), module_name(new)))
        elif old.endswith("/") and new.endswith("/"):
            name_moves.append((module_name(old + "__init__.py"), module_name(new + "__init__.py")))
    for row in rows:
        if row["kind"] in ("module", "symbol") and row["old"] != row["new"]:
            name_moves.append((row["old"], row["new"] or REMOVED))
    bindings = [r["new"] for r in rows if r["kind"] == "symbol" and r["new"]]
    bindings += [
        t for e in plan["entry_points"] if e["ticket"] == ticket and (t := entry_target(e))
    ]
    if skip is not None and skip["kind"] == "symbol":  # an unlanded symbol is defined nowhere
        bindings = [b for b in bindings if b != skip["new"]]
    for dotted in bindings:
        found = module_file(dotted, set(state))
        if found is None:
            problems.append(f"plan: {ticket} target {dotted} has no module created by a row")
            continue
        path, rest = found
        if "." in rest:  # only an ancestor package exists: no row creates the defining module
            problems.append(f"plan: {ticket} target {dotted} has no module created by a row")
            continue
        if rest and rest.split(".")[0] not in top_level_names(state[path]):
            state[path] += f"\n{rest.split('.')[0]} = None\n"
    renamed = {o: n for o, n in name_moves}
    substitutions = [
        (o.rstrip("/"), *_sub_path(o, n)) for o, n in sorted(path_moves, key=lambda m: -len(m[0]))
    ] + [(o, *_sub_name(o, n)) for o, n in sorted(set(name_moves), key=lambda m: -len(m[0]))]
    for path, text in state.items():
        if not text:
            continue
        if path.endswith(".py"):
            text = FROM_IMPORT.sub(lambda m: _split_from_import(m, renamed), text)
        for literal, pattern, replacement in substitutions:
            if literal in text:  # cheap filter: most files name none of the moved paths
                text = pattern.sub(replacement, text)
        state[path] = text
    for row in rows:  # the ideal landing writes the row's ``ideal`` text over every match
        if row["kind"] == "absent":
            pattern = re.compile(row["old"], re.MULTILINE)
            ideal = str(row["ideal"]).replace("\\", "\\\\")  # literal text, not a template
            for path in [p for p in state if p.startswith(row["scope"]) and scanned(p)]:
                state[path] = pattern.sub(ideal, state[path])
    if skip is not None and skip["kind"] == "symbol" and skip["new"]:
        # An unlanded symbol row leaves its target name unbound, even where a module move would
        # carry an unchanged name along (``reader.read_registration`` -> ``registration``).
        found = module_file(skip["new"], set(state))
        if found is not None and found[1] and "." not in found[1]:
            leaf = re.compile(r"(?<![\w.])" + re.escape(found[1]) + r"(?!\w)")
            state[found[0]] = leaf.sub(found[1] + "_unlanded", state[found[0]])
    return state, problems


def simulate_plan(plan: dict[str, Any], source: str | Tree) -> list[str]:
    """Land every ticket ideally, in chain order: each change row fails before and passes after.

    Leaving one change row unlanded is exercised by the self-test, not here (see the module
    docstring).

    Also: every ticket's ``landed`` check fails on the reviewed tree itself, and every retained
    reference names a file its ticket's ideal landing leaves in place.
    """
    reviewed = as_tree(source)
    files = base_files(reviewed)
    problems: list[str] = []
    for ticket in plan["tickets"]:
        before = memory_tree(files)
        paths = set(before.paths)
        rows = [r for r in plan["rows"] if r["ticket"] == ticket]

        def earlier(path: str, ticket: str = ticket) -> set[str]:
            return origins(path, plan, ticket)

        for row in rows:
            if is_change(row) and not row_problems(row, rows, paths, before, earlier):
                problems.append(
                    f"plan: {ticket} row is satisfied before the ticket lands (vacuous): "
                    f"{row['kind']} {row['old'] or row['new']}"
                )
        if not landed_problems(plan, ticket, reviewed):
            problems.append(f"plan: {ticket} landed passes on the reviewed tree (vacuous)")
        files, applied = apply_ticket(plan, ticket, files)
        problems.extend(applied)
        problems.extend(
            f"plan: ideal landing of {ticket} fails: {p}"
            for p in landed_problems(plan, ticket, memory_tree(files))
        )
        for kept in plan.get("retained_references", []):
            if kept["ticket"] == ticket and kept["source"] not in files:
                problems.append(
                    f"plan: retained reference names a file {ticket} does not leave: "
                    f"{kept['source']}"
                )
    return problems


def landing_state(plan: dict[str, Any], source: str | Tree, upto: str) -> dict[str, str]:
    """The simulated tree just before ``upto`` lands (every earlier ticket landed ideally)."""
    files = base_files(as_tree(source))
    for ticket in plan["tickets"]:
        if ticket == upto:
            return files
        files, _ = apply_ticket(plan, ticket, files)
    raise ReviewError(f"unknown ticket {upto}")


# --- Command line ----------------------------------------------------------------------------


def report(problems: list[str], what: str) -> int:
    for problem in problems:
        print(problem)
    print(f"{what}: {'FAIL' if problems else 'PASS'} ({len(problems)} problems)")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n", 1)[0])
    parser.add_argument("command", choices=("inventory", "map", "live", "landed", "discover"))
    parser.add_argument("--rev")
    parser.add_argument("--ticket")
    parser.add_argument("--data", type=Path, default=HERE)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="working tree for live")
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            return report(check_inventory(args.data, args.rev), "inventory")
        if args.command == "map":
            return report(check_map(args.data, args.rev), "map")
        if args.command == "live":
            return report(check_live(args.data, live_paths(args.root)), "live")
        if args.command == "landed":
            if not args.ticket:
                parser.error("landed needs --ticket")
            return report(check_landed(args.data, args.ticket, args.rev or "HEAD"), "landed")
        rev = args.rev or load(args.data, "inventory.json")["reviewed_commit"]
        for edge in discover(rev):
            print(f"{edge.kind}\t{edge.source}\t{edge.target}")
        return 0
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"review data unreadable: {exc!r}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
