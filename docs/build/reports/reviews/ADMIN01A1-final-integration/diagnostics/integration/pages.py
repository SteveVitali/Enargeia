from pathlib import Path
import hashlib,json,re
p=Path(__file__).resolve().parents[2];a=json.loads((p/'admission.json').read_bytes())
rows=[];pages=0;characters=0
for r in a['inventory']:
 h=hashlib.sha256();n=0;parts=[]
 with (p/'early'/r['file']).open('rb') as f:
  while page:=f.read(16384):
   h.update(page);n+=1;parts.append(page)
 assert h.hexdigest()==r['sha256']
 body=b''.join(parts).decode();characters+=len(body);pages+=n
 rows.append([r['file'],r['source'],len(body),n])
dest=Path(__file__).with_name('pages.json')
dest.write_text(json.dumps(dict(page_size_bytes=16384,inputs=rows,pages=pages,characters=characters,scope='full mechanical read in bounded pages; semantic review recorded separately'),indent=2)+'\n')
print(pages,characters)
