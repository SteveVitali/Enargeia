"""Mechanical checks for the 2026-11 code-organization review (CODEORG01).

The review data lives next to this file:

* ``inventory.json``: every Git-tracked path at the reviewed commit, either as an explicit entry
  (engineering files and every repository-relative dependency target) or under a prefix group
  with an exclusion reason;
* ``module-map.json``: the exact current-to-target map for every Python module, test directory,
  resource and entry point, the target dependency rules and the corrective-ticket owner of each
  row.

The oracles are independent of those files: the complete tracked tree comes from Git, and the
dependency edges are discovered here from the source text (Python ASTs, dotted module strings and
repository-relative path literals). Nothing in this module imports engine code.

Commands (run from the repository root)::

    python docs/engineering/review/check_review.py inventory   # coverage and outside-root edges
    python docs/engineering/review/check_review.py map         # map completeness, consumers, rules
    python docs/engineering/review/check_review.py landed --ticket CODEORG03 --rev HEAD
    python docs/engineering/review/check_review.py discover    # print discovered edges (authoring)

``--rev`` selects the Git revision to read (default: the reviewed commit in inventory.json for
``inventory``/``map``, ``HEAD`` for ``landed``); ``--data`` points at another copy of the review
data (used by the removal-sensitive self-test).
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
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


class ReviewError(Exception):
    """The review data disagrees with the independent oracles."""


# --- Git access ------------------------------------------------------------------------------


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


def load(data: Path, name: str) -> Any:
    return json.loads((data / name).read_text(encoding="utf-8"))


# --- Discovery -------------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class Edge:
    """``source`` depends on ``target`` (a tracked path, directory or dotted module)."""

    source: str
    target: str
    kind: str  # import | local-import | dotted-string | path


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


def python_imports(path: str, text: str) -> Iterator[Edge]:
    """Absolute and relative imports, marking those not at module level."""
    tree = ast.parse(text, filename=path)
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


def text_edges(path: str, text: str, files: set[str], dirs: set[str]) -> Iterator[Edge]:
    """Repository-relative path literals and dotted engine/tests module strings."""
    for match in PATH_LITERAL.finditer(text):
        candidate = match.group(1).split("#", 1)[0].rstrip("/.,`'\")")
        while candidate and candidate not in files and candidate not in dirs:
            if "/" not in candidate:
                candidate = ""
                break
            candidate = candidate.rsplit("/", 1)[0]
        if candidate and candidate != path and candidate.count("/") >= 1:
            yield Edge(path, candidate, "path")
    if path.endswith(".py"):
        strings = [
            node.value
            for node in ast.walk(ast.parse(text, filename=path))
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
            yield Edge(path, match.group(1), "dotted-string")


def discover(rev: str, extra_scanned: Iterable[str] = ()) -> list[Edge]:
    paths = tracked(rev)
    files = set(paths)
    dirs = {str(p) for f in paths for p in PurePosixPath(f).parents if str(p) != "."}
    extra = list(extra_scanned)
    edges: set[Edge] = set()
    texts = read_texts(rev, [p for p in paths if scanned(p, extra)])
    for path, text in texts.items():
        if path.endswith(".py"):
            edges.update(python_imports(path, text))
        edges.update(text_edges(path, text, files, dirs))
    return sorted(edges)


def outside_root_targets(edges: Iterable[Edge]) -> dict[str, set[str]]:
    """Tracked path targets outside the primary roots, with the files that reference them."""
    found: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        if edge.kind == "path" and not is_primary(edge.target):
            found[edge.target].add(edge.source)
    return found


# --- Inventory -------------------------------------------------------------------------------


def check_inventory(data: Path, rev: str | None = None) -> list[str]:
    inventory = load(data, "inventory.json")
    rev = rev or inventory["reviewed_commit"]
    paths = tracked(rev)
    files = set(paths)
    dirs = {str(p) for f in paths for p in PurePosixPath(f).parents if str(p) != "."}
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
        problems.append(f"entry is not a tracked path at {rev[:8]}: {path}")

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
    referenced = outside_root_targets(discover(rev, live_tools))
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


def check_map(data: Path, rev: str | None = None) -> list[str]:
    inventory = load(data, "inventory.json")
    plan = load(data, "module-map.json")
    rev = rev or inventory["reviewed_commit"]
    paths = tracked(rev)
    problems: list[str] = []
    rows: list[dict[str, Any]] = plan["rows"]
    tickets = set(plan["tickets"])

    seen: set[tuple[str, str]] = set()
    for row in rows:
        key = (row["kind"], row["old"])
        if key in seen:
            problems.append(f"duplicate map row: {row['kind']} {row['old']}")
        seen.add(key)
        if row["ticket"] not in tickets:
            problems.append(f"row names an unknown ticket {row['ticket']!r}: {row['old']}")
        if row["kind"] not in plan["kinds"]:
            problems.append(f"unknown row kind {row['kind']!r}: {row['old']}")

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

    edges = discover(rev)
    not_modules = set(plan["not_modules"])
    for edge in edges:
        if edge.target in not_modules or any(edge.target.startswith(n + ".") for n in not_modules):
            continue
        if edge.target.startswith("engine.") and edge.kind != "path":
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
    return problems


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
        if edge.kind == "path" or not edge.source.startswith("engine/"):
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


def check_landed(data: Path, ticket: str, rev: str) -> list[str]:
    """After ``ticket``: its old paths are gone, its targets exist, nothing names the old path."""
    plan = load(data, "module-map.json")
    paths = set(tracked(rev))
    problems: list[str] = []
    rows = [r for r in plan["rows"] if r["ticket"] == ticket]
    if not rows:
        return [f"no map rows for {ticket}"]
    old_names: set[str] = set()
    old_paths: set[str] = set()
    for row in rows:
        if row["kind"] == "module":
            old_file = row["old_path"]
            new_file = row["new_path"]
            if old_file in paths and old_file != new_file:
                problems.append(f"old module still present: {old_file}")
            if new_file not in paths:
                problems.append(f"target module missing: {new_file}")
            if row["old"] != row["new"]:
                old_names.add(row["old"])
                old_paths.add(old_file)
        elif row["kind"] in ("resource", "test-dir"):
            if row["old"] != row["new"]:
                old_paths.add(row["old"].rstrip("/"))
            if row["old"] != row["new"] and any(p.startswith(row["old"]) for p in paths):
                problems.append(f"old {row['kind']} still present: {row['old']}")
            if not any(p.startswith(row["new"]) for p in paths):
                problems.append(f"target {row['kind']} missing: {row['new']}")
    for edge in discover(rev):
        if edge.kind == "path" and any(
            edge.target == old or edge.target.startswith(old + "/") for old in old_paths
        ):
            problems.append(f"still names a moved path: {edge.source} -> {edge.target}")
        if edge.kind != "path" and any(
            edge.target == old or edge.target.startswith(old + ".") for old in old_names
        ):
            problems.append(f"still names a moved module: {edge.source} -> {edge.target}")
    return problems


# --- Command line ----------------------------------------------------------------------------


def report(problems: list[str], what: str) -> int:
    for problem in problems:
        print(problem)
    print(f"{what}: {'FAIL' if problems else 'PASS'} ({len(problems)} problems)")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("command", choices=("inventory", "map", "landed", "discover"))
    parser.add_argument("--rev")
    parser.add_argument("--ticket")
    parser.add_argument("--data", type=Path, default=HERE)
    args = parser.parse_args(argv)
    try:
        if args.command == "inventory":
            return report(check_inventory(args.data, args.rev), "inventory")
        if args.command == "map":
            return report(check_map(args.data, args.rev), "map")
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
