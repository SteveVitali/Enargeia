"""Local Playwright fixture: private process pipes for synthetic Delivery, no mailbox HTTP URL."""

import json
import os
import sys
import threading
from wsgiref.simple_server import make_server

from django.core.wsgi import get_wsgi_application

from engine.admin.admin01a1.__main__ import PrivateRequestHandler
from engine.admin.admin01a1.catalog import catalog
from engine.admin.admin01a1.reader import Evidence, GrantScope, Subject
from engine.admin.admin01a1.runtime import runtime


class Control:
    def available(self, tenant_id, now):
        return True


class Provider:
    def __init__(self, ids):
        self.ids = ids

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
            ),
            "fixture-epoch",
            context.expires_at,
            True,
            True,
            True,
        )

    def visible_capabilities(self, scope):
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


def main():
    os.environ["DJANGO_SETTINGS_MODULE"] = "engine.admin.admin01a1.settings"
    # Keep the reserved loopback socket across Django setup and app installation.
    with make_server("localhost", 0, None, handler_class=PrivateRequestHandler) as http:
        os.environ["ENARGEIA_WORKBENCH_PORT"] = str(http.server_port)
        http.set_app(get_wsgi_application())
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
                elif req["op"] == "enable":
                    ctx = rt.identity.login(req["mailbox"], req["password"], rt.now(), "fixture")
                    rt.identity.logout(ctx.secret, rt.now())
                    rt.identity.control = Control()
                    rt.provider = Provider(ctx.metadata)
                    reply = {"ok": True}
                elif req["op"] == "disable":
                    rt.provider = None
                    reply = {"ok": True}
                else:
                    raise ValueError("unknown test request")
                print(json.dumps(reply), flush=True)
        finally:
            http.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
