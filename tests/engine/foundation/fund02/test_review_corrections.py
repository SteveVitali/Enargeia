"""REPAIR01B independent-review corrections (ADR-023): guard shapes the first AST guard missed,
the per-site dumps allowlist and the non-object ``artifact`` refusal.

Every shape below returned no violation under the guard landed at ``057154c``; each test fails
when the corresponding rule is removed (the run ledger records the fail-before run).
"""

from __future__ import annotations

import ast
import copy
from typing import Any

import pytest

from engine.foundation.fund02.producers import (
    BindingError,
    fixture_python_json_ascii_sha256,
    verify_fixture_identity,
)
from engine.foundation.fund02.refs import C202ArtifactRef
from tests.support.codec_guard import (
    DUMPS_DIGEST_ALLOWLIST,
    DUMPS_DIGEST_SITES,
    DigestScan,
    codec_violations,
)
from tests.support.paths import REPO_ROOT

_FUND02 = "from engine.foundation.fund02 import cjson\n"

# --- finding 1: shapes the first AST guard missed ------------------------------------------

REVIEW_EVADING_SHAPES = {
    "percent over a tuple": _FUND02 + 'PREFIX = ("%s/%s\\n" % ("enargeia", "canonical-change/2"))',
    "percent over a name bound to a tuple": (
        _FUND02 + 'ARGS = ("enargeia", "canonical-change/2")\nPREFIX = "%s/%s\\n" % ARGS'
    ),
    "percent over a dict literal": (
        _FUND02 + 'PREFIX = "%(d)s/%(p)s" % {"d": "enargeia", "p": "canonical-change/2"}'
    ),
    "join over a name bound to a list": (
        _FUND02 + 'parts = ["enargeia", "canonical-change/2"]\nPREFIX = "/".join(parts)'
    ),
    "join over a name bound to a tuple": (
        _FUND02 + 'parts = ("enargeia", "release-manifest/2")\nPREFIX = "/".join(parts) + "\\n"'
    ),
    "format keyword fields": (
        _FUND02 + 'PREFIX = "{d}/{p}".format(d="enargeia", p="canonical-change/2")'
    ),
    "format keyword fields from a dict literal": (
        _FUND02 + 'PREFIX = "{d}/{p}".format(**{"d": "enargeia", "p": "canonical-change/2"})'
    ),
    "name bound to json.dumps": (
        "import hashlib, json\nd = json.dumps\n"
        "def h(x):\n    return hashlib.sha256(d(x, sort_keys=True).encode()).hexdigest()"
    ),
    "name bound to a from-imported dumps alias": (
        "import hashlib\nfrom json import dumps as x\nd = x\n"
        "def h(v):\n    return hashlib.sha256(d(v, sort_keys=True).encode()).hexdigest()"
    ),
    "sort_keys through a ** dict literal": (
        "import hashlib, json\n"
        'def h(x):\n    return hashlib.sha256(json.dumps(x, **{"sort_keys": True}).encode())'
    ),
    "sort_keys through a name bound to dict(...)": (
        "import hashlib, json\nOPTIONS = dict(sort_keys=True)\n"
        "def h(x):\n    return hashlib.sha256(json.dumps(x, **OPTIONS).encode())"
    ),
    "hashlib through importlib.import_module": (
        'import importlib, json\nh = importlib.import_module("hashlib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())"
    ),
    "hashlib through from-imported import_module": (
        'import json\nfrom importlib import import_module as im\nh = im("hash" + "lib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())"
    ),
    "hashlib through __import__": (
        'import json\nh = __import__("hashlib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())"
    ),
    "json and hashlib both through import_module": (
        'import importlib\nh = importlib.import_module("hashlib")\n'
        'j = importlib.import_module("json")\n'
        "def f(x):\n    return h.sha256(j.dumps(x, sort_keys=True).encode())"
    ),
}


@pytest.mark.parametrize("shape", sorted(REVIEW_EVADING_SHAPES))
def test_the_guard_flags_the_shapes_the_review_found(shape: str) -> None:
    assert codec_violations(REVIEW_EVADING_SHAPES[shape], "engine/x/second_codec.py"), shape


def test_the_folds_do_not_flag_ordinary_consumers() -> None:
    consumers = [
        _FUND02 + 'MESSAGE = "%s/%s" % ("tenant", "resource")',
        _FUND02 + 'PATH = "/".join(["docs", "build"])',
        _FUND02 + 'URL = "{host}/{path}".format(host="example", path="x")',
        "import json\nd = json.dumps\nd({})",  # an unsorted rendering without hashing
        'import importlib\nm = importlib.import_module("json")\nm.dumps({})',
    ]
    for source in consumers:
        assert codec_violations(source, "engine/x/consumer.py") == [], source
    # Amended by ADR-024 (second audit, finding 4): these three were allowed consumers; any
    # sorted dumps and a hash module with any dumps now need a reviewed entry.
    now_reviewed = [
        "import hashlib, json\n"
        'def h(x):\n    return json.dumps(x, **{"sort_keys": False}), hashlib.sha256(b"")',
        "import json\nd = json.dumps\nd({}, sort_keys=True)",
        'import importlib\nm = importlib.import_module("json")\nm.dumps({}, sort_keys=True)',
    ]
    for source in now_reviewed:
        assert codec_violations(source, "engine/x/consumer.py"), source


# --- finding 5: the allowlist is pinned per call site ---------------------------------------


def test_the_pinned_sites_are_exactly_the_current_ones() -> None:
    assert sorted(DUMPS_DIGEST_SITES) == sorted(DUMPS_DIGEST_ALLOWLIST)
    for relative, pinned in DUMPS_DIGEST_SITES.items():
        scan = DigestScan(ast.parse((REPO_ROOT / relative).read_text(encoding="utf-8")))
        assert scan.reviewed_sites() == pinned, relative  # ADR-024: the pinned subset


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


def _imports_a_hash_module(text: str) -> bool:
    """The guard's own reading (``DigestScan.hashlib_imported``), so ``from hashlib import …``,
    ``hmac`` and ``_hashlib`` count as well as ``import hashlib`` (ADR-025)."""
    return DigestScan(ast.parse(text)).hashlib_imported


# The allowlisted modules that import a hash module (ADR-024 adds a non-hashing entry, whose
# sorted-dumps sites alone are pinned; ``test_second_audit`` covers it). A hashing entry whose
# imports the added-site snippets cannot use fails the precondition below loudly, rather than
# dropping out of the parametrization.
_HASHING_ENTRIES = sorted(
    relative
    for relative in DUMPS_DIGEST_ALLOWLIST
    if _imports_a_hash_module((REPO_ROOT / relative).read_text(encoding="utf-8"))
)


@pytest.mark.parametrize("relative", _HASHING_ENTRIES)
@pytest.mark.parametrize("added", sorted(_ADDED_SITES))
def test_a_new_site_in_an_allowlisted_module_fails_the_guard(relative: str, added: str) -> None:
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    assert "import json" in text and "import hashlib" in text, relative
    assert codec_violations(text, relative) == []
    assert codec_violations(text + _ADDED_SITES[added], relative), (relative, added)


def test_a_second_site_inside_a_reviewed_function_fails_the_guard() -> None:
    relative = "engine/foundation/amend01/installer.py"
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    original = '    return hashlib.sha256(text.encode("utf-8")).hexdigest()\n'
    assert text.count(original) == 1
    doubled = text.replace(original, "    hashlib.sha256(b'')\n" + original)
    assert codec_violations(doubled, relative)


# --- finding 3: a C202 body whose ``artifact`` member is not an object ----------------------


@pytest.mark.parametrize("artifact", [None, ["id"], "id", 1])
def test_a_non_object_artifact_member_is_refused_not_hashed_whole(
    c202_contracts: Any, artifact: object
) -> None:
    record = copy.deepcopy(c202_contracts["x_review_journey"]["artifacts"][0]["instance"])
    envelope = record["artifact"]
    body = {**record, "artifact": artifact}
    # A ref whose digest is the whole-body hash: the old fallback accepted exactly this.
    ref = C202ArtifactRef(
        id=envelope["id"],
        version=envelope["version"],
        kind=envelope["kind"],
        schema_version=envelope["schema_version"],
        digest=fixture_python_json_ascii_sha256(body),
    )
    with pytest.raises(BindingError, match="/artifact is not an object"):
        verify_fixture_identity(ref, body)


def test_a_body_without_an_artifact_member_keeps_the_whole_body_subject() -> None:
    body = {"kind": "RegistryEnvelope", "entries": [1, 2]}
    ref = C202ArtifactRef(
        "e", "1", "RegistryEnvelope", "1.0.0", fixture_python_json_ascii_sha256(body)
    )
    assert verify_fixture_identity(ref, body) == ref.digest
