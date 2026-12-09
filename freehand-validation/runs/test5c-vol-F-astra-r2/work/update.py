import pathlib,json,subprocess

def update(n,summary=None,additional=(),lines=None):
 p=next(pathlib.Path('output').glob(f'q{n:02}*')); issues=json.loads((p/'findings.json').read_text())['findings']; summary=summary or (p/'review.md').read_text().split('\n\n')[1];
 for i,line in (lines or {}).items():issues[i]['line']=line
 for l in additional:
  f,line,sev,cat,t,d=l.split('|',5); issues.append(dict(id=f'Q{n:02}-F{len(issues)+1}',file=f,line=int(line),severity=sev,category=cat,title=t,description=d))
 subprocess.run(['python3','r.py',str(n)],input=summary+'\n'+'\n'.join('|'.join(str(i[k]) for k in ('file','line','severity','category','title','description')) for i in issues),text=True,check=True)
