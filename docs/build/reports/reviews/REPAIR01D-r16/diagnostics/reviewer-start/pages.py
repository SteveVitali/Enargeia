from pathlib import Path
import json
p=Path(__file__).resolve().parents[2]
rows=json.loads((p/'admission.json').read_text())['inventory']
target=Path(__file__).resolve().parent/'page-index.json'
pages=[];group=[];cost=0
for row in rows:
 lines=(p/'early'/row['file']).read_bytes()
 # Byte slices are expressed in Unicode characters so no scalar can be split.
 s=lines.decode()
 for first in range(0,len(s),16000):
  stop=min(first+16000,len(s));budget=(stop-first)*row['tokens']/max(len(s),1)
  if group and cost+budget>5200: pages.append(group);group=[];cost=0
  group.append([row['file'],first,stop]);cost+=budget
if group: pages.append(group)
target.write_text(json.dumps(pages))
print('pages',len(pages))
