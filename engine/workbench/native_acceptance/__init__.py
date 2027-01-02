"""The C201-UI13 coverage and native acceptance operations over ``engine.native_acceptance``.

* ``projection``: the E201 ``ResourceState`` of a coverage assessment, an acceptance decision, a
  native batch and a rebaseline proposal, their history and the authored document;
* ``owner``: ``NativeAcceptanceOwner`` (the proposal and rebaseline handlers installed on the
  shared command registry, the ``RebaselineDraft`` kind's read, the seven reads) and
  ``read_native_acceptance``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.native_acceptance``. The shipped
runtime connects no owner, so every UI13 route refuses with a typed 503 (ADR-170).
"""

from .owner import (
    COMMANDS,
    NATIVE_ACCEPTANCE_PURPOSE,
    READS,
    AcceptanceJobs,
    NativeAcceptanceOwner,
    decode_rebaseline,
    decode_request,
    read_native_acceptance,
)

__all__ = [
    "COMMANDS",
    "NATIVE_ACCEPTANCE_PURPOSE",
    "READS",
    "AcceptanceJobs",
    "NativeAcceptanceOwner",
    "decode_rebaseline",
    "decode_request",
    "read_native_acceptance",
]
