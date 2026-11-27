"""Importable test support: shared code that tests and fixtures use but pytest never collects.

``paths`` locates the repository and its pinned packet and design documents, ``postgres`` holds
the PostgreSQL harness types and builders, ``database`` the test-only core-contract base applier,
``django`` the single test Django configuration, ``codec_guard`` the codec sole-owner scan and
``workbench_server`` the browser suite's workbench server (run as a module).
Conftest files declare fixtures and hooks only; test modules import this package, never another
test module or a conftest (conventions rule 23).
"""
