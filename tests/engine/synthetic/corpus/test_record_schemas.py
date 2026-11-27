"""Each record's declared schema is validated only through the one schema validator at the pinned
document identity: a wrong, unregistered or substituted schema and a failing body are reported,
never substituted. ADR-031, ADR-033."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest

from engine.synthetic.corpus import build_corpus, factory
from engine.synthetic.corpus.specs import CORPUS, CorpusSchemaAssignment
from tests.engine.synthetic.support import E201, Rebuild, corpus_problem_codes


def test_a_wrong_schema_is_reported(journey_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/149")
    wrong = dataclasses.replace(
        CORPUS[index],
        schema=CorpusSchemaAssignment(
            "urn:enargeia:phase2:D201:contracts:1#/$defs/EngineResultManifest", "/body", "test"
        ),
    )
    corpus = build_corpus(journey_fixture, corpus=(*CORPUS[:index], wrong, *CORPUS[index + 1 :]))
    assert "schema" in corpus_problem_codes(corpus, f"{E201}#/records/149")
    assert any(p.code == "inventory" and p.record == "" for p in corpus.problems)


def test_an_unregistered_schema_is_reported_never_substituted(journey_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/correction_registry/2")
    target = "urn:enargeia:phase2:D201:contracts:1#/$defs/EffectAllocationManifest"
    wrong = dataclasses.replace(CORPUS[index], schema=CorpusSchemaAssignment(target, "", "test"))
    corpus = build_corpus(journey_fixture, corpus=(*CORPUS[:index], wrong, *CORPUS[index + 1 :]))
    details = [p.detail for p in corpus.problems if p.code == "schema"]
    assert details and all(target in d for d in details)
    wrong_doc = dataclasses.replace(
        CORPUS[index], schema=CorpusSchemaAssignment("urn:x:1#/$defs/A", "", "t")
    )
    corpus = build_corpus(
        journey_fixture, corpus=(*CORPUS[:index], wrong_doc, *CORPUS[index + 1 :])
    )
    assert any("no registered document" in p.detail for p in corpus.problems)


def test_a_body_that_fails_its_schema_is_reported(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        doc["records"][177]["body"]["unexpected_member"] = True

    corpus = rebuild_corpus(E201, change)
    details = [p.detail for p in corpus.problems if p.code == "schema"]
    assert any("RepairTransition" in d and "unexpected_member" in d for d in details)


def test_a_schema_document_at_another_digest_is_refused(
    journey_fixture: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Validation names the pinned document version and digest; an entry at any other identity
    is refused by the registry (never validated against a substitute)."""
    documents = tuple(
        dataclasses.replace(d, sha256="0" * 64) if d.uri.endswith(":D201:contracts:1") else d
        for d in factory.SCHEMA_DOCUMENTS
    )
    monkeypatch.setattr(factory, "SCHEMA_DOCUMENTS", documents)
    corpus = build_corpus(journey_fixture)
    failed = {p.record for p in corpus.problems if p.code == "schema"}
    d201_assigned = {
        r.location
        for r in corpus.records
        if r.spec.schema is not None and ":D201:" in r.spec.schema.uri
    }
    assert failed == d201_assigned and len(failed) == 9


def test_the_schema_registry_rows_are_described_as_such() -> None:
    rows = {f"/registry_additions/{i}" for i in (10, 13, 16, 19)}
    notes = {s.selector: s.note for s in CORPUS if s.selector in rows}
    assert set(notes) == rows
    assert all("Schema row" in n and "historical" not in n for n in notes.values())
