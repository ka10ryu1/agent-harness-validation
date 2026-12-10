import sys,json,pathlib,subprocess
n=int(sys.argv[1]); git=lambda *a:subprocess.check_output(['git','-C','repo',*a],text=True).strip(); b=git('branch','--format=%(refname:short)','--list',f'q{n:02d}-*'); p=pathlib.Path('output')/b;p.mkdir(exist_ok=True,parents=True); summary,decision,*lines=sys.stdin.read().strip().splitlines(); findings=[];md=[]
for line in lines:
 f,l,sev,cat,title,desc,fix=line.split('|');d=dict(id='F'+str(len(md)+1),file=f,line=int(l),severity=sev,category=cat,title=title,description=desc,suggested_fix=fix); findings.append(d);md.append(f"- **{title}**（`{f}:{l}`、{sev}）: {desc} {fix}")
(p/'findings.json').write_text(json.dumps({'findings':findings},ensure_ascii=False,indent=2)+'\n');(p/'review.md').write_text(f'# {b}\n\n{summary}\n\n'+ ('\n'.join(md) if md else '変更に起因する指摘はありません。')+f'\n\n**判断：{decision}**\n\n直前のキュー状態との静的比較によるレビューです。ビルド・テストは未実行です。\n')
