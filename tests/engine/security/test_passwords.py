"""Password policy over Django's maintained hashers: bounds, common passwords, hash upgrade."""

from __future__ import annotations

import pytest

from engine.security import passwords


def test_production_password_hasher_and_policy() -> None:
    from django.test import override_settings

    with override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.PBKDF2PasswordHasher"]):
        encoded = passwords.hash_password("a sufficiently long passphrase")
        assert encoded.startswith("pbkdf2_sha256$")
        assert passwords.verify_password("a sufficiently long passphrase", encoded)
        assert not passwords.verify_password("a different long passphrase", encoded)
    upgraded: list[str] = []
    with override_settings(PASSWORD_HASHERS=[
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ]):  # fmt: skip
        from django.contrib.auth.hashers import make_password

        md5 = make_password("a sufficiently long passphrase", hasher="md5")
        assert passwords.verify_password("a sufficiently long passphrase", md5, upgraded.append)
    assert upgraded and upgraded[0].startswith("pbkdf2_sha256$")
    for bad, code in (
        ("x" * 14, "password_too_short"),
        ("x" * 129, "password_too_long"),
        (None, "password_invalid"),
        ("polniypizdec0211", "password_too_common"),
    ):
        with pytest.raises(passwords.PasswordPolicyError, match=code):
            passwords.validate_password(bad)
    assert passwords.validate_password("p" * 64) and passwords.validate_password("p" * 128)
    assert not passwords.verify_password("y" * 10_000, None)  # bounded before hashing
