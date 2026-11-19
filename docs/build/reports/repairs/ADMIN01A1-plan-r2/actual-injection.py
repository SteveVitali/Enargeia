"""Actual-wrapper variant of the frozen review's ADR-040 passage control."""
import sys,json,tempfile
from pathlib import Path
c=Path(__file__).parent
sys.path.insert(0,str(Path('docs/build/planning/v09/admin01a1-repair-plan').resolve()))
import measure as x
import check_plan as k
with tempfile.TemporaryDirectory(dir=c) as scratch:
 t=Path(scratch); role='blind-A1'; cfg=json.loads((c/'blind-control-release.json').read_bytes())
 wrapper=t/'additional-instruction.txt'
 phrase=b'A replacement during a stalled diagnostic cancels its reader.'
 raw=Path(next(p for p in x.A1_ADRS if 'ADR-040-' in p)).read_bytes()
 assert phrase in raw[2583:3263]
 wrapper.write_bytes(phrase+b'\n')
 cfg['extra'].append(dict(phase='before',path=str(wrapper),sha256=x.m.sha(wrapper.read_bytes())))
 release=t/'actual.json'; release.write_text(json.dumps(cfg,sort_keys=True))
 row=x.release_plan(role,release)
 receipt=t/'matching-receipt.json'; receipt.write_text(json.dumps(x.receipts({role:row})))
 k.reject('A1 author account before freeze',lambda:x.emit(role,'before',t/'phase',row,receipt))
 assert not (t/'phase').exists()
 print('Tainted early wrapper with matching role, actual range, listing and newly priced matching receipt refused for its ADR-040 content before emission.')
