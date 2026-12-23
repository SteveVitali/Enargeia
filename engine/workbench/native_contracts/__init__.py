"""The C201-UI03 native schema, stream contract, connector profile and capability probe
operations over ``engine.native_contracts``.

* ``projection``: the E201 ``ResourceState`` of a stream contract (with each claimed capability's
  qualification now), native schema, connector profile or probe plan, ``HistoryEntry`` values and
  the ``AuthoredDocument`` of a draft;
* ``owner``: ``NativeContractsOwner`` (handlers installed on the shared command registry, the
  draft kinds' immutable reads, the reads, the transport head) and ``read_native_contracts``, the
  shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.native_contracts``. The shipped runtime
connects no owner, so every UI03 route refuses with a typed 503 (ADR-150).
"""

from .owner import (
    COMMANDS,
    NATIVE_CONTRACTS_PURPOSE,
    READS,
    NativeContractsOwner,
    decode_connector,
    decode_probe,
    read_native_contracts,
)

__all__ = [
    "COMMANDS",
    "NATIVE_CONTRACTS_PURPOSE",
    "READS",
    "NativeContractsOwner",
    "decode_connector",
    "decode_probe",
    "read_native_contracts",
]
