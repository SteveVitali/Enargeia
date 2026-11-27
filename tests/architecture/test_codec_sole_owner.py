"""One codec owner: no engine module outside the codec package implements engine-cjson/1, a
digest domain or a second JSON digest serializer (ADR-007, ADR-022, ADR-023, ADR-024), nor a
second RFC 6901 pointer or pinned-document loader (ADR-075).

The scan is ``tests.support.codec_guard``; its path-keyed ``ALLOWLIST`` holds the reviewed
digest/serialization sites of other packages. Adding a digest profile needs no edit here unless
a new hashing site appears outside the codec.
"""

from __future__ import annotations

import time

import pytest

from tests.support.codec_guard import (
    ALLOWLIST,
    CODEC_PACKAGE,
    FOLD_BUDGET_HIT,
    codec_violations,
    python_files,
    sole_owner_violations,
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
    consumer = 'from engine.codec import owner_digest\nowner_digest("repair-effect/1", r)'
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


# --- the pointer and the pinned loader have one owner too (ADR-075) --------------------------

FORMER_POINTER_COPY = (
    "def resolve_pointer(document, pointer):\n"
    "    node = document\n"
    "    for raw in pointer[1:].split('/'):\n"
    '        node = node[raw.replace("~1", "/").replace("~0", "~")]\n'
    "    return node\n"
)
FORMER_LOADER_COPY = (
    "import hashlib\nimport json\n\n\n"
    "def load(data, sha256):\n"
    "    if hashlib.sha256(data).hexdigest() != sha256:\n"
    "        raise ValueError('changed')\n"
    "    return json.loads(data)\n"
)
SEEDED_COPIES = {
    "pointer token grammar": FORMER_POINTER_COPY,
    "escape through a name": (
        'TILDE_ONE = "~" + "1"\ndef esc(t):\n    return t.replace("/", TILDE_ONE)'
    ),
    "pinned loader": FORMER_LOADER_COPY,
    "pinned loader on the codec parse": (
        "import hashlib as h\nfrom engine.codec import parse as p\n"
        "def load(data, pin):\n    assert h.sha256(data).hexdigest() == pin\n    return p(data)"
    ),
    "pinned loader through the codec package": (
        "from hashlib import sha256\nfrom engine import codec\n"
        "def load(data):\n    sha256(data)\n    return codec.parse(data)"
    ),
    "aliased stdlib parser": (
        "import hmac\nfrom json import loads as read\ndef load(d, k):\n"
        "    hmac.new(k, d, 'sha256')\n    return read(d)"
    ),
    # ADR-076 §3: the evasions the first guard listed as known limits.
    "escape spelled with chr": 'def unesc(t):\n    return t.replace(chr(126) + "1", "/")',
    "escape through a bound code point": (
        'TILDE = 126\ndef esc(t):\n    return t.replace("/", chr(TILDE) + str(1))'
    ),
    "pinned loader through the codec's dotted path": (
        "import hashlib\nimport engine.codec\ndef load(data):\n"
        "    hashlib.sha256(data)\n    return engine.codec.parse(data)"
    ),
    "pinned loader on a stdlib decoder": (
        "import hashlib\nimport json\ndef load(data):\n"
        "    hashlib.sha256(data)\n    return json.JSONDecoder().decode(data.decode())"
    ),
    "pinned loader on an imported decoder": (
        "import hashlib\nfrom json import JSONDecoder as Decoder\ndef load(data):\n"
        "    hashlib.sha256(data)\n    return Decoder().raw_decode(data.decode())"
    ),
    # ADR-077 (D-CODEORG03A-3): escapes spelled from constants, one shape per fold; in each the
    # escape is only the value of the outermost expression.
    "escape spelled with chr arithmetic": (
        'def u(t):\n    return t.replace(chr(0x7D + 1) + "1", "/")'
    ),
    "escape spelled with chr subtraction": 'E = chr(0x7F - 1) + "1"',
    "escape spelled with chr multiplication": 'E = chr(63 * 2) + "0"',
    "escape spelled with chr floor division": 'E = chr(252 // 2) + "1"',
    "escape spelled with chr modulo": 'E = chr(382 % 256) + "1"',
    "escape spelled with ord": 'E = chr(ord("}") + 1) + "1"',
    "escape spelled with int of text": 'E = chr(int("126")) + "1"',
    "escape through a negative index": 'E = "x~"[-1] + "1"',
    "escape reversed by a slice": 'E = "1~"[::-1]',
    "escape repeated": 'E = "~" * 1 + "1"',
    "escape through a str method": 'E = " ~1 ".strip()',
    "escape through replace": 'E = "~2".replace("2", "1")',
    "escape through getattr of a method": 'E = getattr("~", "__add__")("1")',
    "escape through str of text": 'E = str("1~")[::-1]',
    "escape decoded from a byte list": "E = bytes([49, 126]).decode()[::-1]",
    "escape joined from mapped code points": 'E = "".join(map(chr, [126, 49]))',
    # ADR-077 (D-CODEORG03A-3): a parse reached at run time, through a name or a reference.
    "pinned loader through import_module": (
        "import hashlib, importlib\ndef load(d):\n    hashlib.sha256(d)\n"
        '    return importlib.import_module("json").loads(d)'
    ),
    "pinned loader through sys.modules": (
        "import hashlib, sys\ndef load(d):\n    hashlib.sha256(d)\n"
        '    return sys.modules["json"].loads(d)'
    ),
    "pinned loader through getattr": (
        "import hashlib, json\ndef load(d):\n    hashlib.sha256(d)\n"
        '    return getattr(json, "loads")(d)'
    ),
    "pinned loader through a name bound to the parser": (
        "import hashlib, json\nread = json.loads\ndef load(d):\n    hashlib.sha256(d)\n"
        "    return read(d)"
    ),
    "pinned loader through a name bound to the decoder module": (
        "import hashlib, json\ndec = json.decoder\ndef load(d):\n    hashlib.sha256(d)\n"
        "    return dec.JSONDecoder().decode(d)"
    ),
    "pinned loader on a json.decoder import": (
        "import hashlib\nfrom json.decoder import JSONDecoder\ndef load(d):\n"
        "    hashlib.sha256(d)\n    return JSONDecoder().decode(d)"
    ),
    "pinned loader on json.decoder by attribute": (
        "import hashlib, json\ndef load(d):\n    hashlib.sha256(d)\n"
        "    return json.decoder.JSONDecoder().decode(d)"
    ),
    "pinned loader on the decoder module from json": (
        "import hashlib\nfrom json import decoder\ndef load(d):\n    hashlib.sha256(d)\n"
        "    return decoder.JSONDecoder().decode(d)"
    ),
    "pinned loader on a star import": (
        "import hashlib\nfrom json import *\ndef load(d):\n    hashlib.sha256(d)\n"
        "    return loads(d)"
    ),
    "pinned loader on the codec through import_module": (
        "import hashlib, importlib\ndef load(d):\n    hashlib.sha256(d)\n"
        '    return importlib.import_module("engine.codec").parse(d)'
    ),
    "pinned loader on the codec through getattr": (
        "import hashlib\nfrom engine import codec\ndef load(d):\n    hashlib.sha256(d)\n"
        '    return getattr(codec, "parse")(d)'
    ),
    "pinned loader passing the parser along": (
        "import hashlib, json\ndef load(ds):\n    [hashlib.sha256(d) for d in ds]\n"
        "    return list(map(json.loads, ds))"
    ),
    # ADR-078: the trivially exact constant shapes the independent review found unfolded.
    "escape built by an augmented assignment": 'E = "~"\nE += "1"',
    "escape through an augmented code point": 'n = 120\nn += 6\nE = chr(n) + "1"',
    "escape spelled with chr bitwise or": 'E = chr(0x7C | 2) + "1"',
    "escape spelled with chr bitwise and": 'E = chr(0x7E & 0xFF) + "0"',
    "escape spelled with chr bitwise xor": 'E = chr(0xFE ^ 0x80) + "0"',
    "escape spelled with chr left shift": 'E = chr(63 << 1) + "1"',
    "escape spelled with chr right shift": 'E = chr(252 >> 1) + "0"',
    "escape spelled with chr power": 'E = chr(2**7 - 2) + "1"',
    "escape through a constant tuple item": 'E = ("~", "x")[0] + "1"',
    "escape through an item of a name bound to a list": 'T = ["0", "~"]\nE = T[-1] + "1"',
    "escape through a constant dict item": 'E = {"a": "~"}["a"] + "1"',
    "escape through an integer dict key": 'D = {0: "~"}\nE = D[0] + "1"',
}


@pytest.mark.parametrize("shape", sorted(SEEDED_COPIES))
def test_a_seeded_pointer_or_loader_copy_is_reported(shape: str) -> None:
    """Removal-sensitive control: each former copy shape is a second owner."""
    assert sole_owner_violations(SEEDED_COPIES[shape]), shape


def test_codec_consumers_and_unrelated_hashing_are_allowed() -> None:
    consumers = [
        "from engine.codec import load_pinned_views, resolve_pointer, unescape\n"
        "views = load_pinned_views(data, PIN, 'x.json')\nnode = resolve_pointer(views.plain, p)",
        "import hashlib\nhashlib.sha256(original_bytes).hexdigest()",
        "import json\njson.loads(text)",  # a parse without a pin check
        "import hashlib\nimport json\njson.dumps(x)\nhashlib.sha256(b'')",  # no parse
        '"""Pointers unescape ``~1`` then ``~0`` (docs only)."""',
        'SEPARATOR = chr(47)\nLABEL = "item-" + str(1)',  # folded, but no escape
        "import hashlib\nimport engine.codec\nengine.codec.encode(x)",  # no parse
        # ADR-077: constant folds and run-time module access without an escape or a hash
        'LABEL = "~" * 3 + "/".join(map(str, [1, 2])) + "1~0"[1:2]',
        'E = chr(0x7D) + chr(int("49")) + " ~ 1 ".strip()',
        'import importlib\nimportlib.import_module("json").loads(text)',  # a parse, no hash
        "import hashlib, json\nread = json.dumps\nread(x)\nhashlib.sha256(b'')",  # no parse
        "def f(xs):\n    return '~' + ''.join(map(chr, xs)) + '1'",  # a run-time list is unknown
        "codes = [126]\ncodes = [49]\nE = ''.join(map(chr, codes))",  # each binding on its own
        "E = 'x~ 1'.replace(' ', '', 0)",  # folded exactly: still '~ 1'
        # ADR-078: the new folds are exact (each would be an escape with one value changed)
        'E = "~"\nE += "2"',
        'E = chr(0x7C | 1) + "1"',
        'E = chr(2**70) + chr(1 << 99) + "~"',  # too large: not folded, and no escape
        'E = ("~", "x")[1] + "1"',
        'E = {"a": "~", "b": "x"}["b"] + "1"',
        'E = {"0": "~"}[0] + "1"',  # a string key is not the integer 0
    ]
    for source in consumers:
        assert sole_owner_violations(source) == [], source


def test_the_folder_stays_linear_and_bounded() -> None:
    """A chain of names that each double the previous one folds in linear time (results are
    cached per node), and text grown by method calls is capped instead of being built (ADR-077):
    both scans finish and report nothing."""
    chain = "a0 = 'x'\n" + "".join(f"a{i} = a{i - 1} + a{i - 1}\n" for i in range(1, 60))
    grown = 'E = ("a" * 4096).replace("", "b" * 4096).replace("", "c" * 4096)'
    for source in (chain, grown):
        assert sole_owner_violations(source) == []
        assert codec_violations(source) == []


_SIXTY_FOUR_BINDINGS = "".join(f"A = 'a{i}'\n" for i in range(64))
# ADR-078: each folds every combination of a name bound 64 times. Before the work budget the
# first took about 14 s and the replace chain about 34 s; each must finish well under a second.
BUDGET_SHAPES = {
    "a method over every combination of its arguments": _SIXTY_FOUR_BINDINGS
    + "E = A.replace(A, A, A)\n",
    "a chain of methods on a name bound 64 times": _SIXTY_FOUR_BINDINGS
    + "B0 = A\n"
    + "".join(f"B{i} = B{i - 1}.replace(A, A, A)\n" for i in range(1, 21)),
}
# Folds that are cheap and exact only because each method call stops at its 64th result and a
# replace is sized before it is built: they finish fast and report nothing.
FAST_SHAPES = {
    "a chain of replaces with results": _SIXTY_FOUR_BINDINGS
    + "B0 = A\n"
    + "".join(f"B{i} = B{i - 1}.replace(A, A)\n" for i in range(1, 21)),
    "a replace that would grow every binding": "".join("G = 'g' * 4096\n" for _ in range(64))
    + "E = G.replace('', G)\n",
}


@pytest.mark.parametrize("shape", sorted(BUDGET_SHAPES))
def test_a_fold_beyond_its_work_budget_fails_closed_and_fast(shape: str) -> None:
    """Removal-sensitive control (ADR-078): a module whose folds exceed the work budget is
    reported by both scans, never passed, and the scans stop well under a second."""
    start = time.perf_counter()
    assert sole_owner_violations(BUDGET_SHAPES[shape]) == [FOLD_BUDGET_HIT]
    assert codec_violations(BUDGET_SHAPES[shape]) == [FOLD_BUDGET_HIT]
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize("shape", sorted(FAST_SHAPES))
def test_a_wide_fold_with_results_stays_fast_and_exact(shape: str) -> None:
    """Removal-sensitive control (ADR-078): method folds are lazy (each stops at its 64th
    result) and a replace is sized before it is built, so these finish well under a second
    inside the budget and report nothing."""
    start = time.perf_counter()
    assert sole_owner_violations(FAST_SHAPES[shape]) == []
    assert codec_violations(FAST_SHAPES[shape]) == []
    assert time.perf_counter() - start < 1.0


def test_a_fold_too_deep_to_evaluate_fails_closed() -> None:
    """A constant chain deeper than the interpreter's recursion limit raises ``RecursionError``
    from both scans: the module fails the guard's tests instead of passing (ADR-078)."""
    deep = "E = " + " + ".join(["'a'"] * 3000) + "\n"
    with pytest.raises(RecursionError):
        sole_owner_violations(deep)
    with pytest.raises(RecursionError):
        codec_violations(deep)


def test_no_other_engine_module_resolves_pointers_or_loads_pinned_documents() -> None:
    files = [path for path in python_files(ENGINE) if CODEC_PACKAGE not in path.parents]
    assert files, f"no engine module outside {CODEC_PACKAGE} was scanned"
    for path in files:
        hits = sole_owner_violations(path.read_text(encoding="utf-8"))
        assert not hits, f"{path.relative_to(REPO_ROOT)} is a second codec owner: {hits}"


@pytest.mark.parametrize(
    "relative",
    [
        "engine/synthetic/corpus/sources.py",
        "engine/synthetic/review_journey/source.py",
        "engine/schemas/documents.py",
        "engine/workbench/capability_catalog.py",
    ],
)
def test_a_former_copy_seeded_into_a_former_owner_fails(relative: str) -> None:
    """Removal-sensitive control on the real files whose copies moved into the codec."""
    text = (REPO_ROOT / relative).read_text(encoding="utf-8")
    assert sole_owner_violations(text) == []
    assert sole_owner_violations(text + "\n\n" + FORMER_POINTER_COPY)
    assert sole_owner_violations(FORMER_LOADER_COPY + "\n\n" + text)
