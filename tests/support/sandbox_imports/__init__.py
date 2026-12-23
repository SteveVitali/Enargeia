"""Sandbox entry-point modules that import a standard-library module at module level, the way a
parser entry point imports its dependencies before the parse (ADR-149). Each imports a module
the child's allowlist refuses, so the run is refused while the entry point is imported."""
