"""The engineering workbench: a single-process Django application over the engine.

Its framework entry points are dotted names (architecture.md): ``python -m engine.workbench``
(the loopback development server), ``engine.workbench.settings`` (``DJANGO_SETTINGS_MODULE``) and
``engine.workbench.urls`` (``ROOT_URLCONF``). The modules:

* ``routes``: the fixed HTML-form and JSON route table, bound into the security route table;
* ``urls`` and ``views``: the URL table and one fixed view per route (``views.dispatch``), the
  account pages (``views.accounts``), the shell pages and registration read (``views.shell``)
  and the built frontend bundle (``views.assets``);
* ``account_forms`` and ``account_operations``: the closed account form adapters and the seven
  pinned account wire operations they adapt;
* ``capability_catalog``: the versioned, read-only E201 capability catalog;
* ``registration``: the current disclosure of designed capability metadata;
* ``commands``, ``operations``, ``ontology_registry`` and ``inventory``: the shared HTTP command
  protocol and the owners mounted on it (recovery and barriers, the ONT-REG module registry, the
  ARCH-C01 capability and component inventory), over ``resources``, their shared read shapes;
* ``runtime``, ``terms``, ``messages``, ``documents``: the process-local authorities, the fixture
  account terms, the user-visible copy and the pinned-document reader.

The public API below is Django-free: importing this package loads no Django. The catalog and the
account documents are checkout-only (they read ``docs/`` through ``engine.checkout``), and so are
the served bundle files (``frontend/dist``). Production code never imports ``engine.synthetic``.
"""

from .capability_catalog import Catalog, catalog
from .registration import (
    DiscoveryProvider,
    Evidence,
    GrantScope,
    ReadFailure,
    RegistrationRead,
    Subject,
    read_registration,
)

__all__ = [
    "Catalog",
    "DiscoveryProvider",
    "Evidence",
    "GrantScope",
    "ReadFailure",
    "RegistrationRead",
    "Subject",
    "catalog",
    "read_registration",
]
