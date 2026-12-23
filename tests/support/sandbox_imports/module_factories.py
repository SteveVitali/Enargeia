"""Creates modules through the import machinery's own loaders, bypassing the ``import``
statement and the meta path (the ADR-159 §10 routes): a built-in ``pwd``/``grp`` through
``BuiltinImporter.find_spec`` then ``module_from_spec``, and an extension module whose file lies
in the base interpreter's ``site-packages``. ``importlib.machinery`` and ``importlib.util`` are
imported at module level (a lazy import during the parse is refused)."""

from __future__ import annotations

import importlib.machinery
import importlib.util


def builtin(data: bytes) -> bytes:
    """Create the built-in module named by ``data`` directly from its spec."""
    name = data.decode()
    spec = importlib.machinery.BuiltinImporter.find_spec(name)
    if spec is None:  # not built in on this interpreter: nothing for the factory to refuse
        return b"not built in"
    module = importlib.util.module_from_spec(spec)
    return f"created {module.__name__}".encode()


def extension(data: bytes) -> bytes:
    """Create an extension module from the path in ``data`` (its stem is the module name)."""
    path = data.decode()
    name = path.rpartition("/")[2].partition(".")[0]
    loader = importlib.machinery.ExtensionFileLoader(name, path)
    spec = importlib.util.spec_from_file_location(name, path, loader=loader)
    assert spec is not None
    try:
        importlib.util.module_from_spec(spec)
    except ImportError as error:  # the factory let it through and the file is not a module
        return f"factory reached: {type(error).__name__}".encode()
    return b"created"
