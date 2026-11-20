from pathlib import Path
import json,sys
p=Path(__file__).resolve().parents[2];a=json.loads((p/'admission.json').read_bytes());m=[]
for r in a['inventory']:
 # Already fully displayed during startup or from the actual authority.
 if r['file'] in ('005.txt','006.txt','039.txt','072.txt','073.txt','083.txt','298.txt','303.txt','313.txt','316.txt'):continue
 b=(p/'early'/r['file']).read_text()
 m.append('\n['+r['file']+' '+r['source']+']\n'+b)
s=''.join(m);i=int(sys.argv[1]);width=23000
if i<0:print(len(s),(len(s)+width-1)//width)
else:print(s[i*width:(i+1)*width],end='')
