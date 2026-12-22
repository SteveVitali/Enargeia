"""The sole shared semantic review-decision handler (``sem_review_decisions_create``) over
``engine.review_decisions``.

``ReviewDecisionsOwner`` installs the one handler on the shared command registry; later domains
register their exact reviewable kinds with ``with_target``. Django-free: the view adapter is
``engine.workbench.views.review_decisions``. The shipped runtime connects no owner, so the route
refuses with a typed 503 (ADR-138).
"""

from .owner import COMMAND, REVIEW_PURPOSE, ReviewDecisionsOwner, grant_authority

__all__ = ["COMMAND", "REVIEW_PURPOSE", "ReviewDecisionsOwner", "grant_authority"]
