"""Restrict the genuine fixture provider's visibility to a legitimate empty result."""
from pathlib import Path
import runpy
f=Path.cwd()/'tests/engine/admin/admin01a1/browser_fixture.py'
module=runpy.run_path(str(f))
module['Provider'].visible_capabilities=lambda self,scope: frozenset()
module['main']()
