"""Local Playwright fixture: private process pipes for synthetic Delivery, no mailbox HTTP URL."""

import json
import os
import select
import socket
import sys
import threading
from wsgiref.simple_server import make_server

from django.core.wsgi import get_wsgi_application
from django.template.loader import render_to_string

from engine.admin.admin01a1.__main__ import PrivateRequestHandler
from engine.admin.admin01a1.catalog import catalog
from engine.admin.admin01a1.reader import Evidence, GrantScope, Subject
from engine.admin.admin01a1.runtime import runtime
from engine.foundation.fund03.identity import _public_result_supported


class Control:
    def available(self, tenant_id, now):
        return True


class Provider:
    def __init__(self, ids):
        self.ids = ids
        self.allow_registration = True
        self.show_capabilities = True
        self.expired = False

    def current(self, context, realm, now):
        if (
            context.principal_id != self.ids["principal_id"]
            or context.tenant_id != self.ids["tenant_id"]
        ):
            return None
        return GrantScope(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            realm,
            "workbench_registration",
            frozenset({"arch_c01_4", "e201_semantic_operator_registries_post"}),
            frozenset(
                {
                    "engine.operations.read",
                    catalog().operation("e201_semantic_operator_registries_post").permission,
                }
                if self.allow_registration
                else set()
            ),
            "fixture-epoch",
            now if self.expired else context.expires_at,
            True,
            True,
            True,
        )

    def visible_capabilities(self, scope):
        if not self.show_capabilities:
            return frozenset()
        return frozenset(
            row["id"]
            for row in catalog().manifest()["capabilities"]
            if row["id"] == "ARCH-C01"
            or "e201_semantic_operator_registries_post" in row["operation_ids"]
        )

    def subject(self, scope, operation_id):
        return Subject()

    def evidence(self, scope, cap):
        return Evidence(cap, "O208", catalog().version, True, False, False, True, None, None)


class PeerHandler(PrivateRequestHandler):
    def get_environ(self):
        environ = super().get_environ()
        environ["fixture.peer"] = self.connection
        return environ


class StalledRefusal:
    """Delay only a genuine registration refusal. Observe the peer before fixture cleanup."""

    def __init__(self, app):
        self.app = app
        self.armed = threading.Event()
        self.closed = threading.Event()
        self.pending = threading.Event()
        self.release = threading.Event()

    def __call__(self, environ, start_response):
        if not self.armed.is_set() or environ["PATH_INFO"] != "/workbench/registration":
            return self.app(environ, start_response)
        self.armed.clear()

        def headers(status, fields, exc_info=None):
            assert status.startswith("503 ")
            fields = [(k, v) for k, v in fields if k.lower() != "content-length"]
            write = start_response(status, fields, exc_info)
            write(b" ")
            return write

        response = self.app(environ, headers)
        try:
            peer = environ["fixture.peer"]
            self.pending.set()
            while not self.release.is_set():
                ready, _, _ = select.select([peer], [], [], 0.1)
                if ready:
                    try:
                        closed = not peer.recv(1, socket.MSG_PEEK)
                    except ConnectionResetError:
                        closed = True
                    if closed:
                        self.closed.set()
                        return []
            return list(response)
        finally:
            self.pending.clear()
            response.close()


def main():
    os.environ["DJANGO_SETTINGS_MODULE"] = "engine.admin.admin01a1.settings"
    # Keep the reserved loopback socket across Django setup and app installation.
    with make_server("localhost", 0, None, handler_class=PeerHandler) as http:
        os.environ["ENARGEIA_WORKBENCH_PORT"] = str(http.server_port)
        stall = StalledRefusal(get_wsgi_application())
        http.set_app(stall)
        rt = runtime()
        worker = threading.Thread(target=http.serve_forever, daemon=True)
        worker.start()
        print(json.dumps({"origin": f"http://localhost:{http.server_port}"}), flush=True)
        try:
            for line in sys.stdin:
                req = json.loads(line)
                if req["op"] == "delivery":
                    delivery = next(
                        (
                            d
                            for d in reversed(rt.deliveries)
                            if d.mailbox_ref == req["mailbox"] and d.link.endswith(req["path"])
                        ),
                        None,
                    )
                    reply = {"code": delivery.code if delivery else None}
                elif req["op"] == "render_ack":
                    # Inert representation only. No account, proof or receipt lookup.
                    request_id = req["request_id"]
                    reply = {
                        "supported": _public_result_supported(request_id, 3),
                        "html": render_to_string(
                            "account.html",
                            {"done": True, "request_id": request_id, "generation": 3},
                        ),
                    }
                elif req["op"] == "enable":
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    rt.provider = Provider(ctx.metadata)
                    reply = {"ok": True}
                elif req["op"] == "expire_registration":
                    assert isinstance(rt.provider, Provider)
                    rt.provider.expired = True
                    reply = {"ok": True}
                elif req["op"] == "hide_capabilities":
                    assert isinstance(rt.provider, Provider)
                    rt.provider.show_capabilities = False
                    reply = {"ok": True}
                elif req["op"] == "deny_registration":
                    assert isinstance(rt.provider, Provider)
                    rt.provider.allow_registration = False
                    reply = {"ok": True}
                elif req["op"] == "stall_refusal":
                    rt.provider = None
                    stall.release.clear()
                    stall.closed.clear()
                    stall.armed.set()
                    reply = {"ok": True}
                elif req["op"] == "release_refusal":
                    pending = stall.pending.is_set() and not stall.release.is_set()
                    stall.release.set()
                    reply = {"pending": pending and not stall.closed.is_set()}
                elif req["op"] == "peer_closed":
                    reply = {"closed": stall.closed.is_set()}
                elif req["op"] == "disable":
                    rt.provider = None
                    reply = {"ok": True}
                else:
                    raise ValueError("unknown test request")
                print(json.dumps(reply), flush=True)
        finally:
            stall.release.set()
            http.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
