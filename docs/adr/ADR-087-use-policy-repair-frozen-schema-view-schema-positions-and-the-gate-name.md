# ADR-087 — `engine.use_policy` repair: a deep-frozen schema view, enums bound once, schema positions only, and the `gate` name

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG08 (115l), B45 — repair round after independent review and second audit
- **Requirement ids:** B45; CODEORG08 AC2, AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115l_CODEORG08__engine-use-policy-package.md; ADR-086 §4, §5, §7
  (amended here, not rewritten); ADR-069 §7, §8
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

ADR-086 is pushed and immutable. The review and audit of PR #47 found:

1. `vocabulary.__getattr__` re-resolved each schema-derived enum on every access, building a new
   tuple (`ACTS is ACTS` was `False`), and `SCHEMAS` was read-only only at the top level (ADR-086
   §4 chose that on purpose). A write such as
   `SCHEMAS[F1]["$defs"]["UseScope"]["properties"]["act"]["enum"].append(...)` therefore changed
   `vocabulary.ACTS` and widened the registry's `acts <= set(vocabulary.ACTS)` delegation and hold
   checks. Before CODEORG08 the enums were fixed at import.
2. `validate` and `enum_values` resolve fragments through the codec pointer, which also takes array
   indexes, and never checked that the resolved node is a schema. So
   `validate("…F1…#/$defs/UseScope/required/0", None)` passed: the string `"resource_versions"` was
   read as a schema with no keyword. This extended the walker's existing fail-open on fragments
   such as `#/$defs`, `.../type` and `.../properties`, which were accepted as schemas with no
   constraint (fail-before on the pushed head 5352f58e: all four accepted).
3. The module-graph test's `import_graph` missed the absolute and indirect import forms:
   `from engine.use_policy import registry`, a root re-export (`from engine.use_policy import
   PolicyRegistry`), `from ..use_policy import …`, and `importlib.import_module` with a literal.
4. The root binds the function `gate` over the submodule attribute `gate`. So
   `import engine.use_policy.gate as g` gives the function, and pytest's dotted
   `monkeypatch.setattr("engine.use_policy.gate.validate", …)` fails with `AttributeError`.
   (`unittest.mock.patch` imports the module path and is unaffected.)

Nits: the "parsed once" docstring hid the codec's two parses, and the root's `_LAZY` was a plain
`dict`.

## Decision

1. **Deep-frozen schema view (amends ADR-086 §4).** `record_schemas._parse_documents` runs the
   keyword check on the parsed JSON, then deep-freezes it: every object becomes a
   `MappingProxyType` and every array a `tuple`, in `SCHEMAS` and `sources()` alike. This is the
   package's own `records.freeze` representation. A private `_frozen` copy holds it, because
   `records` imports `record_schemas`. The validator reads mappings only through the `Mapping`
   interface, so its results are unchanged. **The representation was chosen on purpose.** The
   alternatives were a `dict`/`list` subclass that refuses writes, and handing out copies. A
   subclass keeps `isinstance(dict)`, `json.dumps` and `deepcopy` working, but `dict.__setitem__`
   still writes it. Handing out copies costs a deep copy on every access and loses identity. A
   mappingproxy cannot be written at all. Its cost is that `isinstance(x, dict)`, `json.dumps`,
   `copy.deepcopy`, `pickle` and an exact `dict`/`list` comparison do not accept it. The top-level
   view already had that cost under ADR-086. Plain JSON is `records.thaw(...)`, a private copy.
   In-repo consumers were checked: `json.dumps`, `deepcopy`, `pickle` and `isinstance(dict)` are
   used on the view by none. Three tests compared it with plain JSON by exact type or equality,
   and they now compare `thaw(...)`, which keeps their intent (these are the changed assertions):
   - `tests/engine/use_policy/test_record_schemas.py::test_every_vendored_selector_equals_its_pinned_source`;
   - `tests/engine/data/data00j0/test_consumers.py::test_fund04_vendored_f2_definitions_equal_the_registered_bodies`
     (`problems_against` requires plain `json` values; another ticket's test, flagged to the
     coordinator);
   - `tests/engine/use_policy/test_record_schema_loading.py::test_every_registered_reference_resolves_to_the_same_node`.
     Its frozen oracle walks a thawed copy, and the frozen view is also resolved and compared.
   `list(SCHEMAS[F2]["$defs"])` (data00f0) and the wheel probe's `len(SCHEMAS)` are unaffected.
2. **Enums bound once.** On the first access of a schema-derived name, `vocabulary.__getattr__`
   resolves it under a module lock, then binds it in the module. Every later read, direct or
   through the package root, is that same tuple, and nothing is resolved again. Importing still
   reads no file (the child-process test is unchanged). Because the view is frozen, a bound enum
   cannot be changed through it either.
3. **Schema positions only (new refusal).** `_resolve_in` (behind `validate`, `enum_values` and
   every `$ref`) requires the fragment to name a schema position and the node to be a mapping.
   A schema position is the document itself, a member of `$defs` or `properties`, an item of
   `anyOf`/`oneOf`, or the value of `items`, which are the only schema-holding keywords the closed
   validator supports. Anything else is a `ValueError("reference … does not name a schema")`.
   That covers `#/$defs`, `.../type`, `.../properties`, `.../required`, `.../required/0` and
   `.../enum/0`. **Removed:** the fail-open that walker had before CODEORG08 on `#/$defs`,
   `.../type` and `.../properties`, and the array-index variant CODEORG08 added. Every registered
   reference and `$defs` name still resolves: the differential below shows no change.
4. **Import graph.** `import_graph(sources, root_source)` turns every import into an absolute
   name, including relative imports of any level, absolute imports and `import_module("<literal>"
   [, __package__ | "<literal>"])`. A name taken from the package root counts as an edge to its
   home module, which the root's own `from .x import` statements give (the lazy names through
   its `TYPE_CHECKING` imports). The seeded controls cover all seven forms the review listed.
5. **The `gate` name: kept, documented and guarded.** Renaming the module would contradict the
   module map (`engine/use_policy/gate.py`, `check_review.py landed`). Renaming the root function
   would contradict the documented entry point (architecture.md) and the D-FUND04/D-REPAIR01A
   locator note ("FUND04's sole `gate`" is `engine.use_policy.gate`). Exporting the function
   under a second name would give the symbol two import paths (ADR-069 §7). So the ambiguity
   stays, and its exact rules are:
   - `engine.use_policy.gate` is the function;
   - the module is `sys.modules["engine.use_policy.gate"]`, which `from engine.use_policy.gate
     import …`, `importlib.import_module("engine.use_policy.gate")` and `unittest.mock.patch(
     "engine.use_policy.gate.X")` reach;
   - `import engine.use_policy.gate [as g]` and pytest's dotted `monkeypatch.setattr(
     "engine.use_policy.gate.X", …)` reach the function, so they are not to be used.
   A test pins this behaviour, and a scan of `engine/`, `tests/`, `tools/` and
   `docs/engineering/review/` refuses any plain `import engine.use_policy.gate` and any string
   constant that starts with `engine.use_policy.gate.`. Seeded controls back the scan. None is
   in the repository today.
6. **Nits.** The `record_schemas` docstring now says the resource is read at most once per
   process: the pin check comes first, then the codec's strict parse, then stdlib `json`, and the
   validator reads the stdlib view. The root's `_LAZY` is a `MappingProxyType`. The frozen-table
   test now scans the package root and private names too (dunders such as `__all__` aside), and
   it asserts `_LAZY` and `_SCHEMA_ENUMS` refuse writes. It keeps its name,
   `test_every_public_module_table_is_immutable`, so the committed test-id map stays valid.

## Consequences

- Pushed head 5352f58e vs this round, using the CODEORG08 differential driver (both trees
  in `head` mode, 8 seeds): 53,024 traced outcomes, 0 differences
  (`docs/build/reports/CODEORG08-proof/repair-differential.json`).
- Fail-before on 5352f58e (`repair-fail-before.txt`): the four non-schema fragments were
  accepted, `ACTS is ACTS` was `False`, and appending to the shared enum widened `ACTS`.
- Each new check has a removal control in a scratch copy, with the copy's `engine.__file__`
  realpath recorded (`repair-controls.json`, driver `repair-controls.py`).
- Code that needs plain JSON from the schema view calls `thaw`.

## Alternatives considered

- **`dict`/`list` subclasses that refuse writes.** These are compatible with `json.dumps` and
  `isinstance(dict)`, but `dict.__setitem__` still writes them, and `deepcopy`/`pickle` need
  custom reduction. Rejected.
- **An immutable copy on each `SCHEMAS` access.** This costs O(size) per read and loses the
  identity the parse-once test asserts. Rejected.
- **Checking only that the node is a mapping.** This misses `.../properties` and `#/$defs`, which
  are mappings of schemas, not schemas. A seeded control shows that test fails. Rejected.
- **Renaming the module or the function `gate`, or a second root name.** See Decision §5.

## Revisit trigger

REPAIR01A consolidates the validators (F-030). A schema-holding keyword outside `$defs`,
`properties`, `anyOf`, `oneOf` and `items` enters the extraction. A consumer needs the schema
view as plain `dict`s on a hot path. The module map renames `gate.py`, or the entry point is
renamed.
