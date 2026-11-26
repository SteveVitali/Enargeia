"""The codec sole-owner guard (``tests.support.codec_guard.codec_violations``) flags every shape of
a second codec, digest domain or JSON digest serializer found in review, and still allows the
codec's ordinary consumers.

Each shape below once evaded the guard of its day and fails when the rule that catches it is
removed. The scan of the live engine tree, the pointer and pinned-loader controls and the
allowlisted-module controls are in ``tests/architecture/test_codec_sole_owner.py``; the reviewed
allowlist itself is tested in ``test_digest_allowlist.py``. See ADR-022, ADR-023, ADR-024.
"""

from __future__ import annotations

import pytest

from tests.support.codec_guard import codec_violations

_IMPORTS_CODEC = "from engine.codec import canonical_json\n"

# One table of evading shapes, by what each spells.
EVADING_SHAPES = [
    # domain prefixes and markers spelled across expressions (ADR-022)
    pytest.param(
        'from engine.codec import canonical_json\nPREFIX = "enargeia/" + "canonical-change/2"',
        id="split prefix",
    ),
    pytest.param(
        "from engine.codec import canonical_json\n"
        'D = "enargeia/"\nPREFIX = (D + "release-manifest/2\\n").encode()',
        id="split prefix through a name",
    ),
    pytest.param('def prefix(p):\n    return f"enargeia/{p}\\n".encode()', id="computed prefix"),
    pytest.param(
        "# fund02 import\nname, version = 'release-manifest', 2\nKIND = f'{name}/{version}'",
        id="profile id through a variable",
    ),
    pytest.param('KIND = "/".join(["logical-artifact", "1"])', id="profile id through a join"),
    pytest.param('CODEC = "engine-" + "cjson/1"', id="codec name split"),
    pytest.param('KEY = "x-{}-profiles".format("digest")', id="profile registry key formatted"),
    # string formatting folds (ADR-023, finding 1)
    pytest.param(
        _IMPORTS_CODEC + 'PREFIX = ("%s/%s\\n" % ("enargeia", "canonical-change/2"))',
        id="percent over a tuple",
    ),
    pytest.param(
        _IMPORTS_CODEC + 'ARGS = ("enargeia", "canonical-change/2")\nPREFIX = "%s/%s\\n" % ARGS',
        id="percent over a name bound to a tuple",
    ),
    pytest.param(
        _IMPORTS_CODEC + 'PREFIX = "%(d)s/%(p)s" % {"d": "enargeia", "p": "canonical-change/2"}',
        id="percent over a dict literal",
    ),
    pytest.param(
        _IMPORTS_CODEC + 'parts = ["enargeia", "canonical-change/2"]\nPREFIX = "/".join(parts)',
        id="join over a name bound to a list",
    ),
    pytest.param(
        _IMPORTS_CODEC
        + 'parts = ("enargeia", "release-manifest/2")\nPREFIX = "/".join(parts) + "\\n"',
        id="join over a name bound to a tuple",
    ),
    pytest.param(
        _IMPORTS_CODEC + 'PREFIX = "{d}/{p}".format(d="enargeia", p="canonical-change/2")',
        id="format keyword fields",
    ),
    pytest.param(
        _IMPORTS_CODEC
        + 'PREFIX = "{d}/{p}".format(**{"d": "enargeia", "p": "canonical-change/2"})',
        id="format keyword fields from a dict literal",
    ),
    # a hash module with a sorted or plain dumps, under any import form (ADR-022, -023, -024)
    pytest.param(
        "import hashlib as h\nimport json as j\n"
        "def d(x):\n    return h.sha256(j.dumps(x, sort_keys=True).encode()).hexdigest()",
        id="aliased imports",
    ),
    pytest.param(
        "from hashlib import sha256 as s\nfrom json import dumps as dd\n"
        "def d(x):\n    return s(dd(x, separators=(',', ':'), sort_keys=1).encode())",
        id="from-imported aliases",
    ),
    pytest.param(
        "import functools, hashlib, json\n"
        "canonical = functools.partial(json.dumps, sort_keys=True)",
        id="wrapped dumps",
    ),
    pytest.param(
        "import hashlib, json\nd = json.dumps\n"
        "def h(x):\n    return hashlib.sha256(d(x, sort_keys=True).encode()).hexdigest()",
        id="name bound to json.dumps",
    ),
    pytest.param(
        "import hashlib\nfrom json import dumps as x\nd = x\n"
        "def h(v):\n    return hashlib.sha256(d(v, sort_keys=True).encode()).hexdigest()",
        id="name bound to a from-imported dumps alias",
    ),
    pytest.param(
        "import hashlib, json\n"
        'def h(x):\n    return hashlib.sha256(json.dumps(x, **{"sort_keys": True}).encode())',
        id="sort_keys through a ** dict literal",
    ),
    pytest.param(
        "import hashlib, json\nOPTIONS = dict(sort_keys=True)\n"
        "def h(x):\n    return hashlib.sha256(json.dumps(x, **OPTIONS).encode())",
        id="sort_keys through a name bound to dict(...)",
    ),
    pytest.param(
        'import importlib, json\nh = importlib.import_module("hashlib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())",
        id="hashlib through importlib.import_module",
    ),
    pytest.param(
        'import json\nfrom importlib import import_module as im\nh = im("hash" + "lib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())",
        id="hashlib through from-imported import_module",
    ),
    pytest.param(
        'import json\nh = __import__("hashlib")\n'
        "def f(x):\n    return h.sha256(json.dumps(x, sort_keys=True).encode())",
        id="hashlib through __import__",
    ),
    pytest.param(
        'import importlib\nh = importlib.import_module("hashlib")\n'
        'j = importlib.import_module("json")\n'
        "def f(x):\n    return h.sha256(j.dumps(x, sort_keys=True).encode())",
        id="json and hashlib both through import_module",
    ),
    pytest.param(
        "import json\n"
        "def canonical(x):\n"
        '    return json.dumps(x, sort_keys=True, separators=(",", ":"))',
        id="sorted dumps hashed in another module",
    ),
    pytest.param(
        'import hashlib, json\nd = getattr(json, "dumps")\n'
        "def h(x):\n    return hashlib.sha256(d(x, sort_keys=True).encode()).hexdigest()",
        id="getattr(json, 'dumps') bound to a name",
    ),
    pytest.param(
        "import hashlib, json\n"
        "def h(x):\n"
        '    return hashlib.sha256(getattr(json, "du" + "mps")(x, sort_keys=True).encode())',
        id="getattr(json, 'dumps') called directly",
    ),
    pytest.param(
        "import hashlib, json\n"
        "def h(x):\n"
        "    text = json.encoder.JSONEncoder(sort_keys=True).encode(x)\n"
        "    return hashlib.sha256(text.encode()).hexdigest()",
        id="json.encoder.JSONEncoder(sort_keys=True)",
    ),
    pytest.param(
        "import hashlib\nfrom json.encoder import JSONEncoder as E\n"
        "def h(x):\n    return hashlib.sha256(E(sort_keys=True).encode(x).encode())",
        id="JSONEncoder from json.encoder",
    ),
    pytest.param(
        "import hashlib, json\n"
        "def h(x):\n"
        "    return hashlib.sha256(json.dumps(dict(sorted(x.items()))).encode()).hexdigest()",
        id="hand-sorted dumps plus hashlib",
    ),
    pytest.param(
        "import hashlib\n"
        "def h(x):\n"
        "    items = sorted(x.items())\n"
        "    return hashlib.sha256(repr(items).encode()).hexdigest()",
        id="hand-sorted items plus hashlib, no dumps",
    ),
    pytest.param(
        'import json, sys\nh = sys.modules["hashlib"]\n'
        "def f(x):\n    return h.sha256(json.dumps(x).encode()).hexdigest()",
        id="sys.modules['hashlib'] with plain dumps",
    ),
    pytest.param(
        "import json, sys\n"
        "def f(x):\n"
        '    return sys.modules.get("hashlib").sha256(json.dumps(x).encode()).hexdigest()',
        id="sys.modules.get('hashlib') used inline",
    ),
    pytest.param(
        'import json\nfrom sys import modules\nh = modules["hash" + "lib"]\n'
        "def f(x):\n    return h.sha256(json.dumps(x).encode()).hexdigest()",
        id="from sys import modules",
    ),
    pytest.param(
        "import _hashlib, json\n"
        "def f(x):\n    return _hashlib.openssl_sha256(json.dumps(x).encode()).hexdigest()",
        id="_hashlib with plain dumps",
    ),
    pytest.param(
        "import hmac, json\n"
        'def f(key, x):\n    return hmac.digest(key, json.dumps(x).encode(), "sha256")',
        id="hmac.digest with plain dumps",
    ),
    pytest.param(
        "import json\nfrom hmac import digest\n"
        'def f(key, x):\n    return digest(key, json.dumps(x).encode(), "sha256")',
        id="from hmac import digest",
    ),
    pytest.param(
        'import hashlib, sys\nj = sys.modules["json"]\n'
        "def f(x):\n    return hashlib.sha256(j.dumps(x).encode()).hexdigest()",
        id="json through sys.modules",
    ),
    # names spelled from constants through the folds ADR-077 adds (formerly known limits)
    pytest.param('CODEC = "1/nosjc-enigne"[::-1]', id="codec name reversed by a slice"),
    pytest.param(
        _IMPORTS_CODEC + 'PREFIX = "ENARGEIA/".lower() + "canonical-change/2"',
        id="domain prefix lowercased",
    ),
    pytest.param(
        'CODEC = "engine-" + bytes([99, 106, 115, 111, 110]).decode() + "/1"',
        id="codec name decoded from a byte list",
    ),
]


@pytest.mark.parametrize("source", EVADING_SHAPES)
def test_the_guard_flags_a_second_codec_or_digest_serializer(source: str) -> None:
    """Each evading shape, in a module outside the codec, is reported."""
    assert codec_violations(source, "engine/x/second_codec.py"), source


ALLOWED_CONSUMERS = [
    pytest.param(
        'from engine.codec import owner_digest\nowner_digest("repair-effect/1", record)',
        id="owner_digest consumer",
    ),
    pytest.param(
        "from engine import codec\nKIND = 'release-manifest/2'",
        id="profile id with the codec imported",
    ),
    pytest.param(
        "import hashlib\nhashlib.sha256(original_bytes).hexdigest()",
        id="hash of original bytes",
    ),
    pytest.param("import json\njson.dumps(record)", id="unsorted dumps without hashing"),
    pytest.param('URN = "urn:enargeia:schema:F2:1.0.0"', id="schema urn"),
    pytest.param(
        _IMPORTS_CODEC + 'MESSAGE = "%s/%s" % ("tenant", "resource")', id="percent message"
    ),
    pytest.param(_IMPORTS_CODEC + 'PATH = "/".join(["docs", "build"])', id="joined path"),
    pytest.param(
        _IMPORTS_CODEC + 'URL = "{host}/{path}".format(host="example", path="x")',
        id="formatted url",
    ),
    pytest.param(
        "import json\nd = json.dumps\nd({})", id="unsorted dumps through a name without hashing"
    ),
    pytest.param(
        'import importlib\nm = importlib.import_module("json")\nm.dumps({})',
        id="unsorted dumps through import_module",
    ),
    pytest.param(
        "import json\ndef render(x):\n    return json.dumps(x, indent=2)",
        id="indented rendering",
    ),
    pytest.param(
        "import hashlib\ndef h(data):\n    return hashlib.sha256(data).hexdigest()",
        id="plain hashing function",
    ),
    pytest.param(
        "import hashlib\ndef h(x):\n    return [hashlib.sha256(v).hexdigest() for k, v in "
        "sorted(x.items())]",  # sorted items as a loop iterator, not a serialization
        id="sorted items as a loop iterator",
    ),
    pytest.param("import sys\nv = sys.modules['os']", id="sys.modules of another module"),
]


@pytest.mark.parametrize("source", ALLOWED_CONSUMERS)
def test_the_guard_still_allows_real_consumers(source: str) -> None:
    """Ordinary codec consumers, unsorted renderings and plain hashing are not reported."""
    assert codec_violations(source, "engine/x/consumer.py") == [], source


# ADR-024 (second audit, finding 4) amends ADR-022/023: these were allowed consumers; any sorted
# dumps (it can be hashed in another module) and a hash module with any dumps now need a
# reviewed allowlist entry.
NOW_REVIEWED = [
    pytest.param("import json\njson.dumps(record, sort_keys=True)", id="sorted dumps"),
    pytest.param(
        "import hashlib, json\njson.dumps(x, sort_keys=False)\nhashlib.sha256(b'')",
        id="hash module with unsorted dumps",
    ),
    pytest.param(
        "import hashlib, json\n"
        'def h(x):\n    return json.dumps(x, **{"sort_keys": False}), hashlib.sha256(b"")',
        id="hash module with dumps through a ** dict literal",
    ),
    pytest.param(
        "import json\nd = json.dumps\nd({}, sort_keys=True)", id="sorted dumps through a name"
    ),
    pytest.param(
        'import importlib\nm = importlib.import_module("json")\nm.dumps({}, sort_keys=True)',
        id="sorted dumps through import_module",
    ),
]


@pytest.mark.parametrize("source", NOW_REVIEWED)
def test_sorted_dumps_or_a_hash_module_with_dumps_needs_a_reviewed_entry(source: str) -> None:
    """Outside an allowlisted module these are reported (ADR-024)."""
    assert codec_violations(source, "engine/x/consumer.py"), source
