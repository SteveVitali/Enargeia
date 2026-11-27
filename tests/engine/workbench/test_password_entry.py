"""The fixed POST adapters pass the holder's actual characters through to FUND03."""

import pytest

from .test_mount import MAILBOX, form, post


@pytest.mark.parametrize("separator", ["\r", "\n", "\r\n", "\u2028", "🔑", " "])
def test_exact_holder_password_on_the_four_forms(mount, client, separator):
    chosen = "fixture value" + separator + "for holder"
    signup = {**form(client, "/signup"), "email": MAILBOX, "password": chosen}
    assert post(client, "/signup", signup).status_code == 202
    code = mount.deliveries[-1].code
    assert post(client, "/verify", {**form(client, "/verify"), "token": code}).status_code == 200
    assert (
        post(client, "/recover", {**form(client, "/recover"), "email": MAILBOX}).status_code == 202
    )
    code = mount.deliveries[-1].code
    fields = {**form(client, "/recover", 1), "new_password": chosen, "token": code}
    assert post(client, "/recover", fields).status_code == 200
    signin = {**form(client, "/signin"), "email": MAILBOX, "password": chosen}
    if separator in ("\r", "\n", "\r\n"):
        for replacement in ("", " "):
            assert (
                post(
                    client,
                    "/signin",
                    {**signin, "password": chosen.replace(separator, replacement)},
                ).status_code
                == 401
            )
    assert post(client, "/signin", signin).status_code == 200
    fields = {**form(client, "/workbench/reauth"), "password": chosen}
    assert post(client, "/workbench/reauth", fields).status_code == 200
