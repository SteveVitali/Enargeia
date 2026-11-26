"""Statement splitting: every construct that can hide a ``;`` from the top level."""

from __future__ import annotations

import pytest

from engine.database.sql_script import SqlSplitError, split_statements, strip_leading_comments


def texts(script: str) -> list[str]:
    return [s.text for s in split_statements(script)]


def test_plain_statements_keep_exact_text_and_lines() -> None:
    script = "CREATE SCHEMA a;\n\n  CREATE TABLE a.t (x int);\n"
    first, second = split_statements(script)
    assert first.text == "CREATE SCHEMA a;"
    assert second.text == "CREATE TABLE a.t (x int);"
    assert (first.ordinal, first.start_line, first.end_line) == (1, 1, 1)
    assert (second.ordinal, second.start_line, second.end_line) == (2, 3, 3)
    assert script[second.start_offset : second.end_offset] == second.text


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("SELECT 'a;b';", ["SELECT 'a;b';"]),
        ("SELECT 'it''s; fine';", ["SELECT 'it''s; fine';"]),
        ('SELECT 1 AS "x;y";', ['SELECT 1 AS "x;y";']),
        ("-- note; here\nSELECT 1;", ["-- note; here\nSELECT 1;"]),
        ("SELECT /* a; /* nested; */ b; */ 1;", ["SELECT /* a; /* nested; */ b; */ 1;"]),
        ("CREATE FUNCTION f() AS $$ BEGIN; END $$;", ["CREATE FUNCTION f() AS $$ BEGIN; END $$;"]),
        ("SELECT $q$ a; $$ b; $q$;", ["SELECT $q$ a; $$ b; $q$;"]),
        ("SELECT a$1 FROM t; SELECT 2;", ["SELECT a$1 FROM t;", "SELECT 2;"]),
    ],
)
def test_hidden_semicolons_do_not_split(script: str, expected: list[str]) -> None:
    assert texts(script) == expected


def test_first_line_offsets_fragment_numbering() -> None:
    (statement,) = split_statements("\nSELECT 1;\n", first_line=1214)
    assert (statement.start_line, statement.end_line) == (1215, 1215)


def test_trailing_comments_and_blank_lines_are_allowed() -> None:
    assert texts("SELECT 1;\n-- done\n/* end */\n\n") == ["SELECT 1;"]


@pytest.mark.parametrize(
    "script",
    [
        "SELECT 1",  # no terminator
        "SELECT 1; SELECT 2",  # trailing partial statement
        "SELECT 'open;",
        'SELECT "open;',
        "SELECT /* open; ",
        "CREATE FUNCTION f() AS $$ open; ",
        "SELECT 1;;",  # empty statement
    ],
)
def test_incomplete_scripts_raise(script: str) -> None:
    with pytest.raises(SqlSplitError):
        split_statements(script)


@pytest.mark.parametrize(
    ("text", "head"),
    [
        pytest.param("  CREATE TABLE a.t;", "CREATE TABLE a.t;", id="whitespace"),
        pytest.param("-- one\n-- two\nCREATE TABLE a.t;", "CREATE TABLE a.t;", id="line"),
        pytest.param("/* c */ CREATE TABLE a.t;", "CREATE TABLE a.t;", id="block"),
        pytest.param(
            "/* outer /* inner */ still */\nCREATE TABLE a.t;", "CREATE TABLE a.t;", id="nested"
        ),
        pytest.param("-- c\n/* d */\n  CREATE x; -- e", "CREATE x; -- e", id="mixed-keeps-rest"),
        pytest.param("/* never closed CREATE TABLE a.t;", "", id="unterminated"),
        pytest.param("-- only a comment", "", id="comment-only"),
    ],
)
def test_leading_comments_are_skipped_with_nesting(text: str, head: str) -> None:
    """The one nesting-aware comment skip: PostgreSQL block comments nest, so a statement head
    after ``/* a /* b */ c */`` is still found (the splitter uses the same skip)."""
    assert strip_leading_comments(text) == head
