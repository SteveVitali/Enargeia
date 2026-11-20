import os,sys,runpy,json
from pathlib import Path
from unittest.mock import patch
c=Path(os.environ['CONTROL']);r=Path(os.environ['REVIEW_ROOT']);oracle=c/'late/047.txt';original=runpy.run_path
os.environ['SOURCE_ORACLE']=str(oracle)
def first(x,y,path=()):
 if type(x)!=type(y):return path
 if isinstance(x,dict):
  if list(x)!=list(y):return path
  for k in x:
   if x[k]!=y[k]:return first(x[k],y[k],path+(k,))
 if isinstance(x,list):
  if len(x)!=len(y):return path
  for i,(a,b) in enumerate(zip(x,y)):
   if a!=b:return first(a,b,path+(i,))
 return path
witnesses=[]
def observed(path,*args,**kw):
 frame=sys._getframe(1);port=frame.f_globals['port'];label=frame.f_globals['label']
 try:return original(path,*args,**kw)
 except AssertionError as exc:
  tb=exc.__traceback__;frames=[]
  while tb:frames.append(tb.tb_frame);tb=tb.tb_next
  f=frames[-1]
  if f.f_code.co_name!='same' or Path(f.f_code.co_filename)!=oracle:raise RuntimeError(('wrong comparator',label))
  loc=first(f.f_locals['x'],f.f_locals['y']);parts=[str(t) for t in loc]
  wanted={
   'resource-to-capability':['resource_registry','0','capability_id'],'manual duty title':['inherited_manual_duties','0','title'],'alias destination':['operation_aliases','sem_c10_1'],'membership ordering':['capabilities','0','operation_ids','0'],
   'same SG id; before':['0','before'],'milestone requirement':['O207','0','must'],'kind permission':['KnowledgeDefinition','read'],'Problem required field':['Problem','required','0'],
   'method':['method'],'path':['path'],'param':['operation','parameters','0','schema','maxLength'],'security':['operation','security','0','csrfHeader'],
   'content':['operation','responses','200','content'],'current checks':['operation','x-effect-contract','current_checks'],
   'protocol':['operation','x-study-protocol-binding'],'queued schema':['operation','x-result-schema','$ref'],'request':['operation','requestBody','content','application/json','schema','$ref'],
   'binary':['operation','responses','200','content'],'handler':[],'permission':[]}[label]
  if parts!=wanted:raise RuntimeError(('wrong difference',port,label,parts,wanted))
  if label in ('handler','permission') and f.f_locals['x']!='fixture-substitute':raise RuntimeError('wrong scalar')
  if isinstance(port,tuple):
   chk=next(a for a in frames if a.f_code.co_name=='check')
   assert chk.f_locals['key']==port[2] and chk.f_globals['stage']==port[1]
  witnesses.append([port,label,parts]);raise
original(str(oracle),run_name='__main__')
with patch.object(runpy,'run_path',observed):
 original(str(c/'late/045.txt'),run_name='__main__')
assert len(witnesses)==44
original(str(oracle),run_name='__main__')
(r/'original-44-results.json').write_text(json.dumps(witnesses,indent=2)+'\n')
print('44 exact original inputs, first mismatching values and both intact controls verified')

