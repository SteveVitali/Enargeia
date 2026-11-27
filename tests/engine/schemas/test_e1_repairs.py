"""REPAIR01B (E1-07): exact nested-root identity, ``$ref`` targets that are schemas, no file
``$ref`` into a nested-root document, the no-review-journey import guard, the pointer-helper
differential, single construction under concurrency and public immutability.

No committed byte is edited: the changed-source probes hash their own altered copies.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import importlib
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from engine import schemas, synthetic
from engine.codec import canonical_json as cjson
from engine.codec import json_pointer as j0_pointer
from engine.schemas import (
    C201,
    C202,
    D201,
    F2,
    SchemaLookupError,
    SchemaRegistrationError,
    SchemaRegistry,
    Selection,
    register,
)
from engine.schemas.documents import NESTED_ROOT_URIS
from engine.synthetic import review_journey
from engine.synthetic.review_journey import source as journey_source
from tests.support.paths import REPO_ROOT
from tests.support.schemas import CLOSURE_DOCUMENTS, CLOSURE_SELECTIONS

PACKAGE = Path(schemas.__file__).parent
F2_FILE_REF = "../F2_artifacts/P01_contract.json"


def _selections(document: object) -> list[str]:
    return [selector for d, selector in CLOSURE_SELECTIONS if d is document]


# --- 6. exact nested-root identity (E1-07-001) ---------------------------------------------


@pytest.mark.parametrize("uri", ["urn:enargeia:schema:F6:1.0.0", "urn:attacker:anything:1.0.0"])
def test_a_relabelled_nested_root_document_is_refused_by_identity(uri: str) -> None:
    relabelled = dataclasses.replace(F2, uri=uri)
    with pytest.raises(SchemaRegistrationError) as info:
        register("X", [Selection(relabelled, s) for s in _selections(F2)])
    assert info.value.code == "document-identity"
    assert any("is not the declared urn:enargeia:schema:F2:1.0.0" in p for p in info.value.problems)
    base = register("C201-ONLY", [Selection(C201, s) for s in _selections(C201)])
    with pytest.raises(SchemaRegistrationError) as info:
        base.extend("X", [Selection(relabelled, s) for s in _selections(F2)])
    assert info.value.code == "document-identity"


def test_an_undeclared_nested_root_document_is_refused() -> None:
    f6 = dataclasses.replace(
        F2, path="docs/design/F6_artifacts/P01_contract.json", uri="urn:enargeia:schema:F6:1.0.0"
    )
    with pytest.raises(SchemaRegistrationError) as info:
        register("X", [Selection(f6, "/design_schema/$defs/VersionRef")])
    assert info.value.code == "document-identity"
    assert any("undeclared nested schema root" in p for p in info.value.problems)


def test_the_declared_nested_root_table_is_exactly_f2() -> None:
    assert dict(NESTED_ROOT_URIS) == {(F2.path, "/design_schema"): "urn:enargeia:schema:F2:1.0.0"}
    assert len(register("F2-ONLY", [Selection(F2, s) for s in _selections(F2)])) == 6


# --- 7. a $ref must land on a schema (E1-07-002) -------------------------------------------


def test_a_ref_into_a_non_schema_value_is_refused(closure_only_registry: SchemaRegistry) -> None:
    digest = closure_only_registry.lookup_uri(f"{C201.uri}#/$defs/Digest")
    for ref in ("#/$defs/Digest/type", "#/$defs/Digest/required", "#/$defs/Digest/required/0"):
        with pytest.raises(SchemaLookupError, match="not a JSON Schema"):
            closure_only_registry.resolve_ref(digest, ref)
    assert closure_only_registry.resolve_ref(digest, "#/$defs/Digest/properties/hex").target() == {
        "type": "string",
        "pattern": "^[0-9a-f]{64}$",
    }
    assert (
        closure_only_registry.resolve_ref(digest, "#/$defs/Digest/additionalProperties").target()
        is False
    )


def test_the_audit_probe_ref_to_a_string_is_reported_by_closure(
    originals: dict[str, bytes],
) -> None:
    text = originals[C201.path].decode("utf-8")
    anchor = '    "Digest": {\n'
    assert text.count(anchor) == 1
    probe = '"not": {"$ref": "#/$defs/Digest/type"}, '
    data = text.replace(anchor, anchor + "      " + probe + "\n").encode("utf-8")
    changed = dataclasses.replace(C201, sha256=hashlib.sha256(data).hexdigest())
    documents = {C201: changed, C202: C202, D201: D201, F2: F2}
    selections = [Selection(documents[d], s) for d, s in CLOSURE_SELECTIONS]
    with pytest.raises(SchemaRegistrationError) as info:
        register("X", selections, sources={C201.path: data})
    assert info.value.code == "closure"
    assert len(info.value.problems) == 1
    assert "#/$defs/Digest/type" in info.value.problems[0]
    assert "not a JSON Schema" in info.value.problems[0]


# --- 8. no file $ref into a nested-root document (E1-07-003) -------------------------------


@pytest.mark.parametrize(
    "fragment", ["/design_schema/$defs/VersionRef", "/$defs/VersionRef", "", "/design_schema"]
)
def test_a_file_ref_into_the_nested_root_document_is_refused_in_both_readings(
    closure_only_registry: SchemaRegistry, fragment: str
) -> None:
    descriptor = closure_only_registry.lookup_file(C202.path, "/$defs/ArtifactDescriptor")
    with pytest.raises(SchemaLookupError, match=r"nested-root document .* ambiguous"):
        closure_only_registry.resolve_ref(descriptor, f"{F2_FILE_REF}#{fragment}")


def test_f2_is_still_reached_by_its_uri_and_same_document_refs_keep_resolving(
    closure_only_registry: SchemaRegistry,
) -> None:
    descriptor = closure_only_registry.lookup_file(C202.path, "/$defs/ArtifactDescriptor")
    resolved = closure_only_registry.resolve_ref(descriptor, f"{F2.uri}#/$defs/VersionRef")
    assert resolved.entry.uri == f"{F2.uri}#/$defs/VersionRef" and resolved.pointer == ""
    f2_entry = closure_only_registry.lookup_uri(f"{F2.uri}#/$defs/PolicyBinding")
    for at, ref in f2_entry.refs():
        if ref.startswith("#"):
            assert closure_only_registry.resolve_ref(f2_entry, ref).entry.document == F2, at
    c201_ref = closure_only_registry.resolve_ref(descriptor, "C201-contracts.json#/$defs/Digest")
    assert c201_ref.entry.document == C201


def test_no_registered_body_uses_a_file_ref_into_a_nested_root_document() -> None:
    from engine.schemas import schema_registry

    union = schema_registry()  # the closed 180-entry union builds under the repaired closure
    nested_paths = {path for path, _root in NESTED_ROOT_URIS}
    for entry in union:
        for at, ref in entry.refs():
            file_part = ref.partition("#")[0]
            if file_part and ":" not in file_part.split("/", 1)[0]:
                joined = Path(entry.path).parent.joinpath(file_part).resolve()
                target = joined.relative_to(REPO_ROOT.resolve()).as_posix()
                assert target not in nested_paths, (entry.uri, at, ref)
    assert union.closure_problems() == []


# --- 9. the no-review-journey import guard (E1-07-004) ---------------------------------------

# The guard's target is the loaded package's own name (a module object), never a literal that a
# rename could leave matching nothing.
JOURNEY_MODULE = review_journey.__name__
JOURNEY_PACKAGE, _, JOURNEY_LEAF = JOURNEY_MODULE.rpartition(".")


def review_journey_import_violations(text: str) -> list[str]:
    """Every way a module can reach the review journey: its dotted name and ``import <leaf>``
    as text markers, plus an AST walk of import statements and string arguments to dynamic
    importers, so aliases and line breaks do not hide it."""
    # The dotted name without its first component also catches a relative submodule import
    # (``from ..synthetic.review_journey import ...``).
    relative = JOURNEY_MODULE.partition(".")[2]
    markers = (JOURNEY_MODULE, relative, f"import {JOURNEY_LEAF}")
    hits = [marker for marker in markers if marker in text]
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            hits += [a.name for a in node.names if a.name.startswith(JOURNEY_MODULE)]
        elif isinstance(node, ast.ImportFrom) and node.module:
            module = node.module if node.level == 0 else f"<relative>.{node.module}"
            if module.startswith(JOURNEY_MODULE):
                hits.append(module)
            elif module == JOURNEY_PACKAGE and any(a.name == JOURNEY_LEAF for a in node.names):
                hits.append(f"{module}.{JOURNEY_LEAF}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            last = node.value.rsplit(".", 1)[-1]
            if node.value.startswith(JOURNEY_MODULE) or last == JOURNEY_LEAF:
                hits.append(f"string {node.value!r}")
    return hits


JOURNEY_IMPORT_FORMS = {
    "import": f"import {JOURNEY_MODULE}",
    "import as": f"import {JOURNEY_MODULE} as x",
    "from package import": f"from {JOURNEY_PACKAGE} import {JOURNEY_LEAF}",
    "from package import as": f"from {JOURNEY_PACKAGE} import (\n    {JOURNEY_LEAF} as fixture,\n)",
    "from module import": f"from {JOURNEY_MODULE} import load_journey",
    "from submodule import": f"from {JOURNEY_MODULE}.source import resolve_pointer",
    "from relative submodule": (f"from ..{JOURNEY_MODULE.partition('.')[2]} import load_journey"),
    "import_module": f'import importlib\nimportlib.import_module("{JOURNEY_MODULE}")',
    "__import__": f'__import__("{JOURNEY_MODULE}")',
    "import_module relative": (
        f'import importlib\nimportlib.import_module(".{JOURNEY_LEAF}", "{JOURNEY_PACKAGE}")'
    ),
}


@pytest.mark.parametrize("form", sorted(JOURNEY_IMPORT_FORMS))
def test_the_import_guard_catches_every_form(form: str) -> None:
    assert review_journey_import_violations(JOURNEY_IMPORT_FORMS[form]), form


def test_the_import_guard_allows_unrelated_text() -> None:
    allowed = [
        "from engine.codec import canonical_json",
        '"""The review journey fixture library is test-only (ADR-016)."""',
        f"from {JOURNEY_PACKAGE} import REALM",
    ]
    for text in allowed:
        assert review_journey_import_violations(text) == [], text


def test_the_import_guard_targets_the_review_journey_package() -> None:
    """A vacuous retarget (a name no package has) fails here."""
    assert importlib.import_module(JOURNEY_MODULE) is review_journey
    assert synthetic.__name__ == JOURNEY_PACKAGE


def test_no_schemas_module_reaches_the_review_journey() -> None:
    modules = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
    assert modules
    for path in modules:
        assert review_journey_import_violations(path.read_text(encoding="utf-8")) == [], path.name


# --- 10. the review journey's binding of the codec pointer (E1-07-005) -----------------------
# The duplication E1-07-005 accepted is retired: both now use the codec's ``json_pointer`` (the
# journey through its own ``JourneyPointerError`` binding and unsorted report). These tests check
# that binding and the unsorted report against the codec; they no longer compare two helpers. The
# differential against the former copies themselves is tests/engine/codec/test_json_pointer.py
# (ADR-075 §6, ADR-076 §4).

DOCUMENT_TEXT = (
    '{"a/b": {"m~n": [10, {"": null, "x": [true, false]}], "~1": "lit"}, "": 0,'
    ' "arr": [[1, 2], [], "s"], "deep": {"0": {"1": [0]}}}'
)
POINTERS = [
    "",
    "/a~1b",
    "/a~1b/m~0n",
    "/a~1b/m~0n/1/",
    "/a~1b/m~0n/1/x/1",
    "/a~1b/~01",
    "/a~1b/~1",
    "/",
    "/arr/0/1",
    "/arr/1",
    "/arr/2/0",
    "/arr/-",
    "/arr/01",
    "/arr/+1",
    "/arr/3",
    "/arr/1/0",
    "/deep/0/1/0",
    "/deep/00",
    "/missing",
    "/a~1b/m~0n/0/x",
    "a~1b",
    "/a~2b",
]


def _outcome(resolve: Any, error: type[Exception], document: Any, pointer: str) -> object:
    try:
        return ("value", json.dumps(resolve(document, pointer), default=repr))
    except error:
        return ("error",)


def test_the_sem00f_pointer_binding_resolves_as_the_codec_pointer() -> None:
    plain = json.loads(DOCUMENT_TEXT)
    exact = cjson.parse(DOCUMENT_TEXT.encode())
    for document in (plain, exact):
        for pointer in POINTERS:
            j0 = _outcome(j0_pointer.resolve_pointer, j0_pointer.PointerError, document, pointer)
            sem = _outcome(
                journey_source.resolve_pointer,
                journey_source.JourneyPointerError,
                document,
                pointer,
            )
            assert j0 == sem, pointer
    outcomes = {_outcome(j0_pointer.resolve_pointer, LookupError, plain, p)[0] for p in POINTERS}
    assert outcomes == {"value", "error"}  # the corpus has both resolving and refused pointers


VALUE_PAIRS = [
    ('{"a": 1, "b": [1, 2]}', '{"a": 1, "b": [1, 2]}'),
    ('{"a": 1, "b": 2}', '{"b": 2, "a": 1}'),
    ("[1, 2]", "[2, 1]"),
    ("[1, 2]", "[1, 2, 3]"),
    ("1", "1.0"),
    ("1", "true"),
    ("0", "false"),
    ("null", "false"),
    ('"1"', "1"),
    ('{"a~b/c": [null]}', '{"a~b/c": [0]}'),
    ('{"x": {"y": [1, {"z": "s"}]}}', '{"x": {"y": [1, {"z": "t"}]}}'),
    ("12e-1", "1"),
    ('{"k": []}', '{"k": {}}'),
]


def test_the_unsorted_value_report_holds_the_sorted_problems() -> None:
    differing = 0
    for exact_text, plain_text in VALUE_PAIRS:
        exact = cjson.parse(exact_text.encode())
        plain = json.loads(plain_text)
        j0 = j0_pointer.value_problems(exact, plain)
        sem = sorted(j0_pointer.value_problems(exact, plain, sort=False))
        assert j0 == sem, (exact_text, plain_text)
        differing += bool(j0)
    assert 0 < differing < len(VALUE_PAIRS)
    assert j0_pointer.escape("a~b/c") == "a~0b~1c"  # SEM00F's former escape is the codec's now


# --- 11. single construction under concurrency (J0 leg of E1-02-003) -----------------------

CONCURRENT_FIRST_ACCESS = textwrap.dedent(
    """
    import json, threading, time
    from engine.schemas import registry as module

    builds = []
    original = module.register

    def counting_register(*args, **kwargs):
        builds.append(threading.get_ident())
        time.sleep(0.2)  # widen the window in which other threads arrive
        return original(*args, **kwargs)

    module.register = counting_register
    threads, results = 8, []
    barrier = threading.Barrier(threads)

    def first_access():
        barrier.wait()
        results.append(module.schema_registry())

    workers = [threading.Thread(target=first_access) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    print(json.dumps({"builds": len(builds), "objects": len({id(r) for r in results}),
                      "results": len(results), "entries": len(results[0].entries("DATA00J0"))}))
    """
)


def test_the_registry_is_built_once_on_concurrent_first_access() -> None:
    """One ``register`` build (of the DATA00J0 slice, then extended) and one object for eight
    threads arriving together, in a fresh interpreter (E1-02-003)."""
    completed = subprocess.run(
        [sys.executable, "-c", CONCURRENT_FIRST_ACCESS],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
        cwd=REPO_ROOT,
    )
    outcome = json.loads(completed.stdout.strip().splitlines()[-1])
    assert outcome == {"builds": 1, "objects": 1, "results": 8, "entries": 114}


def test_the_reset_seam_forgets_only_the_cached_registry(registry: SchemaRegistry) -> None:
    """The registry's one test seam forgets the built object (the next access builds an equal
    one) and puts back the session object other fixtures hold."""
    from engine.schemas import registry as module

    assert module.schema_registry() is registry
    module._REGISTRY.reset_for_tests()
    try:
        rebuilt = module.schema_registry()
        assert rebuilt is not registry and rebuilt.inventory() == registry.inventory()
        assert module.schema_registry() is rebuilt
    finally:
        module._REGISTRY.reset_for_tests(registry)  # restore the session registry
    assert module.schema_registry() is registry


# --- 12. public immutability (E1-07-009) ---------------------------------------------------


def test_values_returned_by_public_accessors_do_not_alter_the_registry(
    closure_only_registry: SchemaRegistry,
) -> None:
    uri = f"{C201.uri}#/$defs/Digest"
    entry = closure_only_registry.lookup_uri(uri)
    before = json.dumps(cjson.encode(entry.body()).decode())
    body = entry.body()
    assert isinstance(body, dict)
    body["type"] = "array"
    body.clear()
    for returned in (
        closure_only_registry.lookup_uri(uri),
        closure_only_registry.lookup_uri(C201.uri, "/$defs/Digest"),
        closure_only_registry.lookup_file(C201.path, "/$defs/Digest"),
        closure_only_registry.require(uri, version=C201.version, digest=C201.sha256),
    ):
        assert returned is entry
        with pytest.raises(dataclasses.FrozenInstanceError):
            returned._body = {}  # type: ignore[misc]
        copy = returned.body()
        assert isinstance(copy, dict)
        copy["additionalProperties"] = True
    # ADR-024: a schema position (the bare ``properties`` map is no longer a $ref target).
    target = closure_only_registry.resolve_ref(entry, "#/$defs/Digest/properties/hex").target()
    assert isinstance(target, dict)
    target.pop("pattern")
    with pytest.raises(TypeError):
        closure_only_registry._by_uri[uri] = entry  # type: ignore[index]
    with pytest.raises(AttributeError):
        closure_only_registry._entries = ()  # type: ignore[misc]
    assert json.dumps(cjson.encode(closure_only_registry.lookup_uri(uri).body()).decode()) == before
    assert (
        "pattern"
        in closure_only_registry.resolve_ref(entry, "#/$defs/Digest/properties/hex").target()
    )  # type: ignore[operator]


def test_the_private_body_is_reachable_only_outside_the_public_api() -> None:
    """The audit's case: mutating the private ``_body`` does alter a registry (so ADR-022 says
    "cannot be altered through its public API"). Run on a private registry, never the shared one."""
    private = register("PRIVATE", [Selection(F2, s) for s in _selections(F2)])
    entry = private.lookup_uri(f"{F2.uri}#/$defs/VersionRef")
    raw = entry._body
    assert isinstance(raw, dict)
    raw["x-probe"] = True
    assert entry.body()["x-probe"] is True  # type: ignore[index, call-overload]
    shared = schemas.schema_registry().lookup_uri(f"{F2.uri}#/$defs/VersionRef")
    assert "x-probe" not in shared.body()  # type: ignore[operator]
    assert {d.path for d in CLOSURE_DOCUMENTS} >= {F2.path}
