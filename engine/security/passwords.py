"""Password policy over Django's maintained hashers and validators (G3 section 4).

Length is bounded before any expensive work: password-only login needs at least 15 characters,
at most 128 are accepted (at least 64 must be), paste/password managers are allowed, commonly
compromised passwords are rejected by Django's bundled local list (no outside service), and
there is no composition or periodic-reset rule. Hashing and automatic hash upgrades are
Django's (``make_password``/``check_password``); the work factor is the configured hasher's
and is fixed by an actual benchmark at deployment, not here. Requires configured Django settings.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import CommonPasswordValidator
from django.core.exceptions import ValidationError

MIN_LENGTH: Final = 15
MAX_LENGTH: Final = 128


class PasswordPolicyError(ValueError):
    """The candidate password violates the policy (safe, non-secret reason code)."""


def validate_password(candidate: object) -> str:
    if not isinstance(candidate, str):
        raise PasswordPolicyError("password_invalid")
    if len(candidate) > MAX_LENGTH:
        raise PasswordPolicyError("password_too_long")
    if len(candidate) < MIN_LENGTH:
        raise PasswordPolicyError("password_too_short")
    try:
        CommonPasswordValidator().validate(candidate)
    except ValidationError:
        raise PasswordPolicyError("password_too_common") from None
    return candidate


def hash_password(candidate: str) -> str:
    return str(make_password(validate_password(candidate)))


def verify_password(
    candidate: object, encoded: str | None, upgrade: Callable[[str], None] | None = None
) -> bool:
    """Constant-path check: an over-long or missing value still costs one bounded hash.

    ``encoded=None`` (unknown account) runs Django's dummy hasher path so response timing does
    not reveal account existence. ``upgrade`` receives the re-hashed value when the configured
    hasher changed (Django's automatic upgrade).
    """
    if not isinstance(candidate, str) or len(candidate) > MAX_LENGTH:
        make_password("bounded timing equalizer")
        return False
    if encoded is None:
        make_password(candidate)  # same hash work as a real check; no account disclosed
        return False

    def setter(raw: str) -> None:
        if upgrade is not None:
            upgrade(str(make_password(raw)))

    return bool(check_password(candidate, encoded, setter=setter))


__all__ = [
    "MAX_LENGTH",
    "MIN_LENGTH",
    "PasswordPolicyError",
    "hash_password",
    "validate_password",
    "verify_password",
]
