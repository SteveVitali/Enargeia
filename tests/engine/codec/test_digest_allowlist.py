"""The reviewed digest/serialization allowlist (``tests.support.codec_guard.ALLOWLIST``): exactly
the reviewed modules, each still needing its entry, each pinning exactly its current sites, so any
new, moved or removed hashing or sorted-dumps site in an allowlisted module fails the guard.

The entries are read by the guard's own AST reading (``DigestScan``), never by source text. See
ADR-022, ADR-023 (finding 5), ADR-024 (finding 4), ADR-025 (N-4).
"""

from __future__ import annotations

import ast

import pytest

from tests.support.codec_guard import (
    DUMPS_DIGEST_ALLOWLIST,
    DUMPS_DIGEST_SITES,
    DigestScan,
    codec_violations,
    needs_digest_review,
)
from tests.support.paths import REPO_ROOT


def _source(relative: str) -> str:
    return (REPO_ROOT / relative).read_text(encoding="utf-8")


def test_the_dumps_allowlist_is_exact() -> None:
    """The allowlist holds exactly the five reviewed modules (ADR-024 adds four to the two of
    ADR-022; CODEORG04 moved them into engine/database, ADR-079; CODEORG05A merged the two
    statement-sequence digests into the one pinned-SQL verifier and moved the definition digest
    to the shared snapshot module, ADR-080). OPS01 adds the G5 request fingerprint, whose
    contract fixes its own preimage (ADR-110 §3): six. OPS04 adds the G4 proposal digest of
    the release records, whose contract fixes its own preimage too (ADR-220 §3, ADR-222): seven."""
    assert sorted(DUMPS_DIGEST_ALLOWLIST) == [
        "engine/current_control/request.py",
        "engine/database/core_contract/installer.py",
        "engine/database/definition.py",
        "engine/database/pinned_sql.py",
        "engine/database/row_security/installer.py",
        "engine/database/storage/installer.py",
        "engine/release/records.py",
    ]


@pytest.mark.parametrize("relative", sorted(DUMPS_DIGEST_ALLOWLIST))
def test_each_entry_is_still_needed_and_covers_only_its_module(relative: str) -> None:
    """Each allowlisted module still needs its entry, passes the guard under its own path, and
    is reported when the same text sits at any other path."""
    text = _source(relative)
    assert needs_digest_review(ast.parse(text)), relative  # still needs its entry
    assert codec_violations(text, relative) == []  # the current tree passes
    assert codec_violations(text, "engine/x/copy.py"), relative  # only by its entry


def test_every_entry_pins_its_sites() -> None:
    """The site table and the reason table name the same modules."""
    assert sorted(DUMPS_DIGEST_SITES) == sorted(DUMPS_DIGEST_ALLOWLIST)


@pytest.mark.parametrize("relative", sorted(DUMPS_DIGEST_SITES))
def test_each_entry_pins_exactly_its_current_sites(relative: str) -> None:
    """The pinned sites are exactly the sites the guard reads in the module today (ADR-024: a
    non-hashing module pins only its sorted dumps)."""
    scan = DigestScan(ast.parse(_source(relative)))
    assert scan.reviewed_sites() == DUMPS_DIGEST_SITES[relative], relative


# --- the hashing entries, selected by the guard's AST reading (ADR-025, N-4) ------------------


def _imports_a_hash_module(text: str) -> bool:
    """The guard's own reading (``DigestScan.hashlib_imported``), so ``from hashlib import …``,
    ``hmac`` and ``_hashlib`` count as well as ``import hashlib`` (ADR-025)."""
    return DigestScan(ast.parse(text)).hashlib_imported


@pytest.mark.parametrize(
    ("source", "selected"),
    [
        pytest.param("from hashlib import sha256\n", True, id="from-hashlib"),
        pytest.param("import hashlib as h\n", True, id="aliased-hashlib"),
        pytest.param("import hmac\n", True, id="hmac"),
        pytest.param("from _hashlib import openssl_sha256\n", True, id="_hashlib"),
        pytest.param("import json\n", False, id="json-only"),
        pytest.param("# import hashlib\n", False, id="comment"),
        pytest.param('TEXT = "import hashlib"\n', False, id="string"),
    ],
)
def test_a_hash_module_import_is_read_from_the_ast_not_the_text(
    source: str, selected: bool
) -> None:
    """Every import form of a hash module counts; a comment or a string that says
    ``import hashlib`` does not."""
    assert _imports_a_hash_module(source) is selected, source


# The allowlisted modules that import a hash module. The non-hashing entry pins only its sorted
# dumps (see ``test_a_new_sorted_dumps_site_in_the_non_hashing_entry_fails_the_guard``).
_HASHING_ENTRIES = sorted(
    relative for relative in DUMPS_DIGEST_ALLOWLIST if _imports_a_hash_module(_source(relative))
)


def test_the_hashing_entries_are_the_entries_with_a_reviewed_hash_site() -> None:
    """The entries the AST reading selects as hashing are exactly the entries whose reviewed
    sites include a ``hashlib`` site: the reading and the reviewed table agree (replaces a
    comparison of the selection with itself)."""
    reviewed = sorted(
        relative
        for relative, sites in DUMPS_DIGEST_SITES.items()
        if any(kind == "hashlib" for kind, _ in sites)
    )
    assert _HASHING_ENTRIES  # the selection is not vacuous
    assert reviewed == _HASHING_ENTRIES
    assert set(DUMPS_DIGEST_ALLOWLIST) - set(_HASHING_ENTRIES)  # a non-hashing entry exists


_ADDED_SITES = {
    "a new hashing function": (
        "\n\ndef added(data: bytes) -> str:\n    return hashlib.sha256(data).hexdigest()\n"
    ),
    "a new sorted-dumps function": (
        "\n\ndef added(value: object) -> str:\n    return json.dumps(value, sort_keys=True)\n"
    ),
    "a new module-level hash": '\n\nEXTRA = hashlib.sha256(b"x").hexdigest()\n',
    "a sorted-dumps digest in a new method": (
        "\n\nclass Added:\n    def digest(self, value: object) -> str:\n"
        "        text = json.dumps(value, sort_keys=True)\n"
        "        return hashlib.sha256(text.encode()).hexdigest()\n"
    ),
}


def _imported_modules(text: str) -> set[str]:
    """The module names bound at module level by a plain ``import x`` (no alias)."""
    return {
        alias.name
        for node in ast.parse(text).body
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.asname is None
    }


@pytest.mark.parametrize("relative", _HASHING_ENTRIES)
@pytest.mark.parametrize("added", sorted(_ADDED_SITES))
def test_a_new_site_in_an_allowlisted_module_fails_the_guard(relative: str, added: str) -> None:
    """A hashing or sorted-dumps site added to a hashing entry is reported. The added snippets
    use the names ``json`` and ``hashlib``, so the module must import both (precondition)."""
    text = _source(relative)
    assert {"json", "hashlib"} <= _imported_modules(text), relative
    assert codec_violations(text, relative) == []
    assert codec_violations(text + _ADDED_SITES[added], relative), (relative, added)


def test_a_second_site_inside_a_reviewed_function_fails_the_guard() -> None:
    """One more ``hashlib`` use inside the reviewed ``policy_digest`` changes its pinned site
    count and is reported (the function is found in the AST, not by its source text)."""
    relative = "engine/database/row_security/installer.py"
    tree = ast.parse(_source(relative))
    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "policy_digest"
    ]
    assert len(functions) == 1
    assert codec_violations(ast.unparse(tree), relative) == []  # unparsing alone changes nothing
    extra = ast.parse("hashlib.sha256(b'')").body[0]
    functions[0].body.insert(len(functions[0].body) - 1, extra)
    assert codec_violations(ast.unparse(tree), relative)


_NON_HASHING_ENTRIES = sorted(set(DUMPS_DIGEST_ALLOWLIST) - set(_HASHING_ENTRIES))


@pytest.mark.parametrize("relative", _NON_HASHING_ENTRIES)
def test_a_new_sorted_dumps_site_in_a_non_hashing_entry_fails_the_guard(relative: str) -> None:
    """A non-hashing entry pins its sorted dumps: one more is reported, and so is any
    hashing, which then pins every site."""
    text = _source(relative)
    added = "\n\ndef added(value: object) -> str:\n    return json.dumps(value, sort_keys=True)\n"
    assert codec_violations(text, relative) == []
    assert codec_violations(text + added, relative)
    hashing = "\n\nimport hashlib\n\nX = hashlib.sha256(json.dumps([]).encode())\n"
    assert codec_violations(text + hashing, relative)  # hashing now pins every site


def test_the_lock_key_module_needs_no_entry_until_it_dumps_json() -> None:
    """The migration lock key is a hash with no JSON, so its module needs no reviewed entry and
    passes; a JSON dump added beside that hash makes it a digest site, which is reported, so
    the lock key's move out of the core-contract installer (ADR-069 §6) cannot hide a second
    digest (ADR-079)."""
    relative = "engine/database/migration.py"
    text = _source(relative)
    assert relative not in DUMPS_DIGEST_ALLOWLIST
    assert DigestScan(ast.parse(text)).hashlib_imported
    assert not needs_digest_review(ast.parse(text))
    assert codec_violations(text, relative) == []
    added = "\n\nimport json\n\nEXTRA = hashlib.sha256(json.dumps([1]).encode()).hexdigest()\n"
    assert needs_digest_review(ast.parse(text + added))
    assert codec_violations(text + added, relative)


@pytest.mark.parametrize(
    "relative",
    ["engine/database/core_contract/manifest.py", "engine/database/storage/artifacts.py"],
)
def test_a_former_sequence_digest_module_needs_no_entry_until_it_dumps_json(
    relative: str,
) -> None:
    """The manifest and the storage artifacts still hash pinned bytes but no longer serialize
    JSON (their sequence digests are the pinned-SQL verifier's), so they need no entry and pass;
    a JSON dump added beside their hash is reported (replaces their former entries' cases,
    ADR-080)."""
    text = _source(relative)
    assert relative not in DUMPS_DIGEST_ALLOWLIST
    assert DigestScan(ast.parse(text)).hashlib_imported
    assert not needs_digest_review(ast.parse(text))
    assert codec_violations(text, relative) == []
    added = "\n\nimport json\n\nEXTRA = hashlib.sha256(json.dumps([1]).encode()).hexdigest()\n"
    assert needs_digest_review(ast.parse(text + added))
    assert codec_violations(text + added, relative)
