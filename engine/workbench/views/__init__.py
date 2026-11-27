"""The workbench views: one fixed callable per route (``route_view``), the account pages, the
shell pages and registration read, and the built frontend bundle."""

from .dispatch import route_view

__all__ = ["route_view"]
