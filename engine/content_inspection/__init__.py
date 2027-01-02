"""What a reader may be told of accepted content: one commit's whole content, one partition of it,
or the exact bytes of one of its artifacts (ADR-308).

* ``records``: the values, and what the reader asks of the store;
* ``stored``: the accepted rows on PostgreSQL;
* ``reads``: who may be told, and the exact bodies.

**One change is told whole or not at all.** A content document has no member that says that
something was left out, and its counts, keys, digests and sizes speak of every record in it. So
none of it is told unless every record of the change may be told.

It writes nothing, judges no meaning and compares bodies through their owner
(``engine.canonical_content``). Library only and Django-free; the routes are
``engine.workbench.content_inspection``.
"""

from .reads import (
    ABSENT,
    KINDS,
    UNKNOWN,
    UNSTATED,
    AcceptedContent,
    Bytes,
    CommitContent,
    PartitionBody,
    Reading,
)
from .records import (
    ARTIFACTS_MAX,
    ATTACHMENT,
    RECORDS_MAX,
    USES_MAX,
    Attached,
    Change,
    ContentRecords,
    Node,
    Partly,
    Stored,
    Under,
)
from .stored import StoredContent

__all__ = [
    "ABSENT",
    "ARTIFACTS_MAX",
    "ATTACHMENT",
    "KINDS",
    "RECORDS_MAX",
    "UNKNOWN",
    "UNSTATED",
    "USES_MAX",
    "AcceptedContent",
    "Attached",
    "Bytes",
    "Change",
    "CommitContent",
    "ContentRecords",
    "Node",
    "PartitionBody",
    "Partly",
    "Reading",
    "Stored",
    "StoredContent",
    "Under",
]
