"""Compare before/after collected test ids under CODEORG03B's committed old->new map.

Usage: python test_id_map.py <before collect.txt> <after collect.txt> > test-id-map.json

CODEORG03B dissolves the four review-round codec test files into behaviour-named files, renames
the storage-seam file, renames the module-named files after the modules they test,
parametrizes case loops and moves two consumer tests to their areas. Each
old id maps to one or more new ids (a loop split into cases, a test split by claim). An old id
whose mapped ids are not all collected is lost; an after id no rule produces is new. Exit 1 when
any id is lost or a rule names an id that is not collected.
"""

import json
import sys
from pathlib import Path

C = "tests/engine/codec/"
E, R, V, S = (
    C + f
    for f in (
        "test_e1_repairs.py",
        "test_recheck.py",
        "test_review_corrections.py",
        "test_second_audit.py",
    )
)
FI, B, A, FC, G, DA = (
    C + f
    for f in (
        "test_fixture_identity_subject.py",
        "test_canonical_json_bounds.py",
        "test_adversarial_inputs.py",
        "test_fixture_codec_bounds.py",
        "test_codec_guard_shapes.py",
        "test_digest_allowlist.py",
    )
)
SEM = "tests/engine/semantics/sem00f/test_journey.py"
NEST = "tests/engine/data/data00j0/test_document_nesting.py"
ENTRIES = [
    "engine/foundation/amend01/installer.py",
    "engine/foundation/fund01_2/definition.py",
    "engine/foundation/fund01_2/installer.py",
    "engine/foundation/fund01_2/manifest.py",
    "engine/foundation/fund02_1/artifacts.py",
    "engine/foundation/fund02_1/installer.py",
]
SHAPES = G + "::test_the_guard_flags_a_second_codec_or_digest_serializer"
ALLOWED = G + "::test_the_guard_still_allows_real_consumers"
REVIEWED = G + "::test_sorted_dumps_or_a_hash_module_with_dumps_needs_a_reviewed_entry"


def same(path: str, name: str, ids: list[str] | None = None) -> list[str]:
    return [f"{path}::{name}"] if ids is None else [f"{path}::{name}[{i}]" for i in ids]


def p(test: str, ids: list[str]) -> list[str]:
    return [f"{test}[{i}]" for i in ids]


# old id (without a parameter) -> new ids; parametrized old ids are listed one by one below.
RULES: dict[str, list[str]] = {
    # fixture-identity subject
    f"{E}::test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope": same(
        FI, "test_every_journey_artifact_verifies_as_a_full_record_under_its_own_envelope"
    ),
    f"{E}::test_the_digest_carrying_records_split_into_identities_and_the_five_named": same(
        FI, "test_the_digest_carrying_records_split_into_identities_and_the_five_named"
    ),
    f"{E}::test_any_altered_field_envelope_member_or_own_digest_is_refused": same(
        FI,
        "test_any_altered_field_envelope_member_or_own_digest_is_refused",
        [
            "body-member",
            "body-envelope-member",
            "ref-envelope-member",
            "body-own-digest",
            "ref-digest",
        ],
    ),
    f"{E}::test_c202_artifact_identity_is_decisive": same(
        FI, "test_c202_artifact_identity_is_decisive"
    ),
    f"{E}::test_registry_envelopes_d201_identities_and_the_sem00f_journey_still_verify": same(
        FI, "test_registry_envelopes_and_d201_identities_keep_the_whole_body_subject"
    )
    + same(
        SEM, "test_the_adopted_journey_has_no_integrity_problems_under_the_c202_logical_subject"
    ),
    f"{E}::test_a_d201_version_ref_keeps_the_whole_body_subject": same(
        FI, "test_a_d201_version_ref_keeps_the_whole_body_subject"
    ),
    f"{V}::test_a_body_without_an_artifact_member_keeps_the_whole_body_subject": same(
        FI, "test_a_body_without_an_artifact_member_keeps_the_whole_body_subject"
    ),
    # canonical-json bounds
    f"{E}::test_the_audit_token_is_refused_on_encode_not_emitted_unparseable": same(
        B, "test_the_audit_token_is_refused_on_encode_not_emitted_unparseable"
    ),
    f"{E}::test_canonicalize_is_idempotent_wherever_it_succeeds_at_the_token_bound": same(
        B, "test_canonicalize_is_idempotent_wherever_it_succeeds_at_the_token_bound"
    ),
    f"{E}::test_encode_refuses_exactly_the_canonical_tokens_longer_than_the_bound[4096]": same(
        B, "test_a_canonical_token_at_the_bound_round_trips"
    ),
    f"{E}::test_encode_refuses_exactly_the_canonical_tokens_longer_than_the_bound[4097]": same(
        B,
        "test_encode_refuses_a_canonical_token_one_over_the_bound",
        ["json-number", "decimal", "int"],
    ),
    f"{E}::test_codec_vectors_still_pass": same(
        B, "test_the_bounds_keep_every_codec_vector_passing"
    ),
    f"{E}::test_no_recursion_error_escapes_and_none_is_mapped": same(
        B, "test_no_recursion_error_escapes_parse_or_encode"
    )
    + same(B, "test_the_codec_maps_no_recursion_error"),
    f"{E}::test_the_bound_covers_every_committed_document_a_landed_consumer_parses": same(
        NEST, "test_the_bound_covers_every_committed_document_a_landed_consumer_parses"
    ),
    f"{R}::test_the_exponent_bound_is_where_the_shortest_token_stops_fitting": same(
        B, "test_the_exponent_bound_is_where_the_shortest_token_stops_fitting"
    ),
    f"{R}::test_parse_still_refuses_only_at_encode_for_a_long_canonical_token": same(
        B, "test_parse_still_refuses_only_at_encode_for_a_long_canonical_token"
    ),
    f"{R}::test_from_int_and_from_decimal_exponents_are_unaffected": same(
        B, "test_from_int_and_from_decimal_exponents_are_unaffected"
    ),
    f"{S}::test_as_decimal_at_the_edge_of_the_range_is_exact": same(
        B, "test_as_decimal_at_the_edge_of_the_range_is_exact"
    ),
    f"{S}::test_as_decimal_outside_the_decimal_range_is_a_codec_error[1e1000000000000000000]": same(
        B, "test_as_decimal_outside_the_decimal_range_is_a_codec_error", ["exponent-1e18"]
    ),
    f"{S}::test_as_decimal_outside_the_decimal_range_is_a_codec_error"
    "[12345e999999999999999998]": same(
        B,
        "test_as_decimal_outside_the_decimal_range_is_a_codec_error",
        ["adjusted-exponent-over-range"],
    ),
    # adversarial inputs
    f"{R}::test_canonical_exponents_are_still_emitted": same(
        A, "test_canonical_exponents_are_still_emitted"
    ),
    f"{S}::test_a_str_subclass_or_int_subclass_field_is_refused": same(
        A,
        "test_a_json_number_with_non_canonical_field_types_is_refused",
        ["str-subclass-digits", "int-subclass-exponent"],
    ),
    f"{S}::test_encode_refuses_a_mutated_number_instead_of_emitting_it": same(
        A, "test_encode_refuses_a_mutated_number_instead_of_emitting_it"
    ),
    f"{S}::test_a_mapping_that_yields_a_key_twice_is_refused": same(
        A, "test_a_mapping_that_yields_a_key_twice_is_refused"
    ),
    f"{S}::test_a_str_subclass_cannot_change_the_emitted_string": same(
        A, "test_a_str_subclass_cannot_change_the_emitted_string"
    ),
    f"{S}::test_a_decimal_subclass_cannot_change_the_emitted_number": same(
        A, "test_a_decimal_subclass_cannot_change_the_emitted_number"
    ),
    f"{S}::test_encode_either_refuses_or_emits_bytes_that_parse_back": same(
        A,
        "test_encode_either_refuses_or_emits_bytes_that_parse_back",
        [
            "repeating-mapping",
            "failing-lookup",
            "failing-iteration",
            "identity-keys",
            "mutated-digits",
            "large-decimal",
            "ordinary-values",
        ],
    ),
    # fixture codec bounds
    f"{S}::test_an_over_deep_body_is_a_binding_error_not_recursion_error": same(
        FC, "test_an_over_deep_body_is_a_binding_error_not_recursion_error"
    ),
    # guard shapes and consumers
    f"{E}::test_the_ast_guard_still_allows_real_consumers": p(
        ALLOWED,
        [
            "owner_digest consumer",
            "profile id with the codec imported",
            "hash of original bytes",
            "unsorted dumps without hashing",
            "schema urn",
        ],
    )
    + p(REVIEWED, ["sorted dumps", "hash module with unsorted dumps"]),
    f"{V}::test_the_folds_do_not_flag_ordinary_consumers": p(
        ALLOWED,
        [
            "percent message",
            "joined path",
            "formatted url",
            "unsorted dumps through a name without hashing",
            "unsorted dumps through import_module",
        ],
    )
    + p(
        REVIEWED,
        [
            "hash module with dumps through a ** dict literal",
            "sorted dumps through a name",
            "sorted dumps through import_module",
        ],
    ),
    f"{S}::test_unsorted_rendering_and_plain_hashing_stay_allowed": p(
        ALLOWED,
        [
            "indented rendering",
            "plain hashing function",
            "sorted items as a loop iterator",
            "sys.modules of another module",
        ],
    ),
    # digest allowlist
    f"{E}::test_the_dumps_allowlist_is_exact_and_not_stale": same(
        DA, "test_the_dumps_allowlist_is_exact"
    )
    + same(DA, "test_each_entry_is_still_needed_and_covers_only_its_module", ENTRIES),
    f"{V}::test_the_pinned_sites_are_exactly_the_current_ones": same(
        DA, "test_every_entry_pins_its_sites"
    )
    + same(DA, "test_each_entry_pins_exactly_its_current_sites", ENTRIES),
    f"{V}::test_a_second_site_inside_a_reviewed_function_fails_the_guard": same(
        DA, "test_a_second_site_inside_a_reviewed_function_fails_the_guard"
    ),
    f"{R}::test_hashing_entries_are_selected_by_the_guards_ast_reading": same(
        DA,
        "test_a_hash_module_import_is_read_from_the_ast_not_the_text",
        ["from-hashlib", "aliased-hashlib", "hmac", "_hashlib", "json-only", "comment", "string"],
    )
    + same(DA, "test_the_hashing_entries_are_the_entries_with_a_reviewed_hash_site"),
    f"{S}::test_a_new_sorted_dumps_site_in_the_non_hashing_entry_fails_the_guard": same(
        DA, "test_a_new_sorted_dumps_site_in_the_non_hashing_entry_fails_the_guard"
    ),
    # decisive guards to their modules' test files
    f"{E}::test_c201_ref_id_length_bound_is_exact": same(
        C + "test_refs.py", "test_c201_ref_id_length_bound_is_exact"
    ),
    f"{E}::test_native_handle_type_guard_is_decisive": same(
        C + "test_producer_codecs.py", "test_native_handle_type_guard_is_decisive"
    ),
    # storage seam renamed by behaviour
    f"{C}test_storage_seam_pg.py::test_registered_digests_fit_the_storage_digest_domain": same(
        C + "test_digests_at_storage_boundary_pg.py",
        "test_registered_digests_fit_the_storage_digest_domain",
    ),
    f"{C}test_storage_seam_pg.py::test_jsonb_is_not_the_preimage": same(
        C + "test_digests_at_storage_boundary_pg.py", "test_jsonb_is_not_the_preimage"
    ),
    # case loops parametrized in place (FOUNDATION-TESTS-17)
    f"{C}test_cjson.py::test_encode_refuses_binary_float_and_nonfinite_decimal": same(
        C + "test_canonical_json.py",
        "test_encode_refuses_a_binary_float",
        ["float", "float-in-array", "float-in-object"],
    )
    + same(
        C + "test_canonical_json.py",
        "test_encode_refuses_a_nonfinite_decimal",
        ["NaN", "Infinity", "-Infinity", "sNaN"],
    ),
    f"{C}test_cjson.py::"
    "test_encode_refuses_lone_surrogates_non_string_keys_and_foreign_types": same(
        C + "test_canonical_json.py",
        "test_encode_refuses_lone_surrogates_non_string_keys_and_foreign_types",
        ["lone-surrogate", "lone-surrogate-key", "int-key", "bytes-key", "set", "bytes"],
    ),
    f"{C}test_cjson.py::test_jsonnumber_rejects_non_canonical_construction": same(
        C + "test_canonical_json.py",
        "test_jsonnumber_rejects_non_canonical_construction",
        [
            "trailing-zero-digits",
            "leading-zero-digits",
            "negative-zero",
            "zero-with-exponent",
            "non-digit",
        ],
    ),
}

PARAM_RULES: dict[str, tuple[str, dict[str, list[str]] | None]] = {
    # old function -> (new test, old param id -> new param ids; None keeps the id)
    f"{E}::test_a_value_at_the_bound_parses_encodes_and_digests_from_deep_callers": (
        f"{B}::test_a_value_at_the_bound_parses_encodes_and_digests_from_deep_callers",
        None,
    ),
    f"{E}::test_the_ast_guard_flags_shapes_that_evade_a_substring_check": (SHAPES, None),
    f"{V}::test_the_guard_flags_the_shapes_the_review_found": (SHAPES, None),
    f"{S}::test_the_guard_flags_the_shapes_the_second_audit_found": (SHAPES, None),
    f"{V}::test_a_new_site_in_an_allowlisted_module_fails_the_guard": (
        f"{DA}::test_a_new_site_in_an_allowlisted_module_fails_the_guard",
        None,
    ),
    f"{S}::test_a_body_missing_an_envelope_member_is_refused": (
        f"{FI}::test_a_body_missing_an_envelope_member_is_refused",
        None,
    ),
    f"{S}::test_no_recursion_error_escapes_the_fixture_codec_from_deep_callers": (
        f"{FC}::test_no_recursion_error_escapes_the_fixture_codec_from_deep_callers",
        None,
    ),
    f"{R}::test_parsed_extreme_exponents_are_unaffected": (
        f"{B}::test_parsed_extreme_exponents_are_unaffected",
        None,
    ),
    f"{S}::test_the_newly_caught_installer_sites_need_their_reviewed_entry": (
        f"{DA}::test_each_entry_is_still_needed_and_covers_only_its_module",
        None,
    ),
    f"{E}::test_one_level_more_is_refused_by_both_with_reject_nesting_depth": (
        f"{B}::test_one_level_more_is_refused_by_both_with_reject_nesting_depth",
        {
            f: [
                f"{shape}-{f}"
                for shape in ("one-container-more", "empty-array-leaf", "empty-object-leaf")
            ]
            for f in ("0", "450", "600")
        },
    ),
    f"{R}::test_a_huge_exponent_is_a_codec_error_through_every_token_path": (
        f"{B}::test_a_huge_exponent_is_a_codec_error_through_every_token_path",
        {
            e: [f"{path}-{e}" for path in ("encode", "encode-in-array", "canonical", "as-decimal")]
            for e in ("plus", "minus")
        },
    ),
    f"{R}::test_a_huge_exponent_set_after_construction_is_a_codec_error": (
        f"{B}::test_a_huge_exponent_set_after_construction_is_a_codec_error",
        {
            e: [f"{path}-{e}" for path in ("encode", "canonical", "as-decimal")]
            for e in ("plus", "minus")
        },
    ),
    f"{R}::test_a_mutated_non_canonical_exponent_text_is_refused": (
        f"{A}::test_a_mutated_non_canonical_exponent_text_is_refused",
        {
            "-0": ["minus-zero"],
            "-00": ["minus-double-zero"],
            "00": ["double-zero"],
            "+1": ["plus-one"],
        },
    ),
    f"{V}::test_a_non_object_artifact_member_is_refused_not_hashed_whole": (
        f"{FI}::test_a_non_object_artifact_member_is_refused_not_hashed_whole",
        {"None": ["null"], "artifact1": ["array"], "id": ["string"], "1": ["number"]},
    ),
    f"{S}::test_a_json_number_with_non_canonical_field_types_is_refused": (
        f"{A}::test_a_json_number_with_non_canonical_field_types_is_refused",
        {
            f"fields{i}": [new]
            for i, new in enumerate(
                [
                    "float-exponent",
                    "bool-exponent",
                    "str-exponent",
                    "int-digits",
                    "int-sign",
                    "none-sign",
                    "decimal-exponent",
                ]
            )
        },
    ),
    f"{S}::test_a_failing_member_access_is_a_codec_error": (
        f"{A}::test_a_failing_member_access_is_a_codec_error",
        {"mapping0": ["failing-lookup"], "mapping1": ["failing-iteration"]},
    ),
    f"{S}::test_a_non_string_key_is_refused_not_coerced": (
        f"{FC}::test_a_non_string_key_is_refused_not_coerced",
        {
            f"coerced{i}-text_keyed{i}": [new]
            for i, new in enumerate(["int-key", "bool-key", "null-key"])
        },
    ),
}


# Assertions split off into a test that is not parametrized like its origin.
EXTRA: dict[str, list[str]] = {
    f"{E}::test_one_level_more_is_refused_by_both_with_reject_nesting_depth": [
        f"{B}::test_brackets_at_the_bound_or_inside_strings_parse"
    ],
}
# Module-named files renamed after the module they test (their ids move unchanged otherwise).
FILE_RENAMES = {
    C + "test_cjson.py": C + "test_canonical_json.py",
    C + "test_profiles.py": C + "test_digests.py",
    C + "test_values.py": C + "test_literals.py",
    C + "test_producers.py": C + "test_producer_codecs.py",
}
# Ids whose case loop moved into a new parametrized test (the old test keeps its other asserts).
KEPT_SPLITS: dict[str, list[str]] = {
    f"{C}test_profiles.py::test_knowledge_vector_is_verified_never_repaired": [
        f"{C}test_digests.py::test_knowledge_vector_is_verified_never_repaired",
        *(
            f"{C}test_digests.py::test_an_invalid_knowledge_vector_is_refused_not_repaired[{i}]"
            for i in (
                "unsorted",
                "duplicate-scope",
                "negative",
                "bool",
                "string",
                "fraction",
                "exact-negative",
                "empty-scope",
                "long-scope",
                "extra-member",
                "not-an-array",
            )
        ),
    ],
}


def mapped(old: str) -> list[str] | None:
    if old in RULES:
        return RULES[old]
    if old in KEPT_SPLITS:
        return KEPT_SPLITS[old]
    path, _, rest = old.partition("::")
    if path in FILE_RENAMES:
        return [f"{FILE_RENAMES[path]}::{rest}"]
    base, bracket, rest = old.partition("[")
    if bracket and base in PARAM_RULES:
        new, ids = PARAM_RULES[base]
        param = rest[:-1]
        return [f"{new}[{i}]" for i in (ids[param] if ids else [param])] + EXTRA.get(base, [])
    return None


def ids(path: str) -> set[str]:
    return {line.strip() for line in Path(path).read_text().splitlines() if "::" in line}


before, after = ids(sys.argv[1]), ids(sys.argv[2])
renamed: dict[str, list[str]] = {}
lost: list[str] = []
produced: set[str] = set()
for old in sorted(before):
    targets = mapped(old)
    if targets is None:
        if old not in after:
            lost.append(old)
        produced.add(old)
        continue
    renamed[old] = targets
    produced.update(targets)
    lost += [f"{old} -> {t}" for t in targets if t not in after]
unused = sorted((set(RULES) | set(KEPT_SPLITS)) - before)
print(
    json.dumps(
        {
            "before": len(before),
            "after": len(after),
            "lost": lost,
            "unused_rules": unused,
            "renamed": renamed,
            "new": sorted(after - produced),
        },
        indent=1,
    )
)
sys.exit(1 if lost or unused else 0)
