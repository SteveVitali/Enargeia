"""One codec owner: no engine module outside the codec package implements engine-cjson/1, a
digest domain or a second JSON digest serializer (ADR-007, ADR-022, ADR-023, ADR-024).

The scan is ``tests.support.codec_guard``; its path-keyed ``ALLOWLIST`` holds the reviewed
digest/serialization sites of other packages. Adding a digest profile needs no edit here unless
a new hashing site appears outside the codec.
"""

from __future__ import annotations

import pytest

from tests.support.codec_guard import (
    ALLOWLIST,
    CODEC_PACKAGE,
    codec_violations,
    python_files,
)
from tests.support.paths import REPO_ROOT

ENGINE = REPO_ROOT / "engine"


def test_the_ownership_check_flags_second_codecs_and_allows_consumers() -> None:
    offenders = [
        'PREFIX = b"enargeia/canonical-change/2\\n"',
        'CODEC = "engine-cjson/1"',
        'h = sha256(dumps(x)); kind = "release-manifest/2"',
    ]
    for source in offenders:
        assert codec_violations(source), source
    consumer = (
        'from engine.foundation.fund02 import owner_digest\nowner_digest("repair-effect/1", r)'
    )
    assert codec_violations(consumer) == []
    assert codec_violations("import hashlib\nhashlib.sha256(original_bytes)") == []


def test_no_other_engine_module_implements_the_codec_or_a_digest_domain() -> None:
    files = [path for path in python_files(ENGINE) if CODEC_PACKAGE not in path.parents]
    assert files, f"no engine module outside {CODEC_PACKAGE} was scanned"
    for path in files:
        relative = path.relative_to(REPO_ROOT).as_posix()
        hits = codec_violations(path.read_text(encoding="utf-8"), relative)
        assert not hits, f"{path.relative_to(REPO_ROOT)} carries codec/domain markers {hits}"


def test_every_allowlist_entry_names_an_engine_module_outside_the_codec() -> None:
    """A moved module cannot leave a stale allowlist key behind (the table is updated with it)."""
    assert ALLOWLIST
    for relative in ALLOWLIST:
        path = REPO_ROOT / relative
        assert path.is_file(), relative
        assert ENGINE in path.parents and CODEC_PACKAGE not in path.parents, relative


SEEDED_DIGEST_SITE = (
    "\nimport hashlib as _seeded_hash\nimport json as _seeded_json\n\n\n"
    "def seeded_digest(value):\n"
    "    text = _seeded_json.dumps(value, sort_keys=True)\n"
    "    return _seeded_hash.sha256(text.encode()).hexdigest()\n"
)


@pytest.mark.parametrize("relative", sorted(ALLOWLIST))
def test_a_seeded_digest_site_fails_even_in_an_allowlisted_module(relative: str) -> None:
    """Removal-sensitive control: a new hashing/serializing site is reported, and the entry
    covers only its reviewed sites."""
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    assert codec_violations(text, relative) == []
    assert codec_violations(text + SEEDED_DIGEST_SITE, relative)
    assert codec_violations(SEEDED_DIGEST_SITE, "engine/x/seeded.py")
