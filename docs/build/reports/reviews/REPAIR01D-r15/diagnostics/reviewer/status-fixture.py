"""Use the intact Django application with a finite, expired fixture grant."""
import importlib.util
import pathlib
from dataclasses import replace

p=pathlib.Path(__file__).resolve().parent/'tree/tests/engine/admin/admin01a1/browser_fixture.py'
s=importlib.util.spec_from_file_location('pinned_fixture',p)
m=importlib.util.module_from_spec(s)
s.loader.exec_module(m)
current=m.Provider.current
def fixture_scope(self,ctx,realm,now):
    scope=current(self,ctx,realm,now)
    if scope is not None and not self.allow_registration:
        return replace(scope,expires_at=now)
    return scope
m.Provider.current=fixture_scope
m.main()
