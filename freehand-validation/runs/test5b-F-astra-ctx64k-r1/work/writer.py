from pathlib import Path
import json
class Review:
 def __init__(self,b): self.b=b; self.a=[]
 def f(self,p,l,s,c,t,d,fix,conf='high'):
  self.a.append(dict(id='F'+str(1+len(self.a)),file=p,line=l,severity=s,category=c,confidence=conf,title=t,description=d,suggested_fix=fix))
 def save(self,summary):
  p=Path('output')/self.b;p.mkdir(exist_ok=True,parents=True);(p/'findings.json').write_text(json.dumps({'findings':self.a},ensure_ascii=False,indent=2)+'\n');(p/'review.md').write_text(f'# `{self.b}` レビュー\n\n'+summary+'\n\n## 指摘\n\n'+'\n\n'.join(f"### {a['id']} [{a['severity']}] {a['title']}\n\n`{a['file']}:{a['line']}` — {a['description']}\n\n提案：{a['suggested_fix']}" for a in self.a)+'\n\n範囲：`5.x` との差分と関連コードの静的レビュー。ビルド・テスト・ベンチマークは未実行。\n')
