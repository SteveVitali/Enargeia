"""The synthetic-fixture realm: pinned design fixtures and the static checks over them.

Its subpackages are imported by name, never through this root (which imports none of them):

* ``review_journey``: the populated C202 review journey (``load_journey``), its exact records by
  complete typed identity and its static integrity checks;
* ``contract_cases``: the C202 example cases checked against their registered schemas
  (``check_contract_cases``);
* ``corpus``: the shared fixture corpus (``build_corpus``), its reference resolution and the
  generation inputs prepared from it (``prepare_generation_inputs``);
* ``execution_journey``: the pinned D203 execution journey, as its fixture factories share it;
* ``native_starting_state`` and ``semantic_artifacts``: the journey's native members and its
  semantic bodies, each selected exactly and checked (``build_native_starting_state``,
  ``build_semantic_artifacts``).

Everything here is synthetic test state: it establishes static fixture integrity and structural
conformance only, never runtime eligibility, source use, human truth or production activation.
Fixtures load only in ``REALM``. Production packages may not import this package; the one planned
exception is the fixed generation-input adapter, which may take exactly five names from the
fixture corpus (ADR-070 §1, ADR-071 §1). A checkout-only capability: the fixtures are read from
the repository's ``docs/design`` through ``engine.checkout``.
"""

from __future__ import annotations

from typing import Final

REALM: Final = "synthetic-fixture"

__all__ = ["REALM"]
