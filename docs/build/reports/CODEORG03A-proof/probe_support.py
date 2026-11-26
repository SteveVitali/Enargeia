"""Baseline support-mode probe for CODEORG01 (results: baseline-support.json).

Run it with the interpreter of a fresh environment that has the built wheel installed, from a
directory outside the checkout, with ``python -I``. Each line shows whether an entry point works
from the installed package alone (wheel-owned) or needs the repository checkout. The names are the
reviewed-commit names; corrective tickets probe the renamed entry points the same way.
"""

import importlib
import json
from collections.abc import Callable

results: dict[str, str] = {}


def probe(name: str, call: Callable[[], object]) -> None:
    try:
        results[name] = "ok: " + str(call())[:80]
    except Exception as exc:  # the probe records every failure as data
        results[name] = f"FAIL {type(exc).__name__}: {str(exc)[:110]}"


def module(name: str) -> object:
    return importlib.import_module(name)


results["engine.__file__"] = module("engine").__file__  # type: ignore[attr-defined]
probe("codec parse", lambda: module("engine.codec").parse(b'{"a":1}'))  # type: ignore[attr-defined]
probe(
    "core schema base+tail (fund01_2.assemble)",
    lambda: len(module("engine.foundation.fund01_2").assemble().statements),  # type: ignore[attr-defined]
)
probe(
    "storage artifacts (fund02_1.load_successor)",
    lambda: len(module("engine.foundation.fund02_1").load_successor()),  # type: ignore[attr-defined]
)
probe(
    "row security import (amend01)",
    lambda: module("engine.foundation.amend01").AM02_POLICY_DIGEST,  # type: ignore[attr-defined]
)
probe(
    "security import (fund03)",
    lambda: module("engine.foundation.fund03").IdentityAuthority.__name__,  # type: ignore[attr-defined]
)
probe(
    "isolation import",
    lambda: module("engine.foundation.fund03.isolation").RUNTIME_FUNCTIONS[:1],  # type: ignore[attr-defined]
)
probe(
    "use policy record schemas (fund04.schemas)",
    lambda: module("engine.foundation.fund04.schemas").__name__,  # type: ignore[attr-defined]
)
probe(
    "schema registry (data00j0.j0_registry)",
    lambda: len(module("engine.data.data00j0").j0_registry().entries),  # type: ignore[attr-defined]
)
probe(
    "schema validator (data00f0.f0_validator)",
    lambda: module("engine.data.data00f0").f0_validator(),  # type: ignore[attr-defined]
)
probe(
    "review journey (sem00f.load_fixture)",
    lambda: module("engine.semantics.sem00f").load_fixture(realm="synthetic-fixture"),  # type: ignore[attr-defined]
)
probe(
    "workbench capability catalog",
    lambda: module("engine.admin.admin01a1.catalog").catalog(),  # type: ignore[attr-defined]
)
probe(
    "workbench account operations",
    lambda: module("engine.admin.admin01a1.account_contract").account_operations(),  # type: ignore[attr-defined]
)
probe(
    "codec pinned loader",
    lambda: module("engine.codec").load_pinned_json(
        b"[1]", "080a9ed428559ef602668b4c00f114f1a11c3f6b02a435f0bdc154578e4d7f22", "x"
    ),
)  # type: ignore[attr-defined]
probe("codec pointer", lambda: module("engine.codec").resolve_pointer({"a/b": [1, 2]}, "/a~1b/1"))  # type: ignore[attr-defined]
probe("codec conformance module", lambda: module("engine.codec.conformance").D201_CONTRACTS_SHA256)  # type: ignore[attr-defined]
probe("old codec path is gone", lambda: module("engine.foundation.fund02"))
print(json.dumps(results, indent=1))
