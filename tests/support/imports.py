"""Which modules a Python source can import: the AST scan the module-name guards share.

``imported_modules(text, module=...)`` names every module an import statement or a dynamic import
in ``text`` can load: ``import a.b`` (``a.b``); ``from p import n`` (``p`` and ``p.n``, since
``n`` may be a submodule); a relative form resolved against the importing module's dotted name;
a string constant passed to ``import_module``/``__import__`` (also under an alias, also as
``importlib.import_module``; positionally or as ``name=``), a relative ``import_module`` name
resolved against its constant package argument (``package=`` too, or ``__package__`` /
``__name__``), a relative ``__import__`` (a ``level`` above 0, positional or keyword) resolved
against the importing module's own package (its ``globals`` argument is taken to be the module's
own, the form ``from . import`` compiles to), with each constant ``fromlist`` entry of
``__import__`` as a submodule; and any string constant that is itself a dotted ``engine`` module
name (a name a dynamic import may be handed later).

Not covered (by design, ADR-097): loading a file by path
(``importlib.util.spec_from_file_location``, ``runpy.run_path``, ``exec`` of read source) and a
module name computed at run time (an f-string, a concatenation, a variable not bound to a
constant).
``reaching(text, target)`` keeps the names that are ``target`` or inside it. Guards derive the
target from a module object (``review_journey.__name__``), so a rename cannot leave a guard that
matches nothing (conventions rule 25).
"""

from __future__ import annotations

import ast
import importlib.util
import re

DYNAMIC_IMPORTERS = frozenset({"import_module", "__import__"})
_DOTTED = re.compile(r"engine(?:\.[A-Za-z_][A-Za-z0-9_]*)+")


def _relative(module: str, is_package: bool, level: int, name: str | None) -> str:
    package = module if is_package else module.rpartition(".")[0]
    parts = package.split(".") if package else []
    if level > 1:
        parts = parts[: len(parts) - (level - 1)]
    return ".".join([*parts, name] if name else parts)


def _dynamic_names(tree: ast.Module) -> dict[str, str]:
    """Each name a dynamic importer is called by, mapped to the importer it is."""
    names = {name: name for name in DYNAMIC_IMPORTERS}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("importlib", "builtins"):
            names.update(
                (a.asname, a.name) for a in node.names if a.name in DYNAMIC_IMPORTERS and a.asname
            )
    return names


def _argument(node: ast.Call, position: int, keyword: str) -> ast.expr | None:
    """The call's argument at ``position``, or passed as ``keyword``."""
    if len(node.args) > position:
        return node.args[position]
    return next((k.value for k in node.keywords if k.arg == keyword), None)


def _constant(node: ast.expr | None) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _package_argument(node: ast.expr | None, module: str, is_package: bool) -> str | None:
    """The package a relative dynamic import resolves against: a string constant, or the
    importing module's own ``__package__`` / ``__name__``."""
    if isinstance(node, ast.Name) and module:
        if node.id == "__package__":
            return module if is_package else module.rpartition(".")[0]
        if node.id == "__name__":
            return module
    return _constant(node)


def imported_modules(text: str, *, module: str = "", is_package: bool = False) -> frozenset[str]:
    """Every module ``text`` can import (see the module doc). ``module`` is the importing
    module's dotted name (for a package, its own name with ``is_package``)."""
    tree = ast.parse(text)
    dynamic = _dynamic_names(tree)
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = _relative(module, is_package, node.level, node.module)
            else:
                base = node.module or ""
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and _DOTTED.fullmatch(node.value)
        ):
            found.add(node.value)
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in dynamic:
                importer = dynamic[func.id]
            elif isinstance(func, ast.Attribute) and func.attr in DYNAMIC_IMPORTERS:
                importer = func.attr
            else:
                continue
            name = _constant(_argument(node, 0, "name"))
            if name is None:
                continue
            level = _argument(node, 4, "level") if importer == "__import__" else None
            if isinstance(level, ast.Constant) and isinstance(level.value, int) and level.value > 0:
                # Relative __import__: against the importing module's package (its globals).
                if not module:
                    continue
                name = _relative(module, is_package, level.value, name.strip(".") or None)
            elif name.startswith("."):
                argument = _argument(node, 1, "package")
                package = _package_argument(argument, module, is_package)
                if not package:
                    continue
                name = importlib.util.resolve_name(name, package)
            found.add(name)
            fromlist = _argument(node, 3, "fromlist") if importer == "__import__" else None
            if isinstance(fromlist, ast.List | ast.Tuple):
                found.update(f"{name}.{entry}" for entry in map(_constant, fromlist.elts) if entry)
    return frozenset(found)


def reaching(text: str, target: str, *, module: str = "", is_package: bool = False) -> list[str]:
    """The modules ``text`` can import that are ``target`` or inside it, sorted."""
    return sorted(
        name
        for name in imported_modules(text, module=module, is_package=is_package)
        if name == target or name.startswith(target + ".")
    )
