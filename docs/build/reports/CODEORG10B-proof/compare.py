import json,sys
S='/Users/stevenvitali/Enargeia-wt/scratch-10b'
a=json.load(open(sys.argv[1])); b=json.load(open(sys.argv[2]))
ren={'A3PreparationError':'GenerationInputsError','A3HistoricalUnavailable':'HistoricalScopeUnavailable','FixtureSourceError':'CorpusSourceError'}
def norm(x):
    if isinstance(x,dict): return {k:norm(v) for k,v in x.items()}
    if isinstance(x,list): return [norm(v) for v in x]
    if isinstance(x,str):
        for o,n in ren.items(): x=x.replace(o,n)
        return x
    return x
out=[]
def diff(x,y,path=''):
    if type(x)!=type(y): out.append(('TYPE',path,str(x)[:300],str(y)[:300])); return 1
    n=0
    if isinstance(x,dict):
        for k in sorted(set(x)|set(y)):
            if k not in x or k not in y: out.append(('KEY',path,k,'')); n+=1
            else: n+=diff(x[k],y[k],path+'/'+k)
    elif isinstance(x,list):
        if len(x)!=len(y): out.append(('LEN',path,len(x),len(y))); return 1
        for i,(u,v) in enumerate(zip(x,y)): n+=diff(u,v,f'{path}/{i}')
    elif x!=y: out.append(('VAL',path,str(x)[:300],str(y)[:300])); n+=1
    return n
a=norm(a); summary={}
for k in sorted(set(a)|set(b)):
    if k in ('engine_file','layout'): continue
    summary[k]=diff(a.get(k),b.get(k),k)
for o in out: print(*o, sep='\n   ')
print(json.dumps(summary))
