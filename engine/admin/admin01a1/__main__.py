"""Launch the isolated, single-process development server on loopback only."""

import os
from wsgiref.simple_server import WSGIRequestHandler, make_server

from django.core.wsgi import get_wsgi_application


class PrivateRequestHandler(WSGIRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        # Request targets can contain user-entered secrets even when no route accepts them.
        pass


def main() -> None:
    os.environ["DJANGO_SETTINGS_MODULE"] = "engine.admin.admin01a1.settings"
    port = int(os.environ.get("ENARGEIA_WORKBENCH_PORT", "8000"))
    with make_server(
        "localhost", port, get_wsgi_application(), handler_class=PrivateRequestHandler
    ) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
