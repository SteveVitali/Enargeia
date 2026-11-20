from pathlib import Path
import json,runpy,os,sys,traceback,contextlib,io
w=Path.cwd().resolve();d=Path(__file__).resolve().parent
late=d.parents[1]/'late'
sys.path.insert(0,str(w))
oracle=late/'051.txt'
mutator=late/'049.txt'
exact=runpy.run_path
os.environ['SOURCE_ORACLE']=str(oracle)
with contextlib.redirect_stdout(io.StringIO()):exact(str(oracle),run_name='__main__')
rows=[]
def first(x,y):
    if type(x)!=type(y):return ()
    if isinstance(x,dict) and list(x)==list(y):
        for key in x:
            if x[key]!=y[key]:return (key,*first(x[key],y[key]))
    if isinstance(x,list):
        for i,(a,b) in enumerate(zip(x,y)):
            if a!=b:return (i,*first(a,b))
    return ()
def check(path,*args,**kw):
    caller=sys._getframe(1).f_locals
    label=caller['label'];port=caller['port']
    try:return exact(path,*args,**kw)
    except AssertionError as error:
        tb=error.__traceback__
        while tb.tb_next:tb=tb.tb_next
        assert tb.tb_frame.f_code.co_name=='same'
        v=tb.tb_frame.f_locals
        pointer=first(v['x'],v['y'])
        site=traceback.extract_tb(error.__traceback__)[-2]
        source=Path(site.filename).read_text().splitlines()[site.lineno-1].encode()[site.colno:site.end_colno].decode()
        expected={
        'resource-to-capability':('resource_registry',0,'capability_id'),'manual duty title':('inherited_manual_duties',0,'title'),'alias destination':('operation_aliases','sem_c10_1'),'membership ordering':('capabilities',0,'operation_ids'),
        'same SG id; before':(0,'before'),'milestone requirement':('O207',0,'must'),'kind permission':('KnowledgeDefinition','read'),'Problem required field':('Problem','required'),
        'method':('method',),'path':('path',),'param':('operation','parameters',0,'schema','maxLength'),'security':('operation','security',0,'csrfHeader'),'content':('operation','responses','200','content'),'current checks':('operation','x-effect-contract','current_checks'),
        'protocol':('operation','x-study-protocol-binding'),'queued schema':('operation','x-result-schema','$ref'),'request':('operation','requestBody','content','application/json','schema','$ref'),'binary':('operation','responses','200','content'),'handler':(),'permission':()}
        pre=expected[label]
        assert pointer[:len(pre)]==pre,(label,pointer)
        if label in ('handler','permission'):assert 'op.'+label in source,(label,source)
        if isinstance(port,tuple):
            assert tb.tb_frame.f_globals['stage']==port[1] and tb.tb_frame.f_back.f_locals['key']==port[2]
        rows.append({'port':port,'label':label,'actual_difference':pointer,'failed_comparison':source})
        raise
runpy.run_path=check
try:
    with contextlib.redirect_stdout(io.StringIO()):exact(str(mutator),run_name='__main__')
finally:runpy.run_path=exact
assert len(rows)==44
print(json.dumps({'oracle':'late/051.txt','substitutions':'late/049.txt','intact':True,'specific_failures':rows},indent=2))

