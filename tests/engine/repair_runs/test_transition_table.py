"""Every pair of repair states, against the pinned ``x_repair_transitions`` of D202."""

from __future__ import annotations

import json
import re
from typing import Any

import pytest

from engine.repair_runs import INTERRUPTED, LAYERS, NORMAL, PAIRS, STATES, TERMINAL, refusal
from tests.support.paths import REPO_ROOT


@pytest.fixture(scope="module")
def design() -> Any:
    path = REPO_ROOT / "docs/design/engine-phase2/D202-contracts.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_states_are_the_designs(design: Any) -> None:
    states = design["$defs"]["RepairRun"]["properties"]["state"]["enum"]
    assert set(STATES) == set(states) and len(STATES) == len(states) == 15
    assert set(design["x_repair_transitions"]["terminal"]) == TERMINAL


def test_every_allowed_pair_has_its_source_and_every_other_a_reason(design: Any) -> None:
    table = design["x_repair_transitions"]
    first = table["initial"]
    allowed: dict[tuple[str | None, str], str] = {(first["from"], first["to"]): "initial"}
    allowed |= {(a, b): "normal" for a, b in table["normal"]}
    before = NORMAL[: NORMAL.index("committed")]
    allowed |= {(s, i): "precommit_interrupts" for s in before
                for i in table["precommit_interrupts"]}  # fmt: skip
    allowed |= {(s, i): "postcommit_interrupts" for s in ("committed", "propagating")
                for i in table["postcommit_interrupts"]}  # fmt: skip
    # Our readings, each marked in the table: an interrupted run resumes at the named targets, and
    # one before acceptance may still be cancelled.
    ended = [i for i in INTERRUPTED if i not in table["terminal"]]
    allowed |= {(i, t): "resume_targets" for i in ended
                for t in set(table["resume_targets"].values())}  # fmt: skip
    allowed |= {(i, "cancelled"): "precommit_interrupts" for i in ended}
    seen = 0
    for before_ in (None, *STATES):
        for after in STATES:
            pair = PAIRS.get((before_, after))
            assert (None if pair is None else pair.source) == allowed.get((before_, after))
            if pair is None:
                assert refusal(before_, after) != "repair_state_unknown"
            seen += 1
    assert seen == 16 * 15 and len(PAIRS) == len(allowed)
    assert not [a for (a, _) in PAIRS if a in TERMINAL]
    for (one, after), pair in PAIRS.items():
        if one in INTERRUPTED and after in ("contained", "cancelled"):
            assert pair.reading


def _listed(sql: str, table: str, column: str) -> list[str]:
    """The words that the installed table takes in a column."""
    body = sql.partition(f"CREATE TABLE engine_p2.{table} (")[2].partition("\n);")[0]
    found = re.search(rf"\b{column} text[^\n]*?CHECK\({column} IN \(([^)]*)\)\)", body)
    assert found is not None, (table, column)
    return re.findall(r"'([^']*)'", found[1])


def test_the_authored_tables_take_exactly_the_words_of_the_contract(design: Any) -> None:
    """The SQL is written by hand and the contract is a schema: nothing derives one from the
    other, so a word that either gains or loses alone fails here (REQ-P2-ELE-0005)."""
    path = REPO_ROOT / "engine/database/storage/sql/engine_storage.sql"
    sql, defs = path.read_text(encoding="utf-8"), design["$defs"]
    run, action = defs["RepairRun"]["properties"], defs["RepairObligation"]["properties"]
    assert set(_listed(sql, "repair_run", "state")) == set(run["state"]["enum"]) == set(STATES)
    assert set(_listed(sql, "repair_run", "containment")) == set(run["containment"]["enum"])
    kinds = {k for k in _enum(run["completion_kind"]) if k is not None}
    assert set(_listed(sql, "repair_run", "completion_kind")) == kinds
    assert _listed(sql, "repair_action", "layer") == action["layer"]["enum"] == list(LAYERS)
    assert set(_listed(sql, "repair_action", "state")) == set(action["state"]["enum"])


def _enum(schema: Any) -> list[Any]:
    if "enum" in schema:
        return list(schema["enum"])
    return [word for one in schema.get("anyOf", schema.get("oneOf", [])) for word in _enum(one)]


def test_what_each_kind_of_pair_needs() -> None:
    def needs(before: str, after: str) -> set[str]:
        return set(PAIRS[before, after].needs)

    assert needs("requested", "contained") == {"containment"}
    assert needs("ready", "committed") == {"accepted_group"}
    assert needs("ready", "propagating") == {"receipt", "impact"}
    assert needs("propagating", "completed") == {"containment", "impact", "settled"}
    assert needs("stale", "contained") == {"containment", "new_plan"}
    for (_, after), pair in PAIRS.items():
        assert ("next_action" in pair.needs) == (after in INTERRUPTED)
        assert ("nothing_lost" in pair.needs) == (after == "cancelled")


@pytest.mark.parametrize(
    ("before", "after", "code"),
    [
        ("completed", "contained", "repair_is_over"), ("cancelled", "requested", "repair_is_over"),
        ("committed", "cancelled", "decided_repair_goes_on"),
        ("propagating", "stale", "decided_repair_goes_on"),
        ("failed", "ready", "repair_resumes_at_its_target"),
        ("requested", "planning", "repair_state_skipped"),
        (None, "contained", "repair_starts_requested"), ("ready", "paused", "repair_state_unknown"),
    ],
)  # fmt: skip
def test_a_refused_pair_says_why(before: str | None, after: str, code: str) -> None:
    assert (before, after) not in PAIRS and refusal(before, after) == code
