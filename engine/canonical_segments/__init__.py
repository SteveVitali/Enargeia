"""Sealed canonical segments: accepted records in immutable files with exact indexes (ADR-332 to
ADR-340).

A set holds what one scope accepted in one range of commits, under one retention policy, in six
files: entities, assertions, closures and lineage, an index by exact logical key and one by exact
parent. It is sealed after those commits, as a whole or not at all, and is a second, verified
representation of rows that stay the authority. Modules by responsibility:

* ``layouts``, ``content``, ``files``: the columns and field IDs of each kind; what its rows mean,
  and the digest of that; the Parquet files;
* ``stores``: the port to wherever the bytes are;
* ``accepted``: the records of a range, read whole from the rows;
* ``staging``, ``validation``, ``sealing``: the recorded plan and its files; what is proved of the
  whole; the writer, ``SegmentSets``;
* ``sets``: the sealed sets of a scope, as members of its commits;
* ``lookup``: exact reading at one cut, ``SegmentReader``;
* ``authority``: which store has the bodies of a generation;
* ``current``: what is asked now, and the order of locks.

Library only and Django-free. It has no HTTP operation, no job kind and no grant, and nothing in
production constructs it: no object store is connected. Copies and their dispositions, the
maintenance of files, and the migration that would make segments the authority are other owners'.
"""

from .accepted import Bounds, Cohort, Range, Retention, cohorts
from .authority import ROWS, SEGMENTS, body_authority
from .current import Authority
from .files import SegmentDamaged
from .layouts import CONTENT, FORMAT, INDEXES, KINDS, LAYOUT_DIGEST, LAYOUTS, UNHELD
from .lookup import Closure, SegmentAssertion, SegmentEntity, SegmentReader
from .sealing import Prepared, SegmentSets
from .sets import Segment, SegmentSet
from .staging import Plan, StagedFile
from .stores import LocationTaken, SegmentStore, StoredBytes, Traffic

__all__ = [
    "CONTENT",
    "FORMAT",
    "INDEXES",
    "KINDS",
    "LAYOUTS",
    "LAYOUT_DIGEST",
    "ROWS",
    "SEGMENTS",
    "UNHELD",
    "Authority",
    "Bounds",
    "Closure",
    "Cohort",
    "LocationTaken",
    "Plan",
    "Prepared",
    "Range",
    "Retention",
    "Segment",
    "SegmentAssertion",
    "SegmentDamaged",
    "SegmentEntity",
    "SegmentReader",
    "SegmentSet",
    "SegmentSets",
    "SegmentStore",
    "StagedFile",
    "StoredBytes",
    "Traffic",
    "body_authority",
    "cohorts",
]
