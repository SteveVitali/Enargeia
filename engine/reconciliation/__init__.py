"""Predicate reconciliation and dependency-aware support (RES01C; 09 §4.3; ADR-288 to ADR-290):
what the accepted assertions about one question say together, and what else supports them.

* ``judgement``: the pure function that judges them, over ``values`` (what compares),
  ``dependence`` (what shares an origin) and ``policy`` (what a scoped authority says);
* ``attachments``, ``attachment_rows``: later evidence attached to an accepted assertion, accepted
  through the one semantic acceptance act;
* ``reads``, ``stored_questions``: the questions a reader may be told of, judged twice.

Django-free and checkout-only: no route, worker, grant or shipped construction. Nothing here
chooses a winner, makes an identity or changes an accepted assertion. A judgement is about accepted
claims, never a verified fact.
"""

from .attachment_rows import Attached, SupportRows, Unread, support_at
from .attachments import CATEGORY, Restatements, SupportHandler, SupportReferences
from .dependence import Assignment, DependenceOwner, Node
from .judgement import REASONS, Beside, judge
from .policy import AUTHORITATIVE, PRESERVE, PolicyOwner, ScopedAuthority
from .reads import READ_MAX, AcceptedQuestions, Event, Found, Listing, Reading, Reconciled, Support
from .records import (
    ATTACHMENT,
    Alternative,
    Cut,
    Judgement,
    PredicateFacts,
    Question,
    Statement,
)
from .stored_questions import QuestionRecords, Row, StoredQuestions

__all__ = [
    "ATTACHMENT",
    "AUTHORITATIVE",
    "CATEGORY",
    "PRESERVE",
    "READ_MAX",
    "REASONS",
    "AcceptedQuestions",
    "Alternative",
    "Assignment",
    "Attached",
    "Beside",
    "Cut",
    "DependenceOwner",
    "Event",
    "Found",
    "Judgement",
    "Listing",
    "Node",
    "PolicyOwner",
    "PredicateFacts",
    "Question",
    "QuestionRecords",
    "Reading",
    "Reconciled",
    "Restatements",
    "Row",
    "ScopedAuthority",
    "Statement",
    "StoredQuestions",
    "Support",
    "SupportHandler",
    "SupportReferences",
    "SupportRows",
    "Unread",
    "judge",
    "support_at",
]
