"""Map every collected test id before CODEORG04 to its id after; report lost and new ids.

Usage: python id_map.py BEFORE.txt AFTER.txt [OUT.json] (one ``pytest --collect-only -q`` id per
line). Exits non-zero when an old id maps to no collected new id.
"""

import json
import re
import sys
from pathlib import Path

DB = "tests/engine/database/"
FILES = {
    "tests/engine/foundation/fund01_1/test_sqlsplit.py": DB + "test_sql_script.py",
    "tests/engine/foundation/fund01_1/test_artifact.py": DB + "core_contract/test_base.py",
    "tests/engine/foundation/fund03/test_isolation_pg.py": DB + "test_isolation_pg.py",
}
DIRS = {
    "tests/engine/foundation/fund01_1/": DB + "core_contract/",
    "tests/engine/foundation/fund01_2/": DB + "core_contract/",
    "tests/engine/foundation/fund02_1/": DB + "storage/",
    "tests/engine/foundation/amend01/": DB + "row_security/",
}
FUNCS = {
    "test_fund01_2_verifier_alone_sees_only_the_declared_delta": (
        "test_core_contract_verifier_alone_sees_only_the_declared_delta"
    ),
    "test_manifest_stores_the_fund01_1_assembly_binding": (
        "test_manifest_stores_the_base_assembly_binding"
    ),
}
OLD_PATHS = {
    "engine/foundation/amend01/installer.py": "engine/database/row_security/installer.py",
    "engine/foundation/fund01_2/definition.py": "engine/database/core_contract/definition.py",
    "engine/foundation/fund01_2/installer.py": "engine/database/core_contract/installer.py",
    "engine/foundation/fund01_2/manifest.py": "engine/database/core_contract/manifest.py",
    "engine/foundation/fund02_1/artifacts.py": "engine/database/storage/artifacts.py",
    "engine/foundation/fund02_1/installer.py": "engine/database/storage/installer.py",
}
LIBRARY = "tests/architecture/test_library_entry_points.py::"
ALLOW = "tests/engine/codec/test_digest_allowlist.py::"
NON_HASHING = "test_a_new_sorted_dumps_site_in_a_non_hashing_entry_fails_the_guard"
PREFLIGHT = "::test_each_incompatibility_is_reported[change5-J1 installation "
SPECIAL = {
    "tests/engine/foundation/fund02_1/test_preflight.py" + PREFLIGHT + "(FUND01.2)]": (
        DB + "storage/test_preflight.py" + PREFLIGHT + "(core contract)]"
    ),
    LIBRARY + "test_the_package_publishes_exactly_its_library_api[core-contract-base]": (
        LIBRARY + "test_the_package_publishes_exactly_its_library_api[database]"
    ),
    LIBRARY + "test_the_package_has_no_main_module[core-contract-base]": (
        LIBRARY + "test_the_package_has_no_main_module[database]"
    ),
    ALLOW + "test_a_new_sorted_dumps_site_in_the_non_hashing_entry_fails_the_guard": (
        ALLOW + NON_HASHING + "[engine/database/storage/installer.py]"
    ),
}
# The core-contract installer is no longer a hashing entry (ADR-079 §7): its four hashing-site
# cases are replaced by the non-hashing case for the same module and the lock-key module control.
REPLACED_PREFIX = ALLOW + "test_a_new_site_in_an_allowlisted_module_fails_the_guard["
REPLACED_MODULE = "engine/foundation/fund01_2/installer.py"
REPLACEMENT = (
    f"REPLACED -> {ALLOW}{NON_HASHING}[engine/database/core_contract/installer.py]"
    f" + {ALLOW}test_the_lock_key_module_needs_no_entry_until_it_dumps_json"
)


def translate(old: str) -> str:
    if old in SPECIAL:
        return SPECIAL[old]
    if old.startswith(REPLACED_PREFIX) and REPLACED_MODULE in old:
        return REPLACEMENT
    path, _, rest = old.partition("::")
    path = FILES.get(path, path)
    for prefix, new in DIRS.items():
        if path.startswith(prefix):
            path = new + path[len(prefix) :]
    for name, new in FUNCS.items():
        rest = re.sub(rf"^{name}\b", new, rest)
    for name, new in OLD_PATHS.items():
        rest = rest.replace(name, new)
    return f"{path}::{rest}"


def main() -> int:
    before = [line.strip() for line in Path(sys.argv[1]).read_text().splitlines() if line.strip()]
    after = {line.strip() for line in Path(sys.argv[2]).read_text().splitlines() if line.strip()}
    mapping = {old: translate(old) for old in before}
    lost = [
        (old, new)
        for old, new in mapping.items()
        if not new.startswith("REPLACED") and new not in after
    ]
    mapped = {new for new in mapping.values() if not new.startswith("REPLACED")}
    report = {
        "before_count": len(before),
        "after_count": len(after),
        "renamed": {old: new for old, new in mapping.items() if old != new},
        "new": sorted(after - mapped),
        "lost": lost,
    }
    print(json.dumps({k: v for k, v in report.items() if k != "renamed"}, indent=1))
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
