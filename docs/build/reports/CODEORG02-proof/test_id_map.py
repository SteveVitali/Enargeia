"""Compare before/after collected test ids under the committed old->new map; print the map."""

# ruff: noqa: E501  (test ids are data)

import json
import sys
from pathlib import Path

before = {line.strip() for line in Path(sys.argv[1]).read_text().splitlines() if "::" in line}
after = {line.strip() for line in Path(sys.argv[2]).read_text().splitlines() if "::" in line}
F = "tests/engine/foundation/"
A = "tests/architecture/"
RENAMES = {
    "tests/test_harness_config.py::": "tests/harness/test_harness_config.py::",
    "tests/test_pg_teardown.py::": "tests/harness/test_pg_teardown.py::",
    F + "fund01_2/test_install_offline.py::": F + "fund01_2/test_install.py::",
    F + "fund02_1/test_preflight_offline.py::": F + "fund02_1/test_preflight.py::",
}
MOVED = {
    F
    + "fund02/test_ownership.py::test_the_ownership_check_flags_second_codecs_and_allows_consumers": [
        A
        + "test_codec_sole_owner.py::test_the_ownership_check_flags_second_codecs_and_allows_consumers"
    ],
    F
    + "fund02/test_ownership.py::test_no_other_engine_module_implements_the_codec_or_a_digest_domain": [
        A
        + "test_codec_sole_owner.py::test_no_other_engine_module_implements_the_codec_or_a_digest_domain"
    ],
    F + "fund02/test_ownership.py::test_the_package_is_library_only": [
        A + "test_library_entry_points.py::test_the_codec_package_is_library_only",
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[codec]",
        A + "test_library_entry_points.py::test_the_project_publishes_no_entry_point",
    ],
    F + "fund01_1/test_artifact.py::test_only_library_entrypoints_are_published": [
        A + "test_library_entry_points.py::test_the_project_publishes_no_entry_point",
        A
        + "test_library_entry_points.py::test_the_package_publishes_exactly_its_library_api[core-contract-base]",
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[core-contract-base]",
    ],
    F + "fund01_2/test_manifest.py::test_only_library_and_migration_entrypoints_are_published": [
        A + "test_library_entry_points.py::test_the_project_publishes_no_entry_point",
        A
        + "test_library_entry_points.py::test_the_package_publishes_exactly_its_library_api[core-contract]",
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[core-contract]",
    ],
    F + "fund02_1/test_artifacts.py::test_only_library_and_migration_entrypoints_are_published": [
        A + "test_library_entry_points.py::test_the_project_publishes_no_entry_point",
        A
        + "test_library_entry_points.py::test_the_package_publishes_exactly_its_library_api[storage]",
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[storage]",
    ],
    F + "amend01/test_policies.py::test_only_library_and_migration_entrypoints_are_published": [
        A
        + "test_library_entry_points.py::test_the_package_publishes_exactly_its_library_api[row-security]",
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[row-security]",
        A + "test_library_entry_points.py::test_the_row_security_package_issues_no_grant",
    ],
    F + "amend01/test_apply_pg.py::test_amend01_exports_no_runtime_entrypoint": [
        A + "test_library_entry_points.py::test_the_package_has_no_main_module[row-security]"
    ],
}
mapping = {}
for old in sorted(before):
    if old in MOVED:
        mapping[old] = MOVED[old]
        continue
    new = old
    for o, n in RENAMES.items():
        if old.startswith(o):
            new = n + old[len(o) :]
    mapping[old] = [new]
lost = sorted(o for o, news in mapping.items() if not all(n in after for n in news))
targets = {n for news in mapping.values() for n in news}
added = sorted(after - targets)
renamed = {o: n for o, n in mapping.items() if n != [o]}
print(
    json.dumps(
        {
            "before": len(before),
            "after": len(after),
            "lost": lost,
            "renamed_or_moved": renamed,
            "added": added,
        },
        indent=1,
    )
)
