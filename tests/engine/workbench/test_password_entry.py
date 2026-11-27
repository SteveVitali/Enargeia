"""The fixed POST adapters pass the holder's actual characters through to the identity authority."""

import pytest

from tests.engine.workbench.support import MAILBOX, form, post


@pytest.mark.parametrize("separator", ["\r", "\n", "\r\n", "\u2028", "🔑", " "])
def test_exact_holder_password_on_the_four_forms(workbench_mount, workbench_client, separator):
    chosen = "fixture value" + separator + "for holder"
    signup = {**form(workbench_client, "/signup"), "email": MAILBOX, "password": chosen}
    assert post(workbench_client, "/signup", signup).status_code == 202
    code = workbench_mount.deliveries[-1].code
    assert (
        post(
            workbench_client, "/verify", {**form(workbench_client, "/verify"), "token": code}
        ).status_code
        == 200
    )
    assert (
        post(
            workbench_client, "/recover", {**form(workbench_client, "/recover"), "email": MAILBOX}
        ).status_code
        == 202
    )
    code = workbench_mount.deliveries[-1].code
    fields = {**form(workbench_client, "/recover", 1), "new_password": chosen, "token": code}
    assert post(workbench_client, "/recover", fields).status_code == 200
    signin = {**form(workbench_client, "/signin"), "email": MAILBOX, "password": chosen}
    if separator in ("\r", "\n", "\r\n"):
        for replacement in ("", " "):
            assert (
                post(
                    workbench_client,
                    "/signin",
                    {**signin, "password": chosen.replace(separator, replacement)},
                ).status_code
                == 401
            )
    assert post(workbench_client, "/signin", signin).status_code == 200
    fields = {**form(workbench_client, "/workbench/reauth"), "password": chosen}
    assert post(workbench_client, "/workbench/reauth", fields).status_code == 200
