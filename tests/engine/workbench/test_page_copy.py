"""User-visible copy describes the capability in domain words, never a build ticket.

The shell page says what is missing when no current-control service is connected, and no
rendered page carries a ticket identifier (conventions rule 31; finding APP-19).
"""

from __future__ import annotations

import re

import pytest
from django.template.loader import render_to_string

CONTROL_MISSING = "Current control is unavailable: the current-control service is not connected."
# A build-plan ticket identifier: a manifest ticket prefix directly followed by its number.
TICKET_ID = re.compile(
    r"(?<![A-Za-z0-9])(?:ADMIN|AMEND|CODEORG|DATA|DISC|FUND|OPS|PROOF|REPAIR|SEC|SEM)\d",
    re.IGNORECASE,
)


def shell(**values: object) -> str:
    context = {"title": "Engineering workbench", "modules": {"catalog": "Catalog"}, **values}
    return render_to_string("workbench.html", context)


def test_the_shell_names_the_missing_current_control_service(mount):
    """Without a connected current-control service the shell says so in domain words."""
    page = shell(control_missing=True)
    assert CONTROL_MISSING in page
    assert TICKET_ID.search(page) is None
    connected = shell(control_missing=False)
    assert CONTROL_MISSING not in connected
    assert "Check current access through the workbench reader." in connected


@pytest.mark.parametrize("path", ["/signup", "/signin", "/verify", "/recover"])
def test_no_account_page_carries_a_ticket_identifier(mount, client, path):
    """Each public account page, as served, is free of build-plan ticket identifiers."""
    response = client.get(path)
    assert response.status_code == 200
    assert TICKET_ID.search(response.content.decode()) is None


def test_the_ticket_pattern_finds_the_former_copy():
    """Removal-sensitive control: the pattern matches the copy this page used to show."""
    assert TICKET_ID.search("Current control is unavailable until OPS01.")
    assert TICKET_ID.search("Common inspection panels are unavailable until ADMIN01A2.")
