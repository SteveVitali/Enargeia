from dataclasses import replace
from pathlib import Path
import runpy
original = runpy.run_path('/private/tmp/enargeia-r2-independent-01a1f610/tests/engine/admin/admin01a1/browser_fixture.py')
provider = original["Provider"]
current = provider.current
def selected_epoch(self, *args):
    scope = current(self, *args)
    if scope is not None and Path('/tmp/enargeia-repair01d-r2-recheck-20261119T225042Z/independent-controls/parity/ordinary-epoch-transition').is_file():
        return replace(scope, policy_epoch="independent-parity-control")
    return scope
provider.current = selected_epoch
original["main"]()
