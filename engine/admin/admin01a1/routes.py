"""Static HTML form/GET bindings are distinct from the additive JSON wire operations."""

from dataclasses import dataclass

from engine.foundation.fund03.browser import RequestClass, Route, RouteTable

MODULES = {
    "catalog": "Catalog & acquisition",
    "meaning": "Meaning & models",
    "knowledge": "Knowledge explorer & resolution",
    "evaluation": "Evaluation & autonomy",
    "operations": "Operations & recovery",
    "access": "Access & obligations",
}
ACCOUNT = {
    "/signup": ("requestSignup",),
    "/verify": ("verifyMailbox",),
    "/signin": ("createSession",),
    "/recover": ("requestRecovery", "completeRecovery"),
    "/workbench/reauth": ("reauthenticate",),
    "/workbench/logout": ("endSession",),
}


@dataclass(frozen=True, slots=True)
class Binding:
    route: Route
    operations: tuple[str, ...] = ()


def _bindings() -> dict[tuple[str, str], Binding]:
    result = {}

    def add(
        path: str,
        method: str,
        kind: RequestClass,
        operations: tuple[str, ...] = (),
        preauth: bool = False,
    ) -> None:
        result[path, method] = Binding(
            Route(path, method, kind, preauthentication=preauth), operations
        )

    for path, operations in ACCOUNT.items():
        public = not path.startswith("/workbench/")
        add(path, "GET", RequestClass.HTML_GET, preauth=public)
        add(path, "POST", RequestClass.FORM_POST, operations, public)
    for path in (
        "/workbench",
        *(f"/workbench/{key}" for key in MODULES),
        "/workbench/assets/account.js",
        "/workbench/assets/workbench.js",
        "/workbench/assets/workbench.css",
    ):
        add(path, "GET", RequestClass.HTML_GET)
    # Normal bootstrap only. FUND05 mounts the operational endpoint when it lands.
    add("/workbench/registration", "GET", RequestClass.SAFE_JSON, ("arch_c01_4",))
    return result


BINDINGS = _bindings()
TABLE = RouteTable(b.route for b in BINDINGS.values())
