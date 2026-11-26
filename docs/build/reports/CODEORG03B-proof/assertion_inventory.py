"""The source-level assertion inventory of CODEORG03B: every ``assert`` and ``pytest.raises`` in
the files the ticket dissolves or edits, before and after, each old condition mapped to its new
location.

Usage: python assertion_inventory.py <old checkout> <new checkout> > assertion-inventory.json

A condition whose source text (``ast.unparse``) occurs in the new files as often as in the old
ones is matched verbatim (multiset). Every other old condition must have a ``MANUAL`` entry: its
new location and why the text differs (a merged parametrized body, a named constant, an AST check
in place of a text grep, scaffolding removed). Exit 1 when one has none. The executed-count
comparison per test is ``assertion_counts.py``.
"""

import ast
import json
import sys
from collections import Counter
from pathlib import Path

C = "tests/engine/codec/"
OLD_FILES = [
    C + f
    for f in (
        "test_e1_repairs.py",
        "test_recheck.py",
        "test_review_corrections.py",
        "test_second_audit.py",
        "test_storage_seam_pg.py",
        "test_cjson.py",
        "test_profiles.py",
        "test_producers.py",
        "test_refs.py",
    )
] + [
    "tests/architecture/test_library_entry_points.py",
    "tests/architecture/test_codec_sole_owner.py",
    "tests/engine/semantics/sem00f/test_journey.py",
]
NEW_FILES = [
    C + f
    for f in (
        "test_fixture_identity_subject.py",
        "test_canonical_json_bounds.py",
        "test_adversarial_inputs.py",
        "test_fixture_codec_bounds.py",
        "test_codec_guard_shapes.py",
        "test_digest_allowlist.py",
        "test_digests_at_storage_boundary_pg.py",
        "test_canonical_json.py",
        "test_digests.py",
        "test_producer_codecs.py",
        "test_refs.py",
    )
] + [
    "tests/architecture/test_library_entry_points.py",
    "tests/architecture/test_codec_sole_owner.py",
    "tests/engine/semantics/sem00f/test_journey.py",
    "tests/engine/data/data00j0/test_document_nesting.py",
]
FI, B, A, G, DA = (
    C + f
    for f in (
        "test_fixture_identity_subject.py",
        "test_canonical_json_bounds.py",
        "test_adversarial_inputs.py",
        "test_codec_guard_shapes.py",
        "test_digest_allowlist.py",
    )
)
SHAPES = f"{G}::test_the_guard_flags_a_second_codec_or_digest_serializer"
ALLOWED = f"{G}::test_the_guard_still_allows_real_consumers"
REVIEWED = f"{G}::test_sorted_dumps_or_a_hash_module_with_dumps_needs_a_reviewed_entry"
ALTERED = f"{FI}::test_any_altered_field_envelope_member_or_own_digest_is_refused"
ONE_TABLE = "one parametrized test over the merged table (same sources, same ids)"
# (old function, condition text) -> (new location, why the text differs)
MANUAL = {
    (
        "test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope",
        "len(artifacts) == 66",
    ): (
        f"{FI}::test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope",
        "66 named once as JOURNEY_ARTIFACTS = 66 (same value)",
    ),
    (
        "test_the_digest_carrying_records_split_into_identities_and_the_five_named",
        "len(journey) == 66",
    ): (
        f"{FI}::test_the_digest_carrying_records_split_into_identities_and_the_five_named",
        "66 named once as JOURNEY_ARTIFACTS = 66 (same value)",
    ),
    (
        "test_any_altered_field_envelope_member_or_own_digest_is_refused",
        "pytest.raises(BindingError)",
    ): (
        f"{ALTERED}[body-member|ref-envelope-member|ref-digest]",
        "the loop's three plain refusals are cases of `pytest.raises(BindingError, match=match)` "
        "with match=None (no match, as before)",
    ),
    (
        "test_any_altered_field_envelope_member_or_own_digest_is_refused",
        "pytest.raises(BindingError, match=f'/artifact/{name}')",
    ): (f"{ALTERED}[body-envelope-member]", "match=match with match=f'/artifact/{name}'"),
    (
        "test_any_altered_field_envelope_member_or_own_digest_is_refused",
        "pytest.raises(BindingError, match='/artifact/digest')",
    ): (f"{ALTERED}[body-own-digest]", "match=match with match='/artifact/digest'"),
    (
        "test_no_recursion_error_escapes_and_none_is_mapped",
        "'RecursionError' not in Path(cjson.__file__).read_text(encoding='utf-8')",
    ): (
        f"{B}::test_the_codec_maps_no_recursion_error",
        "source-text grep replaced by an AST check (FOUNDATION-TESTS-21): no Name/Attribute "
        "`RecursionError` and no non-docstring string containing it. The refused set is "
        "smaller: a comment or docstring that mentions it now passes (intended; it maps nothing)",
    ),
    (
        "test_the_ast_guard_flags_shapes_that_evade_a_substring_check",
        "codec_violations(EVADING_SHAPES[shape], 'engine/x/second_codec.py')",
    ): (SHAPES, ONE_TABLE),
    (
        "test_the_guard_flags_the_shapes_the_review_found",
        "codec_violations(REVIEW_EVADING_SHAPES[shape], 'engine/x/second_codec.py')",
    ): (SHAPES, ONE_TABLE),
    (
        "test_the_guard_flags_the_shapes_the_second_audit_found",
        "codec_violations(SECOND_AUDIT_SHAPES[shape], 'engine/x/second_codec.py')",
    ): (SHAPES, ONE_TABLE),
    (
        "test_the_folds_do_not_flag_ordinary_consumers",
        "codec_violations(source, 'engine/x/consumer.py') == []",
    ): (ALLOWED, "the consumer loop is cases of the one parametrized allowed-consumers test"),
    (
        "test_unsorted_rendering_and_plain_hashing_stay_allowed",
        "codec_violations(source, 'engine/x/consumer.py') == []",
    ): (ALLOWED, "the consumer loop is cases of the one parametrized allowed-consumers test"),
    (
        "test_the_folds_do_not_flag_ordinary_consumers",
        "codec_violations(source, 'engine/x/consumer.py')",
    ): (REVIEWED, "the now-reviewed loop is cases of the one parametrized now-reviewed test"),
    ("test_c201_ref_id_length_bound_is_exact", "ID_MAX_LENGTH == 512"): (
        f"{C}test_refs.py::test_c201_ref_id_length_bound_is_exact",
        "`refs.ID_MAX_LENGTH` (test_refs imports the module)",
    ),
    (
        "test_c201_ref_id_length_bound_is_exact",
        "C201Ref.from_json(ref('x' * ID_MAX_LENGTH)).id == 'x' * ID_MAX_LENGTH",
    ): (f"{C}test_refs.py::test_c201_ref_id_length_bound_is_exact", "`refs.ID_MAX_LENGTH`"),
    ("test_hashing_entries_are_selected_by_the_guards_ast_reading", "select is not None"): (
        f"{DA}::_imports_a_hash_module (module level)",
        "fail-before scaffolding (`getattr(review, '_imports_a_hash_module', None)` across test "
        "modules, needed only for the run at cba7c3f1): the helper is now defined in the same "
        "module, so its absence is a NameError at collection; the property it stood for (the "
        "selection is the AST reading, not text) is asserted by the comment and string cases "
        "of test_a_hash_module_import_is_read_from_the_ast_not_the_text",
    ),
    ("test_hashing_entries_are_selected_by_the_guards_ast_reading", "select(source)"): (
        f"{DA}::test_a_hash_module_import_is_read_from_the_ast_not_the_text[from-hashlib|aliased-hashlib|hmac|_hashlib]",
        "`_imports_a_hash_module(source) is selected` with selected=True (an exact bool now)",
    ),
    ("test_hashing_entries_are_selected_by_the_guards_ast_reading", "not select(source)"): (
        f"{DA}::test_a_hash_module_import_is_read_from_the_ast_not_the_text[json-only|comment|string]",
        "`_imports_a_hash_module(source) is selected` with selected=False",
    ),
    (
        "test_hashing_entries_are_selected_by_the_guards_ast_reading",
        "expected == review._HASHING_ENTRIES",
    ): (
        f"{DA}::test_the_hashing_entries_are_the_entries_with_a_reviewed_hash_site",
        "the tautology (the same selection compared with itself, FOUNDATION-TESTS-16) is "
        "replaced by a comparison with the independent reviewed table: the entries whose pinned "
        "sites include a `hashlib` site; it fails on a seeded defect (controls.json)",
    ),
    ("test_the_pinned_sites_are_exactly_the_current_ones", "scan.reviewed_sites() == pinned"): (
        f"{DA}::test_each_entry_pins_exactly_its_current_sites",
        "the per-entry loop is a parametrized test; `pinned` is DUMPS_DIGEST_SITES[relative]",
    ),
    (
        "test_a_new_site_in_an_allowlisted_module_fails_the_guard",
        "'import json' in text and 'import hashlib' in text",
    ): (
        f"{DA}::test_a_new_site_in_an_allowlisted_module_fails_the_guard",
        "source-text grep replaced by an AST check: the module binds `json` and `hashlib` with a "
        "plain module-level `import` (what the added snippets use)",
    ),
    (
        "test_a_second_site_inside_a_reviewed_function_fails_the_guard",
        "text.count(original) == 1",
    ): (
        f"{DA}::test_a_second_site_inside_a_reviewed_function_fails_the_guard",
        "the exact source line is no longer needed: the reviewed function is found in the AST "
        "(`len(functions) == 1`), and unparsing alone is shown to change nothing",
    ),
    (
        "test_a_second_site_inside_a_reviewed_function_fails_the_guard",
        "codec_violations(doubled, relative)",
    ): (
        f"{DA}::test_a_second_site_inside_a_reviewed_function_fails_the_guard",
        "`codec_violations(ast.unparse(tree), relative)` after inserting `hashlib.sha256(b'')` "
        "before the function's last statement (the same insertion, made in the AST)",
    ),
    (
        "test_the_newly_caught_installer_sites_need_their_reviewed_entry",
        "codec_violations(text, 'engine/x/copy.py')",
    ): (
        f"{DA}::test_each_entry_is_still_needed_and_covers_only_its_module",
        "the same assert of the e1 per-entry loop over the same four paths; one parametrized "
        "test now asserts it for all six entries",
    ),
    (
        "test_a_str_subclass_or_int_subclass_field_is_refused",
        "pytest.raises(CodecError, match='reject_invalid_number')",
    ): (
        f"{A}::test_a_json_number_with_non_canonical_field_types_is_refused[str-subclass-digits|int-subclass-exponent]",
        "the two subclass cases joined the field-types table, which asserts "
        "`info.value.code == 'reject_invalid_number'`; that implies the old message match (the "
        "message is `<code>: <detail>`)",
    ),
    (
        "test_the_newly_caught_installer_sites_need_their_reviewed_entry",
        "codec_violations(text, relative) == []",
    ): (
        f"{DA}::test_each_entry_is_still_needed_and_covers_only_its_module",
        "the same assert of the e1 per-entry loop over the same four paths; one parametrized "
        "test now asserts it for all six entries",
    ),
    ("test_the_codec_package_is_library_only", "'open(' not in path.read_text(encoding='utf-8')"): (
        "tests/architecture/test_library_entry_points.py::test_the_codec_package_is_library_only",
        "source-text grep replaced by an AST check (FOUNDATION-TESTS-21): no Name/Attribute "
        "open/read_bytes/read_text/write_bytes/write_text (stricter); control "
        "test_the_file_access_check_sees_calls_and_references",
    ),
}


def conditions(path: Path) -> list[tuple[str, int, str, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: list[tuple[str, int, str, str]] = []

    def walk(node: ast.AST, func: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = child.name if isinstance(child, ast.FunctionDef) else func
            if isinstance(child, ast.Assert):
                out.append((name, child.lineno, "assert", ast.unparse(child.test)))
            if isinstance(child, ast.With):
                for item in child.items:
                    call = item.context_expr
                    if (
                        isinstance(call, ast.Call)
                        and isinstance(call.func, ast.Attribute)
                        and call.func.attr == "raises"
                    ):
                        out.append((name, child.lineno, "raises", ast.unparse(call)))
            walk(child, name)

    walk(tree, "<module>")
    return out


old_root, new_root = Path(sys.argv[1]), Path(sys.argv[2])
old = [(f, *c) for f in OLD_FILES for c in conditions(old_root / f)]
new = [(f, *c) for f in NEW_FILES if (new_root / f).exists() for c in conditions(new_root / f)]
pool = Counter((kind, text) for _, _, _, kind, text in new)
# A text the new files hold fewer times than the old ones: exactly that many old occurrences
# need a MANUAL mapping, taken from the occurrences MANUAL names.
deficit = Counter((kind, text) for _, _, _, kind, text in old) - pool
where: dict[tuple[str, str], list[str]] = {}
for f, func, line, kind, text in new:
    where.setdefault((kind, text), []).append(f"{f}::{func}:{line}")
manual_rows: set[int] = set()
for index, (_, func, _, kind, text) in enumerate(old):
    if (func, text) in MANUAL and deficit[(kind, text)] > 0:
        deficit[(kind, text)] -= 1
        manual_rows.add(index)
rows, unmapped, used = [], [], set()
for index, (f, func, line, kind, text) in enumerate(old):
    entry = {"old": f"{f}::{func}:{line}", "kind": kind, "condition": text}
    if index in manual_rows:
        used.add((func, text))
        location, why = MANUAL[(func, text)]
        rows.append({**entry, "new": [location], "match": "manual", "why": why})
    elif pool[(kind, text)] > 0:
        pool[(kind, text)] -= 1
        rows.append({**entry, "new": where[(kind, text)], "match": "verbatim"})
    else:
        unmapped.append(entry)
stale = sorted(f"{func}: {text}" for func, text in set(MANUAL) - used)
four = [
    r
    for r in rows
    if any(
        r["old"].startswith(C + n)
        for n in (
            "test_e1_repairs.py",
            "test_recheck.py",
            "test_review_corrections.py",
            "test_second_audit.py",
        )
    )
]
print(
    json.dumps(
        {
            "old_conditions": len(old),
            "new_conditions": len(new),
            "four_round_files": len(four),
            "verbatim": sum(r["match"] == "verbatim" for r in rows),
            "manual": sum(r["match"] == "manual" for r in rows),
            "unmapped": unmapped,
            "stale_manual_entries": stale,
            "rows": rows,
        },
        indent=1,
    )
)
sys.exit(1 if unmapped or stale else 0)
