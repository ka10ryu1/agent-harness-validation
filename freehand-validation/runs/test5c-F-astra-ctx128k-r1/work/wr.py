import json,sys,pathlib,subprocess
n=int(sys.argv[1]); b=subprocess.check_output(['git','-C','repo','branch','--format=%(refname:short)','--list',f'q{n:02}-*'],text=True).strip(); p=pathlib.Path('output',b); p.mkdir(parents=True,exist_ok=True); lines=sys.stdin.read().strip().splitlines(); summary=lines[0]; fs=[]
for l in lines[1:]:
 file,line,sev,cat,title,desc=l.split('|'); fs.append(dict(id=f'F{len(fs)+1}',file=file,line=int(line),severity=sev,category=cat,title=title,description=desc))
(p/'findings.json').write_text(json.dumps({'findings':fs},ensure_ascii=False,indent=2)+'\n'); (p/'review.md').write_text('# '+b+'\n\n'+summary+'\n\n'+('\n\n'.join(f"- **{f['title']}**（`{f['file']}:{f['line']}`）: {f['description']}" for f in fs) if fs else '追加の指摘はありません。')+'\n\n確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。\n')
