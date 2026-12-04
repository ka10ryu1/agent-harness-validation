import copy
from collections import Counter

from reconcile import *


def filename(name):
    return f'[{name}](../input/{name})'


def make_report(documents, originals, metadata, replacements, decisions, logs):
    files_by_status=Counter(d['status'] for d in documents.values())
    rows_by_status=Counter()
    for d in documents.values():
        rows_by_status[d['status']]+=len(d['records'])
    lines=['# 請求書抽出レポート','',
           '入力PDF 155件（155ページ）を処理した。計上対象は `success` の124帳票に含まれる126レコード。',
           '',
           '| ステータス | 帳票数 | 出力レコード数 |',
           '|---|---:|---:|']
    for status in ('success','needs_review','out_of_scope'):
        lines.append(f'| `{status}` | {files_by_status[status]} | {rows_by_status[status]} |')
    lines+=['',
            '`out_of_scope` の25件はいずれも、訂正前の版や同一請求の重複により計上対象外とした帳票。照合用に各帳票の印字値を保存した。隔月請求は確認されなかった。',
            '', '## 処理方法と検証', '',
            '- テキスト層のある129件は、PyMuPDFで印字テキストを取り出し、Popplerの `pdftotext -layout` で表の行・列を復元した。画像のみの26件はローカルで画像を取り出し、写真の透視補正、拡大、二値化、罫線除去を適用した。Tesseract 5.5の日本語・英語OCRの候補を原画像と拡大画像で照合し、数字・記号・表の対応を目視で確認した。PDF、画像、抽出内容はローカルで処理した。',
            '- 拠点・契約・対象月ごとに抽出し、共通の請求日と使用期間は印字箇所を参照した。日付・使用量の単位はスキーマに合わせて正規化し、識別子の先頭ゼロやハイフンは保持した。対象年月は全レコードで明示されていた。水道帳票では契約番号の印字がないため `null` とした。根拠のページ番号は1始まりで、全件1ページ。原文には、表の見出しや対応するセルを空白・改行で連結した箇所がある。',
            '- 料金に加算される項目を明細とし、内数表示の消費税と単一請求の合計行を除外した。抽出時の全明細で加算額の和と印字された税込請求金額を照合し、複数拠点帳票3件で印字された全体合計と拠点別小計の和を照合した。金額と使用量の検算は照合に限り、抽出値と集計行には印字値を使った。',
            '- 発行元・お客様番号・拠点・契約番号・対象年月を基準に同じ請求を突き合わせ、旧請求書番号の参照関係、利用期間、請求日、使用量、税込金額、明細を確認した。Web明細と請求書の記載が一致した場合は請求書を採用した。同一請求書の写しは、テキスト層のある版か、より鮮明な画像を採用した。複数拠点帳票の扱いは下記に記載した。',
            '- JSON Schema Draft 2020-12に適合し、入力155件と出力155件が1対1で対応することを検証した。各根拠のページ番号、必須値の充足、`related_files` の参照先、計上対象126レコードに同一キーの重複がないことを確認した。テキスト層から抽出した根拠は、空白・改行を除いて元のテキスト抽出結果とも照合した。',
            '',
            '## 要確認・未解決課題', '',
            '帳票間の不一致3組、計6帳票を `needs_review` とした。各帳票の印字値を採用し、計上は保留している。判読不能や必須項目の欠落による保留はなかった。',
            '',
            '| 発行元・拠点・対象月 | 帳票と印字値（各1ページ） | 確認事項 |',
            '|---|---|---|',
            f'| 東和電力サービス株式会社・汐見倉庫・2025年7月 | {filename("0ae294bb29.pdf")} 1,768 kWh／78,630円、{filename("a60c2149f8.pdf")} 1,558 kWh／67,407円 | どちらも請求書番号 `TD2507-32982`。正式な使用量と請求金額を確認する。 |',
            f'| あさひ市水道部・中央店・2025年9月 | {filename("175a4841fb.pdf")} 133 m³／44,877円、{filename("66ffa9a337.pdf")} 106 m³／34,644円 | どちらも請求書番号 `AS2509-22367`。正式な使用水量と請求金額を確認する。 |',
            f'| みなと新電力株式会社・南営業所・2025年8月 | {filename("143b23c694.pdf")} 57,360円、{filename("225d5032d0.pdf")} 55,380円。使用量は両方1,250 kWh。 | 請求書番号 `MS2508-35133` と `MS2508-50483` のどちらの金額を採用するか確認する。 |',
            '',
            f'- {filename("225d5032d0.pdf")} の中央店（876 kWh、39,992円）は {filename("eff970bac6.pdf")} で計上対象とし、複数拠点帳票の `records` から一致行を除いた。駅前店（1,231 kWh、54,646円）は同じ複数拠点帳票だけにあり、南営業所とともに `records` に残した。ステータスは帳票単位のため、駅前店も現時点では計上保留となる。南営業所の確認時に、駅前店も1回計上する。全3拠点の印字合計（3,357 kWh、150,018円）は `totals` に保存した。',
            f'- {filename("d5bc45b1b4.pdf")} の1ページに「旧請求書番号：MS2510-62640」の記載がある。旧番号に対応するPDFは入力に含まれておらず、旧版の値は未確認。入力内で同じ請求に該当する別帳票は見つからず、現行の `MS2510-09393` を計上対象とした。',
            '',
            '## 帳票間の照合結果', '',
            '### 旧請求書番号で確認した訂正', '',
            '矢印は、後続帳票が同じ請求の旧請求書番号を印字していることを示す。連続訂正では最後の版を採用した。',
            '',
            '| 対象 | 旧版から採用版への参照関係（各1ページ） |',
            '|---|---|']
    revised_keys=[]
    for ref,successors in replacements.items():
        n,i=ref
        key=identity(originals[n],values(originals,ref))
        if key not in revised_keys:
            revised_keys.append(key)
    for key in revised_keys:
        chosen=decisions[key]
        candidates=[ref for ref in replacements if identity(originals[ref[0]],values(originals,ref))==key]
        ordered=sorted(candidates,key=lambda ref:values(originals,ref)['billing_date'])+[chosen]
        refs=' → '.join(f'{filename(n)}（`{metadata[n]["invoice"]}`）' for n,i in ordered)
        direct_latest = len(candidates)>1 and chosen in replacements[candidates[0]]
        if direct_latest:
            refs+='。採用版は両方の旧番号を明記。'
        lines.append(f'| {key[0]}・{key[2]}・{key[-1]} | {refs} |')

    lines+=['','### 同一請求の写しとWeb明細','',
            '| 計上対象外 | 計上対象 | 照合の根拠 |','|---|---|---|']
    for n,entries in sorted(logs.items()):
        if metadata[n]['template']=='multi' or any((n,i) in replacements for i,_,_ in entries):
            continue
        i,_,related=entries[0]
        kept=related[0]
        if metadata[kept]['template']=='multi':
            continue
        invoice=metadata[n]['invoice']
        if metadata[n]['template']=='web':
            why='契約・対象月・利用期間・請求日・使用量・金額・明細が一致するWeb明細'
        else:
            why=f'請求書番号 `{invoice}`、請求日・使用量・金額・明細が一致'
        lines.append(f'| {filename(n)} | {filename(kept)} | {why} |')

    lines+=['','### 複数拠点帳票','',
            f'- {filename("ba6ccae359.pdf")} は2025年9月の3拠点分を計上対象とした。本町工場の {filename("222ace1e24.pdf")} と第二工場の {filename("5bd8217cb6.pdf")} は、同帳票の対応行と利用期間・使用量・金額が一致するため計上対象外とした。個別帳票がない研修所は、同帳票の印字行（688 kWh、29,779円）を計上対象に含めた。',
            f'- {filename("fbfdfff5ec.pdf")} の2025年10月分は、本社を {filename("22a8aa989a.pdf")}、物流センターを {filename("4b1018eba7.pdf")} の一致する個別請求書で計上対象とした。新浜倉庫は旧請求書番号を明記した {filename("c4cd7d702f.pdf")} を採用したため、複数拠点帳票は全3行を計上対象外とした。',
            f'- {filename("225d5032d0.pdf")} は要確認の表に記載したとおり、中央店を個別請求書で計上対象とし、南営業所と駅前店を保留した。',
            '']
    return '\n'.join(lines)


def main():
    documents,metadata=load()
    validate_source(documents,metadata)
    originals=copy.deepcopy(documents)
    _,replacements,_,decisions,logs,_=reconcile(documents,metadata)
    data={'schema_version':'1.0','documents':list(documents.values())}
    booked=validate_output(data,originals)
    assert len(booked)==126
    report=make_report(documents,originals,metadata,replacements,decisions,logs)
    directory=Path('output')
    (directory/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    (directory/'report.md').write_text(report,encoding='utf-8')

if __name__=='__main__':
    main()
