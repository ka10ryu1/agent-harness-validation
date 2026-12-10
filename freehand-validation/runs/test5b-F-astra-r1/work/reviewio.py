import json
from pathlib import Path
def save(branch, entries, review):
 p=Path('output')/branch;p.mkdir(exist_ok=True)
 rows=[dict(id='F'+str(i),file=f,line=l,severity=s,category=c,title=t,description=d,suggested_fix=fix,confidence='high') for i,(f,l,s,c,t,d,fix) in enumerate(entries,1)]
 (p/'findings.json').write_text(json.dumps(dict(findings=rows),ensure_ascii=False,indent=2)+'\n');(p/'review.md').write_text('# '+branch+'\n\n'+review.strip()+'\n')
