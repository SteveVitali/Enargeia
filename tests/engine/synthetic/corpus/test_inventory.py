"""The corpus inventory is exact: the expected selection list, a missing, repeated or substituted
record and a record the corpus lacks are each reported, never fabricated. ADR-031, ADR-033."""

from __future__ import annotations

import copy
import dataclasses
from typing import Any

from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus, corpus_inventory_problems
from engine.synthetic.corpus.specs import CORPUS
from tests.engine.synthetic.support import D201, E201, Rebuild, corpus_problem_codes


def test_the_expected_inventory_is_exact(
    fixture_corpus: FixtureCorpus, corpus_companion: dict[str, Any]
) -> None:
    selections = corpus_companion["selections"]
    assert corpus_inventory_problems(selections, fixture_corpus) == []
    reordered = [selections[1], selections[0], *selections[2:]]
    assert any(
        p.startswith("order differs at 0")
        for p in corpus_inventory_problems(reordered, fixture_corpus)
    )
    assert "missing docs/design/engine-phase2/E201-backend-fixture-state.json#/records/177" in (
        corpus_inventory_problems(selections[:-1], fixture_corpus)
    )
    extra = [*selections, {**selections[0], "selector": "/records/151"}]
    assert f"unexpected {E201}#/records/151" in corpus_inventory_problems(extra, fixture_corpus)
    assert "expected selections repeat a record" in corpus_inventory_problems(
        [*selections, selections[0]], fixture_corpus
    )
    changed = copy.deepcopy(selections)
    changed[20]["body"]["body"]["required_components_complete"] = False
    assert any("/records/150" in p for p in corpus_inventory_problems(changed, fixture_corpus))
    typed = copy.deepcopy(selections)
    typed[0]["body"]["body"]["members"][0]["fence"] = True  # bool is not the int 1
    assert any("/records/207" in p for p in corpus_inventory_problems(typed, fixture_corpus))
    nulls = copy.deepcopy(selections)
    nulls[20]["body"]["schema_ref"] = "none"
    assert any("/records/150" in p for p in corpus_inventory_problems(nulls, fixture_corpus))
    order = copy.deepcopy(selections)
    order[0]["body"] = dict(reversed(list(order[0]["body"].items())))
    assert any("member order" in p for p in corpus_inventory_problems(order, fixture_corpus))


def test_a_missing_fixture_record_is_reported_not_fabricated(rebuild_corpus: Rebuild) -> None:
    def change(doc: Any) -> None:
        del doc["correction_registry"][16:]

    corpus = rebuild_corpus(D201, change)
    missing = {p.record for p in corpus.problems if p.detail.startswith("missing fixture record")}
    assert missing == {f"{D201}#/correction_registry/16", f"{D201}#/correction_registry/18"}
    assert corpus.record(f"{D201}#/correction_registry/16").body() is None


def test_a_substituted_location_is_reported(journey_fixture: Any) -> None:
    index = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")
    substituted = dataclasses.replace(CORPUS[index], selector="/records/151")
    corpus = build_corpus(
        journey_fixture, corpus=(*CORPUS[:index], substituted, *CORPUS[index + 1 :])
    )
    assert "body" in corpus_problem_codes(corpus, f"{E201}#/records/151")
    repeated = build_corpus(journey_fixture, corpus=(*CORPUS, CORPUS[0]))
    assert any(p.detail == "record repeated" for p in repeated.problems)


def test_inventory_reports_a_record_the_corpus_lacks(
    journey_fixture: Any, corpus_companion: dict[str, Any]
) -> None:
    selections = corpus_companion["selections"]
    short = build_corpus(journey_fixture, corpus=CORPUS[:-1])
    problems = corpus_inventory_problems(selections, short)
    assert f"missing in corpus {E201}#/records/177" in problems
    assert "corpus records are not exactly the pinned CORPUS" in problems
    copied = build_corpus(journey_fixture, corpus=(*CORPUS[:-1], dataclasses.replace(CORPUS[-1])))
    assert corpus_inventory_problems(selections, copied) == [
        "corpus records are not exactly the pinned CORPUS"
    ]
