"""Find every engine module that binds a given object (seals and sentinels exist once).

``holders(value)`` first imports every module under ``engine`` (``pkgutil.walk_packages``,
entry-point ``__main__`` modules excepted), so its verdict does not depend on which modules
earlier tests happened to load, then names every loaded engine module with a module attribute
bound to exactly ``value``. See ADR-069 §8.
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
from types import ModuleType

import engine


def import_engine_modules() -> list[str]:
    """Import every module under ``engine`` (``__main__`` entry points excepted); their names."""
    names = []
    for info in pkgutil.walk_packages(engine.__path__, "engine."):
        if info.name.rpartition(".")[2] == "__main__":
            continue  # running an entry point is not importing a module
        importlib.import_module(info.name)
        names.append(info.name)
    return names


def holders(value: object) -> set[str]:
    """Names of engine modules with a module attribute bound to exactly ``value``.

    Every engine module is imported first, so a binding in a module no earlier test loaded is
    still seen."""
    assert import_engine_modules(), "no engine module was found"
    loaded = [
        (name, module)
        for name, module in list(sys.modules.items())
        if isinstance(module, ModuleType) and (name == "engine" or name.startswith("engine."))
    ]
    assert len(loaded) > 1, "no engine module was inspected"
    return {
        name
        for name, module in loaded
        if any(attribute is value for attribute in vars(module).values())
    }
