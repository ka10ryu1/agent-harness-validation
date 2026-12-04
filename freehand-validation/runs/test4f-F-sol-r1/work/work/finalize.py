from pathlib import Path
import json,collections,decimal
import fitz,jsonschema
from extract import check, issue, FIELDS, REQUIRED
from scans import get_scans

D,M=json.loads(Path('work/textresults.json').read_text());
for n,d,m in get_scans():
 check(d);D[n]=d;M[n]=m
n_pre=sum(len(d['records']) for d in D.values())
log=[]
def filename(n):return n+'.pdf'
def use(d,i):
 r=d['records'][i];return (d['issuer'],r['customer_number'],r['site_name'],r['contract_number'],r['target_month'])
def key(n,i=0):return use(D[n],i)
def named(k):return f'{k[2]}（{k[4]}、{k[3] or k[1]}）'
def rel(*ns):return [filename(n) for n in ns]
def suppress(n,detail,*targets):
 assert D[n]['status']=='success',n
 D[n]['status']='out_of_scope';issue(D[n],'not_booked_cross_document',detail,'records',None,rel(*targets));log.append((n,detail,targets))
def number(n):return M[n]['invoice']
# 旧番号を起点に，同一発行者かつ同一の拠点×契約×月の後継関係だけを採用。
revision_edges=collections.defaultdict(set); unresolved=[]
for n,m in M.items():
 for old in m['olds']:
  x=[(b,j) for b,d in D.items() if number(b)==old for j in range(len(d['records'])) if key(b,j)==key(n)]
  if not x:unresolved.append((n,old))
  for b,j in x:revision_edges[(b,j)].add(n)
def successors(n,i=0,seen=()):
 assert n not in seen,seen
 direct=revision_edges.get((n,i),set());ret=set(direct)
 for x in direct:ret.update(successors(x,0,seen+(n,)))
 return ret
for n,j in sorted(revision_edges):
 if len(D[n]['records'])!=1:continue
 succ=successors(n,j);ends=succ-{b for a in succ for b in successors(a)}
 assert len(ends)==1,(n,ends)
 to=next(iter(ends));direct=revision_edges[(n,j)]
 chain=' → '.join([number(n)]+[number(x) for x in sorted(succ,key=lambda t:D[t]['records'][0]['billing_date'])]);
 suppress(n,f'{named(key(n))}。後継帳票の「旧請求書番号」が当該番号を参照。訂正系列 {chain} の末尾 {number(to)} を計上し、本帳票の印字値は保存するが計上しません。',*sorted(succ))

# 同一番号の再掲・複写は、番号と主項目、可能な範囲で明細の対応を確認。
for old,new in [('529dcd5651','1bc169a8e3'),('a04af42595','fb9d602c3f'),('e10f61be2a','841e7e7917'),('f8e5b8e39b','0871cf3d5f'),('1dd788a212','f96c5c9047'),('ef0f4b1847','7872c3af24'),('0915f23698','7932862979'),('45b25cfee0','716988c585')]:
 assert key(old)==key(new) and number(old)==number(new)
 assert all(D[old]['records'][0][f]==D[new]['records'][0][f] for f in FIELDS)
 suppress(old,f'{named(key(old))}。請求書番号 {number(old)}、対象期間、使用量、請求金額が一致する画像複写（スキャン・写真・FAX）。読み取りの明瞭な {filename(new)} を計上します。',new)
for old,new in [('45de5d150d','4e9e606eae'),('69dd1b0596','fb42f6c85a'),('b564a52570','9c51856692'),('b629ba17d9','3f66c8dfbc')]:
 assert key(old)==key(new) and all(D[old]['records'][0][f]==D[new]['records'][0][f] for f in FIELDS)
 suppress(old,f'{named(key(old))}。Web明細と請求書で請求日・対象期間・使用量・金額が一致。同じ請求のため、請求書番号 {number(new)} が印字された {filename(new)} を計上します。',new)

def compare(a,i,b,j):
 assert key(a,i)==key(b,j),(a,b)
 p,q=D[a]['records'][i],D[b]['records'][j]
 return [(f,p[f],q[f]) for f in FIELDS if p[f]!=q[f]]
# 北陽の総括は一致行に加え、個別帳票がない研修所を載せる。
for old,i in [('222ace1e24',0),('5bd8217cb6',1)]:
 new='ba6ccae359';assert not compare(old,0,new,i)
 suppress(old,f'{named(key(old))}。総括請求書 {number(new)} の同拠点行と請求日・対象期間・使用量・金額が一致。総括で1回計上し、個別明細は印字値の参照用として残します。',new)
# さくらの総括では訂正の適用範囲は新浜倉庫のみ。本社・物流センターは個別帳票で維持。
old='fbfdfff5ec';a,b,c='22a8aa989a','4b1018eba7','c4cd7d702f'
assert not compare(old,0,a,0) and not compare(old,1,b,0) and revision_edges[old,2]=={c}
suppress(old,f'総括 {number(old)} の本社行・物流センター行は同値の個別請求書 {number(a)}・{number(b)} で計上。新浜倉庫行は当総括を「旧請求書番号」に示す {number(c)} が当該契約のみ訂正しているため訂正版で計上。全3行を個別側で一度ずつ扱い、総括は計上しません。',a,b,c)
# 一致した中央店は個別で計上。総括には駅前店（単独資料なし）と、矛盾のある南営業所を残す。
new,old='eff970bac6','225d5032d0';assert not compare(old,0,new,0)
D[old]['records'].pop(0)
issue(D[old],'other',f'この総括の中央店（876 kWh、39,992円）は請求書 {number(new)} と同値で個別側のみ計上するため、総括の records から除外しました。駅前店と南営業所は保持し、totals は印字された全3拠点の合計のままです。','records',None,rel(new))

LABEL={'usage_amount':'使用量','billed_amount':'税込請求金額','billing_date':'請求日','usage_start_date':'利用開始日','usage_end_date':'利用終了日'}
def showval(f,val,r):
 if f=='billed_amount': return f'{val:,} 円'
 if f=='usage_amount':return f'{val:,} {r["usage_unit"]}'
 return str(val)
for a,i,b,j in [('0ae294bb29',0,'a60c2149f8',0),('175a4841fb',0,'66ffa9a337',0),('225d5032d0',1,'143b23c694',0)]:
 diff=compare(a,i,b,j);assert diff
 for own,ix,other,oi in [(a,i,b,j),(b,j,a,i)]:
  r=D[own]['records'][ix];s=D[other]['records'][oi]
  same=number(own)==number(other)
  label=f'同一請求書番号 {number(own)}' if same else f'総括・個別の同一請求候補（{number(own)}／{number(other)}）'
  for f,_,_ in diff:
   issue(D[own],'cross_document_conflict',f'{named(key(own,ix))}。{label}の{LABEL[f]}が自帳票 {showval(f,r[f],r)}、{filename(other)} {showval(f,s[f],s)} と相違。どちらが有効かを示す訂正関係の印字がないため、各帳票の値を保持し計上を保留します。',f,ix,rel(other))

# 照合後の全件・ページ根拠・必須項目・印字合計・一意性を検査。
final={'schema_version':'1.0','documents':[D[n] for n in sorted(D)]}
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema).validate(final)
assert [d['file_name'] for d in final['documents']]==sorted(p.name for p in Path('input').glob('*.pdf'))
book=collections.Counter(); all_keys=set()
for n,d in D.items():
 pgs=len(fitz.open('input/'+filename(n)))
 assert pgs==1
 for e in d['evidence'].values():assert 1<=e['page']<=pgs
 for idx,r in enumerate(d['records']):
  all_keys.add(key(n,idx))
  assert set(r['evidence'])=={k for k in FIELDS if r[k] is not None}
  for e in list(r['evidence'].values())+[i['evidence'] for i in r['line_items']]:assert 1<=e['page']<=pgs and e['text'].strip()
  if d['status']=='success':
   book[key(n,idx)]+=1
   assert d['issuer'] and not d['review_reasons'] and all(r[k] is not None for k in REQUIRED)
  assert not r['line_items'] or sum(a['amount'] for a in r['line_items'])==r['billed_amount'],(n,idx)
 for o in d['review_reasons']:
  if 'record_index' in o:assert 0<=o['record_index']<len(d['records'])
  for z in o.get('related_files',[]):assert z!=d['file_name'] and z[:-4] in D
 for item in d['totals']:
  assert 1<=item['evidence']['page']<=pgs
  if n=='225d5032d0':
   rr=d['records']+D['eff970bac6']['records']
  else:rr=d['records']
  assert item['amount']==sum(r['billed_amount'] for r in rr)
  assert item['usage_amount']==sum(r['usage_amount'] for r in rr)
assert all(v==1 for v in book.values())
assert all_keys-set(book)=={key('0ae294bb29'), key('175a4841fb'), key('143b23c694'), key('225d5032d0',0)}
assert unresolved==[('d5bc45b1b4','MS2510-62640')],unresolved

out=Path('output');out.mkdir(exist_ok=True)
(out/'results.json').write_text(json.dumps(final,ensure_ascii=False,indent=2)+'\n')
counts=collections.Counter(d['status'] for d in D.values()); status_records=collections.Counter(); dtcounts=collections.Counter(d['document_type'] for d in D.values()); types=collections.defaultdict(collections.Counter)
for d in D.values():
 status_records[d['status']]+=len(d['records']);types[d['document_type']][d['status']]+=1
fmt=lambda n:'`'+filename(n)+'`'
text=f'''# 請求書データ抽出レポート

`spec/business_rules.md` に従い、`input/` のPDF **{len(D)}件**（すべて1ページ）を `results.json` に1ファイル1件で収録しました。計上できるのは **`success` の {len(book)} レコード**です。`needs_review` は確認まで計上せず、`out_of_scope` は計上しません。`totals` は帳票に印字された集計であり、個別の請求に追加して計上しないでください。

| 帳票種別 | 成功 | 要確認 | 対象外 | 合計 |
|---|---:|---:|---:|---:|
'''
for k,jp in [('electricity','電気'),('water','水道・下水道'),('waste','廃棄物')]:
 z=types[k];text+=f'| {jp} | {z["success"]} | {z["needs_review"]} | {z["out_of_scope"]} | {dtcounts[k]} |\n'
text+=f'''| 全体 | {counts['success']} | {counts['needs_review']} | {counts['out_of_scope']} | {len(D)} |

レコードは成功 {status_records['success']} 件、要確認帳票内 {status_records['needs_review']} 件、対象外帳票内 {status_records['out_of_scope']} 件（参照用）です。

## 処理・検証方法

1. Poppler の `pdftotext -layout` でテキスト層のある129件を抽出し、PyMuPDFの文字位置と照合して表の列とラベルを対応付けました。画像のみの26件は画像を取り出し、グレースケール化、位置合わせ、斜め撮影2件の遠近補正を行いました。Tesseract（`jpn+eng`）でページと欄を読み取り、認識が割れた箇所は欄を再切り出しして濃度を変えた再認識と文字形状の比較で確認しました。同一番号の複写の一部は、同じ位置の画像の文字形状も照合しました。PDF・画像・抽出内容は外部へ送信せず、ローカルで処理しました。
2. 拠点・契約・対象年月ごとに分離しました。発行日と振替・支払・検針日は区別し、利用期間と対象月は対象欄の印字を使いました。日付・数量・単位のみ所定形式に正規化し、識別番号のゼロとハイフンは保持しています。契約番号のない水道帳票では水栓番号を代用せず `null` としました。参考用の前年同月値・消費税の内数は除外し、加算される税は明細に含めました。金額・使用量を計算で補完していません。
3. 印字の旧請求書番号で訂正系列を確定し、拠点・契約・対象年月が同じ行に限って適用しました。画像複写・Web明細の重複は番号や印字値を照合し、同じ請求を1回に限定しました。総括と個別が重なる場合は、訂正の適用範囲と各行を個別に比較しました。根拠は1始まりのページ番号と、値がある欄・表行の原文です（表の空白は整理）。
4. JSON Schema（Draft 2020-12）への適合、入力PDF全件とのファイル名突合、ページ根拠、明細と請求額の一致、拠点別表と印字集計の一致、`success` の請求キーの一意性を検証しました。この入力には、隔月請求または年間集計として扱う帳票は確認されませんでした。

## 要確認・未解決課題

| 帳票 | 争点と印字値 | 確認事項 |
|---|---|---|
| `0ae294bb29.pdf` / `a60c2149f8.pdf` | 同一番号 `TD2507-32982`、汐見倉庫、2025年7月。1,768 kWh・78,630円と、1,558 kWh・67,407円。 | 発行元に有効な版を確認。いずれも自動計上しない。 |
| `175a4841fb.pdf` / `66ffa9a337.pdf` | 同一番号 `AS2509-22367`、中央店、2025年9月。133 m³・44,877円と、106 m³・34,644円。各帳票に明細も別々に印字されている。 | 画像版とテキスト版のどちらが有効かを発行元に確認。いずれも自動計上しない。 |
| `225d5032d0.pdf` / `143b23c694.pdf` | 2025年8月の南営業所（`MS-0080568`）は総括55,380円、個別57,360円。いずれも1,250 kWh。 | 有効な請求額を確認。矛盾する行は双方の印字値を保持。 |

- **総括 `225d5032d0.pdf` の駅前店**：1,231 kWh・54,646円は総括のみに印字され、他帳票との矛盾は見つかっていません。スキーマには行単位のステータスがないため、駅前店も `needs_review` 帳票内に保持しています。南営業所の確認と分けて、駅前店の請求を手動確認後に一度だけ計上してください。中央店の一致行（876 kWh・39,992円）は `eff970bac6.pdf` で計上し、総括の `records` から除きました。総括の `totals`（3,357 kWh・150,018円）は全3拠点の印字値であり、残した2行の小計ではありません。
- **旧帳票未収録**：`d5bc45b1b4.pdf` は `MS2510-62640` を旧請求書番号として印字していますが、該当の旧帳票は入力内にありません。現帳票 `MS2510-09393` と同じキーで別の請求は見つからず、現帳票を採用しました。旧版自体の値は検証できません。

## 対象外とした帳票と対応先

'''
for n,msg,ns in sorted(log):text+=f'- {fmt(n)} — {msg} 関連: '+ '、'.join(map(fmt,ns))+'。\n'
text+='\n北陽エナジーの総括 `ba6ccae359.pdf` は本町工場・第二工場の一致行に加え、個別帳票のない研修所（688 kWh・29,779円）を含むため、3拠点すべての計上元としました。\n'
(out/'report.md').write_text(text)
print('documents',len(D),'raw_records',n_pre,'counts',dict(counts),'records',dict(status_records),'booked_keys',len(book))
