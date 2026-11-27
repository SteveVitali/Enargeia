"""The cross-runtime ``http-command/1`` corpus: every case's preimage and SHA-256 equal what the
sole codec computes. The browser encoder is checked against the same file by
``frontend/tests/unit/api/fingerprint.test.ts``, so the two runtimes agree case by case
(ADR-105 §7; D-FUND02-2 stays OPEN for values outside the workbench domain)."""

from __future__ import annotations

import hashlib

import pytest

from engine.codec import parse
from engine.workbench.commands import PathParameter, command_fingerprint, command_preimage
from tests.support.paths import REPO_ROOT

CORPUS = REPO_ROOT / "frontend/tests/unit/api/fingerprint-corpus.json"
CASES = parse(CORPUS.read_bytes())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[str(case["id"]) for case in CASES])
def test_the_codec_reproduces_every_corpus_case(case):
    subject = case["subject"]
    arguments = {
        **{k: subject[k] for k in ("principal_id", "tenant_id", "realm", "method")},
        "operation_id": subject["operation_id"],
        "path_parameters": [
            PathParameter(p["name"], p["value"]) for p in subject["path_parameters"]
        ],
        "if_match": subject["if_match"],
        "input_body": subject["input_body"],
    }
    preimage = command_preimage(**arguments)
    assert preimage.decode() == case["preimage_utf8"]
    assert hashlib.sha256(preimage).hexdigest() == case["sha256"]
    assert command_fingerprint(**arguments) == case["sha256"]


def test_the_corpus_covers_the_orderings_where_utf16_and_scalar_order_differ():
    """At least one case has keys whose UTF-16 and Unicode scalar orders differ (an astral key
    beside U+FFFF), and one has control characters: the two runtimes' likeliest divergences."""
    keys = [list(case["subject"]["input_body"]) for case in CASES]
    assert any("￿" in k and "\U0001f600" in k for k in keys)
    assert any("\\u0000" in case["preimage_utf8"] for case in CASES)
