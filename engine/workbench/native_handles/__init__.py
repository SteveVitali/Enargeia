"""The ARCH-C09 native handle read owner over ``engine.native_handles``.

* ``owner``: ``NativeHandleStore`` (one fresh read-only snapshot connection per read),
  ``NativeHandlesOwner`` (``e201_native_handle_read``) and ``read_native_handle``, the shared read
  path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.native_handles``. The shipped runtime
connects no owner, so the route refuses with a typed 503 (ADR-167).
"""

from .owner import (
    NATIVE_HANDLES_PURPOSE,
    READS,
    NativeHandlesOwner,
    NativeHandleStore,
    read_native_handle,
)

__all__ = [
    "NATIVE_HANDLES_PURPOSE",
    "READS",
    "NativeHandleStore",
    "NativeHandlesOwner",
    "read_native_handle",
]
