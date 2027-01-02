"""The installation's own triggers and rules on the kernel tables (ADR-200 §4): the phase guard's
``KERNEL_TRIGGERS`` is exactly what the packaged SQL creates on a ``KERNEL_TABLES`` table, and no
packaged statement adds a rule to one or disables one of its triggers. A baseline with anything
else is ``phase_integrity_unavailable`` (tests/engine/canonical_commits/
test_subtype_phase_integrity_pg.py::test_a_hook_the_installation_does_not_declare_cannot_be_guarded)."""

from __future__ import annotations

import re

from engine.canonical_commits import phase_guard
from engine.database.sql_script import split_statements, strip_leading_comments
from tests.support.paths import REPO_ROOT

PACKAGED_SQL = (
    "engine/database/core_contract/sql/core_base.sql",
    "engine/database/core_contract/sql/core_tail.sql",
    "engine/database/storage/sql/platform_overlay.sql",
    "engine/database/storage/sql/engine_storage.sql",
)
TRIGGER_HEAD = r"CREATE\s+(?:CONSTRAINT\s+)?TRIGGER\s"
TRIGGER = re.compile(
    TRIGGER_HEAD
    + r"+(\w+)\s.*?\sON\s+(\w+\.\w+)\s.*?EXECUTE\s+(?:FUNCTION|PROCEDURE)\s+(\w+\.\w+)\(",
    re.DOTALL,
)
RULE_HEAD = r"CREATE\s+(?:OR\s+REPLACE\s+)?RULE\s"
RULE = re.compile(RULE_HEAD + r"+(\w+)\s+AS\s+ON\s+\w+\s+TO\s+(\w+\.\w+)")


def heads() -> list[str]:
    found: list[str] = []
    for path in PACKAGED_SQL:
        script = (REPO_ROOT / path).read_text(encoding="utf-8")
        found.extend(strip_leading_comments(s.text) for s in split_statements(script))
    return found


def test_the_guards_kernel_triggers_are_the_packaged_ones() -> None:
    statements = heads()
    triggers = [head for head in statements if re.match(TRIGGER_HEAD, head)]
    parsed = [TRIGGER.match(head) for head in triggers]
    assert triggers and all(match is not None for match in parsed)  # every trigger is read
    on_kernel = {
        (match.group(2), match.group(1), match.group(3))
        for match in parsed
        if match is not None and match.group(2) in phase_guard.KERNEL_TABLES
    }
    assert on_kernel == phase_guard.KERNEL_TRIGGERS
    enabled = {
        ("trigger", table, name, function, "O")
        for table, name, function in phase_guard.KERNEL_TRIGGERS
    }
    assert enabled == phase_guard.INSTALLED_HOOKS


def test_no_packaged_statement_adds_a_rule_or_disables_a_kernel_trigger() -> None:
    statements = heads()
    rules = [RULE.match(head) for head in statements if re.match(RULE_HEAD, head)]
    assert all(match is not None for match in rules)
    assert not [m for m in rules if m is not None and m.group(2) in phase_guard.KERNEL_TABLES]
    altered = [
        head
        for head in statements
        if re.search(r"\b(?:DISABLE|ENABLE)\s+(?:ALWAYS\s+|REPLICA\s+)?TRIGGER\b", head)
        or re.match(r"DROP\s+TRIGGER\s", head)
    ]
    assert not [h for h in altered if any(table in h for table in phase_guard.KERNEL_TABLES)]
