"""Launch the isolated, single-process development server on loopback only."""

import os
from wsgiref.simple_server import WSGIRequestHandler, make_server

from django.conf import settings
from django.core.wsgi import get_wsgi_application

# The workbench's Django settings module (a public dotted name, conventions rule 12).
SETTINGS_MODULE = "engine.workbench.settings"


class PrivateRequestHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        # Request targets can contain user-entered secrets even when no route accepts them.
        pass


def main() -> None:
    os.environ["DJANGO_SETTINGS_MODULE"] = SETTINGS_MODULE
    application = get_wsgi_application()
    with make_server(
        "localhost",
        settings.ENARGEIA_WORKBENCH_PORT,
        application,
        handler_class=PrivateRequestHandler,
    ) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
