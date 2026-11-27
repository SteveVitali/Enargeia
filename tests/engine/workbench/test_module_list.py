"""The workbench module list has one owner: the server's ``routes.MODULES``.

Every signed-in shell page serves it, in order, as the JSON element the client reads
(``#workbench-modules``), and the frontend source declares no copy of a module key or label
(finding APP-18).
"""

from __future__ import annotations

import json
import re

from engine.checkout import repository_root
from engine.workbench import routes
from tests.engine.workbench.support import MAILBOX, PASSWORD, T0, form, post

MODULES_ELEMENT = re.compile(
    rb'<script id="workbench-modules" type="application/json">(.*?)</script>', re.S
)


def test_every_shell_page_serves_the_module_list_in_order(workbench_mount, workbench_client):
    """Each module page and the overview carry exactly the server's (key, label) pairs."""
    workbench_mount.identity.verify_mailbox(
        workbench_mount.identity.begin_signup(MAILBOX, T0, "local").code, PASSWORD, "restricted", T0
    )
    signin = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": PASSWORD}
    assert post(workbench_client, "/signin", signin).status_code == 200
    for path in ["/workbench", *(f"/workbench/{key}" for key in routes.MODULES)]:
        page = workbench_client.get(path)
        assert page.status_code == 200
        (served,) = MODULES_ELEMENT.findall(page.content)
        assert json.loads(served) == [[key, label] for key, label in routes.MODULES.items()]


def test_the_frontend_declares_no_module_list_of_its_own():
    """No frontend source file spells a module label or a module route literal."""
    sources = sorted((repository_root() / "frontend" / "src").rglob("*.ts*"))
    assert sources
    copies = {
        str(path.relative_to(repository_root())): needle
        for path in sources
        for needle in [*routes.MODULES.values(), *(f"/workbench/{k}" for k in routes.MODULES)]
        if needle in path.read_text(encoding="utf-8")
    }
    assert copies == {}
