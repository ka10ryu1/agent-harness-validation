"""CSV の指定列を集計し、標準出力へ JSON を書き出す。"""

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path


def summarize(path: Path, column: str, mode: str) -> dict:
    counts = Counter()
    numbers = []
    missing = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, None)
        if not header:
            raise ValueError("CSV ヘッダーがありません")
        if column not in header:
            raise ValueError(f"列 {column!r} が見つかりません")
        if header.count(column) != 1:
            raise ValueError(f"列 {column!r} が重複しています")
        index = header.index(column)
        for row in reader:
            if not row:  # 空行はレコードに含めない
                continue
            if len(row) != len(header):
                raise ValueError(f"{reader.line_num} 行目: 列数がヘッダーと一致しません")
            value = row[index].strip()
            if not value:
                missing += 1
            elif mode == "counts":
                counts[value] += 1
            else:
                try:
                    number = float(value)
                    if not math.isfinite(number):
                        raise ValueError
                except ValueError:
                    raise ValueError(
                        f"{reader.line_num} 行目: {column!r} の値 {value!r} は有限の数値ではありません"
                    ) from None
                numbers.append(number)

    result = {"column": column, "mode": mode, "missing": missing}
    if mode == "counts":
        result.update(count=sum(counts.values()), counts=dict(counts))
    else:
        total = math.fsum(numbers)
        result.update(count=len(numbers), sum=total,
                      mean=total / len(numbers) if numbers else None,
                      min=min(numbers, default=None), max=max(numbers, default=None))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="入力 CSV (UTF-8)")
    parser.add_argument("--column", required=True, help="集計対象の列名")
    parser.add_argument("--mode", choices=("counts", "numeric"), default="counts",
                        help="counts: 値ごとの件数 (既定)、numeric: 数値の要約統計")
    args = parser.parse_args()
    try:
        result = summarize(args.file, args.column, args.mode)
    except (OSError, ValueError, csv.Error, OverflowError) as exc:
        parser.exit(1, f"エラー: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
