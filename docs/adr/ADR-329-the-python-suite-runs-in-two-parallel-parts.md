# ADR-329: The Python suite runs in two parallel parts (amends ADR-322)

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B (162), coordinator change on operator decision B81
- **Requirement ids:** none
- **Amends:** ADR-322 (three parts; `python` is one of them). It stays as written.

## Context

The first run in three parts (53225334417) took 74 minutes in its `python` part, of a limit of 90. The
next one, over the same Python code (53233746657), took 40. So the runner alone nearly doubles the time,
and every ticket adds tests. The operator was asked and chose a split of the Python tests in two.

## Decision

1. The part `python` becomes `python-1` (`make test-python-1`) and `python-2` (`make test-python-2`),
   each with the limit of 90 minutes. `browser`, `records` and `check` stay as they are.
2. `python-1` runs the directories that the Makefile lists in `PYTHON_PART_1`: `tests/engine/` with
   `workbench`, `synthetic`, `current_control`, `canonical_commits` and `use_policy`. By the time stamps
   in the two logs they took 1,142 of 2,314 seconds and 2,184 of 4,305.
3. `python-2` runs `pytest` with the same list as `--ignore`. It is the rest by construction: a new test
   directory needs no entry anywhere, and no test is in neither part or in both.
4. `make test` and `make test-python` run both parts. `tests/harness/test_harness_config.py` fails if the
   list names something that is no directory, or if the second part ignores anything but that list.

## Consequences

- A run is expected to take about half as long: 20 to 40 minutes for each Python part, with its setup.
- Setup runs once more, so a run uses a few more runner minutes in all.
- Two sessions instead of one: a test that relied on another directory's tests having run before it
  would now show.

## Alternatives considered

- Database tests and the others, by the marker `pg`: also complete, but less even. The files named
  `_pg` took 826 of 2,314 seconds.
- A plugin that shards by recorded durations: a new dependency and a file of durations to keep.

## Revisit trigger

Either Python part takes more than 60 minutes on a pull request head, or one takes twice as long as the other.
