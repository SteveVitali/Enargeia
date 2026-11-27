"""The workbench's user-visible copy: page titles, success messages and error messages.

The views select from these tables; the templates hold the page text that does not vary by
result. Problem codes and HTTP statuses are wire identities and are not translated here.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

# The account page titles, by route.
TITLES: Final = MappingProxyType(
    {
        "/signup": "Create your account",
        "/signin": "Sign in",
        "/verify": "Verify your mailbox",
        "/recover": "Set or reset your password",
        "/workbench/reauth": "Confirm your password",
        "/workbench/logout": "Sign out",
    }
)
# The account status message after each operation succeeds.
MESSAGES: Final = MappingProxyType(
    {
        "requestSignup": "If this address can be used, the fixture inbox has the next steps.",
        "verifyMailbox": (
            "Mailbox verified. Request a separate password-setting code, then sign in."
        ),
        "requestRecovery": "If this address can be used, the fixture inbox has the next steps.",
        "completeRecovery": "Password set. Sign in with the password you chose.",
        "createSession": "Signed in.",
        "reauthenticate": "Password confirmed.",
        "endSession": "Signed out.",
    }
)
# The account error summary for each public error code.
ERRORS: Final = MappingProxyType(
    {
        "invalid_request": "Check the form fields and try again.",
        "authentication_failed": (
            "We could not sign you in. Check your details or use account recovery."
        ),
        "proof_required": "This request cannot be completed. Request a new code or sign in.",
        "expired": "This link cannot be used. Request a new link or sign in.",
        "already_processed": "This request was already processed. Check your account status.",
        "stale_generation": "Your account changed. Sign in again.",
        "rate_limited": "Too many attempts. Wait before trying again.",
        "current_authority_unavailable": "Current authority is unavailable. Try again later.",
    }
)
# The public error code for a refusal whose own code has no message, by HTTP status.
SAFE_ERRORS: Final = MappingProxyType(
    {
        400: "invalid_request",
        401: "authentication_failed",
        403: "proof_required",
        409: "already_processed",
        410: "expired",
        429: "rate_limited",
        503: "current_authority_unavailable",
    }
)
# The error summary for an escaped password entry that does not decode.
PASSWORD_ENTRY_ERROR: Final = "Check the quoted password and its escapes, then enter it again."
# The detail of every registration-read problem response.
READ_UNAVAILABLE: Final = "The requested workbench read is unavailable."
# The plain-text body when the frontend bundle has not been built.
ASSETS_NOT_BUILT: Final = "Workbench assets have not been built."
