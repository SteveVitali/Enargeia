"""The workbench URL table: each bound route mounted once at its own fixed view."""

from django.urls import path

from .routes import BINDINGS
from .views import route_view

urlpatterns = [
    path(route[1:], route_view(route)) for route in dict.fromkeys(route for route, _ in BINDINGS)
]
