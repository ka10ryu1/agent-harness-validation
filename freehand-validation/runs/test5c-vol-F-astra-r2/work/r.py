import json,pathlib,sys,subprocess
n=int(sys.argv[1]); branch=subprocess.check_output(['git','-C','repo','branch','--format=%(refname:short)','--list',f'q{n:02}*'],text=True).strip(); p=pathlib.Path('output')/branch;p.mkdir(exist_ok=True,parents=True); summary=input(); issues=[]
for l in sys.stdin:
 if not l.strip():continue
 f,line,sev,cat,t,d=l.strip().split('|',5);issues.append(dict(id=f'Q{n:02}-F{len(issues)+1}',file=f,line=int(line),severity=sev,category=cat,title=t,description=d))
(p/'findings.json').write_text(json.dumps({'findings':issues},indent=2,ensure_ascii=False)+'\n'); (p/'review.md').write_text('# '+branch+'\n\n'+summary+'\n\n'+''.join(f"- **{i['title']}** (`{i['file']}:{i['line']}`) — {i['description']}\n" for i in issues)+'\n確認方法：直前のブランチとの差分と関連実装の静的レビュー。ビルド・テストは未実施。\n');
