import json,re
from datetime import date
from pathlib import Path
from scans import scans
from jsonschema import Draft202012Validator
from collections import Counter
from decimal import Decimal
P=Path('.extract')
files=sorted(Path('input').glob('*.pdf'))
docs={}
type_proof={}
fields='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
def record():
    return dict(dict.fromkeys(fields),line_items=[],evidence={})
def ev(text): return {'page':1,'text':text}
def put(rec,field,val,proof):
    rec[field]=val
    rec['evidence'][field]=ev(proof)
def number(s):
    d=Decimal(s.replace(',','').replace('−','-'))
    return int(d) if d==int(d) else float(d)
def iso(s):
    nums=[int(x) for x in re.findall(r'\d+',s)]
    if s.startswith('令和'): nums[0]+=2018
    if len(nums)==2:return date(*nums,1).isoformat()[:7]
    return date(*nums).isoformat()
day=r'(?:令和\d+年\d+月\d+日|\d{4}年\d+月\d+日|\d{4}[/\.]\d+[/\.]\d+)'
month=r'(?:令和)?\d+年\d+月分?'
num=r'[-−]?[\d,]+(?:\.\d+)?'
def read_fields(s,r):
    def grab(field,pat,convert=lambda x:x):
        m=re.search(pat,s)
        if m:put(r,field,convert(m[1]),m[0])
    grab('customer_number',r'(?:お客様番号|顧客コード) ([-\w]+)')
    grab('contract_number',r'契約番号 ([A-Z0-9-]+)')
    grab('site_name',r'(?:ご使用場所|施設名|排出事業場|排出場所) (?!請求月)(\S+)')
    grab('billing_date',r'(?:ご請求日|請求日|発行日)[ ：\n]*('+day+')',iso)
    grab('target_month',r'(?:対象年月|対象月|対象) ('+month+')',iso)
    m=re.search(r'(?:ご使用期間|使用期間|作業期間|収集期間) ('+day+r')(?:\s*[～-]\s*| から )('+day+r')(?: まで)?',s)
    assert m,s
    for i,field in enumerate(('usage_start_date','usage_end_date'),1):put(r,field,iso(m[i]),m[0])
    if 'お客さま番号 水栓番号' in s:
        cust=re.search(r'お客さま番号 水栓番号\n(\S+)',s)[1]
        site,mon=re.search(r'ご使用場所 請求月\n(\S+) ('+month+')',s).groups()
        for field,val,label,raw in [('customer_number',cust,'お客さま番号',cust),('site_name',site,'ご使用場所',site),('target_month',iso(mon),'請求月',mon)]:put(r,field,val,label+' '+raw)
def usage(r,label,n,u):
    proof=f'{label} {n} {u}'
    put(r,'usage_amount',number(n),proof)
    put(r,'usage_unit',{'m³':'m3'}.get(u,u),proof)
def items(s,r):
    for line in s.splitlines():
        m=re.fullmatch(r'(基本料金|電力量料金(?:（[^）]+）)?|燃料費調整額|再エネ発電賦課金|消費税等?（10%）|水道料金 \S+|下水道使用料 \S+|前月分調整額（[^）]+）)(?: (.*?))? ('+num+')',line)
        q=u=None
        if m:
            desc,calc,amt=m.groups()
            qmatch=re.search('('+num+')(kVA|kWh|kW|m³)',calc or '')
            if qmatch:q,u=qmatch.groups()
        else:
            m=re.fullmatch(r'(?:\d+/\d+ )?(.+?) ('+num+r') (kg|回) \S+ ('+num+')',line)
            if not m:continue
            desc,q,u,amt=m.groups()
        item={'description':desc,'amount':number(amt),'evidence':ev(line)}
        if q is not None:item.update(quantity=number(q),quantity_unit=u)
        r['line_items'].append(item)
for f in files:
    raw=(P/(f.stem+'.txt')).read_text().strip()
    if not raw:raw=scans[f.stem]
    s='\n'.join(' '.join(l.split()) for l in raw.splitlines() if l.strip())
    title=s.splitlines()[0]
    if '電気' in title:t='electricity'
    elif '水道' in title:t='water'
    else:t='waste'
    if '上下水道料金 請求書' in title:issuer=title.split()[0]
    else:
        l=s.splitlines()[1]
        issuer=l.split()[-1] if l.startswith('〒') else l
    assert any(x in issuer for x in ('会社','水道','環境')),issuer
    type_proof[f.stem]=(title if t!='waste' or '廃棄物' in title else re.search(r'\d+/\d+ (.+?可燃ごみ.*|可燃ごみ.*)',s)[1])
    doc=dict(file_name=f.name,document_type=t,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)})
    docs[f.stem]=doc
    if '総括' in title:
        header=next(l for l in s.splitlines() if l.startswith('No.'))
        for line in s.splitlines():
            if re.match(r'^\d+ ',line):
                r=record()
                read_fields(s,r)
                n,site,cust,contr,*_,quantity,amt=line.split()
                for field,val in [('site_name',site),('customer_number',cust),('contract_number',contr),('usage_amount',number(quantity)),('usage_unit','kWh'),('billed_amount',number(amt))]:put(r,field,val,header+'\n'+line)
                doc['records'].append(r)
            if line.startswith('合計 '):
                label,quantity,amt=line.split()
                doc['totals'].append(dict(label=label,amount=number(amt),usage_amount=number(quantity),usage_unit='kWh',evidence=ev(header+'\n'+line)))
        assert doc['records'] and doc['totals']
    else:
        r=record()
        read_fields(s,r)
        m=re.search(r'(ご使用量|使用水量) ((?:今回)?ご請求金額(?:（税込）)?)\n('+num+r') (kWh|m³) ('+num+r') 円',s)
        if m:
            label,bl,n,u,amt=m.groups()
            usage(r,label,n,u)
            put(r,'billed_amount',number(amt),f'{bl} {amt} 円')
        else:
            m=re.search(r'(使用水量|収集量合計|総重量) ('+num+r') (kg|m³)',s)
            usage(r,*m.groups())
            m=re.search(r'(?:請求金額合計 |ご請求金額（税込） ¥|ご請求額\(税込\) )('+num+')(?:(?: 円)?)',s)
            put(r,'billed_amount',number(m[1]),m[0])
        items(s,r)
        assert r['line_items']
        doc['records'].append(r)
    for r in doc['records']:
        assert all(r[x] is not None for x in fields if x!='contract_number'),(f,r)
        if r['line_items']: assert sum(a['amount'] for a in r['line_items'])==r['billed_amount'],(f,r)
    print(f.stem,issuer,[(r['site_name'],r['contract_number'],r['target_month'],r['usage_amount'],r['billed_amount']) for r in doc['records']])
def exclude(key,related,why):
    d=docs[key]
    d['status']='out_of_scope'
    d['review_reasons'].append(dict(code='not_booked_cross_document',detail=why,related_files=[k+'.pdf' for k in related]))
def conflict(k,peer,field,why):
    d=docs[k]
    d['status']='needs_review'
    d['review_reasons'].append(dict(code='cross_document_conflict',field=field,record_index=0,detail=why,related_files=[peer+'.pdf']))
exclude('169c19dcc1',['3872a8dba2','a8ab4eaa3e','b9f2f0bc4b'],'1頁の総括表3行すべてが各拠点の個別請求書と契約・使用量・金額で一致。各個別請求書を計上する。')
exclude('ee5a28e67a',['6f26f6fc7e'],'9月12日付の訂正版の1頁に「2025年9月3日付でお送りした請求書を訂正」とあり、旧版53,226円は失効。訂正版53,948円を採用。')
for k,other in [('c04fb858ce','1a33b0281a'),('1a33b0281a','c04fb858ce')]:
    exclude(k,['ea1cbae065',other],'11月19日付再訂正版の1頁に「2025年11月4日付・11月11日付の請求書は破棄してください」と指定。最終版63,577円を採用。')
exclude('3bc0fced4d',['dc26b3049a','c882dd620b'],'10月6日発行の訂正通知1頁に9月24日発行分が無効と明記。訂正後は47 m³・13,291円。訂正通知のFAX写しも同一請求。')
exclude('c882dd620b',['dc26b3049a','3bc0fced4d'],'旧版を訂正した10月6日発行通知のFAX写し。訂正内容・使用水量47 m³・金額13,291円が一致し、dc26b3049a.pdfで計上。')
exclude('f4e4f1c537',['d257daec41'],'10月27日付通知の1頁に10月16日発行分を無効とする記載。旧版52 m³・14,958円から訂正された47 m³・13,291円を採用。')
exclude('48ebc415b3',['c6e13ffef3'],'1頁で11月7日発行分と同一内容の再発行と明記。請求書番号GF-1107-305、収集量2,341.1 kg、請求額91,548円が一致。元の請求書を採用。')
exclude('9de53ba1ab',['d0f51cbab1'],'港南第三工場の11月7日付請求書のFAX写し。契約番号K-2201-12210、2,387 kWh、84,771円および明細が一致。文字付きPDFで計上。')
exclude('4e346dccc1',['4e7da3151d'],'ひかり台第三クリニックの同一通知を撮影した画像。8月6日発行・お客さま番号0233-18-9907・水栓H-20-7710・7月分66 m³・19,484円・内訳が一致。正面スキャンで計上。')

# 総括表のうち計上済みの個別請求を取り除く。totals は原票の全行についての印字を保持。
from copy import deepcopy
summary_rows={k:deepcopy(d['records']) for k,d in docs.items() if d['totals']}
docs['2390f0f65b']['records']=docs['2390f0f65b']['records'][2:]
docs['af1745553b']['records']=docs['af1745553b']['records'][1:]
west='1頁。あさひ西センター（MS-0090115、10月分）の2,406 kWhは一致するが、総括表83,283円と個別請求書85,263円が相違。訂正・優先の記載がなく両方を保留。'
for k,other in [('af1745553b','2dbde10e28'),('2dbde10e28','af1745553b')]:
    conflict(k,other,'billed_amount',west)
for k,other in [('47284789bc','96febcef4a'),('96febcef4a','47284789bc')]:
    conflict(k,other,'usage_amount','1頁。同一顧客000732266・同一施設・同一期間・同じ9月19日付で、使用水量が58 m³と85 m³。訂正表示がなく優先する帳票を確定できない。')
    conflict(k,other,'billed_amount','1頁。使用水量の相違に伴い請求金額合計も17,232円と27,465円に分かれる。各帳票の印字値を保持し、両方を保留。')
for k,other in [('d7a378fc05','dc2b20e0ef'),('dc2b20e0ef','d7a378fc05')]:
    conflict(k,other,'usage_amount','1頁。あさひ東第二店の同一水栓AS-25-1185で期間が連続するが、10月分の「今回指針 22,810」と11月分の「前回指針 22,801」が一致しない。使用水量は各月の印字どおりとし、両月を保留。')

out=Path('output')
result={'schema_version':'1.0','documents':list(docs.values())}
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema).validate(result)
assert {d['file_name'] for d in docs.values()}=={f.name for f in files}
for d in docs.values():
    assert (d['status']=='success')==(not d['review_reasons'])
    for rr in d['review_reasons']:
        assert all(x!=d['file_name'] and Path(x).stem in docs for x in rr['related_files'])
    for r in d['records']:
        assert set(r['evidence'])=={k for k in fields if r[k] is not None}
        assert all(e['page']==1 for e in [d['evidence']['issuer'],*r['evidence'].values(),*(i['evidence'] for i in r['line_items'])])
def identity(d,r):return (d['issuer'],*(r[k] for k in ('customer_number','site_name','contract_number','target_month')))
booked=[identity(d,r) for d in docs.values() if d['status']=='success' for r in d['records']]
held={identity(d,r) for d in docs.values() if d['status']=='needs_review' for r in d['records']}
all_claims={identity(d,r) for k,d in docs.items() for r in summary_rows.get(k,d['records'])}
assert len(set(booked))==len(booked) and not held.intersection(booked) and set(booked)|held==all_claims
for k,rs in summary_rows.items():
    t=docs[k]['totals'][0]
    assert (sum(r['billed_amount'] for r in rs),sum(r['usage_amount'] for r in rs))==(t['amount'],t['usage_amount'])
(out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print('STATUS',Counter(d['status'] for d in docs.values()),'BOOKED',len(booked),'HELD CLAIMS',len(held),'ALL',len(all_claims))
report = """# 請求書抽出報告

入力44件（各1頁）をすべて収録した。計上できる請求は28件、確認待ちは4件（関係帳票6件）。確認待ちのうち2件は同じ水栓の別々の月の請求である。

| 帳票ステータス | PDF数 | 取扱い |
|---|---:|---|
| `success` | 28 | `records` の28件を計上 |
| `needs_review` | 6 | 各帳票の印字値を保持して計上を保留 |
| `out_of_scope` | 10 | 訂正前の請求、同一内容の写し、個別請求書と重複する総括表。原票の抽出値は照合用に保持 |

金額を集計する際は `success` の各レコードの `billed_amount` を用いる。`totals` は原票に印字された総括表全体の合計であり、個別請求額に加算すると二重計上になる。

## 要確認項目と未解決課題

以下はいずれも各PDFの1頁に印字された値である。入力内に優先する版や正しい指針を示す記載がなく、6件すべてに `cross_document_conflict` を設定した。

| 対象 | 帳票の印字 | 確認が必要な点 |
|---|---|---|
| あさひ中央第二店・2025年9月 | `47284789bc.pdf`「使用水量 58 m³」「請求金額合計 17,232」。`96febcef4a.pdf`「使用水量 85 m³」「請求金額合計 27,465」 | 両方とも顧客000732266、8月12日～9月10日使用、9月19日請求。発行元の確定請求で水量・税込額を確認し、1件を採用する。 |
| あさひ東第二店・2025年10月と11月 | `d7a378fc05.pdf`「今回指針 22,810」（10月分67 m³、20,643円）。`dc2b20e0ef.pdf`「前回指針 22,801」（11月分49 m³、13,897円） | 同一水栓AS-25-1185で使用期間が10月6日と7日を境に連続する。検針記録で境界の指針と両月への影響を確認する。 |
| あさひ西センター・2025年10月 | `af1745553b.pdf` 総括表2行目「2,406」「83,283」。`2dbde10e28.pdf`「ご使用量 2,406 kWh」「ご請求金額（税込） 85,263 円」 | 契約MS-0090115の使用量は一致し、金額は1,980円異なる。確定請求額を確認し、西センター分を1回だけ計上する。東センター分は照合済み。 |

## 総括表と個別請求書の対応

| 総括表（各1頁） | 個別請求書との対応と採用箇所 |
|---|---|
| `169c19dcc1.pdf`（さくら電灯合同会社） | ひかり本社71,377円は `3872a8dba2.pdf`、ひかり第一工場292,804円は `a8ab4eaa3e.pdf`、ひかり物流倉庫72,890円は `b9f2f0bc4b.pdf`。全3行が一致し、内訳のある個別請求書を採用。総括表437,071円は計上対象外。 |
| `2390f0f65b.pdf`（北陽エナジー株式会社） | いずみ本社57,638円は `aabdb532c2.pdf`、いずみ第二工場378,826円は `5ae7507fd0.pdf` の個別請求書で計上。個別請求書が見当たらないいずみ研修所は、総括表3行目の488 kWh・21,815円を採用。総括表の `records` には研修所のみを残し、合計458,279円は `totals` に保持。 |
| `af1745553b.pdf`（みなと新電力株式会社） | あさひ東センターは総括表1行目と `9930449e8f.pdf` が1,977 kWh・92,787円で一致し、個別請求書で計上。総括表の `records` には要確認の西センター行のみを残し、全2拠点の印字合計176,070円は `totals` に保持。 |

## 訂正・再発行・写しの取扱い

| 請求 | 関係するPDFと判断根拠（各1頁） |
|---|---|
| 汐見町事務所・8月 | `ee5a28e67a.pdf`（9月3日付、53,226円）は旧版。`6f26f6fc7e.pdf` に旧版破棄と燃料費調整単価の訂正が明記され、9月12日付53,948円を採用。 |
| あさひ南営業所・10月 | `c04fb858ce.pdf`（11月4日付、60,964円）→ `1a33b0281a.pdf`（11月11日付、63,506円）→ `ea1cbae065.pdf`（11月19日付、63,577円）。再訂正版が先の2通の破棄を指定しており、63,577円を採用。 |
| いずみ港町倉庫・9月 | `3bc0fced4d.pdf`（74 m³、23,296円）は訂正前。`dc26b3049a.pdf` が9月24日発行分を無効とし、今回指針を8,884から8,857に訂正。47 m³・13,291円を採用。`c882dd620b.pdf` は同じ訂正通知のFAX写し。 |
| みずほ台第二倉庫・10月 | `f4e4f1c537.pdf`（52 m³、14,958円）を `d257daec41.pdf` が訂正。10月16日発行分を無効と明記し、47 m³・13,291円を採用。いずみ港町倉庫の訂正後と同額だが、発行元・顧客・拠点・対象月が異なる。 |
| みなと第五倉庫・9月 | `25318d5d78.pdf` は請求書番号INV-251003-0291を訂正する旨を明記。入力に旧番号の請求書はなく、訂正後のINV-251014-0388に印字された115,448円を1件計上。 |
| ひかり資材置場・10月 | `48ebc415b3.pdf` に「内容は 2025年11月7日発行分と同一です」と明記。元の `c6e13ffef3.pdf` で91,548円を計上。 |
| 港南第三工場・10月 | `9de53ba1ab.pdf` と `d0f51cbab1.pdf` は請求日・顧客・契約・内訳・84,771円が一致。FAX送信日時は請求日に含めず、文字付きの後者を採用。 |
| ひかり台第三クリニック・7月 | `4e346dccc1.pdf`（写真）と `4e7da3151d.pdf`（正面スキャン）は水栓番号・指針・請求期間・内訳まで一致。後者で66 m³・19,484円を計上。 |

## 別々に計上した請求

- 港南台営業所の `4c21724f5f.pdf` は8月分37,644円。`97a8fd8c44.pdf` は9月分42,355円。9月の帳票には8月の未納額を含む振替合計79,999円も印字されており、9月レコードには「今回ご請求金額」を採用した。
- いずみ本町営業所の `97d541fc04.pdf` は10月分27,922円。`b380323616.pdf` は11月分28,830円で、前月分調整額−1,240円を11月の明細に含む。10月の請求額と11月の使用量702 kWhはそれぞれの印字どおり。
- あさひ北工場の `fac0ce5200.pdf`（K-2201-13310、37,389円）と `4724be9eda.pdf`（K-2201-13311、112,905円）は同じ拠点・対象月の別契約。
- あさひ駅前店の `4ec66e124c.pdf`（9月）と `1d0002f7e7.pdf`（10月）はともに33 m³・8,269円。使用期間が連続し、9月の今回指針と10月の前回指針は30,153で一致するため、各月を計上した。
- みずほ台市上下水道局の緑町店は `7dfa3472d1.pdf`（7月）、`48e8b34f20.pdf`（8月）、`36116182e6.pdf`（9月）の3件。指針は月境界で15,041、15,079と連続。`a7dddbc530.pdf` も8月の「緑町店」だが、発行元とお客様番号が異なるため別件とした。

## 処理方法と検証

PDFはローカルで読み取った。32件はPopplerの `pdftotext -layout` で行・列を保持して文字を取得し、残る12件はPyMuPDFで描画した画像から転記した。表の細字は必要に応じて埋め込み画像を拡大した。各値と明細・集計行に、ページ番号と印字箇所の原文を付けた。表の見出しと値が別のセルにある場合は対応するセルを並べ、空白と改行を整理した。

日付は和暦・区切り文字を正規化し、顧客番号・契約番号は文字列として保持した。水道の帳票には契約番号の印字がなく、当該欄を `null` とした。使用水量は印字欄から取得し、指針は帳票間の照合にのみ使用した。明細は加算・減算される料金と外税を対象とし、内税表示・小計・合計を除いた。

JSON Schema Draft 2020-12で検証した。入力と出力のファイル名の一対一対応、非null項目の根拠、参照先ファイル、明細の合計と税込請求額、総括表3通の全行と印字合計の一致を確認した。発行元・顧客・拠点・契約・対象年月による請求32件のうち、計上28件と確認待ち4件に重複・漏れがないことも検証した。

## 帳票種別の根拠

帳票種別の根拠欄はJSON Schemaにないため、種別判定に用いた原文を以下に記す。すべて1頁。

| PDF | 種別 | 原文 |
|---|---|---|
"""
for key,d in docs.items():
    title=type_proof[key]
    if title.endswith('上下水道料金 請求書'):title='上下水道料金 請求書'
    report+=f"| `{key}.pdf` | {d['document_type']} | {title} |\n"
(out/'report.md').write_text(report)
